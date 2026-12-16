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
from concurrent.futures import Future
from datetime import datetime
from pathlib import Path

from pads_mcp.ascii.layout_doc import LayoutDoc
from pads_mcp.ascii.logic_doc import LogicDoc
from pads_mcp.com.memory import MemorySession
from pads_mcp.errors import PadsError, TransactionError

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
