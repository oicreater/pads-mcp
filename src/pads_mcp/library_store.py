"""Part, decal, and symbol files kept beside the server.

PADS library databases are not a stable write API. The server lists part
types and decals from the open design, and reads or writes JSON descriptions
in this folder so an agent can create a simple symbol or decal and reuse it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def packaged_root() -> Path:
    return Path(__file__).resolve().parents[2] / "library"


def write_root() -> Path:
    env = os.environ.get("PADS_LIBRARY")
    if env:
        return Path(env)
    return Path.cwd() / "pads_library"


def read_roots() -> list[Path]:
    roots = []
    for path in (write_root(), packaged_root()):
        if path not in roots:
            roots.append(path)
    return roots


def list_records(kind: str) -> list[dict]:
    found = []
    seen = set()
    for root in read_roots():
        folder = root / kind
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            if path.stem in seen:
                continue
            seen.add(path.stem)
            data = json.loads(path.read_text(encoding="utf-8"))
            data["name"] = data.get("name", path.stem)
            data["source"] = str(path)
            found.append(data)
    return found


def get_record(kind: str, name: str) -> dict:
    for record in list_records(kind):
        if record["name"].lower() == name.lower():
            return record
    raise KeyError(name)


def save_record(kind: str, name: str, payload: dict) -> str:
    folder = write_root() / kind
    folder.mkdir(parents=True, exist_ok=True)
    payload = dict(payload)
    payload["name"] = name
    path = folder / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return str(path)
