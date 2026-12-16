"""PADS coordinate conversions.

PADS 9.4 BASIC units are (2/3) nanometre, so 1 mm is 1_500_000 basic
units. 12 mil clearance is 457200 basic units, 10 mil track width is 381000.
"""

from __future__ import annotations

BASIC_PER_MM = 1_500_000
MM_PER_MIL = 0.0254
MM_PER_INCH = 25.4

UNIT_NAMES = ("BASIC", "METRIC", "MILS", "INCHES")


def normalize_unit(unit: str) -> str:
    name = unit.strip().upper()
    if name in {"MM", "METRIC"}:
        return "METRIC"
    if name in {"MIL", "MILS"}:
        return "MILS"
    if name in {"IN", "INCH", "INCHES"}:
        return "INCHES"
    if name in {"BASIC", "DB", "DATABASE"}:
        return "BASIC"
    raise ValueError(f"unknown PADS unit {unit!r}")


def to_mm(value: float, unit: str) -> float:
    name = normalize_unit(unit)
    if name == "METRIC":
        return float(value)
    if name == "MILS":
        return float(value) * MM_PER_MIL
    if name == "INCHES":
        return float(value) * MM_PER_INCH
    return float(value) / BASIC_PER_MM


def from_mm(value_mm: float, unit: str) -> float:
    name = normalize_unit(unit)
    if name == "METRIC":
        return float(value_mm)
    if name == "MILS":
        return float(value_mm) / MM_PER_MIL
    if name == "INCHES":
        return float(value_mm) / MM_PER_INCH
    return float(value_mm) * BASIC_PER_MM


def format_coord(value_mm: float, unit: str) -> str:
    raw = from_mm(value_mm, unit)
    name = normalize_unit(unit)
    if name == "BASIC":
        return str(int(round(raw)))
    if name == "MILS":
        text = f"{raw:.2f}"
    elif name == "INCHES":
        text = f"{raw:.5f}"
    else:
        text = f"{raw:.4f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def header_unit(header: str) -> str:
    marker = header.upper()
    for name in ("METRIC", "MILS", "INCHES", "BASIC"):
        if f"-{name}" in marker:
            return name
    return "BASIC"
