"""Same-layer clearance from a parsed Layout ASCII document."""

from __future__ import annotations

import math

from pads_mcp.ascii.layout_doc import LayoutDoc


def check_clearance(doc: LayoutDoc, nets: list[str] | None = None) -> list[dict]:
    rules = doc.clearance_rules()
    track_gap = rules.get("TRACK_TO_TRACK", 0.2)
    min_width = rules.get("MIN_TRACK_WIDTH", 0.0)
    pad_gap = rules.get("PAD_TO_TRACK", track_gap)
    selected = {name.lower() for name in nets} if nets else None
    tracks = [
        track
        for track in doc.tracks()
        if selected is None or track["net"].lower() in selected
    ]
    others = doc.tracks() if selected else tracks
    findings = []
    for index, track in enumerate(tracks):
        if track["width"] + 1e-6 < min_width:
            findings.append(
                {
                    "type": "width",
                    "net": track["net"],
                    "gap_mm": track["width"],
                    "required_mm": min_width,
                    "x": track["x1"],
                    "y": track["y1"],
                }
            )
        for other in others[index + 1 :] if selected is None else others:
            if other is track or other["layer"] != track["layer"]:
                continue
            if _same_segment(track, other):
                continue
            if track["net"] == other["net"] and _shares_endpoint(track, other):
                continue
            gap = _segment_gap(
                (track["x1"], track["y1"]),
                (track["x2"], track["y2"]),
                track["width"],
                (other["x1"], other["y1"]),
                (other["x2"], other["y2"]),
                other["width"],
            )
            if gap + 1e-4 < track_gap:
                findings.append(
                    {
                        "type": "track_to_track",
                        "net": track["net"],
                        "other": other["net"],
                        "layer": track["layer"],
                        "gap_mm": round(gap, 4),
                        "required_mm": track_gap,
                        "x": track["x2"],
                        "y": track["y2"],
                    }
                )
        for part in doc.parts:
            for pin in part.ensure_pins():
                gap = _point_segment_gap(
                    (pin.x, pin.y),
                    pin.radius,
                    (track["x1"], track["y1"]),
                    (track["x2"], track["y2"]),
                    track["width"],
                )
                own = track["pin_a"].split(".", 1)[0].lower() == part.ref.lower() or track[
                    "pin_b"
                ].split(".", 1)[0].lower() == part.ref.lower()
                if own and gap < pin.radius:
                    continue
                if gap + 1e-4 < pad_gap:
                    findings.append(
                        {
                            "type": "pad_to_track",
                            "net": track["net"],
                            "other": f"{part.ref}.{pin.name}",
                            "gap_mm": round(gap, 4),
                            "required_mm": pad_gap,
                            "x": pin.x,
                            "y": pin.y,
                        }
                    )
    return findings


def check_placement(doc: LayoutDoc) -> list[dict]:
    body_gap = doc.rule_mm("BODY_TO_BODY", 0.2) or 0.2
    findings = []
    for index, left in enumerate(doc.parts):
        for right in doc.parts[index + 1 :]:
            distance = math.hypot(left.x - right.x, left.y - right.y)
            # Without a courtyard polygon, treat a 1 mm body radius.
            gap = distance - 1.0
            if gap < body_gap:
                findings.append(
                    {
                        "type": "body",
                        "a": left.ref,
                        "b": right.ref,
                        "gap_mm": round(gap, 4),
                        "required_mm": body_gap,
                    }
                )
    outline = doc.outline_points()
    if outline:
        min_x = min(p[0] for p in outline)
        max_x = max(p[0] for p in outline)
        min_y = min(p[1] for p in outline)
        max_y = max(p[1] for p in outline)
        for part in doc.parts:
            if not (min_x <= part.x <= max_x and min_y <= part.y <= max_y):
                findings.append({"type": "outside_board", "ref": part.ref, "x": part.x, "y": part.y})
    return findings


def _same_segment(left: dict, right: dict) -> bool:
    return (left["x1"], left["y1"], left["x2"], left["y2"]) == (
        right["x1"],
        right["y1"],
        right["x2"],
        right["y2"],
    )


def _shares_endpoint(left: dict, right: dict) -> bool:
    points = ((left["x1"], left["y1"]), (left["x2"], left["y2"]))
    others = ((right["x1"], right["y1"]), (right["x2"], right["y2"]))
    for point in points:
        for other in others:
            if abs(point[0] - other[0]) < 1e-6 and abs(point[1] - other[1]) < 1e-6:
                return True
    return False


def _segment_gap(a1, a2, aw, b1, b2, bw) -> float:
    return _segment_distance(a1, a2, b1, b2) - aw / 2 - bw / 2


def _point_segment_gap(point, radius, a, b, width) -> float:
    return _point_segment_distance(point, a, b) - radius - width / 2


def _segment_distance(a1, a2, b1, b2) -> float:
    if _segments_intersect(a1, a2, b1, b2):
        return 0.0
    return min(
        _point_segment_distance(a1, b1, b2),
        _point_segment_distance(a2, b1, b2),
        _point_segment_distance(b1, a1, a2),
        _point_segment_distance(b2, a1, a2),
    )


def _point_segment_distance(point, start, end) -> float:
    px, py = point
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _segments_intersect(a1, a2, b1, b2) -> bool:
    def cross(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1 = cross(b1, b2, a1)
    d2 = cross(b1, b2, a2)
    d3 = cross(a1, a2, b1)
    d4 = cross(a1, a2, b2)
    return d1 * d2 < 0 and d3 * d4 < 0
