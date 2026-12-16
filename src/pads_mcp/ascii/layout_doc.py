"""Read and edit a PADS Layout ASCII design.

Sections this module does not understand are kept and written back unchanged.
Coordinates inside the model are millimetres. The file unit comes from the
header (`!PADS-POWERPCB-V9.x-METRIC!` and the BASIC / MILS / INCHES forms).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from pads_mcp.units import format_coord, from_mm, header_unit, to_mm

_SECTION_NAMES = {
    "PART",
    "PCB",
    "ROUTE",
    "NET",
    "CONNECTION",
    "CONN",
    "POUR",
    "TEXT",
    "LINES",
    "VIA",
    "MISC",
    "PARTTYPE",
    "PARTDECAL",
    "CLUSTER",
    "CAM",
    "REUSE",
    "TESTPOINT",
    "JUMPER",
    "STANDARD",
    "END",
}
_LINE_TYPES = {"LINES", "BOARD", "COPPER", "COPCUT", "KEEPOUT"}
_PART_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9_]*)\s+(\S+)\s+"
    r"([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s+"
    r"([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s+"
    r"([+-]?\d+(?:\.\d+)?)\s+"
    r"([GUgu])\s+([MNmn])"
    r"(?:\s+(\d+))?(.*)$"
)
_PIN_PAIR_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9_]*\.[A-Za-z0-9_]+)\s+([A-Za-z][A-Za-z0-9_]*\.[A-Za-z0-9_]+)\b"
)
_STACK_MARK = "PADS_MCP_STACKUP "


@dataclass
class Pin:
    name: str
    x: float
    y: float
    radius: float = 0.3

    def to_dict(self) -> dict:
        return {"name": self.name, "x": self.x, "y": self.y, "radius": self.radius}


@dataclass
class Part:
    ref: str
    part_type: str
    x: float
    y: float
    rotation: float = 0.0
    glued: bool = False
    mirrored: bool = False
    alt: int = 0
    suffix: str = ""
    extra_lines: list[str] = field(default_factory=list)
    pins: list[Pin] = field(default_factory=list)
    attributes: dict[str, str] = field(default_factory=dict)

    def ensure_pins(self) -> list[Pin]:
        if not self.pins:
            self.pins = [Pin("1", self.x, self.y)]
        return self.pins

    def to_dict(self) -> dict:
        return {
            "ref": self.ref,
            "part_type": self.part_type,
            "x": round(self.x, 4),
            "y": round(self.y, 4),
            "rotation": self.rotation,
            "glued": self.glued,
            "mirrored": self.mirrored,
            "layer": "bottom" if self.mirrored else "top",
            "alt": self.alt,
            "attributes": dict(self.attributes),
            "pins": [pin.to_dict() for pin in self.ensure_pins()],
        }


@dataclass
class RoutePoint:
    x: float
    y: float
    layer: int
    width: float
    flag: int = 0
    via: str | None = None


@dataclass
class Connection:
    pin_a: str
    pin_b: str
    points: list[RoutePoint] = field(default_factory=list)
    raw_lines: list[str] = field(default_factory=list)
    dirty: bool = False


@dataclass
class Signal:
    name: str
    header: str
    connections: list[Connection] = field(default_factory=list)
    extras: list[str] = field(default_factory=list)


@dataclass
class Piece:
    type: str
    width: float
    linestyle: int
    level: int
    coords: list[tuple[float, float]]
    restrictions: str = ""


@dataclass
class LineItem:
    name: str
    linetype: str
    origin_x: float
    origin_y: float
    flags: int
    pieces: list[Piece]
    net: str | None = None


@dataclass
class TextItem:
    x: float
    y: float
    rotation: float
    level: int
    height: float
    width: float
    text: str
    hjust: str = "LEFT"
    vjust: str = "DOWN"
    fontface: str = "Arial"


def blank_layout() -> str:
    return "\n".join(
        [
            "!PADS-POWERPCB-V9.5-METRIC! DESIGN DATABASE ASCII FILE 1.0",
            "",
            "*PCB*",
            "UNITS 1",
            "MAXIMUMLAYER 2",
            "",
            "*PART*",
            "",
            "*ROUTE*",
            "",
            "*LINES*",
            "",
            "*TEXT*",
            "",
            "*MISC*",
            "RULES_SECTION",
            "UNITS BASIC",
            "RULE_SET DEFAULT",
            "{",
            "FOR",
            "{",
            "DEFAULT",
            "}",
            "CLEARANCE_RULE :",
            "{",
            "TRACK_TO_TRACK 300000",
            "VIA_TO_TRACK 300000",
            "VIA_TO_VIA 300000",
            "PAD_TO_TRACK 300000",
            "PAD_TO_VIA 300000",
            "PAD_TO_PAD 300000",
            "SMD_TO_TRACK 300000",
            "SMD_TO_PAD 300000",
            "SMD_TO_SMD 300000",
            "MIN_TRACK_WIDTH 150000",
            "REC_TRACK_WIDTH 300000",
            "MAX_TRACK_WIDTH 1500000",
            "}",
            "}",
            "}",
            "*END*",
            "",
        ]
    )


class LayoutDoc:
    def __init__(self) -> None:
        self.header = "!PADS-POWERPCB-V9.5-METRIC! DESIGN DATABASE ASCII FILE 1.0"
        self.unit = "METRIC"
        self.layer_count = 2
        self.parts: list[Part] = []
        self.part_extras: list[str] = []
        self.signals: list[Signal] = []
        self.line_items: list[LineItem] = []
        self.texts: list[TextItem] = []
        self.misc_lines: list[str] = []
        self.sections: dict[str, list[str]] = {}
        self.section_order: list[str] = []
        self.parts_dirty = False
        self.route_dirty = False
        self.lines_dirty = False
        self.texts_dirty = False
        self.misc_dirty = False
        self.path: str | None = None

    @classmethod
    def parse(cls, text: str, path: str | None = None) -> "LayoutDoc":
        doc = cls()
        doc.path = path
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        sections, header = _split_sections(lines)
        doc.header = header.strip() or doc.header
        doc.unit = header_unit(doc.header)
        doc.sections = {name: body for name, body in sections}
        doc.section_order = [name for name, _ in sections]
        doc._parse_pcb(doc.sections.get("PCB", []))
        doc._parse_parts(doc.sections.get("PART", []))
        route_name = "ROUTE" if "ROUTE" in doc.sections else None
        if route_name is None and "NET" in doc.sections:
            route_name = "NET"
        elif route_name is None and "CONN" in doc.sections:
            route_name = "CONN"
        elif route_name is None and "CONNECTION" in doc.sections:
            route_name = "CONNECTION"
        if route_name:
            doc._parse_route(doc.sections.get(route_name, []))
        doc._parse_lines(doc.sections.get("LINES", []))
        doc._parse_texts(doc.sections.get("TEXT", []))
        doc.misc_lines = list(doc.sections.get("MISC", []))
        doc._load_stackup_remark()
        return doc

    def dumps(self) -> str:
        order = list(self.section_order) or [
            "PCB",
            "PART",
            "ROUTE",
            "LINES",
            "TEXT",
            "MISC",
        ]
        for name in ("PCB", "PART", "ROUTE", "LINES", "TEXT", "MISC"):
            if name not in order:
                order.append(name)
        # ROUTE replaces NET and CONN once we own connectivity.
        if self.signals or self.route_dirty:
            order = [name for name in order if name not in {"NET", "CONN", "CONNECTION"}]
            if "ROUTE" not in order:
                order.insert(order.index("PART") + 1 if "PART" in order else 0, "ROUTE")
        chunks = [self.header, ""]
        written = set()
        for name in order:
            if name == "END" or name in written:
                continue
            written.add(name)
            body = self._section_body(name)
            chunks.append(f"*{name}*")
            chunks.extend(body)
            chunks.append("")
        for name, body in self.sections.items():
            if name in written or name == "END" or name in {"NET", "CONN", "CONNECTION"}:
                continue
            chunks.append(f"*{name}*")
            chunks.extend(body)
            chunks.append("")
        chunks.append("*END*")
        chunks.append("")
        return "\n".join(chunks)

    def _section_body(self, name: str) -> list[str]:
        if name == "PART" and self.parts_dirty:
            return self._dump_parts()
        if name == "ROUTE" and (
            self.route_dirty or self.signals or "ROUTE" not in self.sections
        ):
            return self._dump_route()
        if name == "LINES" and self.lines_dirty:
            return self._dump_lines()
        if name == "TEXT" and self.texts_dirty:
            return self._dump_texts()
        if name == "MISC" and self.misc_dirty:
            return list(self.misc_lines)
        if name == "PCB":
            return self._dump_pcb()
        return list(self.sections.get(name, []))

    def part(self, ref: str) -> Part:
        for item in self.parts:
            if item.ref.lower() == ref.lower():
                return item
        raise KeyError(ref)

    def signal(self, name: str) -> Signal | None:
        for item in self.signals:
            if item.name.lower() == name.lower():
                return item
        return None

    @property
    def part_count(self) -> int:
        return len(self.parts)

    @property
    def net_count(self) -> int:
        return len(self.signals)

    def move_part(self, ref: str, x: float, y: float) -> Part:
        part = self.part(ref)
        dx, dy = x - part.x, y - part.y
        part.x, part.y = x, y
        for pin in part.pins:
            pin.x += dx
            pin.y += dy
        self.parts_dirty = True
        return part

    def rotate_part(self, ref: str, rotation: float) -> Part:
        part = self.part(ref)
        part.rotation = rotation % 360
        self.parts_dirty = True
        return part

    def flip_part(self, ref: str, bottom: bool | None = None) -> Part:
        part = self.part(ref)
        part.mirrored = (not part.mirrored) if bottom is None else bottom
        self.parts_dirty = True
        return part

    def set_glued(self, ref: str, glued: bool) -> Part:
        part = self.part(ref)
        part.glued = glued
        self.parts_dirty = True
        return part

    def delete_part(self, ref: str) -> None:
        part = self.part(ref)
        self.parts = [item for item in self.parts if item is not part]
        prefix = part.ref.lower() + "."
        for signal in self.signals:
            kept = [
                conn
                for conn in signal.connections
                if not conn.pin_a.lower().startswith(prefix) and not conn.pin_b.lower().startswith(prefix)
            ]
            if len(kept) != len(signal.connections):
                signal.connections = kept
                self.route_dirty = True
        self.parts_dirty = True

    def add_part(
        self,
        ref: str,
        part_type: str,
        x: float,
        y: float,
        rotation: float = 0,
        mirrored: bool = False,
        pins: list[dict] | None = None,
    ) -> Part:
        if any(item.ref.lower() == ref.lower() for item in self.parts):
            raise ValueError(f"part {ref} already exists")
        part = Part(
            ref=ref,
            part_type=part_type,
            x=x,
            y=y,
            rotation=rotation,
            mirrored=mirrored,
        )
        if pins:
            part.pins = [
                Pin(
                    str(pin.get("name", index + 1)),
                    float(pin.get("x", x)),
                    float(pin.get("y", y)),
                    float(pin.get("radius", 0.3)),
                )
                for index, pin in enumerate(pins)
            ]
        self.parts.append(part)
        self.parts_dirty = True
        return part

    def add_net(self, name: str) -> Signal:
        found = self.signal(name)
        if found:
            return found
        signal = Signal(name=name, header=f"*SIGNAL* {name} 0")
        self.signals.append(signal)
        self.route_dirty = True
        return signal

    def add_route(
        self,
        net: str,
        pin_a: str,
        pin_b: str,
        points: list[tuple],
        width: float | None = None,
        via: str = "STANDARDVIA",
    ) -> Connection:
        self._require_pin(pin_a)
        self._require_pin(pin_b)
        signal = self.add_net(net)
        seen = _pins_of(signal)
        if seen and pin_a not in seen and pin_b not in seen:
            raise ValueError(
                f"connection {pin_a} {pin_b} is not tied to net {signal.name}"
            )
        track = width if width is not None else self.rule_mm("REC_TRACK_WIDTH", 0.2)
        route_points = []
        previous_layer = None
        for index, point in enumerate(points):
            x = float(point[0])
            y = float(point[1])
            layer = self.parse_layer(point[2] if len(point) > 2 else "top")
            point_via = None
            if previous_layer is not None and layer != previous_layer:
                point_via = via
                if route_points:
                    route_points[-1].via = via
            flag = 0
            if index == len(points) - 1:
                layer_out = 65
            else:
                layer_out = layer
            route_points.append(RoutePoint(x, y, layer_out, track, flag, point_via))
            previous_layer = layer
        if route_points and route_points[-1].layer != 65:
            route_points[-1].layer = 65
        conn = Connection(pin_a=pin_a, pin_b=pin_b, points=route_points, dirty=True)
        signal.connections.append(conn)
        self.route_dirty = True
        return conn

    def unroute(self, net: str | None = None, pin_a: str | None = None, pin_b: str | None = None) -> int:
        removed = 0
        for signal in self.signals:
            if net and signal.name.lower() != net.lower():
                continue
            for conn in signal.connections:
                if pin_a and pin_b:
                    pins = {conn.pin_a.lower(), conn.pin_b.lower()}
                    if pins != {pin_a.lower(), pin_b.lower()}:
                        continue
                if not conn.points:
                    continue
                start, end = conn.points[0], conn.points[-1]
                width = start.width
                conn.points = [
                    RoutePoint(start.x, start.y, 0, width),
                    RoutePoint(end.x, end.y, 65, width),
                ]
                conn.dirty = True
                conn.raw_lines = []
                removed += 1
        if removed:
            self.route_dirty = True
        return removed

    def parse_layer(self, value) -> int:
        if isinstance(value, int):
            return value
        text = str(value).strip().lower()
        if text in {"top", "t", "component"}:
            return 1
        if text in {"bottom", "b", "bot", "solder"}:
            return max(self.layer_count, 2)
        return int(float(text))

    def set_outline(self, shape: str, **kwargs) -> LineItem:
        self.line_items = [item for item in self.line_items if item.linetype != "BOARD"]
        shape = shape.lower()
        if shape == "rectangle":
            x, y = float(kwargs["x"]), float(kwargs["y"])
            w, h = float(kwargs["width"]), float(kwargs["height"])
            coords = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
            piece = Piece("CLOSED", 0.1, 0, 0, coords)
        elif shape == "circle":
            cx, cy, r = float(kwargs["x"]), float(kwargs["y"]), float(kwargs["radius"])
            piece = Piece("CIRCLE", 0.1, 0, 0, [(cx, cy), (cx + r, cy)])
        elif shape == "polygon":
            raw = [(float(p[0]), float(p[1])) for p in kwargs["points"]]
            if raw[0] != raw[-1]:
                raw.append(raw[0])
            piece = Piece("CLOSED", 0.1, 0, 0, raw)
        else:
            raise ValueError(f"unsupported outline {shape}")
        item = LineItem("BOARD_OUTLINE", "BOARD", piece.coords[0][0], piece.coords[0][1], 0, [piece])
        self.line_items.append(item)
        self.lines_dirty = True
        return item

    def clear_outline(self) -> None:
        self.line_items = [item for item in self.line_items if item.linetype != "BOARD"]
        self.lines_dirty = True

    def add_text(self, x: float, y: float, text: str, height: float = 1.5, layer: int = 1) -> TextItem:
        item = TextItem(x, y, 0, layer, height, max(height * 0.15, 0.15), text)
        self.texts.append(item)
        self.texts_dirty = True
        return item

    def add_mounting_hole(self, x: float, y: float, radius: float) -> LineItem:
        piece = Piece("CIRCLE", 0.1, 0, 0, [(x, y), (x + radius, y)])
        item = LineItem(f"MH{len(self.line_items) + 1}", "LINES", x, y, 0, [piece])
        self.line_items.append(item)
        self.lines_dirty = True
        return item

    def add_pour(self, net: str, points: list[tuple[float, float]], layer: int = 1) -> LineItem:
        coords = [(float(p[0]), float(p[1])) for p in points]
        if coords[0] != coords[-1]:
            coords.append(coords[0])
        piece = Piece("COPCLS", 0.0, 0, layer, coords)
        item = LineItem(f"POUR_{net}", "COPPER", coords[0][0], coords[0][1], 1, [piece], net=net)
        self.line_items.append(item)
        self.lines_dirty = True
        return item

    def add_keepout(self, points: list[tuple[float, float]], layer: int = 0) -> LineItem:
        coords = [(float(p[0]), float(p[1])) for p in points]
        if coords[0] != coords[-1]:
            coords.append(coords[0])
        piece = Piece("KPTCLS", 0.0, 0, layer, coords, restrictions="R")
        item = LineItem(f"KO{len(self.line_items) + 1}", "KEEPOUT", coords[0][0], coords[0][1], 0, [piece])
        self.line_items.append(item)
        self.lines_dirty = True
        return item

    def edit_pour(
        self,
        name: str,
        *,
        points: list | None = None,
        net: str | None = None,
        layer: int | None = None,
    ) -> LineItem:
        for item in self.line_items:
            if item.linetype != "COPPER" or item.name.lower() != name.lower():
                continue
            if net is not None:
                item.net = net
            if points is not None:
                coords = [(float(p[0]), float(p[1])) for p in points]
                if coords[0] != coords[-1]:
                    coords.append(coords[0])
                level = layer if layer is not None else (item.pieces[0].level if item.pieces else 1)
                item.pieces = [Piece("COPCLS", 0.0, 0, level, coords)]
                item.origin_x, item.origin_y = coords[0]
            elif layer is not None and item.pieces:
                item.pieces[0].level = layer
            self.lines_dirty = True
            return item
        raise KeyError(name)

    def delete_pour(self, name: str) -> None:
        before = len(self.line_items)
        self.line_items = [
            item for item in self.line_items if not (item.linetype == "COPPER" and item.name.lower() == name.lower())
        ]
        if len(self.line_items) == before:
            raise KeyError(name)
        self.lines_dirty = True

    def list_part_decals(self) -> list[dict]:
        return [{"name": name, "pads": pads} for name, pads in self._parse_part_decals().items()]

    def get_padstack(self, name: str) -> dict:
        decals = self._parse_part_decals()
        if name not in decals:
            # case-insensitive
            for key, pads in decals.items():
                if key.lower() == name.lower():
                    return {"name": key, "pads": pads}
            raise KeyError(name)
        return {"name": name, "pads": decals[name]}

    def apply_decal_pins(self) -> int:
        """Copy PARTDECAL pad geometry onto matching parts that lack pins."""
        decals = self._parse_part_decals()
        if not decals:
            return 0
        applied = 0
        for part in self.parts:
            if part.pins:
                continue
            pads = None
            for key, value in decals.items():
                if key.lower() == part.part_type.lower() or part.part_type.lower().endswith(key.lower()):
                    pads = value
                    break
            if not pads:
                continue
            part.pins = [
                Pin(
                    str(pad.get("name", index + 1)),
                    part.x + float(pad["x"]),
                    part.y + float(pad["y"]),
                    float(pad.get("radius", 0.3)),
                )
                for index, pad in enumerate(pads)
            ]
            applied += 1
        return applied

    def set_net_rules(self, net: str, rules: dict[str, float]) -> None:
        if self.signal(net) is None:
            raise KeyError(net)
        block = [f"PADS_MCP_NET_RULES {net}"]
        for key, value in rules.items():
            block.append(f"{key} {value}")
        # drop previous block for this net
        cleaned: list[str] = []
        skip = False
        for line in self.misc_lines:
            if line.startswith(f"PADS_MCP_NET_RULES {net}"):
                skip = True
                continue
            if skip:
                if line.startswith("PADS_MCP_") or line.startswith("RULES_SECTION") or line.startswith("*"):
                    skip = False
                elif re.match(r"^[A-Z_]+ ", line) and not re.match(r"^[A-Z_]+ [0-9.]+$", line):
                    skip = False
                else:
                    if re.match(r"^[A-Z_]+ [0-9.]+$", line):
                        continue
                    skip = False
            if not skip:
                cleaned.append(line)
        self.misc_lines = cleaned + block
        self.misc_dirty = True

    def _parse_part_decals(self) -> dict[str, list[dict]]:
        body = list(self.sections.get("PARTDECAL", []))
        if not body:
            return {}
        decals: dict[str, list[dict]] = {}
        current: str | None = None
        pads: list[dict] = []
        # Heuristic: a header line starts a decal; later numeric triples are pads.
        header_re = re.compile(r"^([A-Za-z][A-Za-z0-9_\-\.]*)\b")
        pad_re = re.compile(
            r"^([A-Za-z0-9_]+)?\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)"
            r"(?:\s+([+-]?\d+(?:\.\d+)?))?"
        )
        for raw in body:
            line = raw.strip()
            if not line or line.startswith("*"):
                continue
            if line.upper().startswith("OPEN ") or line.upper().startswith("CLOSED") or line.upper().startswith("CIRCLE"):
                continue
            nums = pad_re.match(line)
            hdr = header_re.match(line)
            token_count = len(line.split())
            if hdr and token_count <= 3 and not re.match(r"^[+-]?\d", line):
                if current is not None:
                    decals[current] = pads
                current = hdr.group(1)
                pads = []
                continue
            if current is None:
                continue
            if nums:
                name = nums.group(1) or str(len(pads) + 1)
                x = to_mm(float(nums.group(2)), self.unit)
                y = to_mm(float(nums.group(3)), self.unit)
                radius = 0.3
                if nums.group(4):
                    radius = to_mm(float(nums.group(4)), self.unit)
                # Prefer relative pad coords that look like footprint offsets
                pads.append({"name": name, "x": x, "y": y, "radius": radius})
        if current is not None:
            decals[current] = pads
        return decals

    def outline_points(self) -> list[tuple[float, float]]:
        for item in self.line_items:
            if item.linetype == "BOARD" and item.pieces:
                return list(item.pieces[0].coords)
        return []

    def extents(self) -> dict | None:
        points = self.outline_points()
        xs = [p[0] for p in points] or [part.x for part in self.parts]
        ys = [p[1] for p in points] or [part.y for part in self.parts]
        if not xs:
            return None
        return {
            "min_x": min(xs),
            "min_y": min(ys),
            "max_x": max(xs),
            "max_y": max(ys),
            "width": max(xs) - min(xs),
            "height": max(ys) - min(ys),
        }

    def rules_unit(self) -> str:
        for line in self.misc_lines:
            match = re.match(r"UNITS\s+([A-Za-z]+)", line.strip(), re.I)
            if match:
                return match.group(1).upper()
        return "BASIC"

    def rule_mm(self, key: str, default: float | None = None) -> float | None:
        match = re.search(rf"^{re.escape(key)}\s+([0-9.]+)", "\n".join(self.misc_lines), re.M)
        if not match:
            return default
        return to_mm(float(match.group(1)), self.rules_unit())

    def set_rule(self, key: str, value_mm: float) -> None:
        rendered = format_coord(value_mm, self.rules_unit())
        if self.rules_unit() == "BASIC":
            rendered = str(int(round(from_mm(value_mm, "BASIC"))))
        pattern = re.compile(rf"^({re.escape(key)}\s+)[0-9.]+", re.M)
        text = "\n".join(self.misc_lines)
        updated, count = pattern.subn(rf"\g<1>{rendered}", text, count=1)
        if count == 0:
            block = ["CLEARANCE_RULE :", "{", f"{key} {rendered}", "}"]
            if "RULES_SECTION" not in text:
                updated = "\n".join(["RULES_SECTION", "UNITS BASIC", *block])
            else:
                updated = text + "\n" + "\n".join(block)
        self.misc_lines = updated.split("\n")
        self.misc_dirty = True

    def clearance_rules(self) -> dict[str, float]:
        keys = [
            "TRACK_TO_TRACK",
            "VIA_TO_TRACK",
            "VIA_TO_VIA",
            "PAD_TO_TRACK",
            "PAD_TO_PAD",
            "SMD_TO_TRACK",
            "SMD_TO_SMD",
            "MIN_TRACK_WIDTH",
            "REC_TRACK_WIDTH",
            "MAX_TRACK_WIDTH",
            "BODY_TO_BODY",
        ]
        found = {}
        for key in keys:
            value = self.rule_mm(key)
            if value is not None:
                found[key] = value
        return found

    def stackup(self) -> list[dict]:
        if getattr(self, "_stackup", None):
            return list(self._stackup)
        return [
            {"name": "top", "type": "copper", "thickness_mm": 0.035},
            {"name": "core", "type": "dielectric", "thickness_mm": 1.53, "er": 4.2, "loss": 0.02},
            {"name": "bottom", "type": "copper", "thickness_mm": 0.035},
        ]

    def set_stackup(self, layers: list[dict]) -> None:
        self._stackup = [dict(layer) for layer in layers]
        self.layer_count = max(1, sum(1 for layer in layers if layer.get("type") == "copper"))
        payload = json.dumps(self._stackup, ensure_ascii=False)
        kept = [line for line in self.misc_lines if _STACK_MARK not in line]
        kept.append(f"REMARK {_STACK_MARK}{payload}")
        self.misc_lines = kept
        self.misc_dirty = True

    def tracks(self) -> list[dict]:
        items = []
        for signal in self.signals:
            for conn in signal.connections:
                points = conn.points
                for index in range(len(points) - 1):
                    start, end = points[index], points[index + 1]
                    if start.layer in {0, 65}:
                        continue
                    items.append(
                        {
                            "net": signal.name,
                            "pin_a": conn.pin_a,
                            "pin_b": conn.pin_b,
                            "x1": start.x,
                            "y1": start.y,
                            "x2": end.x,
                            "y2": end.y,
                            "layer": start.layer,
                            "width": start.width,
                            "via": start.via,
                        }
                    )
        return items

    def vias(self) -> list[dict]:
        found = []
        for signal in self.signals:
            for conn in signal.connections:
                previous = None
                for point in conn.points:
                    if previous is not None and previous not in {0, 65} and point.layer not in {0, 65} and previous != point.layer:
                        found.append(
                            {
                                "net": signal.name,
                                "x": point.x,
                                "y": point.y,
                                "via": point.via or "STANDARDVIA",
                                "from_layer": previous,
                                "to_layer": point.layer,
                            }
                        )
                    if point.layer not in {0, 65}:
                        previous = point.layer
                    elif point.via:
                        found.append(
                            {
                                "net": signal.name,
                                "x": point.x,
                                "y": point.y,
                                "via": point.via,
                            }
                        )
        return found

    def validate(self) -> list[str]:
        problems = []
        refs = [part.ref.lower() for part in self.parts]
        if len(refs) != len(set(refs)):
            problems.append("duplicate reference designators")
        known = set(refs)
        for signal in self.signals:
            seen: set[str] = set()
            for conn in signal.connections:
                for pin in (conn.pin_a, conn.pin_b):
                    ref = pin.split(".", 1)[0].lower()
                    if ref not in known:
                        problems.append(f"net {signal.name} uses missing part {ref}")
                if seen and conn.pin_a not in seen and conn.pin_b not in seen:
                    problems.append(
                        f"net {signal.name} connection {conn.pin_a} {conn.pin_b} is not a tree"
                    )
                seen.add(conn.pin_a)
                seen.add(conn.pin_b)
        return problems

    def summary(self) -> dict:
        box = self.extents()
        return {
            "path": self.path,
            "unit": self.unit,
            "layers": self.layer_count,
            "parts": self.part_count,
            "nets": self.net_count,
            "tracks": len(self.tracks()),
            "vias": len(self.vias()),
            "extents": box,
        }

    def _require_pin(self, pin: str) -> Part:
        ref = pin.split(".", 1)[0]
        return self.part(ref)

    def _load_stackup_remark(self) -> None:
        for line in self.misc_lines:
            if _STACK_MARK in line:
                payload = line.split(_STACK_MARK, 1)[1]
                self._stackup = json.loads(payload)
                return

    def _parse_pcb(self, lines: list[str]) -> None:
        for line in lines:
            match = re.match(r"MAXIMUMLAYER\s+(\d+)", line.strip(), re.I)
            if match:
                self.layer_count = int(match.group(1))

    def _parse_parts(self, lines: list[str]) -> None:
        current: Part | None = None
        for raw in lines:
            if not raw.strip() or raw.strip().startswith("*"):
                continue
            if raw[:1].isspace() and current is not None:
                current.extra_lines.append(raw)
                continue
            attr = re.match(r'ATTR\s+(\S+)\s+"(.*)"\s*$', raw.strip())
            if attr and current is not None:
                current.attributes[attr.group(1)] = attr.group(2)
                continue
            match = _PART_RE.match(raw.strip())
            if not match:
                self.part_extras.append(raw)
                current = None
                continue
            part = Part(
                ref=match.group(1),
                part_type=match.group(2),
                x=to_mm(float(match.group(3)), self.unit),
                y=to_mm(float(match.group(4)), self.unit),
                rotation=float(match.group(5)),
                glued=match.group(6).upper() == "G",
                mirrored=match.group(7).upper() == "M",
                alt=int(match.group(8) or 0),
                suffix=match.group(9).strip(),
            )
            self.parts.append(part)
            current = part

    def _parse_route(self, lines: list[str]) -> None:
        current: Signal | None = None
        current_conn: Connection | None = None
        for raw in lines:
            stripped = raw.strip()
            if not stripped:
                continue
            if stripped.startswith("*SIGNAL*") or stripped.startswith("*SIG "):
                name = stripped.split()[1]
                current = Signal(name=name, header=stripped)
                self.signals.append(current)
                current_conn = None
                continue
            if current is None:
                continue
            pair = _PIN_PAIR_RE.match(stripped)
            if pair:
                current_conn = Connection(pin_a=pair.group(1), pin_b=pair.group(2), raw_lines=[raw])
                current.connections.append(current_conn)
                continue
            coord = re.sub(r"^\[\d+\]\s*", "", stripped)
            bits = coord.split()
            if len(bits) >= 4 and _is_number(bits[0]) and _is_number(bits[1]) and _is_number(bits[2]):
                via = _via_token(bits[5:])
                point = RoutePoint(
                    x=to_mm(float(bits[0]), self.unit),
                    y=to_mm(float(bits[1]), self.unit),
                    layer=int(float(bits[2])),
                    width=to_mm(float(bits[3]), self.unit),
                    flag=int(float(bits[4])) if len(bits) > 4 and _is_number(bits[4]) else 0,
                    via=via,
                )
                if current_conn is None:
                    current.extras.append(raw)
                else:
                    current_conn.points.append(point)
                    current_conn.raw_lines.append(raw)
                continue
            if current_conn is not None:
                current_conn.raw_lines.append(raw)
            else:
                current.extras.append(raw)

    def _parse_lines(self, lines: list[str]) -> None:
        index = 0
        usable = [line for line in lines if line.strip()]
        while index < len(usable):
            bits = usable[index].split()
            if len(bits) < 6 or bits[1] not in _LINE_TYPES:
                index += 1
                continue
            name, linetype = bits[0], bits[1]
            origin_x = to_mm(float(bits[2]), self.unit)
            origin_y = to_mm(float(bits[3]), self.unit)
            piece_count = int(float(bits[4]))
            flags = int(float(bits[5]))
            net = None
            if linetype == "COPPER":
                for token in bits[6:]:
                    if not token.isdigit():
                        net = token
                        break
            index += 1
            pieces: list[Piece] = []
            for _ in range(piece_count):
                if index >= len(usable):
                    break
                piece_bits = usable[index].split()
                index += 1
                if len(piece_bits) < 5:
                    continue
                count = int(float(piece_bits[1]))
                coords = []
                for _coord in range(count):
                    if index >= len(usable):
                        break
                    xy = usable[index].split()
                    index += 1
                    if len(xy) < 2:
                        continue
                    coords.append(
                        (
                            origin_x + to_mm(float(xy[0]), self.unit),
                            origin_y + to_mm(float(xy[1]), self.unit),
                        )
                    )
                pieces.append(
                    Piece(
                        type=piece_bits[0],
                        width=to_mm(float(piece_bits[2]), self.unit),
                        linestyle=int(float(piece_bits[3])),
                        level=int(float(piece_bits[4])),
                        coords=coords,
                        restrictions=piece_bits[5] if len(piece_bits) > 5 else "",
                    )
                )
            self.line_items.append(
                LineItem(name, linetype, origin_x, origin_y, flags, pieces, net=net)
            )

    def _parse_texts(self, lines: list[str]) -> None:
        index = 0
        usable = lines
        while index < len(usable) - 1:
            bits = usable[index].split()
            if len(bits) < 6 or not _is_number(bits[0]):
                index += 1
                continue
            try:
                item = TextItem(
                    x=to_mm(float(bits[0]), self.unit),
                    y=to_mm(float(bits[1]), self.unit),
                    rotation=float(bits[2]),
                    level=int(float(bits[3])),
                    height=to_mm(float(bits[4]), self.unit),
                    width=to_mm(float(bits[5]), self.unit),
                    text=usable[index + 1].strip(),
                )
            except (ValueError, IndexError):
                index += 1
                continue
            self.texts.append(item)
            index += 2

    def _dump_pcb(self) -> list[str]:
        body = list(self.sections.get("PCB", []))
        if not any(line.strip().upper().startswith("MAXIMUMLAYER") for line in body):
            body.append(f"MAXIMUMLAYER {self.layer_count}")
        else:
            body = [
                f"MAXIMUMLAYER {self.layer_count}"
                if line.strip().upper().startswith("MAXIMUMLAYER")
                else line
                for line in body
            ]
        if not body:
            body = ["UNITS 1", f"MAXIMUMLAYER {self.layer_count}"]
        return body

    def _dump_parts(self) -> list[str]:
        lines: list[str] = []
        for part in self.parts:
            glue = "G" if part.glued else "U"
            mirror = "M" if part.mirrored else "N"
            suffix = f" {part.suffix}" if part.suffix else ""
            lines.append(
                " ".join(
                    [
                        part.ref,
                        part.part_type,
                        format_coord(part.x, self.unit),
                        format_coord(part.y, self.unit),
                        _trim_number(part.rotation),
                        glue,
                        mirror,
                        str(part.alt),
                    ]
                )
                + suffix
            )
            for key, value in part.attributes.items():
                lines.append(f'ATTR {key} "{value}"')
            lines.extend(part.extra_lines)
        lines.extend(self.part_extras)
        return lines

    def _dump_route(self) -> list[str]:
        lines: list[str] = []
        for signal in self.signals:
            lines.append(signal.header or f"*SIGNAL* {signal.name} 0")
            for conn in signal.connections:
                if conn.raw_lines and not conn.dirty:
                    lines.extend(conn.raw_lines)
                    continue
                lines.append(f"{conn.pin_a} {conn.pin_b}")
                for point in conn.points:
                    via = f" {point.via}" if point.via else ""
                    lines.append(
                        " ".join(
                            [
                                format_coord(point.x, self.unit),
                                format_coord(point.y, self.unit),
                                str(point.layer),
                                format_coord(point.width, self.unit),
                                str(point.flag),
                            ]
                        )
                        + via
                    )
            lines.extend(signal.extras)
        return lines

    def _dump_lines(self) -> list[str]:
        lines: list[str] = []
        for item in self.line_items:
            net = f" {item.net}" if item.net else ""
            lines.append(
                f"{item.name} {item.linetype} "
                f"{format_coord(item.origin_x, self.unit)} {format_coord(item.origin_y, self.unit)} "
                f"{len(item.pieces)} {item.flags}{net}"
            )
            for piece in item.pieces:
                restriction = f" {piece.restrictions}" if piece.restrictions else ""
                lines.append(
                    f"{piece.type} {len(piece.coords)} {format_coord(piece.width, self.unit)} "
                    f"{piece.linestyle} {piece.level}{restriction}"
                )
                for x, y in piece.coords:
                    lines.append(
                        f"{format_coord(x - item.origin_x, self.unit)} "
                        f"{format_coord(y - item.origin_y, self.unit)}"
                    )
        return lines

    def _dump_texts(self) -> list[str]:
        lines: list[str] = []
        for item in self.texts:
            lines.append(
                " ".join(
                    [
                        format_coord(item.x, self.unit),
                        format_coord(item.y, self.unit),
                        _trim_number(item.rotation),
                        str(item.level),
                        format_coord(item.height, self.unit),
                        format_coord(item.width, self.unit),
                        item.hjust,
                        item.vjust,
                        "Regular",
                        item.fontface,
                    ]
                )
            )
            lines.append(item.text)
        return lines


def _split_sections(lines: list[str]) -> tuple[list[tuple[str, list[str]]], str]:
    sections: list[tuple[str, list[str]]] = []
    header: list[str] = []
    current_name: str | None = None
    current: list[str] = []
    for line in lines:
        name = _section_name(line)
        if name is None:
            if current_name is None:
                header.append(line)
            else:
                current.append(line)
            continue
        if current_name is not None:
            sections.append((current_name, _strip_edges(current)))
        current_name = name
        current = []
    if current_name is not None:
        sections.append((current_name, _strip_edges(current)))
    return sections, "\n".join(header).strip()


def _section_name(line: str) -> str | None:
    stripped = line.strip()
    match = re.match(r"^\*([A-Z][A-Z0-9]*)\*?\s*$", stripped)
    if not match:
        return None
    name = match.group(1)
    if name == "SIGNAL" or name == "SIG":
        return None
    if name in _SECTION_NAMES:
        return name
    return None


def _strip_edges(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def _is_number(token: str) -> bool:
    try:
        float(token)
    except ValueError:
        return False
    return True


def _via_token(tokens: list[str]) -> str | None:
    ignored = {"THERMAL", "TEARDROP", "REUSE", "R", "CW", "CCW", "P", "N", "S", "E"}
    for token in tokens:
        if token.upper() in ignored or _is_number(token):
            continue
        return token
    return None


def _pins_of(signal: Signal) -> set[str]:
    pins: set[str] = set()
    for conn in signal.connections:
        pins.add(conn.pin_a)
        pins.add(conn.pin_b)
    return pins


def _trim_number(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text or "0"
