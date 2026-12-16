"""License-free geometric autorouter that writes PADS ASCII *ROUTE* paths.

Uses a coarse grid A* between unrouted pin pairs. Obstacles are foreign pads
and track segments. This is a fallback when BlazeRouter is unavailable — not a
replacement for PADS Router strategies.
"""

from __future__ import annotations

import heapq
import math
from typing import Iterable

from pads_mcp.ascii.layout_doc import LayoutDoc


def unrouted_pairs(doc: LayoutDoc, nets: list[str] | None = None) -> list[dict]:
    wanted = {name.lower() for name in nets} if nets else None
    pairs = []
    for signal in doc.signals:
        if wanted is not None and signal.name.lower() not in wanted:
            continue
        for conn in signal.connections:
            if _is_routed(conn):
                continue
            ax, ay = _pin_xy(doc, conn.pin_a)
            bx, by = _pin_xy(doc, conn.pin_b)
            pairs.append(
                {
                    "net": signal.name,
                    "from": conn.pin_a,
                    "to": conn.pin_b,
                    "x1": ax,
                    "y1": ay,
                    "x2": bx,
                    "y2": by,
                    "length": math.hypot(bx - ax, by - ay),
                }
            )
    pairs.sort(key=lambda item: item["length"])
    return pairs


def autoroute(
    doc: LayoutDoc,
    *,
    nets: list[str] | None = None,
    width: float | None = None,
    clearance: float | None = None,
    layers: list[str] | None = None,
    via: str = "STANDARDVIA",
    grid: float | None = None,
    dry_run: bool = False,
) -> dict:
    track = width if width is not None else doc.rule_mm("REC_TRACK_WIDTH", 0.2) or 0.2
    gap = clearance if clearance is not None else doc.rule_mm("TRACK_TO_TRACK", 0.2) or 0.2
    step = grid if grid is not None else max(track + gap, 0.2)
    layer_names = layers or ["top", "bottom"]
    layer_ids = [doc.parse_layer(name) for name in layer_names]
    pairs = unrouted_pairs(doc, nets)
    if dry_run:
        return {
            "via": "ascii-astar",
            "dry_run": True,
            "pending": pairs,
            "count": len(pairs),
            "width": track,
            "clearance": gap,
            "grid": step,
            "layers": layer_names,
        }

    routed = []
    failed = []
    for pair in pairs:
        obstacles = _obstacle_disks(
            doc,
            exclude_net=pair["net"],
            exclude_pins={pair["from"].lower(), pair["to"].lower()},
            radius=track / 2 + gap,
        )
        path = _route_pair(
            doc,
            pair,
            layer_ids=layer_ids,
            step=step,
            obstacles=obstacles,
            keepout_radius=track / 2 + gap,
        )
        if path is None:
            failed.append({**pair, "reason": "no path"})
            continue
        if not dry_run:
            # remove empty stub connection then add routed one
            signal = doc.signal(pair["net"])
            if signal is not None:
                signal.connections = [
                    conn
                    for conn in signal.connections
                    if not (
                        {conn.pin_a.lower(), conn.pin_b.lower()}
                        == {pair["from"].lower(), pair["to"].lower()}
                        and not _is_routed(conn)
                    )
                ]
            doc.add_route(pair["net"], pair["from"], pair["to"], path, width=track, via=via)
            obstacles.extend(
                _segment_disks(path, radius=track / 2 + gap * 0.5)
            )
        routed.append({"net": pair["net"], "from": pair["from"], "to": pair["to"], "points": path})
    return {
        "via": "ascii-astar",
        "routed": routed,
        "failed": failed,
        "routed_count": len(routed),
        "failed_count": len(failed),
        "width": track,
        "clearance": gap,
        "grid": step,
        "layers": layer_names,
    }


def _is_routed(conn) -> bool:
    if not conn.points:
        return False
    # Unroute leaves endpoints with layers 0 and 65 and no midpoints.
    if len(conn.points) == 2 and conn.points[0].layer == 0 and conn.points[1].layer == 65:
        return False
    if len(conn.points) == 2 and all(point.layer in {0, 65} for point in conn.points):
        return False
    return len(conn.points) > 2 or any(point.layer not in {0, 65} for point in conn.points)


def _pin_xy(doc: LayoutDoc, pin: str) -> tuple[float, float]:
    ref, _, name = pin.partition(".")
    part = doc.part(ref)
    for item in part.ensure_pins():
        if item.name == name:
            return item.x, item.y
    return part.x, part.y


def _obstacle_disks(
    doc: LayoutDoc,
    exclude_net: str | None,
    radius: float,
    exclude_pins: set[str] | None = None,
) -> list[tuple[float, float, float]]:
    disks = []
    skip_pins = exclude_pins or set()
    for part in doc.parts:
        for pin in part.ensure_pins():
            full = f"{part.ref}.{pin.name}".lower()
            if full in skip_pins:
                continue
            disks.append((pin.x, pin.y, max(pin.radius, 0.15) + radius * 0.25))
    for track in doc.tracks():
        if exclude_net and track.get("net", "").lower() == exclude_net.lower():
            continue
        disks.append((track["x1"], track["y1"], radius))
        disks.append((track["x2"], track["y2"], radius))
        mx = (track["x1"] + track["x2"]) / 2
        my = (track["y1"] + track["y2"]) / 2
        disks.append((mx, my, radius))
    return disks


def _segment_disks(path: list, radius: float) -> list[tuple[float, float, float]]:
    disks = []
    for point in path:
        disks.append((float(point[0]), float(point[1]), radius))
    return disks


def _route_pair(
    doc: LayoutDoc,
    pair: dict,
    *,
    layer_ids: list[int],
    step: float,
    obstacles: list[tuple[float, float, float]],
    keepout_radius: float,
) -> list | None:
    extents = doc.extents() or {
        "min_x": min(pair["x1"], pair["x2"]) - 5,
        "min_y": min(pair["y1"], pair["y2"]) - 5,
        "max_x": max(pair["x1"], pair["x2"]) + 5,
        "max_y": max(pair["y1"], pair["y2"]) + 5,
    }
    margin = max(step * 4, 2.0)
    min_x = extents["min_x"] - margin
    min_y = extents["min_y"] - margin
    max_x = extents["max_x"] + margin
    max_y = extents["max_y"] + margin

    def cell(x: float, y: float) -> tuple[int, int]:
        return (int(round((x - min_x) / step)), int(round((y - min_y) / step)))

    def world(ix: int, iy: int) -> tuple[float, float]:
        return (min_x + ix * step, min_y + iy * step)

    start = cell(pair["x1"], pair["y1"])
    goal = cell(pair["x2"], pair["y2"])
    max_ix = int((max_x - min_x) / step) + 1
    max_iy = int((max_y - min_y) / step) + 1

    def blocked(ix: int, iy: int) -> bool:
        if ix < 0 or iy < 0 or ix > max_ix or iy > max_iy:
            return True
        x, y = world(ix, iy)
        # allow start/goal even if near own pads
        if (ix, iy) in {start, goal}:
            return False
        for ox, oy, rad in obstacles:
            if math.hypot(x - ox, y - oy) < rad + keepout_radius * 0.15:
                return True
        return False

    path_cells = _astar(start, goal, blocked)
    if path_cells is None:
        # try direct Manhattan corridor ignoring soft obstacles near ends
        path_cells = _manhattan(start, goal)
        if any(blocked(ix, iy) for ix, iy in path_cells[1:-1]):
            return None

    layer = layer_ids[0]
    points = []
    for index, (ix, iy) in enumerate(path_cells):
        x, y = world(ix, iy)
        if index == 0:
            x, y = pair["x1"], pair["y1"]
        elif index == len(path_cells) - 1:
            x, y = pair["x2"], pair["y2"]
        points.append([x, y, "top" if layer == layer_ids[0] else "bottom"])
    # simplify collinear
    return _simplify(points)


def _astar(start, goal, blocked) -> list[tuple[int, int]] | None:
    open_heap = [(0, start)]
    came: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    cost = {start: 0}
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    while open_heap:
        _, current = heapq.heappop(open_heap)
        if current == goal:
            break
        cx, cy = current
        for dx, dy in dirs:
            nxt = (cx + dx, cy + dy)
            if blocked(nxt[0], nxt[1]):
                continue
            step_cost = 1.414 if dx and dy else 1.0
            tentative = cost[current] + step_cost
            if tentative < cost.get(nxt, 1e18):
                cost[nxt] = tentative
                came[nxt] = current
                heuristic = math.hypot(goal[0] - nxt[0], goal[1] - nxt[1])
                heapq.heappush(open_heap, (tentative + heuristic, nxt))
    if goal not in came:
        return None
    path = []
    node: tuple[int, int] | None = goal
    while node is not None:
        path.append(node)
        node = came[node]
    path.reverse()
    return path


def _manhattan(start, goal) -> list[tuple[int, int]]:
    path = [start]
    x, y = start
    gx, gy = goal
    while x != gx:
        x += 1 if gx > x else -1
        path.append((x, y))
    while y != gy:
        y += 1 if gy > y else -1
        path.append((x, y))
    return path


def _simplify(points: list) -> list:
    if len(points) <= 2:
        return points
    out = [points[0]]
    for index in range(1, len(points) - 1):
        prev, cur, nxt = out[-1], points[index], points[index + 1]
        v1 = (cur[0] - prev[0], cur[1] - prev[1])
        v2 = (nxt[0] - cur[0], nxt[1] - cur[1])
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        same_layer = cur[2] == prev[2] == nxt[2]
        if abs(cross) < 1e-9 and same_layer:
            continue
        out.append(cur)
    out.append(points[-1])
    return out
