"""Windows COM session for a running PADS Logic / PADS Layout.

Queries and placement use `PowerLogic.Application` and `PowerPCB.Application`.
Traces, vias, schematic wires, and rules are edited as ASCII, then imported
back. Every import is checked against the part and net counts in the file.
A mismatch reopens the backup.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import Future
from datetime import datetime
from pathlib import Path

from pads_mcp.ascii.layout_doc import LayoutDoc
from pads_mcp.ascii.logic_doc import LogicDoc
from pads_mcp.com.memory import MemorySession
from pads_mcp.errors import PadsError, TransactionError
from pads_mcp.units import to_mm

# PADS VX.2.3 type library: ppcbUnitMetric and plogUnitMetric are both 4.
UNIT_MM = int(os.environ.get("PADS_COM_UNIT_MM", "4"))
# CurVer on that install is PowerPCB.Application.62 / PowerLogic.Application.62.
# The unversioned ProgID is tried first so older releases still attach.
_LAYOUT_IDS = ("PowerPCB.Application", "PowerPCB.Application.62")
_LOGIC_IDS = ("PowerLogic.Application", "PowerLogic.Application.62")


def process_bits() -> int:
    return 64 if sys.maxsize > 2**32 else 32


def progids(kind: str) -> list[str]:
    override = os.environ.get("PADS_LAYOUT_PROGID" if kind == "layout" else "PADS_LOGIC_PROGID")
    defaults = _LAYOUT_IDS if kind == "layout" else _LOGIC_IDS
    ordered = [override, *defaults] if override else list(defaults)
    seen: list[str] = []
    for item in ordered:
        if item and item not in seen:
            seen.append(item)
    return seen


def require_com_bitness() -> None:
    if process_bits() == 32 or os.environ.get("PADS_ALLOW_64BIT") == "1":
        return
    raise PadsError(
        "PADS VX.2.3 exposes a 32-bit COM server "
        "(PowerPCB.Application.62 / PowerLogic.Application.62). "
        "This Python is 64-bit, so GetActiveObject fails with MK_E_UNAVAILABLE. "
        "Install 32-bit Python and point the MCP command at it, for example py -3-32."
    )


class LiveSession(MemorySession):
    """COM when PADS is installed, with the same ASCII model as a cache."""

    kind = "com"

    def __init__(self) -> None:
        super().__init__()
        if os.name != "nt":
            raise PadsError("PADS COM is only available on Windows")
        require_com_bitness()
        import pythoncom
        import win32com.client

        self._pythoncom = pythoncom
        self._client = win32com.client
        self._queue: list = []
        self._cond = threading.Condition()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._sta, name="pads-com-sta", daemon=True)
        self._thread.start()
        if not self._ready.wait(15):
            raise PadsError("PADS COM thread did not start")
        self._history = Path(os.environ.get("PADS_MCP_HISTORY", Path.cwd() / "work" / "history"))
        self._history.mkdir(parents=True, exist_ok=True)

    def _sta(self) -> None:
        self._pythoncom.CoInitialize()
        self._layout_app = None
        self._logic_app = None
        self._ready.set()
        while True:
            with self._cond:
                while not self._queue:
                    self._cond.wait()
                item = self._queue.pop(0)
            if item is None:
                break
            func, future = item
            try:
                future.set_result(func())
            except Exception as exc:
                future.set_exception(exc)

    def call(self, func):
        future: Future = Future()
        with self._cond:
            self._queue.append((func, future))
            self._cond.notify()
        return future.result(timeout=180)

    def status(self) -> dict:
        def read():
            layout = self._attach("layout", launch=False)
            logic = self._attach("logic", launch=False)
            return {
                "backend": self.kind,
                "platform": "windows",
                "python_bits": process_bits(),
                "unit_mm_index": UNIT_MM,
                "layout_running": layout is not None,
                "logic_running": logic is not None,
                "layout_version": _version(layout),
                "logic_version": _version(logic),
                "layout_document": _doc_name(layout),
                "logic_document": _doc_name(logic),
            }

        info = self.call(read)
        info["cached_layout"] = self.layout_doc.summary()
        info["cached_logic"] = self.logic_doc.summary()
        return info

    def refresh_layout(self) -> LayoutDoc:
        text, path = self.call(lambda: self._export_text("layout"))
        self.layout_doc = LayoutDoc.parse(text, path)
        self.layout_dirty = False
        return self.layout_doc

    def refresh_logic(self) -> LogicDoc:
        text, path = self.call(lambda: self._export_text("logic"))
        self.logic_doc = LogicDoc.parse(text, path)
        self.logic_dirty = False
        return self.logic_doc

    def mutate_layout(self, edit) -> LayoutDoc:
        text, path = self.call(lambda: self._export_text("layout"))
        current = LayoutDoc.parse(text, path)
        working = LayoutDoc.parse(text, path)
        edit(working)
        problems = working.validate()
        if problems:
            raise TransactionError("; ".join(problems))
        backup = self._write_history("layout", text)
        edited = self._write_history("layout-edit", working.dumps())

        def apply():
            self._open("layout", str(edited))
            live_parts = self._count("layout", "Components")
            live_nets = self._count("layout", "Nets")
            if live_parts not in {None, working.part_count} or live_nets not in {None, working.net_count}:
                self._open("layout", str(backup))
                raise TransactionError(
                    f"PADS Layout counts parts={live_parts} nets={live_nets}, "
                    f"ASCII has parts={working.part_count} nets={working.net_count}"
                )
            self._dismiss_font_dialog()

        try:
            self.call(apply)
        except TransactionError:
            self.layout_doc = current
            raise
        except Exception:
            self.layout_doc = current
            raise
        self.layout_undo.append(text)
        self.layout_doc = working
        self.layout_doc.path = path
        self.layout_dirty = True
        return working

    def mutate_logic(self, edit) -> LogicDoc:
        text, path = self.call(lambda: self._export_text("logic"))
        current = LogicDoc.parse(text, path)
        working = LogicDoc.parse(text, path)
        edit(working)
        problems = working.validate()
        if problems:
            raise TransactionError("; ".join(problems))
        backup = self._write_history("logic", text)
        edited = self._write_history("logic-edit", working.dumps())

        def apply():
            self._open("logic", str(edited))
            live_parts = self._count("logic", "Components")
            if live_parts not in {None, working.part_count}:
                self._open("logic", path or str(backup))
                raise TransactionError(
                    f"PADS Logic part count {live_parts} != ASCII {working.part_count}"
                )
            self._dismiss_font_dialog()

        try:
            self.call(apply)
        except Exception:
            self.logic_doc = current
            raise
        self.logic_undo.append(text)
        self.logic_doc = working
        self.logic_doc.path = path
        self.logic_dirty = True
        return working

    def move_component_live(self, ref: str, x: float, y: float) -> None:
        def apply():
            doc = self._document("layout")
            comp = _find_named(doc.Components, ref)
            _set_xy(comp, x, y)

        self.call(apply)

    def rotate_component_live(self, ref: str, rotation: float) -> None:
        def apply():
            comp = _find_named(self._document("layout").Components, ref)
            try:
                comp.Orientation = float(rotation)
            except Exception:
                setattr(comp, "Orientation", float(rotation))

        self.call(apply)

    def flip_component_live(self, ref: str, bottom: bool | None = None) -> bool:
        def apply():
            comp = _find_named(self._document("layout").Components, ref)
            current = int(getattr(comp, "layer", 1) or 1)
            if bottom is None:
                target = 2 if current <= 1 else 1
            else:
                target = 2 if bottom else 1
            try:
                comp.layer = target
            except Exception:
                setattr(comp, "layer", target)
            return target >= 2

        return bool(self.call(apply))

    def set_glued_live(self, ref: str, glued: bool) -> None:
        def apply():
            comp = _find_named(self._document("layout").Components, ref)
            try:
                comp.Glued = bool(glued)
            except Exception:
                setattr(comp, "Glued", bool(glued))

        self.call(apply)

    def live_components(self) -> list[dict]:
        def read():
            doc = self._document("layout")
            rows = []
            for comp in _iter_objs(doc.Components):
                rows.append(
                    {
                        "ref": str(getattr(comp, "Name", "")),
                        "x": _get_xy(comp, "PositionX"),
                        "y": _get_xy(comp, "PositionY"),
                        "rotation": _safe_float(getattr(comp, "Orientation", 0)),
                        "layer": int(getattr(comp, "layer", 1) or 1),
                        "glued": bool(getattr(comp, "Glued", False)),
                        "part_type": str(getattr(comp, "PartType", getattr(comp, "Decal", "")) or ""),
                    }
                )
            return rows

        return self.call(read)

    def live_logic_parts(self, sheet: str | None = None) -> list[dict]:
        """Native PowerLogic part placement via Gate.PositionX/Y (not Component)."""

        def read():
            doc = self._document("logic")
            wanted = sheet.lower() if sheet else None
            rows = []
            # Prefer Component → Gates so refdes/part_type stay linked.
            for comp in _iter_objs(getattr(doc, "Components", None)):
                ref = str(getattr(comp, "Name", "") or "")
                part_type = str(
                    getattr(comp, "PartType", None) or getattr(comp, "PCBDecal", None) or ""
                )
                gates = list(_iter_objs(getattr(comp, "Gates", None)))
                if not gates:
                    continue
                for gate in gates:
                    sheet_name = _logic_sheet_name(gate)
                    if wanted and (sheet_name or "").lower() != wanted:
                        continue
                    x = _logic_xy(gate, "PositionX")
                    y = _logic_xy(gate, "PositionY")
                    if x is None and y is None:
                        continue
                    gate_name = str(getattr(gate, "Name", "") or "") or None
                    rows.append(
                        {
                            "ref": ref or gate_name or "",
                            "gate": gate_name,
                            "part_type": part_type,
                            "x": round(x or 0.0, 4),
                            "y": round(y or 0.0, 4),
                            "rotation": _logic_rotation(gate),
                            "sheet": sheet_name or "1",
                            "reflected_x": _safe_bool(getattr(gate, "ReflectedX", None)),
                            "reflected_y": _safe_bool(getattr(gate, "ReflectedY", None)),
                        }
                    )
            if rows:
                return rows
            # Fallback: sheet.Gates when Components.Gates is empty on some builds.
            for sheet_obj in _iter_objs(getattr(doc, "Sheets", None)):
                sheet_name = _safe_name(sheet_obj) or str(getattr(sheet_obj, "Name", "") or "")
                if wanted and sheet_name.lower() != wanted:
                    continue
                for gate in _iter_objs(getattr(sheet_obj, "Gates", None)):
                    x = _logic_xy(gate, "PositionX")
                    y = _logic_xy(gate, "PositionY")
                    if x is None and y is None:
                        continue
                    gate_name = str(getattr(gate, "Name", "") or "")
                    rows.append(
                        {
                            "ref": gate_name,
                            "gate": gate_name,
                            "part_type": str(getattr(gate, "PartType", "") or ""),
                            "x": round(x or 0.0, 4),
                            "y": round(y or 0.0, 4),
                            "rotation": _logic_rotation(gate),
                            "sheet": sheet_name or "1",
                            "reflected_x": _safe_bool(getattr(gate, "ReflectedX", None)),
                            "reflected_y": _safe_bool(getattr(gate, "ReflectedY", None)),
                        }
                    )
            return rows

        return self.call(read)

    def live_logic_pins(self, ref: str | None = None) -> list[dict]:
        """Native PowerLogic pin sheet coordinates via Pin.PositionX/Y."""

        def read():
            doc = self._document("logic")
            rows = []
            comps = []
            if ref:
                comps = [_find_named(doc.Components, ref)]
            else:
                comps = list(_iter_objs(getattr(doc, "Components", None)))
            for comp in comps:
                cref = str(getattr(comp, "Name", ref or "") or "")
                for pin in _iter_objs(getattr(comp, "Pins", None)):
                    x = _logic_xy(pin, "PositionX")
                    y = _logic_xy(pin, "PositionY")
                    if x is None and y is None:
                        continue
                    rows.append(
                        {
                            "ref": cref,
                            "name": str(getattr(pin, "Name", "") or ""),
                            "x": round(x or 0.0, 4),
                            "y": round(y or 0.0, 4),
                            "net": _safe_name(getattr(pin, "Net", None)),
                            "sheet": _logic_sheet_name(pin),
                        }
                    )
            return rows

        return self.call(read)

    def live_nets(self) -> list[dict]:
        def read():
            doc = self._document("layout")
            rows = []
            for net in _iter_objs(doc.Nets):
                name = str(getattr(net, "Name", ""))
                length = None
                try:
                    length = float(net.Length(True, UNIT_MM))
                except Exception:
                    try:
                        length = float(net.Length(UNIT_MM))
                    except Exception:
                        length = None
                net_class = None
                try:
                    cls = getattr(net, "NetClass", None)
                    net_class = str(getattr(cls, "Name", cls) or "") or None
                except Exception:
                    pass
                pin_count = _safe_count(getattr(net, "Pins", None))
                via_count = _safe_count(getattr(net, "Vias", None))
                rows.append(
                    {
                        "name": name,
                        "power": bool(getattr(net, "Power", False)),
                        "length_mm": length,
                        "class": net_class,
                        "pins": pin_count,
                        "vias": via_count,
                    }
                )
            return rows

        return self.call(read)

    def live_pins(self, ref: str | None = None) -> list[dict]:
        def read():
            doc = self._document("layout")
            rows = []
            if ref:
                comps = [_find_named(doc.Components, ref)]
            else:
                comps = list(_iter_objs(doc.Components))
            for comp in comps:
                cref = str(getattr(comp, "Name", ref or ""))
                pins = getattr(comp, "Pins", None)
                if pins is None:
                    continue
                for pin in _iter_objs(pins):
                    rows.append(
                        {
                            "ref": cref,
                            "name": str(getattr(pin, "Name", "")),
                            "x": _get_xy(pin, "PositionX"),
                            "y": _get_xy(pin, "PositionY"),
                            "net": _safe_name(getattr(pin, "Net", None)),
                        }
                    )
            return rows

        return self.call(read)

    def live_layers(self) -> dict:
        def read():
            doc = self._document("layout")
            count = int(getattr(doc, "LayerCount", 0) or 0)
            layers = []
            for index in range(1, count + 1):
                name = None
                layer_type = None
                enabled = None
                try:
                    name = str(doc.LayerName(index))
                except Exception:
                    name = str(index)
                try:
                    layer_type = doc.LayerType(index)
                except Exception:
                    pass
                try:
                    enabled = bool(doc.LayerEnabled(index))
                except Exception:
                    pass
                layers.append({"index": index, "name": name, "type": layer_type, "enabled": enabled})
            active = None
            try:
                active = int(doc.ActiveLayer)
            except Exception:
                pass
            return {"count": count, "active": active, "layers": layers}

        return self.call(read)

    def live_traces(self, net: str | None = None) -> list[dict]:
        def read():
            doc = self._document("layout")
            rows = []
            segs = getattr(doc, "RouteSegments", None)
            if segs is None:
                return rows
            for seg in _iter_objs(segs):
                seg_net = _safe_name(getattr(seg, "Net", None))
                if net and seg_net and seg_net.lower() != net.lower():
                    continue
                rows.append(
                    {
                        "net": seg_net,
                        "x1": _get_xy(seg, "Point1X") if hasattr(seg, "Point1X") else _get_xy(seg, "PositionX"),
                        "y1": _get_xy(seg, "Point1Y") if hasattr(seg, "Point1Y") else _get_xy(seg, "PositionY"),
                        "x2": _get_xy(seg, "Point2X") if hasattr(seg, "Point2X") else None,
                        "y2": _get_xy(seg, "Point2Y") if hasattr(seg, "Point2Y") else None,
                        "layer": _safe_int(getattr(seg, "layer", getattr(seg, "Layer", None))),
                        "width": _get_xy(seg, "Width") if hasattr(seg, "Width") else None,
                    }
                )
            return rows

        return self.call(read)

    def live_vias(self) -> list[dict]:
        def read():
            doc = self._document("layout")
            rows = []
            vias = getattr(doc, "Vias", None)
            if vias is None:
                return rows
            for via in _iter_objs(vias):
                rows.append(
                    {
                        "x": _get_xy(via, "PositionX"),
                        "y": _get_xy(via, "PositionY"),
                        "net": _safe_name(getattr(via, "Net", None)),
                        "name": str(getattr(via, "Name", "") or ""),
                    }
                )
            return rows

        return self.call(read)

    def select_objects(self, object_type: int = 9999, value: str = "", select: bool = True) -> dict:
        def apply():
            doc = self._document("layout")
            doc.SelectObjects(object_type, value, select)
            return {"type": object_type, "value": value, "select": select}

        return self.call(apply)

    def integrity_test(self) -> dict:
        def apply():
            doc = self._document("layout")
            ok = bool(doc.IntegrityTest())
            errors = []
            try:
                for err in _iter_objs(doc.Errors):
                    errors.append(
                        {
                            "name": str(getattr(err, "Name", "") or ""),
                            "text": str(getattr(err, "Text", getattr(err, "Description", "")) or ""),
                        }
                    )
            except Exception:
                pass
            return {"ok": ok, "errors": errors, "count": len(errors)}

        return self.call(apply)

    def export_netlist_com(self, path: str) -> dict:
        def apply():
            doc = self._document("layout")
            code = doc.ExportNetList(path, 0)
            return {"path": path, "code": int(code) if code is not None else 0}

        return self.call(apply)

    def export_rules_com(self, path: str) -> dict:
        def apply():
            doc = self._document("layout")
            code = doc.ExportRules(path, 0)
            return {"path": path, "code": int(code) if code is not None else 0}

        return self.call(apply)

    def import_netlist_com(self, path: str) -> dict:
        def apply():
            doc = self._document("layout")
            code = doc.ImportNetList(path)
            return {"path": path, "code": int(code) if code is not None else 0}

        return self.call(apply)

    def eco_export(self, path: str) -> dict:
        def apply():
            doc = self._document("layout")
            code = doc.ExportECOFile(path)
            return {"path": path, "code": int(code) if code is not None else 0}

        return self.call(apply)

    def eco_import(self, path: str) -> dict:
        def apply():
            doc = self._document("layout")
            code = doc.ImportECOFile(path)
            return {"path": path, "code": int(code) if code is not None else 0}

        return self.call(apply)

    def check_ascii_com(self, path: str, ignore_net: str = "") -> dict:
        def apply():
            doc = self._document("layout")
            code = doc.CheckASCII(path, ignore_net)
            return {"path": path, "code": int(code) if code is not None else 0}

        return self.call(apply)

    def origin_grid(self, origin: list[float] | None = None, grid: float | None = None) -> dict:
        def apply():
            doc = self._document("layout")
            if origin is not None:
                _call_set(doc, "OriginX", float(origin[0]))
                _call_set(doc, "OriginY", float(origin[1]))
            if grid is not None:
                try:
                    doc.GridX(1, UNIT_MM, float(grid))
                except Exception:
                    try:
                        doc.GridX = float(grid)
                    except Exception:
                        pass
                try:
                    doc.GridY(1, UNIT_MM, float(grid))
                except Exception:
                    try:
                        doc.GridY = float(grid)
                    except Exception:
                        pass
            ox = _get_xy(doc, "OriginX")
            oy = _get_xy(doc, "OriginY")
            gx = gy = None
            try:
                gx = float(doc.GridX(1, UNIT_MM))
            except Exception:
                pass
            try:
                gy = float(doc.GridY(1, UNIT_MM))
            except Exception:
                pass
            return {"origin_x": ox, "origin_y": oy, "grid_x": gx, "grid_y": gy, "unit": "mm"}

        return self.call(apply)

    def list_libraries_com(self, name: str = "") -> dict:
        def read():
            app = self._application("layout")
            items = []
            try:
                libs = app.GetLibraryItems(9999, name)
                for item in _iter_objs(libs):
                    items.append(
                        {
                            "name": str(getattr(item, "Name", "") or ""),
                            "type": str(getattr(item, "Type", getattr(item, "ObjectType", "")) or ""),
                        }
                    )
            except Exception as exc:
                try:
                    for lib in _iter_objs(app.Libraries):
                        items.append({"name": str(getattr(lib, "Name", "") or ""), "path": str(getattr(lib, "Path", "") or "")})
                except Exception as inner:
                    raise PadsError(f"cannot list libraries: {exc}; {inner}") from inner
            return {"items": items, "count": len(items)}

        return self.call(read)

    def set_active_sheet(self, sheet: str) -> dict:
        def apply():
            doc = self._document("logic")
            sheets = list(_iter_objs(getattr(doc, "Sheets", [])))
            names = []
            target = None
            for item in sheets:
                label = str(getattr(item, "Name", "") or getattr(item, "SheetName", "") or "")
                names.append(label)
                if label.lower() == sheet.lower() or str(getattr(item, "Number", "")) == sheet:
                    target = item
            if target is None:
                raise PadsError(f"sheet {sheet} not found; known={names}")
            try:
                doc.ActiveSheet = target
            except Exception:
                activate = getattr(target, "Activate", None) or getattr(target, "Select", None)
                if activate is None:
                    raise PadsError("PowerLogic has no writable ActiveSheet on this build")
                activate()
            active = _safe_name(getattr(doc, "ActiveSheet", None)) or sheet
            return {"active": active, "sheets": names}

        return self.call(apply)

    def export_ascii_sections(self, path: str, sections: int = -1) -> dict:
        def apply():
            doc = self._document("layout")
            method = getattr(doc, "ExportASCII", None)
            if method is None:
                raise PadsError("ExportASCII missing")
            method(path, sections, 0, 0)
            return {"path": path, "sections": sections, "size": os.path.getsize(path) if os.path.exists(path) else 0}

        return self.call(apply)

    def mgc_outline(self, points: list | None = None) -> dict:
        def apply():
            app = self._mgc_app()
            doc = getattr(app, "ActiveDocument", None) or getattr(app, "Document", None)
            if doc is None:
                raise PadsError("MGCPCB has no active document")
            if points:
                put = getattr(doc, "PutBoardOutline", None) or getattr(doc, "BoardOutline", None)
                if put is None:
                    raise PadsError("MGCPCB document has no PutBoardOutline")
                try:
                    put(points)
                except Exception:
                    put()
            get = getattr(doc, "BoardOutline", None)
            surface = getattr(doc, "BoardOutlineSurface", None)
            result = {"via": "mgcpcb"}
            if get is not None and not callable(get):
                result["outline"] = str(get)
            elif callable(get):
                try:
                    result["outline"] = str(get())
                except Exception:
                    pass
            if callable(surface):
                try:
                    result["surface"] = float(surface(UNIT_MM))
                except Exception:
                    pass
            return result

        return self.call(apply)

    def mgc_stackup(self) -> dict:
        def apply():
            app = self._mgc_app()
            doc = getattr(app, "ActiveDocument", None) or getattr(app, "Document", None)
            if doc is None:
                raise PadsError("MGCPCB has no active document")
            method = getattr(doc, "GetLayerStackupLayerType", None)
            if method is None:
                raise PadsError("MGCPCB document has no GetLayerStackupLayerType")
            layers = []
            for index in range(0, 64):
                try:
                    layers.append({"index": index, "type": method(index)})
                except Exception:
                    break
            return {"via": "mgcpcb", "layers": layers}

        return self.call(apply)

    def router_capability(self) -> dict:
        return self.router_status()

    def router_status(self) -> dict:
        def apply():
            app, how = self._router_app()
            if app is None:
                return {
                    "unsupported": True,
                    "available": False,
                    "reason": how,
                    "hint": "Install/license PADS Router (BlazeRouter / powerbre).",
                    "fallback": "layout_autoroute",
                }
            started = "dispatch" in how
            info = {
                "available": True,
                "attach": how,
                "version": _safe_str(getattr(app, "Version", None)),
                "visible": _safe_bool(getattr(app, "Visible", None)),
                "document": None,
                "strategy": None,
                "license": {},
                "unroute_count": None,
            }
            try:
                app.Visible = True
            except Exception:
                pass
            for license_id in range(0, 16):
                try:
                    avail = bool(app.IsLicenseAvailable(license_id))
                    acquired = bool(app.IsLicenseAcquired(license_id))
                    if avail or acquired:
                        info["license"][str(license_id)] = {"available": avail, "acquired": acquired}
                except Exception:
                    break
            try:
                strat = app.ActiveStrategy
                info["strategy"] = _safe_name(strat) or _safe_str(strat)
            except Exception:
                pass
            try:
                doc = app.ActiveDocument
                if doc is not None:
                    info["document"] = _doc_name_from_doc(doc)
                    try:
                        info["unroute_count"] = int(doc.UnrouteCount)
                    except Exception:
                        pass
            except Exception:
                pass
            info["started_by_mcp"] = started and info["document"] is None
            return info

        return self.call(apply)

    def router_open(self, path: str, *, no_lock: bool = False) -> dict:
        def apply():
            app, how = self._router_app(required=True)
            try:
                app.Visible = True
            except Exception:
                pass
            method = app.OpenDocumentNoLock if no_lock and hasattr(app, "OpenDocumentNoLock") else app.OpenDocument
            doc = method(path)
            name = _doc_name_from_doc(doc) or path
            unroute = None
            try:
                unroute = int(doc.UnrouteCount)
            except Exception:
                pass
            return {"path": name, "attach": how, "unroute_count": unroute}

        return self.call(apply)

    def router_unroute(self) -> dict:
        def apply():
            doc = self._router_document()
            before = _safe_int(getattr(doc, "UnrouteCount", None))
            doc.Unroute()
            after = _safe_int(getattr(doc, "UnrouteCount", None))
            return {"before": before, "after": after, "unroute_count": after}

        return self.call(apply)

    def router_errors(self) -> dict:
        def apply():
            doc = self._router_document()
            errors = []
            try:
                for err in _iter_objs(doc.Errors):
                    errors.append(
                        {
                            "name": _safe_str(getattr(err, "Name", None)),
                            "text": _safe_str(
                                getattr(err, "Text", None)
                                or getattr(err, "Description", None)
                                or getattr(err, "Message", None)
                            ),
                        }
                    )
            except Exception as exc:
                return {"errors": [], "count": 0, "warning": str(exc)}
            return {"errors": errors, "count": len(errors)}

        return self.call(apply)

    def router_run_drc(self) -> dict:
        def apply():
            doc = self._router_document()
            checker = getattr(doc, "Checker", None)
            used = None
            if checker is not None:
                # VX.2.3 powerbre.tlb: Checker.Run is a Boolean propget/propput.
                try:
                    checker.Run = True
                    used = "Checker.Run=True"
                    _wait_blaze_flag(checker, "CheckerComplete", timeout_s=180.0)
                except Exception:
                    used = None
                    for name in ("Check", "Verify", "CheckDesign", "DoCheck"):
                        method = getattr(checker, name, None)
                        if callable(method):
                            method()
                            used = f"Checker.{name}"
                            break
            if used is None:
                app, _ = self._router_app(required=True)
                for command in ("Check", "DRC", "DesignRuleCheck", "Check Design Rules"):
                    try:
                        app.ModelessCmd(command)
                        used = f"ModelessCmd:{command}"
                        break
                    except Exception:
                        continue
            if used is None:
                raise PadsError("BlazeRouter Checker.Run could not be set; ModelessCmd also failed")
            err_list = []
            try:
                for err in _iter_objs(doc.Errors):
                    err_list.append(
                        {
                            "name": _safe_str(getattr(err, "Name", None)),
                            "text": _safe_str(
                                getattr(err, "Text", None)
                                or getattr(err, "Description", None)
                                or getattr(err, "Message", None)
                            ),
                        }
                    )
            except Exception:
                pass
            total = None
            if checker is not None:
                total = _safe_int(getattr(checker, "TotalErrorCount", None))
            return {
                "via": "blazerouter",
                "method": used,
                "errors": err_list,
                "count": len(err_list),
                "total_error_count": total,
            }

        return self.call(apply)

    def router_autoroute(self, nets: list[str] | None = None, dry_run: bool = False) -> dict:
        def apply():
            doc = self._router_document()
            before = _safe_int(getattr(doc, "UnrouteCount", None))
            if dry_run:
                pending = []
                try:
                    for conn in _iter_objs(getattr(doc, "Connections", None)):
                        pending.append({"name": _safe_name(conn) or _safe_str(conn)})
                except Exception:
                    pass
                return {
                    "via": "blazerouter",
                    "dry_run": True,
                    "unroute_count": before,
                    "pending_connections": pending[:200],
                    "pending_count": len(pending),
                    "nets": nets,
                }
            router = getattr(doc, "Router", None)
            used = None
            if router is not None:
                if nets:
                    # Best-effort selection, then Route() for selected objects.
                    for net in nets:
                        try:
                            doc.SelectObjects(9999, net, True)
                        except Exception:
                            pass
                    method = getattr(router, "Route", None)
                    if callable(method):
                        method()
                        used = "Router.Route()"
                if used is None:
                    # Strategy autoroute: Boolean Run propput (CHM / typelib).
                    try:
                        router.Run = True
                        used = "Router.Run=True"
                    except Exception:
                        used = None
                if used is not None:
                    _wait_blaze_flag(router, "RouteComplete", timeout_s=900.0)
            if used is None:
                app, _ = self._router_app(required=True)
                for command in ("Autoroute", "Auto Route", "Route", "Start Routing"):
                    try:
                        app.ModelessCmd(command)
                        used = f"ModelessCmd:{command}"
                        break
                    except Exception:
                        continue
            if used is None:
                raise PadsError("BlazeRouter Router.Run/Route unavailable; ModelessCmd also failed")
            try:
                doc.Save()
            except Exception:
                pass
            after = _safe_int(getattr(doc, "UnrouteCount", None))
            if after is None and router is not None:
                after = _safe_int(getattr(router, "UnroutedCount", None))
            return {
                "via": "blazerouter",
                "method": used,
                "unroute_before": before,
                "unroute_after": after,
                "nets": nets,
            }

        result = self.call(apply)
        # Pull copper back into PowerPCB ASCII cache when possible.
        try:
            self.refresh_layout()
            result["layout_refreshed"] = True
        except Exception as exc:
            result["layout_refreshed"] = False
            result["refresh_warning"] = str(exc)
        return result

    def router_list_strategies(self) -> dict:
        def apply():
            app, _ = self._router_app(required=True)
            active = getattr(app, "ActiveStrategy", None)
            passes = []
            name = _safe_name(active) or _safe_str(active)
            try:
                collection = getattr(active, "Passes", None) or getattr(active, "StrategyPasses", None)
                for item in _iter_objs(collection):
                    passes.append({"name": _safe_name(item) or _safe_str(item)})
            except Exception:
                pass
            strategies = []
            for attr in ("Strategies", "StrategyList"):
                try:
                    for item in _iter_objs(getattr(app, attr, None)):
                        strategies.append(_safe_name(item) or _safe_str(item))
                except Exception:
                    continue
                if strategies:
                    break
            return {
                "active": name,
                "passes": passes,
                "count": len(passes),
                "strategies": [item for item in strategies if item],
            }

        return self.call(apply)

    def router_set_strategy(self, name: str) -> dict:
        def apply():
            app, _ = self._router_app(required=True)
            # Prefer ActiveStrategy assignment, then Preference / ModelessCmd.
            try:
                app.ActiveStrategy = name
                return {"active": name, "method": "ActiveStrategy"}
            except Exception:
                pass
            try:
                app.Preference("ActiveStrategy", name)
                return {"active": name, "method": "Preference"}
            except Exception:
                pass
            try:
                app.ModelessCmd(f"Strategy {name}")
                return {"active": name, "method": "ModelessCmd"}
            except Exception as exc:
                raise PadsError(f"cannot set strategy {name}: {exc}") from exc

        return self.call(apply)

    def _router_app(self, required: bool = False):
        errors = []
        for prog in ("BlazeRouter.Application", "BlazeRouter.Application.62", "PADS Router.Application"):
            try:
                return self._client.GetActiveObject(prog), f"GetActiveObject:{prog}"
            except Exception as exc:
                errors.append(f"GetActiveObject {prog}: {exc}")
        for prog in ("BlazeRouter.Application", "BlazeRouter.Application.62"):
            try:
                return self._client.Dispatch(prog), f"Dispatch:{prog}"
            except Exception as exc:
                errors.append(f"Dispatch {prog}: {exc}")
        # CLSID from powerbre.tlb Application coclass on VX.2.3
        clsid = "{6915ECC7-6E3E-1014-8BBB-EDE9F991C0EA}"
        try:
            return self._client.Dispatch(clsid), f"Dispatch:{clsid}"
        except Exception as exc:
            errors.append(f"Dispatch CLSID: {exc}")
        detail = "; ".join(errors)
        if required:
            raise PadsError(f"cannot attach BlazeRouter: {detail}")
        return None, detail

    def _router_document(self):
        app, _ = self._router_app(required=True)
        doc = getattr(app, "ActiveDocument", None)
        if doc is None:
            # Fall back to the PCB open in PowerPCB.
            layout_path = _doc_name(self._attach("layout", launch=False))
            if not layout_path:
                raise PadsError("BlazeRouter has no active document; call router_open with a .pcb path")
            doc = app.OpenDocument(layout_path)
        return doc

    def _mgc_app(self):
        layout = self._application("layout")
        try:
            mgc = layout.MGCPCBApplication
            if mgc is not None:
                return mgc
        except Exception:
            pass
        for prog in ("MGCPCB.Application", "MGCPCB.Application.1"):
            try:
                return self._client.Dispatch(prog)
            except Exception:
                continue
        raise PadsError("MGCPCB.Application is not registered or not reachable from this session")

    def save_layout(self, path: str | None = None) -> str:
        def apply():
            doc = self._document("layout")
            if path:
                _save_as(doc, path)
                return path
            doc.Save()
            return _doc_name(self._attach("layout", launch=False)) or ""

        return self.call(apply)

    def save_logic(self, path: str | None = None) -> str:
        def apply():
            doc = self._document("logic")
            if path:
                _save_as(doc, path)
                return path
            doc.Save()
            return _doc_name(self._attach("logic", launch=False)) or ""

        return self.call(apply)

    def open_layout(self, path: str, *, copy: bool = False) -> LayoutDoc:
        target = path
        if copy:
            target = str(self._history / f"copy-{Path(path).name}")
            shutil.copy2(path, target)
        self.call(lambda: self._open("layout", target))
        return self.refresh_layout()

    def open_logic(self, path: str, *, copy: bool = True) -> LogicDoc:
        target = path
        if copy:
            copied = self._history / f"logic-{Path(path).name}"
            shutil.copy2(path, copied)
            target = str(copied)
        self.call(lambda: self._open("logic", target))
        return self.refresh_logic()

    def _attach(self, kind: str, launch: bool):
        errors: list[str] = []
        for prog_id in progids(kind):
            try:
                return self._client.GetActiveObject(prog_id)
            except Exception as exc:
                errors.append(f"GetActiveObject {prog_id}: {exc}")
        if not launch:
            return None
        for prog_id in progids(kind):
            try:
                app = self._client.Dispatch(prog_id)
                try:
                    app.Visible = True
                except Exception:
                    pass
                return app
            except Exception as exc:
                errors.append(f"Dispatch {prog_id}: {exc}")
        raise PadsError("cannot attach to PADS " + kind + ": " + "; ".join(errors))

    def _application(self, kind: str):
        app = self._attach(kind, launch=True)
        if kind == "layout":
            self._layout_app = app
        else:
            self._logic_app = app
        return app

    def _document(self, kind: str):
        app = self._application(kind)
        doc = getattr(app, "ActiveDocument", None)
        if doc is None:
            raise PadsError(f"PADS {kind} has no active document")
        return doc

    def _export_text(self, kind: str) -> tuple[str, str | None]:
        doc = self._document(kind)
        path = _doc_name(self._application(kind))
        handle = tempfile.NamedTemporaryFile(suffix=".asc", delete=False)
        handle.close()
        _export_ascii(doc, handle.name, kind)
        text = Path(handle.name).read_text(encoding="utf-8", errors="replace")
        if "PADS-" not in text.upper() and "*PART*" not in text.upper():
            raise PadsError(f"PADS {kind} did not export ASCII to {handle.name}")
        return text, path

    def _open(self, kind: str, path: str) -> None:
        app = self._application(kind)
        last = None
        for name in ("OpenDocument", "Open"):
            method = getattr(app, name, None)
            if method is None:
                continue
            try:
                method(path)
                self._dismiss_font_dialog()
                return
            except Exception as exc:
                last = exc
        raise PadsError(f"PADS {kind} could not open {path}: {last}")

    def _count(self, kind: str, collection: str):
        try:
            doc = self._document(kind)
            return int(getattr(doc, collection).Count)
        except Exception:
            return None

    def _write_history(self, label: str, text: str) -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = self._history / f"{stamp}-{label}.asc"
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def _dismiss_font_dialog(self) -> None:
        try:
            import win32con
            import win32gui
        except Exception:
            return

        def visit(hwnd, _):
            title = win32gui.GetWindowText(hwnd) or ""
            if "font" in title.lower() and win32gui.IsWindowVisible(hwnd):
                win32gui.PostMessage(hwnd, win32con.WM_KEYDOWN, win32con.VK_RETURN, 0)
            return True

        try:
            win32gui.EnumWindows(visit, None)
        except Exception:
            return


def _version(app) -> str | None:
    if app is None:
        return None
    try:
        return str(app.Version)
    except Exception:
        return None


def _doc_name(app) -> str | None:
    if app is None:
        return None
    try:
        doc = app.ActiveDocument
    except Exception:
        return None
    for attr in ("FullName", "Path", "Name"):
        try:
            value = getattr(doc, attr)
        except Exception:
            continue
        if value:
            return str(value)
    return None


def _find_named(collection, ref: str):
    try:
        return collection.Item(ref)
    except Exception:
        pass
    count = int(collection.Count)
    for index in range(1, count + 1):
        item = collection.Item(index)
        if str(getattr(item, "Name", "")).lower() == ref.lower():
            return item
    raise PadsError(f"component {ref} is not in the active document")


def _iter_objs(collection):
    if collection is None:
        return
    try:
        count = int(collection.Count)
    except Exception:
        try:
            for item in collection:
                yield item
        except Exception:
            return
        return
    for index in range(1, count + 1):
        try:
            yield collection.Item(index)
        except Exception:
            continue


def _safe_count(collection) -> int:
    try:
        return int(collection.Count)
    except Exception:
        return 0


def _safe_name(obj) -> str | None:
    if obj is None:
        return None
    try:
        return str(getattr(obj, "Name", obj) or "") or None
    except Exception:
        return None


def _safe_float(value) -> float:
    try:
        return float(value)
    except Exception:
        return 0.0


def _safe_int(value) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except Exception:
        return None


def _safe_str(value) -> str | None:
    if value is None:
        return None
    try:
        text = str(value)
    except Exception:
        return None
    return text or None


def _safe_bool(value) -> bool | None:
    if value is None:
        return None
    try:
        return bool(value)
    except Exception:
        return None


def _doc_name_from_doc(doc) -> str | None:
    if doc is None:
        return None
    for attr in ("FullName", "path", "Path", "Name"):
        try:
            value = getattr(doc, attr)
        except Exception:
            continue
        if value:
            return str(value)
    return None


def _wait_blaze_flag(obj, attr: str, *, timeout_s: float = 120.0, poll_s: float = 0.25) -> bool:
    """Poll a BlazeRouter completion flag (RouteComplete / CheckerComplete)."""
    if obj is None:
        return False
    deadline = time.time() + timeout_s
    saw = False
    while time.time() < deadline:
        try:
            value = getattr(obj, attr)
        except Exception:
            return saw
        saw = True
        if bool(value):
            return True
        time.sleep(poll_s)
    return False


def _get_xy(obj, name: str) -> float | None:
    member = getattr(obj, name, None)
    if member is None:
        return None
    try:
        return float(member(UNIT_MM))
    except TypeError:
        try:
            return float(member)
        except Exception:
            return None
    except Exception:
        try:
            return float(member)
        except Exception:
            return None


def _logic_xy(obj, name: str) -> float | None:
    """Read PowerLogic Gate/Pin Position* as millimetres.

    VX.2.3 exposes bare float properties in mils (matches ExportASCII *PART*).
    If a unit-parameterized getter exists, prefer UNIT_MM.
    """
    member = getattr(obj, name, None)
    if member is None:
        return None
    if callable(member):
        try:
            return float(member(UNIT_MM))
        except TypeError:
            pass
        except Exception:
            pass
        try:
            return to_mm(float(member()), "MILS")
        except Exception:
            pass
    try:
        raw = float(member)
    except Exception:
        return None
    return to_mm(raw, "MILS")


def _logic_sheet_name(obj) -> str | None:
    sheet = getattr(obj, "Sheet", None)
    if sheet is None:
        return None
    name = _safe_name(sheet)
    if name:
        return name
    try:
        return str(getattr(sheet, "Name", "") or "") or None
    except Exception:
        return _safe_str(sheet)


def _logic_rotation(gate) -> float:
    try:
        if bool(getattr(gate, "Rotated90", False)):
            return 90.0
    except Exception:
        pass
    orient = getattr(gate, "Orientation", None)
    if orient is None:
        orient = getattr(gate, "Rotation", None)
    try:
        return float(orient or 0)
    except Exception:
        return 0.0


def _set_xy(comp, x: float, y: float) -> None:
    _call_set(comp, "PositionX", x)
    _call_set(comp, "PositionY", y)


def _call_set(comp, name: str, value: float) -> None:
    member = getattr(comp, name)
    try:
        member(UNIT_MM, value)
        return
    except TypeError:
        pass
    except Exception:
        pass
    try:
        member[UNIT_MM] = value
        return
    except Exception:
        setattr(comp, name, value)


def _save_as(doc, path: str) -> None:
    last = None
    for name in ("SaveAs", "Save"):
        method = getattr(doc, name, None)
        if method is None:
            continue
        try:
            method(path)
            return
        except Exception as exc:
            last = exc
    raise PadsError(f"PADS could not save {path}: {last}")


def _export_ascii(doc, path: str, kind: str) -> None:
    """Call the type-library ExportASCII.

    Layout is ExportASCII(Name, sections=-1, ver=0, expandAttrs=0).
    Logic is ExportASCII(Name, ver=0). There is no Document.Export member.
    """
    method = getattr(doc, "ExportASCII", None) or getattr(doc, "ExportAscii", None)
    attempts = []
    signatures = [(path, -1, 0, 0), (path,)] if kind == "layout" else [(path, 0), (path,)]
    if method is not None:
        for args in signatures:
            try:
                method(*args)
                if os.path.exists(path) and os.path.getsize(path) > 0:
                    return
            except Exception as exc:
                attempts.append(f"ExportASCII{args}: {exc}")
    else:
        attempts.append("ExportASCII is missing")
    detail = "; ".join(attempts)
    raise PadsError(f"PADS ASCII export failed: {detail}")
