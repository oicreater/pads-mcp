"""Operations shared by every MCP tool."""

from __future__ import annotations

import math
import os
from pathlib import Path

from pads_mcp import library_store
from pads_mcp.autoroute import autoroute as ascii_autoroute, unrouted_pairs
from pads_mcp.checks.clearance import check_clearance, check_placement
from pads_mcp.com.memory import MemorySession
from pads_mcp.errors import PadsError

_SERVICE = None

TOOLBOXES = {
    "essential": [
        "pads_status",
        "logic_status",
        "layout_status",
        "logic_list_parts",
        "layout_list_components",
        "layout_list_nets",
        "layout_route",
        "layout_check",
        "logic_draw",
        "layout_save",
        "logic_save",
    ],
    "schematic": [
        "logic_open",
        "logic_list_parts",
        "logic_get_part",
        "logic_list_nets",
        "logic_place_part",
        "logic_wire",
        "logic_draw",
        "logic_list_sheets",
    ],
    "layout": [
        "layout_open",
        "layout_get_info",
        "layout_set_outline",
        "layout_list_components",
        "layout_move_component",
        "layout_place_component",
        "layout_get_pads",
    ],
    "routing": [
        "layout_list_nets",
        "layout_get_net",
        "layout_region",
        "layout_route",
        "layout_route_diff_pair",
        "layout_unroute",
        "layout_autoroute",
        "router_autoroute",
        "layout_check",
    ],
    "library": [
        "list_part_types",
        "get_part_type",
        "list_decals",
        "list_symbols",
        "create_symbol",
        "create_decal",
        "pads_list_libraries",
    ],
    "export": [
        "export_ascii",
        "export_netlist",
        "export_bom",
        "export_pos",
        "export_gerber",
        "export_drill",
        "export_pdf",
        "export_dxf",
        "layout_export_netlist_com",
        "layout_export_rules_com",
    ],
    "live": [
        "pads_status",
        "layout_live_components",
        "layout_live_nets",
        "layout_live_layers",
        "logic_live_parts",
        "logic_live_pins",
        "layout_select",
        "layout_integrity",
    ],
    "router": [
        "router_status",
        "router_open",
        "router_autoroute",
        "router_run_drc",
        "router_get_errors",
        "router_unroute",
        "router_list_strategies",
        "router_set_strategy",
        "layout_autoroute",
    ],
}


def get_service() -> "PadsService":
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = PadsService(_default_session())
    return _SERVICE


def set_service(service: "PadsService | None") -> None:
    global _SERVICE
    _SERVICE = service


def _default_session():
    if os.environ.get("PADS_MCP_MEMORY") == "1" or os.name != "nt":
        return MemorySession()
    from pads_mcp.com.live import LiveSession

    return LiveSession()


class PadsService:
    def __init__(self, session) -> None:
        self.session = session

    def status(self) -> dict:
        return self.session.status()

    def logic_status(self) -> dict:
        return {"logic": self.session.logic_doc.summary(), "dirty": self.session.logic_dirty}

    def layout_status(self) -> dict:
        return {"layout": self.session.layout_doc.summary(), "dirty": self.session.layout_dirty}

    def reload_layout(self) -> dict:
        refresh = getattr(self.session, "refresh_layout", None)
        if refresh:
            return refresh().summary()
        return self.session.layout_doc.summary()

    def reload_logic(self) -> dict:
        refresh = getattr(self.session, "refresh_logic", None)
        if refresh:
            return refresh().summary()
        return self.session.logic_doc.summary()

    def open_logic(self, path: str) -> dict:
        doc = self.session.open_logic(path, copy=True)
        return doc.summary()

    def open_layout(self, path: str) -> dict:
        doc = self.session.open_layout(path, copy=False)
        return doc.summary()

    def save_logic(self, path: str | None = None) -> dict:
        return {"path": self.session.save_logic(path)}

    def save_layout(self, path: str | None = None) -> dict:
        return {"path": self.session.save_layout(path)}

    def undo_logic(self) -> dict:
        return self.session.undo_logic()

    def undo_layout(self) -> dict:
        return self.session.undo_layout()

    def export_text(self, kind: str) -> dict:
        doc = self.session.logic_doc if kind == "logic" else self.session.layout_doc
        return {"format": "ascii", "kind": kind, "text": doc.dumps()}

    def list_logic_parts(self, sheet: str | None = None) -> dict:
        live = self.live_logic_parts(sheet)
        if live.get("via") == "com" and live.get("parts") is not None:
            return live
        parts = self.session.logic_doc.parts
        if sheet:
            parts = [part for part in parts if part.sheet == sheet]
        return {"via": "ascii", "parts": [part.to_dict() for part in parts], "count": len(parts)}

    def get_logic_part(self, ref: str) -> dict:
        live = self.live_logic_parts()
        if live.get("via") == "com":
            matches = [part for part in live.get("parts", []) if str(part.get("ref", "")).lower() == ref.lower()]
            if matches:
                primary = dict(matches[0])
                primary["gates"] = matches
                primary["via"] = "com"
                primary["count"] = len(matches)
                return primary
        part = self.session.logic_doc.part(ref).to_dict()
        part["via"] = "ascii"
        return part

    def live_logic_parts(self, sheet: str | None = None) -> dict:
        fn = self._require_com("live_logic_parts")
        if not fn:
            parts = self.session.logic_doc.parts
            if sheet:
                parts = [part for part in parts if part.sheet == sheet]
            return {
                "via": "ascii",
                "parts": [part.to_dict() for part in parts],
                "count": len(parts),
                "hint": "PowerLogic COM Gate.PositionX/Y needs a Windows pads-mcp session; ASCII cache used.",
            }
        try:
            rows = fn(sheet)
            return {"via": "com", "parts": rows, "count": len(rows)}
        except PadsError as exc:
            return {"via": "ascii", "unsupported": True, "reason": str(exc), "parts": [], "count": 0}

    def live_logic_pins(self, ref: str | None = None) -> dict:
        fn = self._require_com("live_logic_pins")
        if not fn:
            return {
                "via": "ascii",
                "unsupported": True,
                "reason": "Schematic pin XY needs PowerLogic COM (Pin.PositionX/Y).",
                "pins": [],
                "count": 0,
            }
        try:
            rows = fn(ref)
            return {"via": "com", "pins": rows, "count": len(rows)}
        except PadsError as exc:
            return {"via": "ascii", "unsupported": True, "reason": str(exc), "pins": [], "count": 0}

    def list_logic_nets(self) -> dict:
        return {"nets": [net.to_dict() for net in self.session.logic_doc.nets]}

    def get_logic_net(self, name: str) -> dict:
        net = self.session.logic_doc.net(name)
        if net is None:
            raise PadsError(f"net {name} not found")
        return net.to_dict()

    def place_logic_part(self, ref: str, part_type: str, x: float, y: float, rotation: float = 0, sheet: str = "1", pins: list[str] | None = None) -> dict:
        def edit(doc):
            doc.add_part(ref, part_type, x, y, rotation, sheet, pins)

        self.session.mutate_logic(edit)
        return self.session.logic_doc.part(ref).to_dict()

    def move_logic_part(self, ref: str, x: float, y: float) -> dict:
        def edit(doc):
            doc.move_part(ref, x, y)

        self.session.mutate_logic(edit)
        return self.session.logic_doc.part(ref).to_dict()

    def rotate_logic_part(self, ref: str, rotation: float) -> dict:
        def edit(doc):
            doc.rotate_part(ref, rotation)

        self.session.mutate_logic(edit)
        return self.session.logic_doc.part(ref).to_dict()

    def delete_logic_part(self, ref: str) -> dict:
        def edit(doc):
            doc.delete_part(ref)

        self.session.mutate_logic(edit)
        return {"deleted": ref}

    def set_logic_attribute(self, ref: str, name: str, value: str) -> dict:
        def edit(doc):
            doc.set_attribute(ref, name, value)

        self.session.mutate_logic(edit)
        return self.session.logic_doc.part(ref).to_dict()

    def set_logic_refdes(self, ref: str, new_ref: str) -> dict:
        def edit(doc):
            doc.set_refdes(ref, new_ref)

        self.session.mutate_logic(edit)
        return self.session.logic_doc.part(new_ref).to_dict()

    def logic_wire(self, action: str, net: str, pins: list[str] | None = None, pin: str | None = None) -> dict:
        action = action.lower()

        def edit(doc):
            if action in {"connect", "label"}:
                doc.connect(net, pins or [])
            elif action == "power":
                doc.connect(net, pins or [], power=True)
            elif action == "disconnect":
                if not pin:
                    raise PadsError("disconnect needs pin")
                doc.disconnect(net, pin)
            else:
                raise PadsError(f"unknown wire action {action}")

        self.session.mutate_logic(edit)
        return self.session.logic_doc.net(net).to_dict()

    def logic_draw(self, parts: list[dict], nets: list[dict]) -> dict:
        def edit(doc):
            for part in parts:
                doc.add_part(
                    part["ref"],
                    part["part_type"],
                    float(part["x"]),
                    float(part["y"]),
                    float(part.get("rotation", 0)),
                    part.get("sheet", "1"),
                    part.get("pins"),
                    part.get("attributes"),
                )
            for net in nets:
                doc.connect(net["name"], list(net.get("pins", [])), power=bool(net.get("power")))

        self.session.mutate_logic(edit)
        return self.session.logic_doc.summary()

    def list_sheets(self) -> dict:
        return {"sheets": list(self.session.logic_doc.sheets)}

    def add_sheet(self, sheet_id: str, name: str) -> dict:
        def edit(doc):
            doc.add_sheet(sheet_id, name)

        self.session.mutate_logic(edit)
        return {"sheets": list(self.session.logic_doc.sheets)}

    def layout_info(self) -> dict:
        doc = self.session.layout_doc
        return {**doc.summary(), "rules": doc.clearance_rules(), "stackup": doc.stackup()}

    def set_outline(self, shape: str, x: float = 0, y: float = 0, width: float = 0, height: float = 0, radius: float = 0, points: list | None = None) -> dict:
        def edit(doc):
            kwargs = {"x": x, "y": y, "width": width, "height": height, "radius": radius, "points": points or []}
            doc.set_outline(shape, **kwargs)

        self.session.mutate_layout(edit)
        return {"outline": self.session.layout_doc.outline_points(), "extents": self.session.layout_doc.extents()}

    def clear_outline(self) -> dict:
        def edit(doc):
            doc.clear_outline()

        self.session.mutate_layout(edit)
        return {"outline": []}

    def list_layers(self) -> dict:
        count = self.session.layout_doc.layer_count
        layers = [{"number": 1, "name": "top"}]
        for number in range(2, count):
            layers.append({"number": number, "name": f"inner{number - 1}"})
        if count > 1:
            layers.append({"number": count, "name": "bottom"})
        return {"layers": layers}

    def get_stackup(self) -> dict:
        return {"stackup": self.session.layout_doc.stackup()}

    def set_stackup(self, layers: list[dict]) -> dict:
        def edit(doc):
            doc.set_stackup(layers)

        self.session.mutate_layout(edit)
        return {"stackup": self.session.layout_doc.stackup()}

    def add_text(self, x: float, y: float, text: str, height: float = 1.5, layer: int = 1) -> dict:
        def edit(doc):
            doc.add_text(x, y, text, height, layer)

        self.session.mutate_layout(edit)
        return {"texts": len(self.session.layout_doc.texts)}

    def list_graphics(self) -> dict:
        items = []
        for item in self.session.layout_doc.line_items:
            items.append(
                {
                    "name": item.name,
                    "type": item.linetype,
                    "net": item.net,
                    "pieces": len(item.pieces),
                }
            )
        return {"graphics": items}

    def add_mounting_hole(self, x: float, y: float, radius: float) -> dict:
        def edit(doc):
            doc.add_mounting_hole(x, y, radius)

        self.session.mutate_layout(edit)
        return {"x": x, "y": y, "radius": radius}

    def list_components(self, query: str | None = None) -> dict:
        parts = self.session.layout_doc.parts
        if query:
            needle = query.lower()
            parts = [
                part
                for part in parts
                if needle in part.ref.lower() or needle in part.part_type.lower()
            ]
        return {"components": [part.to_dict() for part in parts]}

    def get_component(self, ref: str) -> dict:
        return self.session.layout_doc.part(ref).to_dict()

    def get_pads(self, ref: str | None = None, net: str | None = None) -> dict:
        doc = self.session.layout_doc
        pads = []
        if net:
            signal = doc.signal(net)
            if signal is None:
                raise PadsError(f"net {net} not found")
            wanted = []
            for conn in signal.connections:
                wanted.extend([conn.pin_a, conn.pin_b])
            for pin_name in wanted:
                part_ref, name = pin_name.split(".", 1)
                part = doc.part(part_ref)
                pin = next((item for item in part.ensure_pins() if item.name == name), None)
                point = pin or part.ensure_pins()[0]
                pads.append({"pin": pin_name, "x": point.x, "y": point.y, "net": net})
            return {"pads": pads}
        parts = [doc.part(ref)] if ref else doc.parts
        for part in parts:
            for pin in part.ensure_pins():
                pads.append({"ref": part.ref, "pin": pin.name, "x": pin.x, "y": pin.y, "radius": pin.radius})
        return {"pads": pads}

    def place_component(self, ref: str, part_type: str, x: float, y: float, rotation: float = 0, mirrored: bool = False, pins: list[dict] | None = None) -> dict:
        def edit(doc):
            doc.add_part(ref, part_type, x, y, rotation, mirrored, pins)

        self.session.mutate_layout(edit)
        return self.session.layout_doc.part(ref).to_dict()

    def move_component(self, ref: str, x: float, y: float) -> dict:
        live = getattr(self.session, "move_component_live", None)
        if live and self.session.kind == "com":
            live(ref, x, y)
            try:
                self.session.layout_doc.move_part(ref, x, y)
            except KeyError:
                pass
            return {"ref": ref, "x": x, "y": y, "via": "com"}

        def edit(doc):
            doc.move_part(ref, x, y)

        self.session.mutate_layout(edit)
        return self.session.layout_doc.part(ref).to_dict()

    def batch_move(self, moves: list[dict]) -> dict:
        def edit(doc):
            for move in moves:
                doc.move_part(move["ref"], float(move["x"]), float(move["y"]))
                if "rotation" in move:
                    doc.rotate_part(move["ref"], float(move["rotation"]))

        self.session.mutate_layout(edit)
        return {"moved": [move["ref"] for move in moves]}

    def rotate_component(self, ref: str, rotation: float) -> dict:
        live = getattr(self.session, "rotate_component_live", None)
        if live and self.session.kind == "com":
            live(ref, rotation)
            try:
                self.session.layout_doc.rotate_part(ref, rotation)
            except KeyError:
                pass
            return {"ref": ref, "rotation": rotation, "via": "com"}

        def edit(doc):
            doc.rotate_part(ref, rotation)

        self.session.mutate_layout(edit)
        return self.session.layout_doc.part(ref).to_dict()

    def flip_component(self, ref: str, bottom: bool | None = None) -> dict:
        live = getattr(self.session, "flip_component_live", None)
        if live and self.session.kind == "com":
            mirrored = live(ref, bottom)
            try:
                self.session.layout_doc.flip_part(ref, mirrored)
            except KeyError:
                pass
            return {"ref": ref, "mirrored": mirrored, "via": "com"}

        def edit(doc):
            doc.flip_part(ref, bottom)

        self.session.mutate_layout(edit)
        return self.session.layout_doc.part(ref).to_dict()

    def delete_component(self, ref: str) -> dict:
        def edit(doc):
            doc.delete_part(ref)

        self.session.mutate_layout(edit)
        return {"deleted": ref}

    def set_glued(self, ref: str, glued: bool) -> dict:
        live = getattr(self.session, "set_glued_live", None)
        if live and self.session.kind == "com":
            live(ref, glued)
            try:
                self.session.layout_doc.set_glued(ref, glued)
            except KeyError:
                pass
            return {"ref": ref, "glued": glued, "via": "com"}

        def edit(doc):
            doc.set_glued(ref, glued)

        self.session.mutate_layout(edit)
        return self.session.layout_doc.part(ref).to_dict()

    def align_components(self, refs: list[str], mode: str) -> dict:
        def edit(doc):
            parts = [doc.part(ref) for ref in refs]
            if mode == "left":
                target = min(part.x for part in parts)
                for part in parts:
                    doc.move_part(part.ref, target, part.y)
            elif mode == "top":
                target = max(part.y for part in parts)
                for part in parts:
                    doc.move_part(part.ref, part.x, target)
            elif mode == "grid":
                origin_x = min(part.x for part in parts)
                origin_y = min(part.y for part in parts)
                for index, part in enumerate(parts):
                    doc.move_part(part.ref, origin_x + index * 2, origin_y)
            else:
                raise PadsError("mode must be left, top, or grid")

        self.session.mutate_layout(edit)
        return self.list_components()

    def place_array(self, prefix: str, part_type: str, x: float, y: float, columns: int, rows: int, pitch_x: float, pitch_y: float) -> dict:
        def edit(doc):
            number = 1
            for row in range(rows):
                for column in range(columns):
                    doc.add_part(
                        f"{prefix}{number}",
                        part_type,
                        x + column * pitch_x,
                        y + row * pitch_y,
                    )
                    number += 1

        self.session.mutate_layout(edit)
        return {"placed": columns * rows}

    def ratsnest(self) -> dict:
        doc = self.session.layout_doc
        items = []
        for signal in doc.signals:
            for conn in signal.connections:
                routed = any(point.layer not in {0, 65} for point in conn.points)
                if routed:
                    continue
                start = _pin_xy(doc, conn.pin_a)
                end = _pin_xy(doc, conn.pin_b)
                items.append(
                    {
                        "net": signal.name,
                        "from": conn.pin_a,
                        "to": conn.pin_b,
                        "length_mm": round(math.hypot(end[0] - start[0], end[1] - start[1]), 4),
                    }
                )
        return {"airwires": items, "count": len(items)}

    def check_placement(self) -> dict:
        findings = check_placement(self.session.layout_doc)
        return {"violations": findings, "count": len(findings)}

    def list_nets(self) -> dict:
        doc = self.session.layout_doc
        nets = []
        for signal in doc.signals:
            pins = []
            for conn in signal.connections:
                pins.extend([conn.pin_a, conn.pin_b])
            nets.append(
                {
                    "name": signal.name,
                    "pins": sorted(set(pins)),
                    "connections": len(signal.connections),
                    "routed_segments": len([track for track in doc.tracks() if track["net"] == signal.name]),
                }
            )
        return {"nets": nets}

    def get_net(self, name: str) -> dict:
        doc = self.session.layout_doc
        signal = doc.signal(name)
        if signal is None:
            raise PadsError(f"net {name} not found")
        return {
            "name": signal.name,
            "connections": [
                {
                    "from": conn.pin_a,
                    "to": conn.pin_b,
                    "points": [
                        {"x": point.x, "y": point.y, "layer": point.layer, "width": point.width, "via": point.via}
                        for point in conn.points
                    ],
                }
                for conn in signal.connections
            ],
            "tracks": [track for track in doc.tracks() if track["net"] == signal.name],
        }

    def region(self, x1: float, y1: float, x2: float, y2: float) -> dict:
        doc = self.session.layout_doc
        min_x, max_x = sorted((x1, x2))
        min_y, max_y = sorted((y1, y2))

        def inside(x, y):
            return min_x <= x <= max_x and min_y <= y <= max_y

        parts = [part.to_dict() for part in doc.parts if inside(part.x, part.y)]
        tracks = [
            track
            for track in doc.tracks()
            if inside(track["x1"], track["y1"]) or inside(track["x2"], track["y2"])
        ]
        return {"parts": parts, "tracks": tracks, "vias": [via for via in doc.vias() if inside(via["x"], via["y"])]}

    def add_net(self, name: str) -> dict:
        def edit(doc):
            doc.add_net(name)

        self.session.mutate_layout(edit)
        return {"name": name}

    def route(self, net: str, pin_a: str, pin_b: str, path: list, width: float | None = None, via: str = "STANDARDVIA") -> dict:
        def edit(doc):
            start = _pin_xy(doc, pin_a)
            end = _pin_xy(doc, pin_b)
            points = [(*start, path[0][2] if path and len(path[0]) > 2 else "top"), *path, (*end, path[-1][2] if path and len(path[-1]) > 2 else "top")]
            doc.add_route(net, pin_a, pin_b, points, width, via)

        self.session.mutate_layout(edit)
        findings = check_clearance(self.session.layout_doc, [net])
        return {"net": net, "from": pin_a, "to": pin_b, "check": findings}

    def route_diff_pair(self, pair: str, positive: dict, negative: dict) -> dict:
        first = self.route(positive["net"], positive["from"], positive["to"], positive["path"], positive.get("width"))
        second = self.route(negative["net"], negative["from"], negative["to"], negative["path"], negative.get("width"))
        return {"pair": pair, "positive": first, "negative": second}

    def unroute(self, net: str | None = None, pin_a: str | None = None, pin_b: str | None = None) -> dict:
        removed = {"count": 0}

        def edit(doc):
            removed["count"] = doc.unroute(net, pin_a, pin_b)

        self.session.mutate_layout(edit)
        return removed

    def query_traces(self, net: str | None = None, layer: int | None = None) -> dict:
        tracks = self.session.layout_doc.tracks()
        if net:
            tracks = [track for track in tracks if track["net"].lower() == net.lower()]
        if layer is not None:
            tracks = [track for track in tracks if track["layer"] == layer]
        return {"tracks": tracks, "count": len(tracks)}

    def summarize_vias(self) -> dict:
        vias = self.session.layout_doc.vias()
        return {"count": len(vias), "vias": vias}

    def add_pour(self, net: str, points: list, layer: int = 1) -> dict:
        def edit(doc):
            doc.add_pour(net, points, layer)

        self.session.mutate_layout(edit)
        return {"net": net, "points": len(points)}

    def query_pours(self) -> dict:
        pours = [
            {
                "name": item.name,
                "net": item.net,
                "pieces": len(item.pieces),
                "points": list(item.pieces[0].coords) if item.pieces else [],
            }
            for item in self.session.layout_doc.line_items
            if item.linetype == "COPPER"
        ]
        return {"pours": pours}

    def edit_pour(self, name: str, points: list | None = None, net: str | None = None, layer: int | None = None) -> dict:
        def edit(doc):
            doc.edit_pour(name, points=points, net=net, layer=layer)

        self.session.mutate_layout(edit)
        return self.query_pours()

    def delete_pour(self, name: str) -> dict:
        def edit(doc):
            doc.delete_pour(name)

        self.session.mutate_layout(edit)
        return {"deleted": name}

    def add_keepout(self, points: list, layer: int = 0) -> dict:
        def edit(doc):
            doc.add_keepout([(float(p[0]), float(p[1])) for p in points], layer)

        self.session.mutate_layout(edit)
        return {"points": len(points), "layer": layer}

    def list_keepouts(self) -> dict:
        items = [
            {
                "name": item.name,
                "layer": item.pieces[0].level if item.pieces else 0,
                "points": list(item.pieces[0].coords) if item.pieces else [],
            }
            for item in self.session.layout_doc.line_items
            if item.linetype == "KEEPOUT"
        ]
        return {"keepouts": items, "count": len(items)}

    def list_part_decals(self) -> dict:
        return {"decals": self.session.layout_doc.list_part_decals()}

    def get_padstack(self, name: str) -> dict:
        return self.session.layout_doc.get_padstack(name)

    def apply_decal_pins(self) -> dict:
        applied = {"count": 0}

        def edit(doc):
            applied["count"] = doc.apply_decal_pins()

        self.session.mutate_layout(edit)
        return applied

    def set_net_rules(self, net: str, rules: dict) -> dict:
        def edit(doc):
            doc.set_net_rules(net, {str(k).upper(): float(v) for k, v in rules.items()})

        self.session.mutate_layout(edit)
        return {"net": net, "rules": rules}

    def delete_logic_sheet(self, sheet_id: str) -> dict:
        def edit(doc):
            doc.delete_sheet(sheet_id)

        self.session.mutate_logic(edit)
        return {"deleted": sheet_id, "sheets": self.session.logic_doc.sheets}

    def rename_logic_sheet(self, sheet_id: str, name: str) -> dict:
        def edit(doc):
            doc.rename_sheet(sheet_id, name)

        self.session.mutate_logic(edit)
        return {"id": sheet_id, "name": name, "sheets": self.session.logic_doc.sheets}

    def get_rules(self) -> dict:
        return {"rules": self.session.layout_doc.clearance_rules(), "unit": "mm"}

    def set_rules(self, rules: dict) -> dict:
        def edit(doc):
            for key, value in rules.items():
                doc.set_rule(key.upper(), float(value))

        self.session.mutate_layout(edit)
        return self.get_rules()

    def assign_net_class(self, net: str, net_class: str) -> dict:
        def edit(doc):
            if doc.signal(net) is None:
                raise PadsError(f"net {net} not found")
            line = f"PADS_MCP_NET_CLASS {net} {net_class}"
            if line not in doc.misc_lines:
                doc.misc_lines.append(line)
                doc.misc_dirty = True

        self.session.mutate_layout(edit)
        return {"net": net, "class": net_class}

    def check(self, net: str | None = None) -> dict:
        findings = check_clearance(self.session.layout_doc, [net] if net else None)
        return {"violations": findings, "count": len(findings)}

    def impedance(self, z_ohm: float, height_mm: float | None = None, er: float | None = None, copper_mm: float | None = None) -> dict:
        stack = self.session.layout_doc.stackup()
        dielectric = next((layer for layer in stack if layer.get("type") == "dielectric"), {})
        height = height_mm if height_mm is not None else float(dielectric.get("thickness_mm", 0.2))
        epsilon = er if er is not None else float(dielectric.get("er", 4.2))
        copper = copper_mm if copper_mm is not None else 0.035
        exponent = z_ohm * math.sqrt(epsilon + 1.41) / 87.0
        if exponent <= 0:
            raise PadsError("impedance must be positive")
        width = (5.98 * height / math.exp(exponent) - copper) / 0.8
        if width <= 0:
            raise PadsError("stackup cannot meet that impedance with a positive trace width")
        return {
            "target_ohm": z_ohm,
            "width_mm": round(width, 4),
            "height_mm": height,
            "er": epsilon,
            "copper_mm": copper,
            "model": "ipc-microstrip",
        }

    def bom(self, variant: str | None = None) -> dict:
        rows = {}
        for part in self.session.layout_doc.parts:
            if variant and part.attributes.get(f"DNP_{variant}", "").lower() in {"yes", "1", "true"}:
                continue
            key = (part.part_type, part.attributes.get("Value", ""))
            rows.setdefault(key, []).append(part.ref)
        items = [
            {"part_type": key[0], "value": key[1], "qty": len(refs), "refs": refs}
            for key, refs in sorted(rows.items())
        ]
        return {"items": items}

    def netlist(self) -> dict:
        return self.list_nets()

    def positions(self) -> dict:
        return {
            "units": "mm",
            "parts": [
                {
                    "ref": part.ref,
                    "x": part.x,
                    "y": part.y,
                    "rotation": part.rotation,
                    "side": "bottom" if part.mirrored else "top",
                    "part_type": part.part_type,
                }
                for part in self.session.layout_doc.parts
            ],
        }

    def cam_export(self, kind: str, path: str | None = None) -> dict:
        if self.session.kind != "com":
            return {
                "unsupported": True,
                "format": kind,
                "reason": "Gerber, drill, PDF and DXF are produced by PADS CAM. This session is not attached to PADS.",
            }
        target = path or str(Path.cwd() / f"pads-export.{kind}")

        def run():
            doc = self.session._document("layout")
            for method_name in (f"Export{kind.capitalize()}", "RunCam", "Export"):
                method = getattr(doc, method_name, None)
                if method is None:
                    continue
                try:
                    method(target) if method_name != "Export" else method(target, kind)
                    return {"format": kind, "path": target}
                except Exception as exc:
                    last = str(exc)
            return {
                "unsupported": True,
                "format": kind,
                "reason": "The open PADS Layout document has no CAM method for this format. Run CAM inside PADS, or File > Export.",
            }

        return self.session.call(run)

    def validate_layout(self) -> dict:
        problems = self.session.layout_doc.validate()
        return {"ok_design": not problems, "problems": problems}

    def validate_logic(self) -> dict:
        problems = self.session.logic_doc.validate()
        return {"ok_design": not problems, "problems": problems}

    def list_part_types(self) -> dict:
        design = sorted({part.part_type for part in self.session.layout_doc.parts})
        library = [record["name"] for record in library_store.list_records("part_types")]
        return {"design": design, "library": library}

    def get_part_type(self, name: str) -> dict:
        return library_store.get_record("part_types", name)

    def list_decals(self) -> dict:
        return {"decals": [record["name"] for record in library_store.list_records("decals")]}

    def get_decal(self, name: str) -> dict:
        return library_store.get_record("decals", name)

    def list_symbols(self) -> dict:
        design = sorted({part.part_type for part in self.session.logic_doc.parts})
        library = [record["name"] for record in library_store.list_records("symbols")]
        return {"design": design, "library": library}

    def create_symbol(self, name: str, pins: list[dict]) -> dict:
        path = library_store.save_record("symbols", name, {"pins": pins})
        return {"name": name, "path": path}

    def create_decal(self, name: str, pads: list[dict], body: dict | None = None) -> dict:
        path = library_store.save_record("decals", name, {"pads": pads, "body": body or {}})
        return {"name": name, "path": path}

    def set_dnp(self, ref: str, variant: str, dnp: bool, kind: str = "layout") -> dict:
        key = f"DNP_{variant}"

        def edit(doc):
            part = doc.part(ref)
            part.attributes[key] = "yes" if dnp else "no"
            if hasattr(doc, "parts_dirty"):
                doc.parts_dirty = True

        if kind == "logic":
            self.session.mutate_logic(edit)
        else:
            self.session.mutate_layout(edit)
        return {"ref": ref, "variant": variant, "dnp": dnp}

    def variant_bom(self, variant: str) -> dict:
        data = self.bom(variant)
        data["variant"] = variant
        return data

    def _require_com(self, method: str):
        fn = getattr(self.session, method, None)
        if self.session.kind != "com" or fn is None:
            return None
        return fn

    def live_components(self) -> dict:
        fn = self._require_com("live_components")
        if fn:
            rows = fn()
            return {"via": "com", "components": rows, "count": len(rows)}
        return {"via": "ascii", **self.list_components()}

    def live_nets(self) -> dict:
        fn = self._require_com("live_nets")
        if fn:
            rows = fn()
            return {"via": "com", "nets": rows, "count": len(rows)}
        return {"via": "ascii", **self.list_nets()}

    def live_pins(self, ref: str | None = None) -> dict:
        fn = self._require_com("live_pins")
        if fn:
            rows = fn(ref)
            return {"via": "com", "pins": rows, "count": len(rows)}
        pads = self.get_pads(ref=ref).get("pads", [])
        return {"via": "ascii", "pins": pads, "count": len(pads)}

    def live_layers(self) -> dict:
        fn = self._require_com("live_layers")
        if fn:
            return {"via": "com", **fn()}
        return {"via": "ascii", **self.list_layers()}

    def live_traces(self, net: str | None = None) -> dict:
        fn = self._require_com("live_traces")
        if fn:
            rows = fn(net)
            return {"via": "com", "tracks": rows, "count": len(rows)}
        return {"via": "ascii", **self.query_traces(net)}

    def live_vias(self) -> dict:
        fn = self._require_com("live_vias")
        if fn:
            rows = fn()
            return {"via": "com", "vias": rows, "count": len(rows)}
        return {"via": "ascii", **self.summarize_vias()}

    def select_objects(self, object_type: int = 9999, value: str = "", select: bool = True) -> dict:
        fn = self._require_com("select_objects")
        if not fn:
            return {
                "unsupported": True,
                "reason": "SelectObjects requires a live PADS Layout COM session.",
            }
        return fn(object_type, value, select)

    def integrity_test(self) -> dict:
        fn = self._require_com("integrity_test")
        if not fn:
            return {
                "unsupported": True,
                "reason": "IntegrityTest requires a live PADS Layout COM session.",
            }
        return fn()

    def export_netlist_com(self, path: str) -> dict:
        fn = self._require_com("export_netlist_com")
        if not fn:
            return {"unsupported": True, "reason": "ExportNetList requires live PADS COM."}
        return fn(path)

    def export_rules_com(self, path: str) -> dict:
        fn = self._require_com("export_rules_com")
        if not fn:
            return {"unsupported": True, "reason": "ExportRules requires live PADS COM."}
        return fn(path)

    def import_netlist(self, path: str) -> dict:
        fn = self._require_com("import_netlist_com")
        if not fn:
            return {"unsupported": True, "reason": "ImportNetList requires live PADS COM."}
        return fn(path)

    def eco_export(self, path: str) -> dict:
        fn = self._require_com("eco_export")
        if not fn:
            return {"unsupported": True, "reason": "ExportECOFile requires live PADS COM."}
        return fn(path)

    def eco_import(self, path: str) -> dict:
        fn = self._require_com("eco_import")
        if not fn:
            return {"unsupported": True, "reason": "ImportECOFile requires live PADS COM."}
        return fn(path)

    def check_ascii(self, path: str, ignore_net: str = "") -> dict:
        fn = self._require_com("check_ascii_com")
        if not fn:
            return {"unsupported": True, "reason": "CheckASCII requires live PADS COM."}
        return fn(path, ignore_net)

    def origin_grid(self, origin: list[float] | None = None, grid: float | None = None) -> dict:
        fn = self._require_com("origin_grid")
        if not fn:
            return {
                "unsupported": True,
                "reason": "Origin/grid COM properties require a live PADS Layout session.",
            }
        return fn(origin, grid)

    def list_libraries(self, name: str = "") -> dict:
        fn = self._require_com("list_libraries_com")
        if not fn:
            design = sorted({part.part_type for part in self.session.layout_doc.parts})
            library = [record["name"] for record in library_store.list_records("part_types")]
            return {
                "via": "json",
                "items": [{"name": item, "type": "part_type"} for item in library],
                "design": design,
                "count": len(library),
            }
        return {"via": "com", **fn(name)}

    def set_active_sheet(self, sheet: str) -> dict:
        fn = self._require_com("set_active_sheet")
        if not fn:
            sheets = self.session.logic_doc.sheets
            match = next((item for item in sheets if item["id"] == sheet or item["name"] == sheet), None)
            if match is None:
                raise PadsError(f"sheet {sheet} not found")
            return {"via": "ascii", "active": match, "sheets": sheets}
        return {"via": "com", **fn(sheet)}

    def export_ascii_sections(self, path: str, sections: int = -1) -> dict:
        fn = self._require_com("export_ascii_sections")
        if not fn:
            text = self.session.layout_doc.dumps()
            Path(path).write_text(text, encoding="utf-8")
            return {"via": "ascii", "path": path, "sections": sections, "size": len(text)}
        return {"via": "com", **fn(path, sections)}

    def mgc_get_outline(self) -> dict:
        fn = self._require_com("mgc_outline")
        if not fn:
            return {
                "unsupported": True,
                "reason": "True board outline polygons live on MGCPCB.Application, not IPowerPCBDoc.",
                "fallback_outline": self.session.layout_doc.outline_points(),
            }
        try:
            return fn(None)
        except PadsError as exc:
            return {"unsupported": True, "reason": str(exc), "fallback_outline": self.session.layout_doc.outline_points()}

    def mgc_set_outline(self, points: list) -> dict:
        fn = self._require_com("mgc_outline")
        if not fn:
            return {
                "unsupported": True,
                "reason": "PutBoardOutline requires MGCPCB.Application. Use layout_set_outline for ASCII BOARD lines.",
            }
        return fn(points)

    def mgc_get_stackup(self) -> dict:
        fn = self._require_com("mgc_stackup")
        if not fn:
            return {
                "unsupported": True,
                "reason": "Physical stackup is on MGCPCB, not PowerPCB. ASCII fallback is REMARK-based.",
                "fallback": self.session.layout_doc.stackup(),
            }
        try:
            return fn()
        except PadsError as exc:
            return {"unsupported": True, "reason": str(exc), "fallback": self.session.layout_doc.stackup()}

    def router_status(self) -> dict:
        fn = self._require_com("router_status")
        if not fn:
            return {
                "unsupported": True,
                "available": False,
                "reason": "BlazeRouter COM is only available on a Windows pads-mcp session.",
                "fallback": "layout_autoroute",
            }
        return fn()

    def router_open(self, path: str, no_lock: bool = False) -> dict:
        fn = self._require_com("router_open")
        if not fn:
            return {"unsupported": True, "reason": "router_open requires BlazeRouter COM."}
        return fn(path, no_lock=no_lock)

    def router_unroute(self) -> dict:
        fn = self._require_com("router_unroute")
        if not fn:
            return {"unsupported": True, "reason": "router_unroute requires BlazeRouter COM."}
        return fn()

    def router_get_errors(self) -> dict:
        fn = self._require_com("router_errors")
        if not fn:
            return {"unsupported": True, "reason": "router_get_errors requires BlazeRouter COM."}
        return fn()

    def router_list_strategies(self) -> dict:
        fn = self._require_com("router_list_strategies")
        if not fn:
            return {"unsupported": True, "reason": "router_list_strategies requires BlazeRouter COM."}
        return fn()

    def router_set_strategy(self, name: str) -> dict:
        fn = self._require_com("router_set_strategy")
        if not fn:
            return {"unsupported": True, "reason": "router_set_strategy requires BlazeRouter COM."}
        return fn(name)

    def router_run_drc(self) -> dict:
        fn = self._require_com("router_run_drc")
        if not fn:
            return {
                "unsupported": True,
                "reason": "BlazeRouter DRC needs a live Router session. Use layout_check for geometric clearance.",
                "fallback": "layout_check",
            }
        try:
            return fn()
        except PadsError as exc:
            return {
                "unsupported": True,
                "reason": str(exc),
                "fallback": "layout_check",
            }

    def router_autoroute(self, nets: list[str] | None = None, dry_run: bool = False) -> dict:
        fn = self._require_com("router_autoroute")
        if not fn:
            return {
                "unsupported": True,
                "reason": "BlazeRouter is not attached. Use layout_autoroute for geometric ASCII routing.",
                "fallback": "layout_autoroute",
                "pending": unrouted_pairs(self.session.layout_doc, nets),
            }
        try:
            return fn(nets=nets, dry_run=dry_run)
        except PadsError as exc:
            return {
                "unsupported": True,
                "reason": str(exc),
                "fallback": "layout_autoroute",
            }

    def layout_autoroute(
        self,
        nets: list[str] | None = None,
        width: float | None = None,
        clearance: float | None = None,
        layers: list[str] | None = None,
        via: str = "STANDARDVIA",
        grid: float | None = None,
        dry_run: bool = False,
    ) -> dict:
        result_holder = {}

        def edit(doc):
            result_holder["result"] = ascii_autoroute(
                doc,
                nets=nets,
                width=width,
                clearance=clearance,
                layers=layers,
                via=via,
                grid=grid,
                dry_run=dry_run,
            )

        if dry_run:
            return ascii_autoroute(
                self.session.layout_doc,
                nets=nets,
                width=width,
                clearance=clearance,
                layers=layers,
                via=via,
                grid=grid,
                dry_run=True,
            )
        self.session.mutate_layout(edit)
        result = result_holder["result"]
        result["check"] = check_clearance(self.session.layout_doc, nets)
        return result

    def screenshot(self, region: list[float] | None = None) -> dict:
        if os.name != "nt":
            raise PadsError("screenshot runs on the Windows machine where PADS is open")
        try:
            from PIL import ImageGrab
        except Exception as exc:
            raise PadsError("Pillow is required for screenshots on Windows") from exc
        if region:
            image = ImageGrab.grab(bbox=tuple(region))
        else:
            image = ImageGrab.grab()
        path = Path.cwd() / "work" / "pads-screenshot.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)
        return {"path": str(path), "size": list(image.size)}

    def dialogs(self) -> dict:
        if os.name != "nt":
            raise PadsError("dialog listing runs on the Windows machine where PADS is open")
        import win32gui

        found = []

        def visit(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title and any(word in title.lower() for word in ("pads", "power", "font", "logic", "layout")):
                    found.append({"hwnd": int(hwnd), "title": title})
            return True

        win32gui.EnumWindows(visit, None)
        return {"dialogs": found}

    def click_dialog(self, title: str, button: str = "OK") -> dict:
        if os.name != "nt":
            raise PadsError("dialog clicks run on the Windows machine where PADS is open")
        import win32con
        import win32gui

        target = {"hwnd": None}

        def visit(hwnd, _):
            text = win32gui.GetWindowText(hwnd) or ""
            if title.lower() in text.lower() and win32gui.IsWindowVisible(hwnd):
                target["hwnd"] = hwnd
            return True

        win32gui.EnumWindows(visit, None)
        if not target["hwnd"]:
            raise PadsError(f"no visible dialog matching {title}")
        win32gui.PostMessage(target["hwnd"], win32con.WM_KEYDOWN, win32con.VK_RETURN, 0)
        return {"title": title, "button": button, "sent": "enter"}


def _pin_xy(doc, pin: str) -> tuple[float, float]:
    ref, _, name = pin.partition(".")
    part = doc.part(ref)
    for item in part.ensure_pins():
        if item.name == name:
            return item.x, item.y
    return part.x, part.y
