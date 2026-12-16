"""MCP tool functions. Names are PADS-specific; KiCad names are aliases for search."""

from __future__ import annotations

import functools
import json

from pads_mcp.ascii.layout_doc import LayoutDoc, blank_layout
from pads_mcp.ascii.logic_doc import LogicDoc, blank_logic
from pads_mcp.errors import PadsError
from pads_mcp.service import TOOLBOXES, PadsService, get_service

TOOLS: list[dict] = []


def expose(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            result = fn(*args, **kwargs)
            if isinstance(result, dict) and "unsupported" in result:
                payload = {"ok": False, **result}
            elif isinstance(result, dict):
                payload = {"ok": True, **result}
            else:
                payload = {"ok": True, "result": result}
        except PadsError as exc:
            payload = {"ok": False, "error": str(exc)}
        except KeyError as exc:
            payload = {"ok": False, "error": f"not found: {exc}"}
        except Exception as exc:
            payload = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        return json.dumps(payload, ensure_ascii=False)

    return wrapper


def padstool(category: str, aliases: tuple[str, ...] = ()):
    def deco(fn):
        wrapped = expose(fn)
        TOOLS.append(
            {
                "name": fn.__name__,
                "description": (fn.__doc__ or "").strip(),
                "category": category,
                "aliases": list(aliases),
                "fn": wrapped,
            }
        )
        return wrapped

    return deco


def _svc() -> PadsService:
    return get_service()


@padstool("discovery")
def list_tool_categories() -> dict:
    """List PADS MCP tool categories and how many tools each one has."""
    counts: dict[str, int] = {}
    for tool in TOOLS:
        counts[tool["category"]] = counts.get(tool["category"], 0) + 1
    return {"categories": counts}


@padstool("discovery")
def get_category_tools(category: str) -> dict:
    """List the tools in one category."""
    tools = [
        {"name": tool["name"], "description": tool["description"], "aliases": tool["aliases"]}
        for tool in TOOLS
        if tool["category"] == category
    ]
    if not tools:
        raise PadsError(f"unknown category {category}")
    return {"category": category, "tools": tools}


@padstool("discovery", ("search",))
def search_tools(query: str) -> dict:
    """Find tools by PADS name, KiCad alias, or description."""
    needle = query.lower()
    hits = []
    for tool in TOOLS:
        haystack = " ".join([tool["name"], tool["description"], *tool["aliases"]]).lower()
        if needle in haystack:
            hits.append(
                {
                    "name": tool["name"],
                    "category": tool["category"],
                    "aliases": tool["aliases"],
                    "description": tool["description"],
                }
            )
    return {"tools": hits}


@padstool("discovery")
def list_toolboxes() -> dict:
    """List named tool subsets so a client can avoid loading every tool at once."""
    return {"toolboxes": {name: items for name, items in TOOLBOXES.items()}}


@padstool("discovery")
def activate_toolbox(name: str) -> dict:
    """Return the tools in a toolbox. Every tool stays callable."""
    if name not in TOOLBOXES:
        raise PadsError(f"unknown toolbox {name}")
    return {"toolbox": name, "tools": TOOLBOXES[name]}


@padstool("session")
def pads_status() -> dict:
    """Report whether PADS Logic and PADS Layout are reachable and what is open."""
    return _svc().status()


@padstool("session")
def pads_reload_layout() -> dict:
    """Re-read the active PADS Layout design into the server cache."""
    return _svc().reload_layout()


@padstool("session")
def pads_reload_logic() -> dict:
    """Re-read the active PADS Logic design into the server cache."""
    return _svc().reload_logic()


@padstool("session", ("get_board_2d_view",))
def pads_screenshot(region: list[float] | None = None) -> dict:
    """Capture the Windows screen. Optional region is left, top, right, bottom in pixels."""
    return _svc().screenshot(region)


@padstool("session")
def pads_dialogs() -> dict:
    """List visible PADS-related dialogs on the Windows desktop."""
    return _svc().dialogs()


@padstool("session")
def pads_click_dialog(title: str, button: str = "OK") -> dict:
    """Send Enter to a visible dialog whose title contains `title`."""
    return _svc().click_dialog(title, button)


@padstool("project", ("create_project",))
def create_project(directory: str, name: str) -> dict:
    """Create a blank Logic ASCII file and a blank Layout ASCII file."""
    from pathlib import Path

    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    logic_path = root / f"{name}-logic.asc"
    layout_path = root / f"{name}-layout.asc"
    logic_path.write_text(blank_logic(), encoding="utf-8")
    layout_path.write_text(blank_layout(), encoding="utf-8")
    service = _svc()
    service.session.logic_doc = LogicDoc.parse(logic_path.read_text(encoding="utf-8"), str(logic_path))
    service.session.layout_doc = LayoutDoc.parse(layout_path.read_text(encoding="utf-8"), str(layout_path))
    return {"logic": str(logic_path), "layout": str(layout_path)}


@padstool("project", ("open_project",))
def logic_open(path: str) -> dict:
    """Open a copy of a PADS Logic ASCII or schematic export. The source file is not modified."""
    return _svc().open_logic(path)


@padstool("project")
def logic_save(path: str | None = None) -> dict:
    """Save the Logic design."""
    return _svc().save_logic(path)


@padstool("project", ("save_as",))
def logic_save_as(path: str) -> dict:
    """Save the Logic design to a new path."""
    return _svc().save_logic(path)


@padstool("project")
def logic_export() -> dict:
    """Return the Logic design as ASCII text."""
    return _svc().export_text("logic")


@padstool("project")
def logic_undo() -> dict:
    """Restore the Logic design from the last server-side backup."""
    return _svc().undo_logic()


@padstool("project")
def logic_status() -> dict:
    """Summarize the Logic design in the server cache."""
    return _svc().logic_status()


@padstool("project", ("is_dirty",))
def logic_is_dirty() -> dict:
    """Report whether the Logic cache has unsaved server edits."""
    return {"dirty": _svc().session.logic_dirty}


@padstool("project", ("open_board",))
def layout_open(path: str) -> dict:
    """Open a PADS Layout ASCII or board export in the session."""
    return _svc().open_layout(path)


@padstool("project", ("save_board",))
def layout_save(path: str | None = None) -> dict:
    """Save the Layout design."""
    return _svc().save_layout(path)


@padstool("project")
def layout_save_as(path: str) -> dict:
    """Save the Layout design to a new path."""
    return _svc().save_layout(path)


@padstool("project")
def layout_export() -> dict:
    """Return the Layout design as ASCII text."""
    return _svc().export_text("layout")


@padstool("project")
def layout_undo() -> dict:
    """Restore the Layout design from the last server-side backup."""
    return _svc().undo_layout()


@padstool("project")
def layout_status() -> dict:
    """Summarize the Layout design in the server cache."""
    return _svc().layout_status()


@padstool("project")
def layout_is_dirty() -> dict:
    """Report whether the Layout cache has unsaved server edits."""
    return {"dirty": _svc().session.layout_dirty}


@padstool("schematic")
def logic_list_parts(sheet: str | None = None) -> dict:
    """List schematic parts with placement. Prefers live PowerLogic Gate XY when COM is attached."""
    return _svc().list_logic_parts(sheet)


@padstool("schematic")
def logic_get_part(ref: str) -> dict:
    """Read one schematic part. Prefers live PowerLogic Gate XY when COM is attached."""
    return _svc().get_logic_part(ref)


@padstool("schematic", ("live_logic_components",))
def logic_live_parts(sheet: str | None = None) -> dict:
    """List native schematic gate placement from PowerLogic COM (Gate.PositionX/Y in mm). Falls back to ASCII cache."""
    return _svc().live_logic_parts(sheet)


@padstool("schematic")
def logic_live_pins(ref: str | None = None) -> dict:
    """List native schematic pin coordinates from PowerLogic COM. Optional ref filters one part."""
    return _svc().live_logic_pins(ref)


@padstool("schematic", ("get_nets_list",))
def logic_list_nets() -> dict:
    """List schematic nets and their pins."""
    return _svc().list_logic_nets()


@padstool("schematic")
def logic_get_net(name: str) -> dict:
    """Read one schematic net."""
    return _svc().get_logic_net(name)


@padstool("schematic", ("add_schematic_component",))
def logic_place_part(
    ref: str,
    part_type: str,
    x: float,
    y: float,
    rotation: float = 0,
    sheet: str = "1",
    pins: list[str] | None = None,
) -> dict:
    """Place a library part on the schematic. Coordinates are millimetres."""
    return _svc().place_logic_part(ref, part_type, x, y, rotation, sheet, pins)


@padstool("schematic")
def logic_move_part(ref: str, x: float, y: float) -> dict:
    """Move a schematic part."""
    return _svc().move_logic_part(ref, x, y)


@padstool("schematic")
def logic_rotate_part(ref: str, rotation: float) -> dict:
    """Set a schematic part rotation in degrees."""
    return _svc().rotate_logic_part(ref, rotation)


@padstool("schematic", ("delete_schematic_component",))
def logic_delete_part(ref: str) -> dict:
    """Delete a schematic part and remove it from nets."""
    return _svc().delete_logic_part(ref)


@padstool("schematic", ("edit_schematic_component",))
def logic_set_attribute(ref: str, name: str, value: str) -> dict:
    """Set a schematic part attribute such as Value or MPN."""
    return _svc().set_logic_attribute(ref, name, value)


@padstool("schematic")
def logic_set_refdes(ref: str, new_ref: str) -> dict:
    """Rename a schematic reference designator."""
    return _svc().set_logic_refdes(ref, new_ref)


@padstool("schematic")
def logic_wire(action: str, net: str, pins: list[str] | None = None, pin: str | None = None) -> dict:
    """Edit a schematic net. action is connect, power, label, or disconnect."""
    return _svc().logic_wire(action, net, pins, pin)


@padstool("schematic")
def logic_draw(parts: list[dict], nets: list[dict]) -> dict:
    """Place several parts and nets in one transaction."""
    return _svc().logic_draw(parts, nets)


@padstool("schematic_hierarchy")
def logic_list_sheets() -> dict:
    """List schematic sheets."""
    return _svc().list_sheets()


@padstool("schematic_hierarchy")
def logic_add_sheet(sheet_id: str, name: str) -> dict:
    """Add a schematic sheet."""
    return _svc().add_sheet(sheet_id, name)


@padstool("board", ("get_board_info",))
def layout_get_info() -> dict:
    """Board summary, extents, rules, and stackup. Coordinates are millimetres."""
    return _svc().layout_info()


@padstool("board", ("add_board_outline", "replace_board_outline"))
def layout_set_outline(
    shape: str,
    x: float = 0,
    y: float = 0,
    width: float = 0,
    height: float = 0,
    radius: float = 0,
    points: list | None = None,
) -> dict:
    """Set the board outline. shape is rectangle, circle, or polygon."""
    return _svc().set_outline(shape, x, y, width, height, radius, points)


@padstool("board", ("clear_board_outline",))
def layout_clear_outline() -> dict:
    """Remove the board outline."""
    return _svc().clear_outline()


@padstool("board", ("get_layer_list",))
def layout_list_layers() -> dict:
    """List copper layers. 1 is top."""
    return _svc().list_layers()


@padstool("board", ("get_stackup",))
def layout_get_stackup() -> dict:
    """Read the layer stackup in millimetres."""
    return _svc().get_stackup()


@padstool("board", ("set_stackup_layer",))
def layout_set_stackup(layers: list[dict]) -> dict:
    """Replace the stackup. Each layer has name, type, thickness_mm, and optional er."""
    return _svc().set_stackup(layers)


@padstool("board", ("add_board_text",))
def layout_add_text(x: float, y: float, text: str, height: float = 1.5, layer: int = 1) -> dict:
    """Add free text on the board."""
    return _svc().add_text(x, y, text, height, layer)


@padstool("board", ("list_graphics",))
def layout_list_graphics() -> dict:
    """List board drawings: outline, copper, keepouts, and lines."""
    return _svc().list_graphics()


@padstool("board", ("add_mounting_hole",))
def layout_add_mounting_hole(x: float, y: float, radius: float) -> dict:
    """Add a circular mounting-hole mark."""
    return _svc().add_mounting_hole(x, y, radius)


@padstool("component", ("get_component_list",))
def layout_list_components(query: str | None = None) -> dict:
    """List PCB parts. query matches reference or part type."""
    return _svc().list_components(query)


@padstool("component", ("get_component_properties", "find_component"))
def layout_get_component(ref: str) -> dict:
    """Read one PCB part, including pin positions."""
    return _svc().get_component(ref)


@padstool("component", ("get_component_pads", "get_pads", "get_net_pads"))
def layout_get_pads(ref: str | None = None, net: str | None = None) -> dict:
    """Read pads for one part, or every pad on a net."""
    return _svc().get_pads(ref, net)


@padstool("component", ("place_component",))
def layout_place_component(
    ref: str,
    part_type: str,
    x: float,
    y: float,
    rotation: float = 0,
    mirrored: bool = False,
    pins: list[dict] | None = None,
) -> dict:
    """Place a part on the PCB. pins can override pad coordinates."""
    return _svc().place_component(ref, part_type, x, y, rotation, mirrored, pins)


@padstool("component", ("move_component",))
def layout_move_component(ref: str, x: float, y: float) -> dict:
    """Move a PCB part. On a live PADS session this uses COM."""
    return _svc().move_component(ref, x, y)


@padstool("component", ("batch_move_components",))
def layout_batch_move(moves: list[dict]) -> dict:
    """Move several parts. Each item has ref, x, y, and optional rotation."""
    return _svc().batch_move(moves)


@padstool("component", ("rotate_component",))
def layout_rotate_component(ref: str, rotation: float) -> dict:
    """Set a PCB part rotation in degrees."""
    return _svc().rotate_component(ref, rotation)


@padstool("component")
def layout_flip_component(ref: str, bottom: bool | None = None) -> dict:
    """Flip a part to the other side, or force bottom True or False."""
    return _svc().flip_component(ref, bottom)


@padstool("component", ("delete_component",))
def layout_delete_component(ref: str) -> dict:
    """Delete a PCB part and its connections."""
    return _svc().delete_component(ref)


@padstool("component")
def layout_set_glued(ref: str, glued: bool) -> dict:
    """Lock or unlock a part."""
    return _svc().set_glued(ref, glued)


@padstool("component", ("align_components",))
def layout_align(refs: list[str], mode: str) -> dict:
    """Align parts. mode is left, top, or grid."""
    return _svc().align_components(refs, mode)


@padstool("component", ("place_component_array",))
def layout_place_array(
    prefix: str,
    part_type: str,
    x: float,
    y: float,
    columns: int,
    rows: int,
    pitch_x: float,
    pitch_y: float,
) -> dict:
    """Place a grid of parts named prefix1, prefix2, and so on."""
    return _svc().place_array(prefix, part_type, x, y, columns, rows, pitch_x, pitch_y)


@padstool("component", ("get_ratsnest", "estimate_airwire_lengths"))
def layout_ratsnest() -> dict:
    """Estimate unrouted pin-to-pin lengths from current pad positions."""
    return _svc().ratsnest()


@padstool("component", ("check_courtyard_overlaps", "check_placement_clearance"))
def layout_check_placement() -> dict:
    """Flag parts that sit on each other or outside the board outline."""
    return _svc().check_placement()


@padstool("routing", ("get_nets_list",))
def layout_list_nets() -> dict:
    """List PCB nets with pin counts and routed segment counts."""
    return _svc().list_nets()


@padstool("routing")
def layout_get_net(name: str) -> dict:
    """Read one PCB net, including track points."""
    return _svc().get_net(name)


@padstool("routing")
def layout_region(x1: float, y1: float, x2: float, y2: float) -> dict:
    """List parts, tracks, and vias inside a rectangle."""
    return _svc().region(x1, y1, x2, y2)


@padstool("routing", ("add_net",))
def layout_add_net(name: str) -> dict:
    """Create an empty PCB net."""
    return _svc().add_net(name)


@padstool("routing", ("route_trace", "route_pad_to_pad"))
def layout_route(
    net: str,
    pin_a: str,
    pin_b: str,
    path: list,
    width: float | None = None,
    via: str = "STANDARDVIA",
) -> dict:
    """Route a connection along path. Each point is [x, y] or [x, y, layer]. Layer may be top or bottom. Pad centres are added. A layer change inserts a via."""
    return _svc().route(net, pin_a, pin_b, path, width, via)


@padstool("routing", ("route_differential_pair",))
def layout_route_diff_pair(pair: str, positive: dict, negative: dict) -> dict:
    """Route two nets. positive and negative each have net, from, to, path, and optional width."""
    return _svc().route_diff_pair(pair, positive, negative)


@padstool("routing", ("delete_trace",))
def layout_unroute(net: str | None = None, pin_a: str | None = None, pin_b: str | None = None) -> dict:
    """Remove copper from a net, or from one pin pair."""
    return _svc().unroute(net, pin_a, pin_b)


@padstool("routing", ("query_traces",))
def layout_query_traces(net: str | None = None, layer: int | None = None) -> dict:
    """List track segments, optionally filtered by net or layer."""
    return _svc().query_traces(net, layer)


@padstool("routing", ("summarize_vias",))
def layout_summarize_vias() -> dict:
    """Count vias and list their positions."""
    return _svc().summarize_vias()


@padstool("routing", ("add_copper_pour", "add_zone"))
def layout_add_pour(net: str, points: list, layer: int = 1) -> dict:
    """Add a copper pour polygon on a net. points are [x, y] pairs in millimetres."""
    return _svc().add_pour(net, points, layer)


@padstool("routing", ("query_zones",))
def layout_query_pours() -> dict:
    """List copper pours."""
    return _svc().query_pours()


@padstool("drc", ("get_design_rules",))
def layout_get_rules() -> dict:
    """Read clearance and width rules in millimetres."""
    return _svc().get_rules()


@padstool("drc", ("set_design_rules",))
def layout_set_rules(rules: dict) -> dict:
    """Set rules in millimetres. Keys are PADS names such as TRACK_TO_TRACK and REC_TRACK_WIDTH."""
    return _svc().set_rules(rules)


@padstool("drc", ("assign_net_to_class", "create_netclass"))
def layout_assign_net_class(net: str, net_class: str) -> dict:
    """Record which net class a net belongs to."""
    return _svc().assign_net_class(net, net_class)


@padstool("drc", ("run_drc", "get_drc_violations", "check_clearance"))
def layout_check(net: str | None = None) -> dict:
    """Check track clearance and minimum width from the ASCII geometry. This does not use PADS Router."""
    return _svc().check(net)


@padstool("drc")
def layout_impedance(
    z_ohm: float,
    height_mm: float | None = None,
    er: float | None = None,
    copper_mm: float | None = None,
) -> dict:
    """Suggest a microstrip width for a target impedance using the stackup."""
    return _svc().impedance(z_ohm, height_mm, er, copper_mm)


@padstool("export", ("export_bom",))
def export_bom(variant: str | None = None) -> dict:
    """Bill of materials from the PCB parts. variant skips parts marked DNP for that name."""
    return _svc().bom(variant)


@padstool("export", ("export_netlist",))
def export_netlist() -> dict:
    """Export the PCB netlist."""
    return _svc().netlist()


@padstool("export", ("export_position_file", "export_pos"))
def export_pos() -> dict:
    """Pick-and-place positions in millimetres."""
    return _svc().positions()


@padstool("export")
def export_ascii(kind: str = "layout") -> dict:
    """Export Logic or Layout ASCII. kind is layout or logic."""
    if kind not in {"layout", "logic"}:
        raise PadsError("kind must be layout or logic")
    return _svc().export_text(kind)


@padstool("export", ("export_gerber", "export_gerbers"))
def export_gerber(path: str | None = None) -> dict:
    """Ask PADS CAM for Gerbers. Unsupported when this process is not attached to PADS."""
    return _svc().cam_export("gerber", path)


@padstool("export", ("export_drill",))
def export_drill(path: str | None = None) -> dict:
    """Ask PADS CAM for a drill file."""
    return _svc().cam_export("drill", path)


@padstool("export", ("export_pdf", "export_pcb_pdf"))
def export_pdf(path: str | None = None) -> dict:
    """Ask PADS CAM for a PDF plot."""
    return _svc().cam_export("pdf", path)


@padstool("export", ("export_pcb_dxf",))
def export_dxf(path: str | None = None) -> dict:
    """Ask PADS CAM for a DXF plot."""
    return _svc().cam_export("dxf", path)


@padstool("library", ("list_libraries",))
def list_part_types() -> dict:
    """List part types used on the board and part types in the JSON library."""
    return _svc().list_part_types()


@padstool("library")
def get_part_type(name: str) -> dict:
    """Read a part type from the JSON library."""
    return _svc().get_part_type(name)


@padstool("library", ("list_libraries",))
def list_decals() -> dict:
    """List footprint decals in the JSON library."""
    return _svc().list_decals()


@padstool("library")
def get_decal(name: str) -> dict:
    """Read a decal from the JSON library."""
    return _svc().get_decal(name)


@padstool("symbol_library", ("list_symbol_libraries",))
def list_symbols() -> dict:
    """List schematic symbol names from the design and the JSON library."""
    return _svc().list_symbols()


@padstool("symbol_library")
def create_symbol(name: str, pins: list[dict]) -> dict:
    """Save a schematic symbol description. pins are {name, x, y}."""
    return _svc().create_symbol(name, pins)


@padstool("footprint")
def create_decal(name: str, pads: list[dict], body: dict | None = None) -> dict:
    """Save a decal description. pads are {name, x, y, radius} in millimetres relative to the origin."""
    return _svc().create_decal(name, pads, body)


@padstool("variants")
def set_variant_dnp(ref: str, variant: str, dnp: bool = True, kind: str = "layout") -> dict:
    """Mark a part do-not-place for a named assembly variant. kind is layout or logic."""
    return _svc().set_dnp(ref, variant, dnp, kind)


@padstool("variants")
def export_variant_bom(variant: str) -> dict:
    """BOM with that variant's DNP parts removed."""
    return _svc().variant_bom(variant)


@padstool("validation")
def validate_layout() -> dict:
    """Check reference designators and that each net is a pin tree."""
    return _svc().validate_layout()


@padstool("validation")
def validate_logic() -> dict:
    """Check schematic reference designators and net pins."""
    return _svc().validate_logic()


@padstool("component", ("live_component_list",))
def layout_live_components() -> dict:
    """List PCB parts from live COM when attached, otherwise from the ASCII cache."""
    return _svc().live_components()


@padstool("routing", ("live_nets_list",))
def layout_live_nets() -> dict:
    """List PCB nets from live COM when attached, otherwise from the ASCII cache."""
    return _svc().live_nets()


@padstool("component")
def layout_live_pins(ref: str | None = None) -> dict:
    """List pins from live COM when attached. Optional ref limits to one part."""
    return _svc().live_pins(ref)


@padstool("board", ("live_layer_list",))
def layout_live_layers() -> dict:
    """List copper layers from live COM LayerName/LayerType when attached."""
    return _svc().live_layers()


@padstool("routing")
def layout_live_traces(net: str | None = None) -> dict:
    """List route segments from live COM RouteSegments when attached."""
    return _svc().live_traces(net)


@padstool("routing")
def layout_live_vias() -> dict:
    """List vias from live COM when attached, otherwise from the ASCII cache."""
    return _svc().live_vias()


@padstool("session", ("select_objects",))
def layout_select(object_type: int = 9999, value: str = "", select: bool = True) -> dict:
    """Select or deselect objects in live PADS Layout via SelectObjects."""
    return _svc().select_objects(object_type, value, select)


@padstool("component")
def layout_set_orientation(ref: str, rotation: float) -> dict:
    """Set part orientation in degrees. Uses COM Orientation when attached."""
    return _svc().rotate_component(ref, rotation)


@padstool("component")
def layout_set_glued_live(ref: str, glued: bool) -> dict:
    """Lock or unlock a part. Uses COM Glued when attached."""
    return _svc().set_glued(ref, glued)


@padstool("validation", ("integrity_test",))
def layout_integrity() -> dict:
    """Run PADS Layout IntegrityTest and return Errors when COM is attached."""
    return _svc().integrity_test()


@padstool("export")
def layout_export_netlist_com(path: str) -> dict:
    """Export a native PADS netlist file with Document.ExportNetList."""
    return _svc().export_netlist_com(path)


@padstool("export")
def layout_export_rules_com(path: str) -> dict:
    """Export native design rules with Document.ExportRules."""
    return _svc().export_rules_com(path)


@padstool("project", ("import_netlist",))
def layout_import_netlist(path: str) -> dict:
    """Import a netlist into the live Layout document with ImportNetList."""
    return _svc().import_netlist(path)


@padstool("project")
def layout_eco_export(path: str) -> dict:
    """Export an ECO file from live Layout with ExportECOFile."""
    return _svc().eco_export(path)


@padstool("project")
def layout_eco_import(path: str) -> dict:
    """Import an ECO file into live Layout with ImportECOFile."""
    return _svc().eco_import(path)


@padstool("validation")
def layout_check_ascii(path: str, ignore_net: str = "") -> dict:
    """Validate an ASCII file with Document.CheckASCII before import."""
    return _svc().check_ascii(path, ignore_net)


@padstool("board")
def layout_origin_grid(origin: list[float] | None = None, grid: float | None = None) -> dict:
    """Read or set layout origin and grid in millimetres via COM."""
    return _svc().origin_grid(origin, grid)


@padstool("schematic_hierarchy")
def logic_set_active_sheet(sheet: str) -> dict:
    """Activate a PowerLogic sheet by name or id when COM is attached."""
    return _svc().set_active_sheet(sheet)


@padstool("library", ("list_pads_libraries",))
def pads_list_libraries(name: str = "") -> dict:
    """List PADS library items from the live Application, or JSON part types offline."""
    return _svc().list_libraries(name)


@padstool("board", ("add_keepout",))
def layout_add_keepout(points: list, layer: int = 0) -> dict:
    """Add a keepout polygon. points are [x, y] pairs in millimetres."""
    return _svc().add_keepout(points, layer)


@padstool("board")
def layout_list_keepouts() -> dict:
    """List keepout polygons from the ASCII LINES/KEEPOUT section."""
    return _svc().list_keepouts()


@padstool("routing")
def layout_edit_pour(name: str, points: list | None = None, net: str | None = None, layer: int | None = None) -> dict:
    """Edit a copper pour by name. Optional new points, net, or layer."""
    return _svc().edit_pour(name, points, net, layer)


@padstool("routing")
def layout_delete_pour(name: str) -> dict:
    """Delete a copper pour by name from the ASCII LINES/COPPER section."""
    return _svc().delete_pour(name)


@padstool("footprint")
def layout_list_part_decals() -> dict:
    """List PARTDECAL names and pad heuristics parsed from the Layout ASCII."""
    return _svc().list_part_decals()


@padstool("footprint", ("get_padstack",))
def layout_get_padstack(name: str) -> dict:
    """Read pad coordinates for one PARTDECAL name from the Layout ASCII."""
    return _svc().get_padstack(name)


@padstool("footprint")
def layout_apply_decal_pins() -> dict:
    """Copy PARTDECAL pads onto parts that have no pin geometry yet."""
    return _svc().apply_decal_pins()


@padstool("drc")
def layout_set_net_rules(net: str, rules: dict) -> dict:
    """Attach per-net clearance/width hints in the MISC section."""
    return _svc().set_net_rules(net, rules)


@padstool("schematic_hierarchy")
def logic_delete_sheet(sheet_id: str) -> dict:
    """Delete a schematic sheet by id from the Logic ASCII."""
    return _svc().delete_logic_sheet(sheet_id)


@padstool("schematic_hierarchy")
def logic_rename_sheet(sheet_id: str, name: str) -> dict:
    """Rename a schematic sheet in the Logic ASCII."""
    return _svc().rename_logic_sheet(sheet_id, name)


@padstool("export")
def export_ascii_sections(path: str, sections: int = -1) -> dict:
    """Export Layout ASCII with an optional PPcbASCIISections mask (-1 = all)."""
    return _svc().export_ascii_sections(path, sections)


@padstool("board")
def mgc_get_outline() -> dict:
    """Read board outline from MGCPCB when available; otherwise ASCII BOARD lines."""
    return _svc().mgc_get_outline()


@padstool("board")
def mgc_set_outline(points: list) -> dict:
    """Set board outline through MGCPCB PutBoardOutline when that application is reachable."""
    return _svc().mgc_set_outline(points)


@padstool("board")
def mgc_get_stackup() -> dict:
    """Read physical stackup from MGCPCB when available; otherwise REMARK fallback."""
    return _svc().mgc_get_stackup()


@padstool("session")
def router_status() -> dict:
    """Report BlazeRouter attach, version, license probes, active document, and strategy."""
    return _svc().router_status()


@padstool("project")
def router_open(path: str, no_lock: bool = False) -> dict:
    """Open a .pcb in PADS Router (BlazeRouter) via OpenDocument."""
    return _svc().router_open(path, no_lock)


@padstool("drc")
def router_run_drc() -> dict:
    """Run BlazeRouter Checker DRC and return Errors. Falls back to layout_check guidance when unavailable."""
    return _svc().router_run_drc()


@padstool("routing")
def router_autoroute(nets: list[str] | None = None, dry_run: bool = False) -> dict:
    """Run PADS Router autoroute (menu-equivalent BlazeRouter). Use dry_run to inspect pending connections."""
    return _svc().router_autoroute(nets, dry_run)


@padstool("routing")
def router_unroute() -> dict:
    """Unroute copper in the active BlazeRouter document (Document.Unroute)."""
    return _svc().router_unroute()


@padstool("drc")
def router_get_errors() -> dict:
    """Read BlazeRouter document Errors without starting a new check."""
    return _svc().router_get_errors()


@padstool("routing")
def router_list_strategies() -> dict:
    """List the active BlazeRouter strategy and its passes."""
    return _svc().router_list_strategies()


@padstool("routing")
def router_set_strategy(name: str) -> dict:
    """Select a BlazeRouter strategy by name when the build exposes Preference/ModelessCmd."""
    return _svc().router_set_strategy(name)


@padstool("routing", ("autoroute", "auto_route"))
def layout_autoroute(
    nets: list[str] | None = None,
    width: float | None = None,
    clearance: float | None = None,
    layers: list[str] | None = None,
    via: str = "STANDARDVIA",
    grid: float | None = None,
    dry_run: bool = False,
) -> dict:
    """Geometric multi-net autoroute into ASCII *ROUTE* (no Router license). Prefer router_autoroute when BlazeRouter is available."""
    return _svc().layout_autoroute(nets, width, clearance, layers, via, grid, dry_run)
