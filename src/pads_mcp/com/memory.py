"""In-memory PADS session used by tests and by non-Windows processes."""

from __future__ import annotations

from pads_mcp.ascii.layout_doc import LayoutDoc, blank_layout
from pads_mcp.ascii.logic_doc import LogicDoc, blank_logic
from pads_mcp.errors import PadsError, TransactionError


class MemorySession:
    kind = "memory"

    def __init__(self, layout: LayoutDoc | None = None, logic: LogicDoc | None = None) -> None:
        self.layout_doc = layout or LayoutDoc.parse(blank_layout())
        self.logic_doc = logic or LogicDoc.parse(blank_logic())
        self.layout_undo: list[str] = []
        self.logic_undo: list[str] = []
        self.layout_dirty = False
        self.logic_dirty = False

    def status(self) -> dict:
        return {
            "backend": self.kind,
            "platform": "memory",
            "logic": self.logic_doc.summary(),
            "layout": self.layout_doc.summary(),
        }

    def mutate_layout(self, edit) -> LayoutDoc:
        original = self.layout_doc.dumps()
        working = LayoutDoc.parse(original, self.layout_doc.path)
        edit(working)
        problems = working.validate()
        if problems:
            raise TransactionError("; ".join(problems))
        self.layout_undo.append(original)
        self.layout_doc = working
        self.layout_dirty = True
        return working

    def mutate_logic(self, edit) -> LogicDoc:
        original = self.logic_doc.dumps()
        working = LogicDoc.parse(original, self.logic_doc.path)
        edit(working)
        problems = working.validate()
        if problems:
            raise TransactionError("; ".join(problems))
        self.logic_undo.append(original)
        self.logic_doc = working
        self.logic_dirty = True
        return working

    def undo_layout(self) -> dict:
        if not self.layout_undo:
            raise PadsError("layout has no undo history")
        self.layout_doc = LayoutDoc.parse(self.layout_undo.pop(), self.layout_doc.path)
        self.layout_dirty = True
        return self.layout_doc.summary()

    def undo_logic(self) -> dict:
        if not self.logic_undo:
            raise PadsError("logic has no undo history")
        self.logic_doc = LogicDoc.parse(self.logic_undo.pop(), self.logic_doc.path)
        self.logic_dirty = True
        return self.logic_doc.summary()

    def save_layout(self, path: str | None = None) -> str:
        target = path or self.layout_doc.path
        if not target:
            raise PadsError("layout has no path; pass one to save")
        text = self.layout_doc.dumps()
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        self.layout_doc.path = target
        self.layout_dirty = False
        return target

    def save_logic(self, path: str | None = None) -> str:
        target = path or self.logic_doc.path
        if not target:
            raise PadsError("logic has no path; pass one to save")
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(self.logic_doc.dumps())
        self.logic_doc.path = target
        self.logic_dirty = False
        return target

    def open_layout(self, path: str, *, copy: bool = False) -> LayoutDoc:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.layout_doc = LayoutDoc.parse(text, None if copy else path)
        self.layout_dirty = False
        self.layout_undo.clear()
        return self.layout_doc

    def open_logic(self, path: str, *, copy: bool = True) -> LogicDoc:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.logic_doc = LogicDoc.parse(text, None if copy else path)
        self.logic_dirty = False
        self.logic_undo.clear()
        return self.logic_doc
