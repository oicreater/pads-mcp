"""PADS Logic ASCII: parts, nets, and sheets.

The electrical netlist is the part this module edits. Graphic wires that
PowerLogic draws are not a stable COM surface, so a connection is stored as
pins on a `*SIGNAL*`. Unknown sections are preserved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from pads_mcp.units import format_coord, header_unit, to_mm

_PART_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9_]*)\s+(\S+)\s+"
    r"([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s+"
    r"([+-]?\d+(?:\.\d+)?)(?:\s+(\d+))?(.*)$"
)
_PIN_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_]*\.[A-Za-z0-9_]+)$")


def blank_logic() -> str:
    return "\n".join(
        [
            "!PADS-POWERLOGIC-V9.5-METRIC! DESIGN DATABASE ASCII FILE 1.0",
            "",
            "*SHEET*",
            "SHEET 1 Main",
            "",
            "*PART*",
            "",
            "*NET*",
            "",
            "*END*",
            "",
        ]
    )


@dataclass
class LogicPart:
    ref: str
    part_type: str
    x: float
    y: float
    rotation: float = 0
    sheet: str = "1"
    suffix: str = ""
    attributes: dict[str, str] = field(default_factory=dict)
    pins: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "ref": self.ref,
            "part_type": self.part_type,
            "x": round(self.x, 4),
            "y": round(self.y, 4),
            "rotation": self.rotation,
            "sheet": self.sheet,
            "attributes": dict(self.attributes),
            "pins": list(self.pins) or ["1", "2"],
        }


@dataclass
class LogicNet:
    name: str
    pins: list[str] = field(default_factory=list)
    power: bool = False

    def to_dict(self) -> dict:
        return {"name": self.name, "pins": list(self.pins), "power": self.power}


class LogicDoc:
    def __init__(self) -> None:
        self.header = "!PADS-POWERLOGIC-V9.5-METRIC! DESIGN DATABASE ASCII FILE 1.0"
        self.unit = "METRIC"
        self.parts: list[LogicPart] = []
        self.nets: list[LogicNet] = []
        self.sheets: list[dict] = [{"id": "1", "name": "Main"}]
        self.sections: dict[str, list[str]] = {}
        self.section_order: list[str] = []
        self.parts_dirty = False
        self.nets_dirty = False
        self.path: str | None = None

    @classmethod
    def parse(cls, text: str, path: str | None = None) -> "LogicDoc":
        doc = cls()
        doc.path = path
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        sections, header = _split(lines)
        doc.header = header or doc.header
        doc.unit = header_unit(doc.header)
        doc.sections = {name: body for name, body in sections}
        doc.section_order = [name for name, _ in sections]
        doc._parse_sheets(doc.sections.get("SHEET", []))
        doc._parse_parts(doc.sections.get("PART", []))
        doc._parse_nets(doc.sections.get("NET", []))
        doc._apply_attributes()
        return doc

    def dumps(self) -> str:
        order = list(self.section_order) or ["SHEET", "PART", "NET"]
        for name in ("SHEET", "PART", "NET"):
            if name not in order:
                order.append(name)
        chunks = [self.header, ""]
        written = set()
        for name in order:
            if name == "END" or name in written:
                continue
            written.add(name)
            chunks.append(f"*{name}*")
            chunks.extend(self._body(name))
            chunks.append("")
        for name, body in self.sections.items():
            if name in written or name == "END":
                continue
            chunks.append(f"*{name}*")
            chunks.extend(body)
            chunks.append("")
        chunks.append("*END*")
        chunks.append("")
        return "\n".join(chunks)

    @property
    def part_count(self) -> int:
        return len(self.parts)

    @property
    def net_count(self) -> int:
        return len(self.nets)

    def part(self, ref: str) -> LogicPart:
        for item in self.parts:
            if item.ref.lower() == ref.lower():
                return item
        raise KeyError(ref)

    def net(self, name: str) -> LogicNet | None:
        for item in self.nets:
            if item.name.lower() == name.lower():
                return item
        return None

    def add_part(
        self,
        ref: str,
        part_type: str,
        x: float,
        y: float,
        rotation: float = 0,
        sheet: str = "1",
        pins: list[str] | None = None,
        attributes: dict | None = None,
    ) -> LogicPart:
        if any(item.ref.lower() == ref.lower() for item in self.parts):
            raise ValueError(f"part {ref} already exists")
        part = LogicPart(
            ref=ref,
            part_type=part_type,
            x=x,
            y=y,
            rotation=rotation,
            sheet=sheet,
            pins=list(pins or []),
            attributes={key: str(value) for key, value in (attributes or {}).items()},
        )
        self.parts.append(part)
        self.parts_dirty = True
        return part

    def move_part(self, ref: str, x: float, y: float) -> LogicPart:
        part = self.part(ref)
        part.x, part.y = x, y
        self.parts_dirty = True
        return part

    def rotate_part(self, ref: str, rotation: float) -> LogicPart:
        part = self.part(ref)
        part.rotation = rotation % 360
        self.parts_dirty = True
        return part

    def delete_part(self, ref: str) -> None:
        part = self.part(ref)
        prefix = part.ref.lower() + "."
        self.parts = [item for item in self.parts if item is not part]
        for net in self.nets:
            net.pins = [pin for pin in net.pins if not pin.lower().startswith(prefix)]
        self.parts_dirty = True
        self.nets_dirty = True

    def set_attribute(self, ref: str, name: str, value: str) -> LogicPart:
        part = self.part(ref)
        part.attributes[name] = value
        self.parts_dirty = True
        return part

    def set_refdes(self, ref: str, new_ref: str) -> LogicPart:
        part = self.part(ref)
        if any(item.ref.lower() == new_ref.lower() for item in self.parts if item is not part):
            raise ValueError(f"part {new_ref} already exists")
        old = part.ref
        part.ref = new_ref
        for net in self.nets:
            net.pins = [
                new_ref + pin[len(old) :] if pin.lower().startswith(old.lower() + ".") else pin
                for pin in net.pins
            ]
        self.parts_dirty = True
        self.nets_dirty = True
        return part

    def connect(self, net_name: str, pins: list[str], power: bool = False) -> LogicNet:
        for pin in pins:
            self.part(pin.split(".", 1)[0])
        net = self.net(net_name)
        if net is None:
            net = LogicNet(name=net_name, power=power)
            self.nets.append(net)
        net.power = net.power or power
        for pin in pins:
            if pin not in net.pins:
                net.pins.append(pin)
        self.nets_dirty = True
        return net

    def disconnect(self, net_name: str, pin: str) -> LogicNet:
        net = self.net(net_name)
        if net is None:
            raise KeyError(net_name)
        net.pins = [item for item in net.pins if item.lower() != pin.lower()]
        self.nets_dirty = True
        return net

    def add_sheet(self, sheet_id: str, name: str) -> dict:
        if any(sheet["id"] == sheet_id for sheet in self.sheets):
            raise ValueError(f"sheet {sheet_id} already exists")
        sheet = {"id": sheet_id, "name": name}
        self.sheets.append(sheet)
        return sheet

    def delete_sheet(self, sheet_id: str) -> None:
        before = len(self.sheets)
        self.sheets = [sheet for sheet in self.sheets if sheet["id"] != sheet_id]
        if len(self.sheets) == before:
            raise KeyError(sheet_id)
        if not self.sheets:
            self.sheets = [{"id": "1", "name": "Main"}]

    def rename_sheet(self, sheet_id: str, name: str) -> dict:
        for sheet in self.sheets:
            if sheet["id"] == sheet_id:
                sheet["name"] = name
                return sheet
        raise KeyError(sheet_id)

    def validate(self) -> list[str]:
        problems = []
        refs = [part.ref.lower() for part in self.parts]
        if len(refs) != len(set(refs)):
            problems.append("duplicate reference designators")
        known = set(refs)
        for net in self.nets:
            for pin in net.pins:
                ref = pin.split(".", 1)[0].lower()
                if ref not in known:
                    problems.append(f"net {net.name} uses missing part {ref}")
        return problems

    def summary(self) -> dict:
        return {
            "path": self.path,
            "unit": self.unit,
            "sheets": list(self.sheets),
            "parts": self.part_count,
            "nets": self.net_count,
        }

    def _body(self, name: str) -> list[str]:
        if name == "PART" and self.parts_dirty:
            return self._dump_parts()
        if name == "NET" and self.nets_dirty:
            return self._dump_nets()
        if name == "SHEET":
            return [f"SHEET {sheet['id']} {sheet['name']}" for sheet in self.sheets]
        return list(self.sections.get(name, []))

    def _dump_parts(self) -> list[str]:
        lines = []
        for part in self.parts:
            suffix = f" {part.suffix}" if part.suffix else ""
            lines.append(
                " ".join(
                    [
                        part.ref,
                        part.part_type,
                        format_coord(part.x, self.unit),
                        format_coord(part.y, self.unit),
                        _trim(part.rotation),
                        part.sheet,
                    ]
                )
                + suffix
            )
            for key, value in part.attributes.items():
                lines.append(f'ATTR {key} "{value}"')
        return lines

    def _dump_nets(self) -> list[str]:
        lines = []
        for net in self.nets:
            flag = " POWER" if net.power else ""
            lines.append(f"*SIGNAL* {net.name}{flag}")
            lines.extend(net.pins)
        return lines

    def _parse_sheets(self, lines: list[str]) -> None:
        found = []
        for raw in lines:
            match = re.match(r"SHEET\s+(\S+)\s+(.+)$", raw.strip(), re.I)
            if match:
                found.append({"id": match.group(1), "name": match.group(2).strip()})
        if found:
            self.sheets = found

    def _parse_parts(self, lines: list[str]) -> None:
        for raw in lines:
            stripped = raw.strip()
            if not stripped or stripped.startswith("*"):
                continue
            attr = re.match(r'ATTR\s+(\S+)\s+"(.*)"\s*$', stripped)
            if attr and self.parts:
                self.parts[-1].attributes[attr.group(1)] = attr.group(2)
                continue
            match = _PART_RE.match(stripped)
            if not match:
                continue
            self.parts.append(
                LogicPart(
                    ref=match.group(1),
                    part_type=match.group(2),
                    x=to_mm(float(match.group(3)), self.unit),
                    y=to_mm(float(match.group(4)), self.unit),
                    rotation=float(match.group(5)),
                    sheet=match.group(6) or "1",
                    suffix=match.group(7).strip(),
                )
            )

    def _parse_nets(self, lines: list[str]) -> None:
        current: LogicNet | None = None
        for raw in lines:
            stripped = raw.strip()
            if not stripped:
                continue
            if stripped.startswith("*SIGNAL*") or stripped.startswith("*SIG "):
                bits = stripped.split()
                name = bits[1]
                current = LogicNet(name=name, power="POWER" in bits[2:])
                self.nets.append(current)
                continue
            if current is None:
                continue
            if _PIN_RE.match(stripped):
                current.pins.append(stripped)

    def _apply_attributes(self) -> None:
        return


def _split(lines: list[str]) -> tuple[list[tuple[str, list[str]]], str]:
    sections: list[tuple[str, list[str]]] = []
    header: list[str] = []
    name: str | None = None
    body: list[str] = []
    for line in lines:
        match = re.match(r"^\*([A-Z][A-Z0-9]*)\*?\s*$", line.strip())
        section = match.group(1) if match else None
        if section == "SIGNAL":
            section = None
        if section is None:
            if name is None:
                header.append(line)
            else:
                body.append(line)
            continue
        if name is not None:
            sections.append((name, body))
        name = section
        body = []
    if name is not None:
        sections.append((name, body))
    return sections, "\n".join(header).strip()


def _trim(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text or "0"
