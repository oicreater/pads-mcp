# PADS MCP 工具一览

共 **142** 个工具。坐标单位为毫米，Y 向上。中文说明见 [TOOLS.zh.md](TOOLS.zh.md)。

对话里可先调用 `search_tools` / `list_tool_categories` / `get_category_tools` 再选工具。
`search_tools` 也认 KiCad 别名（例如 `route_trace` → `layout_route`）。

## 分类汇总

| 分类 | 数量 |
| --- | ---: |
| `discovery` | 5 |
| `session` | 8 |
| `project` | 19 |
| `schematic` | 14 |
| `schematic_hierarchy` | 5 |
| `board` | 16 |
| `component` | 18 |
| `routing` | 21 |
| `drc` | 8 |
| `export` | 11 |
| `library` | 5 |
| `symbol_library` | 2 |
| `footprint` | 4 |
| `variants` | 2 |
| `validation` | 4 |

## Toolbox

用 `list_toolboxes` / `activate_toolbox` 切换常用子集：

- **essential**：`pads_status`, `logic_status`, `layout_status`, `logic_list_parts`, `layout_list_components`, `layout_list_nets`, `layout_route`, `layout_check`, `logic_draw`, `layout_save`, `logic_save`
- **schematic**：`logic_open`, `logic_list_parts`, `logic_get_part`, `logic_list_nets`, `logic_place_part`, `logic_wire`, `logic_draw`, `logic_list_sheets`
- **layout**：`layout_open`, `layout_get_info`, `layout_set_outline`, `layout_list_components`, `layout_move_component`, `layout_place_component`, `layout_get_pads`
- **routing**：`layout_list_nets`, `layout_get_net`, `layout_region`, `layout_route`, `layout_route_diff_pair`, `layout_unroute`, `layout_autoroute`, `router_autoroute`, `layout_check`
- **library**：`list_part_types`, `get_part_type`, `list_decals`, `list_symbols`, `create_symbol`, `create_decal`, `pads_list_libraries`
- **export**：`export_ascii`, `export_netlist`, `export_bom`, `export_pos`, `export_gerber`, `export_drill`, `export_pdf`, `export_dxf`, `layout_export_netlist_com`, `layout_export_rules_com`
- **live**：`pads_status`, `layout_live_components`, `layout_live_nets`, `layout_live_layers`, `logic_live_parts`, `logic_live_pins`, `layout_select`, `layout_integrity`
- **router**：`router_status`, `router_open`, `router_autoroute`, `router_run_drc`, `router_get_errors`, `router_unroute`, `router_list_strategies`, `router_set_strategy`, `layout_autoroute`

## 工具明细

### discovery（5）

#### `list_tool_categories`

List PADS MCP tool categories and how many tools each one has.

- 签名：`list_tool_categories() -> dict`

#### `get_category_tools`

List the tools in one category.

- 签名：`get_category_tools(category: str) -> dict`

#### `search_tools`

Find tools by PADS name, KiCad alias, or description.

- 签名：`search_tools(query: str) -> dict`
- 别名：`search`

#### `list_toolboxes`

List named tool subsets so a client can avoid loading every tool at once.

- 签名：`list_toolboxes() -> dict`

#### `activate_toolbox`

Return the tools in a toolbox. Every tool stays callable.

- 签名：`activate_toolbox(name: str) -> dict`

### session（8）

#### `pads_status`

Report whether PADS Logic and PADS Layout are reachable and what is open.

- 签名：`pads_status() -> dict`

#### `pads_reload_layout`

Re-read the active PADS Layout design into the server cache.

- 签名：`pads_reload_layout() -> dict`

#### `pads_reload_logic`

Re-read the active PADS Logic design into the server cache.

- 签名：`pads_reload_logic() -> dict`

#### `pads_screenshot`

Capture the Windows screen. Optional region is left, top, right, bottom in pixels.

- 签名：`pads_screenshot(region: list[float] | None = None) -> dict`
- 别名：`get_board_2d_view`

#### `pads_dialogs`

List visible PADS-related dialogs on the Windows desktop.

- 签名：`pads_dialogs() -> dict`

#### `pads_click_dialog`

Send Enter to a visible dialog whose title contains `title`.

- 签名：`pads_click_dialog(title: str, button: str = OK) -> dict`

#### `layout_select`

Select or deselect objects in live PADS Layout via SelectObjects.

- 签名：`layout_select(object_type: int = 9999, value: str = , select: bool = True) -> dict`
- 别名：`select_objects`

#### `router_status`

Attach result for PADS Router (BlazeRouter): version, license probes, active document, and strategy.

- 签名：`router_status() -> dict`

### project（19）

#### `create_project`

Create a blank Logic ASCII file and a blank Layout ASCII file.

- 签名：`create_project(directory: str, name: str) -> dict`
- 别名：`create_project`

#### `logic_open`

Open a copy of a PADS Logic ASCII or schematic export. The source file is not modified.

- 签名：`logic_open(path: str) -> dict`
- 别名：`open_project`

#### `logic_save`

Save the Logic design.

- 签名：`logic_save(path: str | None = None) -> dict`

#### `logic_save_as`

Save the Logic design to a new path.

- 签名：`logic_save_as(path: str) -> dict`
- 别名：`save_as`

#### `logic_export`

Return the Logic design as ASCII text.

- 签名：`logic_export() -> dict`

#### `logic_undo`

Restore the Logic design from the last server-side backup.

- 签名：`logic_undo() -> dict`

#### `logic_status`

Summarize the Logic design in the server cache.

- 签名：`logic_status() -> dict`

#### `logic_is_dirty`

Report whether the Logic cache has unsaved server edits.

- 签名：`logic_is_dirty() -> dict`
- 别名：`is_dirty`

#### `layout_open`

Open a PADS Layout ASCII or board export in the session.

- 签名：`layout_open(path: str) -> dict`
- 别名：`open_board`

#### `layout_save`

Save the Layout design.

- 签名：`layout_save(path: str | None = None) -> dict`
- 别名：`save_board`

#### `layout_save_as`

Save the Layout design to a new path.

- 签名：`layout_save_as(path: str) -> dict`

#### `layout_export`

Return the Layout design as ASCII text.

- 签名：`layout_export() -> dict`

#### `layout_undo`

Restore the Layout design from the last server-side backup.

- 签名：`layout_undo() -> dict`

#### `layout_status`

Summarize the Layout design in the server cache.

- 签名：`layout_status() -> dict`

#### `layout_is_dirty`

Report whether the Layout cache has unsaved server edits.

- 签名：`layout_is_dirty() -> dict`

#### `layout_import_netlist`

Import a netlist into the live Layout document with ImportNetList.

- 签名：`layout_import_netlist(path: str) -> dict`
- 别名：`import_netlist`

#### `layout_eco_export`

Export an ECO file from live Layout with ExportECOFile.

- 签名：`layout_eco_export(path: str) -> dict`

#### `layout_eco_import`

Import an ECO file into live Layout with ImportECOFile.

- 签名：`layout_eco_import(path: str) -> dict`

#### `router_open`

Open a .pcb in PADS Router via OpenDocument / OpenDocumentNoLock.

- 签名：`router_open(path: str, no_lock: bool = False) -> dict`

### schematic（14）

#### `logic_list_parts`

List schematic parts with placement. Prefers live PowerLogic Gate XY when COM is attached.

- 签名：`logic_list_parts(sheet: str | None = None) -> dict`

#### `
#### `logic_live_parts`

List native schematic gate placement from PowerLogic COM (Gate.PositionX/Y in mm). Falls back to ASCII cache.

- 签名：`logic_live_parts(sheet: str | None = None) -> dict`
- 别名：`live_logic_components`

#### `logic_live_pins`

List native schematic pin coordinates from PowerLogic COM. Optional ref filters one part.

- 签名：`logic_live_pins(ref: str | None = None) -> dict`

logic_get_part`

Read one schematic part. Prefers live PowerLogic Gate XY when COM is attached.

- 签名：`logic_get_part(ref: str) -> dict`

#### `logic_list_nets`

List schematic nets and their pins.

- 签名：`logic_list_nets() -> dict`
- 别名：`get_nets_list`

#### `logic_get_net`

Read one schematic net.

- 签名：`logic_get_net(name: str) -> dict`

#### `logic_place_part`

Place a library part on the schematic. Coordinates are millimetres.

- 签名：`logic_place_part(ref: str, part_type: str, x: float, y: float, rotation: float = 0, sheet: str = 1, pins: list[str] | None = None) -> dict`
- 别名：`add_schematic_component`

#### `logic_move_part`

Move a schematic part.

- 签名：`logic_move_part(ref: str, x: float, y: float) -> dict`

#### `logic_rotate_part`

Set a schematic part rotation in degrees.

- 签名：`logic_rotate_part(ref: str, rotation: float) -> dict`

#### `logic_delete_part`

Delete a schematic part and remove it from nets.

- 签名：`logic_delete_part(ref: str) -> dict`
- 别名：`delete_schematic_component`

#### `logic_set_attribute`

Set a schematic part attribute such as Value or MPN.

- 签名：`logic_set_attribute(ref: str, name: str, value: str) -> dict`
- 别名：`edit_schematic_component`

#### `logic_set_refdes`

Rename a schematic reference designator.

- 签名：`logic_set_refdes(ref: str, new_ref: str) -> dict`

#### `logic_wire`

Edit a schematic net. action is connect, power, label, or disconnect.

- 签名：`logic_wire(action: str, net: str, pins: list[str] | None = None, pin: str | None = None) -> dict`

#### `logic_draw`

Place several parts and nets in one transaction.

- 签名：`logic_draw(parts: list[dict], nets: list[dict]) -> dict`

### schematic_hierarchy（5）

#### `logic_list_sheets`

List schematic sheets.

- 签名：`logic_list_sheets() -> dict`

#### `logic_add_sheet`

Add a schematic sheet.

- 签名：`logic_add_sheet(sheet_id: str, name: str) -> dict`

#### `logic_set_active_sheet`

Activate a PowerLogic sheet by name or id when COM is attached.

- 签名：`logic_set_active_sheet(sheet: str) -> dict`

#### `logic_delete_sheet`

Delete a schematic sheet by id from the Logic ASCII.

- 签名：`logic_delete_sheet(sheet_id: str) -> dict`

#### `logic_rename_sheet`

Rename a schematic sheet in the Logic ASCII.

- 签名：`logic_rename_sheet(sheet_id: str, name: str) -> dict`

### board（16）

#### `layout_get_info`

Board summary, extents, rules, and stackup. Coordinates are millimetres.

- 签名：`layout_get_info() -> dict`
- 别名：`get_board_info`

#### `layout_set_outline`

Set the board outline. shape is rectangle, circle, or polygon.

- 签名：`layout_set_outline(shape: str, x: float = 0, y: float = 0, width: float = 0, height: float = 0, radius: float = 0, points: list | None = None) -> dict`
- 别名：`add_board_outline`, `replace_board_outline`

#### `layout_clear_outline`

Remove the board outline.

- 签名：`layout_clear_outline() -> dict`
- 别名：`clear_board_outline`

#### `layout_list_layers`

List copper layers. 1 is top.

- 签名：`layout_list_layers() -> dict`
- 别名：`get_layer_list`

#### `layout_get_stackup`

Read the layer stackup in millimetres.

- 签名：`layout_get_stackup() -> dict`
- 别名：`get_stackup`

#### `layout_set_stackup`

Replace the stackup. Each layer has name, type, thickness_mm, and optional er.

- 签名：`layout_set_stackup(layers: list[dict]) -> dict`
- 别名：`set_stackup_layer`

#### `layout_add_text`

Add free text on the board.

- 签名：`layout_add_text(x: float, y: float, text: str, height: float = 1.5, layer: int = 1) -> dict`
- 别名：`add_board_text`

#### `layout_list_graphics`

List board drawings: outline, copper, keepouts, and lines.

- 签名：`layout_list_graphics() -> dict`
- 别名：`list_graphics`

#### `layout_add_mounting_hole`

Add a circular mounting-hole mark.

- 签名：`layout_add_mounting_hole(x: float, y: float, radius: float) -> dict`
- 别名：`add_mounting_hole`

#### `layout_live_layers`

List copper layers from live COM LayerName/LayerType when attached.

- 签名：`layout_live_layers() -> dict`
- 别名：`live_layer_list`

#### `layout_origin_grid`

Read or set layout origin and grid in millimetres via COM.

- 签名：`layout_origin_grid(origin: list[float] | None = None, grid: float | None = None) -> dict`

#### `layout_add_keepout`

Add a keepout polygon. points are [x, y] pairs in millimetres.

- 签名：`layout_add_keepout(points: list, layer: int = 0) -> dict`
- 别名：`add_keepout`

#### `layout_list_keepouts`

List keepout polygons from the ASCII LINES/KEEPOUT section.

- 签名：`layout_list_keepouts() -> dict`

#### `mgc_get_outline`

Read board outline from MGCPCB when available; otherwise ASCII BOARD lines.

- 签名：`mgc_get_outline() -> dict`

#### `mgc_set_outline`

Set board outline through MGCPCB PutBoardOutline when that application is reachable.

- 签名：`mgc_set_outline(points: list) -> dict`

#### `mgc_get_stackup`

Read physical stackup from MGCPCB when available; otherwise REMARK fallback.

- 签名：`mgc_get_stackup() -> dict`

### component（18）

#### `layout_list_components`

List PCB parts. query matches reference or part type.

- 签名：`layout_list_components(query: str | None = None) -> dict`
- 别名：`get_component_list`

#### `layout_get_component`

Read one PCB part, including pin positions.

- 签名：`layout_get_component(ref: str) -> dict`
- 别名：`get_component_properties`, `find_component`

#### `layout_get_pads`

Read pads for one part, or every pad on a net.

- 签名：`layout_get_pads(ref: str | None = None, net: str | None = None) -> dict`
- 别名：`get_component_pads`, `get_pads`, `get_net_pads`

#### `layout_place_component`

Place a part on the PCB. pins can override pad coordinates.

- 签名：`layout_place_component(ref: str, part_type: str, x: float, y: float, rotation: float = 0, mirrored: bool = False, pins: list[dict] | None = None) -> dict`
- 别名：`place_component`

#### `layout_move_component`

Move a PCB part. On a live PADS session this uses COM.

- 签名：`layout_move_component(ref: str, x: float, y: float) -> dict`
- 别名：`move_component`

#### `layout_batch_move`

Move several parts. Each item has ref, x, y, and optional rotation.

- 签名：`layout_batch_move(moves: list[dict]) -> dict`
- 别名：`batch_move_components`

#### `layout_rotate_component`

Set a PCB part rotation in degrees.

- 签名：`layout_rotate_component(ref: str, rotation: float) -> dict`
- 别名：`rotate_component`

#### `layout_flip_component`

Flip a part to the other side, or force bottom True or False.

- 签名：`layout_flip_component(ref: str, bottom: bool | None = None) -> dict`

#### `layout_delete_component`

Delete a PCB part and its connections.

- 签名：`layout_delete_component(ref: str) -> dict`
- 别名：`delete_component`

#### `layout_set_glued`

Lock or unlock a part.

- 签名：`layout_set_glued(ref: str, glued: bool) -> dict`

#### `layout_align`

Align parts. mode is left, top, or grid.

- 签名：`layout_align(refs: list[str], mode: str) -> dict`
- 别名：`align_components`

#### `layout_place_array`

Place a grid of parts named prefix1, prefix2, and so on.

- 签名：`layout_place_array(prefix: str, part_type: str, x: float, y: float, columns: int, rows: int, pitch_x: float, pitch_y: float) -> dict`
- 别名：`place_component_array`

#### `layout_ratsnest`

Estimate unrouted pin-to-pin lengths from current pad positions.

- 签名：`layout_ratsnest() -> dict`
- 别名：`get_ratsnest`, `estimate_airwire_lengths`

#### `layout_check_placement`

Flag parts that sit on each other or outside the board outline.

- 签名：`layout_check_placement() -> dict`
- 别名：`check_courtyard_overlaps`, `check_placement_clearance`

#### `layout_live_components`

List PCB parts from live COM when attached, otherwise from the ASCII cache.

- 签名：`layout_live_components() -> dict`
- 别名：`live_component_list`

#### `layout_live_pins`

List pins from live COM when attached. Optional ref limits to one part.

- 签名：`layout_live_pins(ref: str | None = None) -> dict`

#### `layout_set_orientation`

Set part orientation in degrees. Uses COM Orientation when attached.

- 签名：`layout_set_orientation(ref: str, rotation: float) -> dict`

#### `layout_set_glued_live`

Lock or unlock a part. Uses COM Glued when attached.

- 签名：`layout_set_glued_live(ref: str, glued: bool) -> dict`

### routing（21）

#### `layout_list_nets`

List PCB nets with pin counts and routed segment counts.

- 签名：`layout_list_nets() -> dict`
- 别名：`get_nets_list`

#### `layout_get_net`

Read one PCB net, including track points.

- 签名：`layout_get_net(name: str) -> dict`

#### `layout_region`

List parts, tracks, and vias inside a rectangle.

- 签名：`layout_region(x1: float, y1: float, x2: float, y2: float) -> dict`

#### `layout_add_net`

Create an empty PCB net.

- 签名：`layout_add_net(name: str) -> dict`
- 别名：`add_net`

#### `layout_route`

Route a connection along path. Each point is [x, y] or [x, y, layer]. Layer may be top or bottom. Pad centres are added. A layer change inserts a via.

- 签名：`layout_route(net: str, pin_a: str, pin_b: str, path: list, width: float | None = None, via: str = STANDARDVIA) -> dict`
- 别名：`route_trace`, `route_pad_to_pad`

#### `layout_route_diff_pair`

Route two nets. positive and negative each have net, from, to, path, and optional width.

- 签名：`layout_route_diff_pair(pair: str, positive: dict, negative: dict) -> dict`
- 别名：`route_differential_pair`

#### `layout_unroute`

Remove copper from a net, or from one pin pair.

- 签名：`layout_unroute(net: str | None = None, pin_a: str | None = None, pin_b: str | None = None) -> dict`
- 别名：`delete_trace`

#### `layout_query_traces`

List track segments, optionally filtered by net or layer.

- 签名：`layout_query_traces(net: str | None = None, layer: int | None = None) -> dict`
- 别名：`query_traces`

#### `layout_summarize_vias`

Count vias and list their positions.

- 签名：`layout_summarize_vias() -> dict`
- 别名：`summarize_vias`

#### `layout_add_pour`

Add a copper pour polygon on a net. points are [x, y] pairs in millimetres.

- 签名：`layout_add_pour(net: str, points: list, layer: int = 1) -> dict`
- 别名：`add_copper_pour`, `add_zone`

#### `layout_query_pours`

List copper pours.

- 签名：`layout_query_pours() -> dict`
- 别名：`query_zones`

#### `layout_live_nets`

List PCB nets from live COM when attached, otherwise from the ASCII cache.

- 签名：`layout_live_nets() -> dict`
- 别名：`live_nets_list`

#### `layout_live_traces`

List route segments from live COM RouteSegments when attached.

- 签名：`layout_live_traces(net: str | None = None) -> dict`

#### `layout_live_vias`

List vias from live COM when attached, otherwise from the ASCII cache.

- 签名：`layout_live_vias() -> dict`

#### `layout_edit_pour`

Edit a copper pour by name. Optional new points, net, or layer.

- 签名：`layout_edit_pour(name: str, points: list | None = None, net: str | None = None, layer: int | None = None) -> dict`

#### `layout_delete_pour`

Delete a copper pour by name from the ASCII LINES/COPPER section.

- 签名：`layout_delete_pour(name: str) -> dict`

#### `router_autoroute`

Menu-equivalent BlazeRouter autoroute (Router.Run / Route). Use dry_run to list pending connections.

- 签名：`router_autoroute(nets: list[str] | None = None, dry_run: bool = False) -> dict`

#### `router_unroute`

Unroute copper in the active BlazeRouter document (Document.Unroute).

- 签名：`router_unroute() -> dict`

#### `router_list_strategies`

List the active BlazeRouter strategy and its passes.

- 签名：`router_list_strategies() -> dict`

#### `router_set_strategy`

Select a BlazeRouter strategy by name (ActiveStrategy / Preference / ModelessCmd).

- 签名：`router_set_strategy(name: str) -> dict`

#### `layout_autoroute`

Geometric multi-net autoroute into ASCII *ROUTE* without a Router license (grid A*). Prefer router_autoroute when BlazeRouter is available.

- 签名：`layout_autoroute(nets: list[str] | None = None, width: float | None = None, clearance: float | None = None, layers: list[str] | None = None, via: str = STANDARDVIA, grid: float | None = None, dry_run: bool = False) -> dict`
- 别名：`autoroute`, `auto_route`

### drc（8）

#### `layout_get_rules`

Read clearance and width rules in millimetres.

- 签名：`layout_get_rules() -> dict`
- 别名：`get_design_rules`

#### `layout_set_rules`

Set rules in millimetres. Keys are PADS names such as TRACK_TO_TRACK and REC_TRACK_WIDTH.

- 签名：`layout_set_rules(rules: dict) -> dict`
- 别名：`set_design_rules`

#### `layout_assign_net_class`

Record which net class a net belongs to.

- 签名：`layout_assign_net_class(net: str, net_class: str) -> dict`
- 别名：`assign_net_to_class`, `create_netclass`

#### `layout_check`

Check track clearance and minimum width from the ASCII geometry. This does not use PADS Router.

- 签名：`layout_check(net: str | None = None) -> dict`
- 别名：`run_drc`, `get_drc_violations`, `check_clearance`

#### `layout_impedance`

Suggest a microstrip width for a target impedance using the stackup.

- 签名：`layout_impedance(z_ohm: float, height_mm: float | None = None, er: float | None = None, copper_mm: float | None = None) -> dict`

#### `layout_set_net_rules`

Attach per-net clearance/width hints in the MISC section.

- 签名：`layout_set_net_rules(net: str, rules: dict) -> dict`

#### `router_run_drc`

Run BlazeRouter Checker DRC (Checker.Run=True) and return Errors. Falls back to layout_check guidance when unavailable.

- 签名：`router_run_drc() -> dict`

#### `router_get_errors`

Read BlazeRouter Document.Errors without starting a new check.

- 签名：`router_get_errors() -> dict`

### export（11）

#### `export_bom`

Bill of materials from the PCB parts. variant skips parts marked DNP for that name.

- 签名：`export_bom(variant: str | None = None) -> dict`
- 别名：`export_bom`

#### `export_netlist`

Export the PCB netlist.

- 签名：`export_netlist() -> dict`
- 别名：`export_netlist`

#### `export_pos`

Pick-and-place positions in millimetres.

- 签名：`export_pos() -> dict`
- 别名：`export_position_file`, `export_pos`

#### `export_ascii`

Export Logic or Layout ASCII. kind is layout or logic.

- 签名：`export_ascii(kind: str = layout) -> dict`

#### `export_gerber`

Ask PADS CAM for Gerbers. Unsupported when this process is not attached to PADS.

- 签名：`export_gerber(path: str | None = None) -> dict`
- 别名：`export_gerber`, `export_gerbers`

#### `export_drill`

Ask PADS CAM for a drill file.

- 签名：`export_drill(path: str | None = None) -> dict`
- 别名：`export_drill`

#### `export_pdf`

Ask PADS CAM for a PDF plot.

- 签名：`export_pdf(path: str | None = None) -> dict`
- 别名：`export_pdf`, `export_pcb_pdf`

#### `export_dxf`

Ask PADS CAM for a DXF plot.

- 签名：`export_dxf(path: str | None = None) -> dict`
- 别名：`export_pcb_dxf`

#### `layout_export_netlist_com`

Export a native PADS netlist file with Document.ExportNetList.

- 签名：`layout_export_netlist_com(path: str) -> dict`

#### `layout_export_rules_com`

Export native design rules with Document.ExportRules.

- 签名：`layout_export_rules_com(path: str) -> dict`

#### `export_ascii_sections`

Export Layout ASCII with an optional PPcbASCIISections mask (-1 = all).

- 签名：`export_ascii_sections(path: str, sections: int = -1) -> dict`

### library（5）

#### `list_part_types`

List part types used on the board and part types in the JSON library.

- 签名：`list_part_types() -> dict`
- 别名：`list_libraries`

#### `get_part_type`

Read a part type from the JSON library.

- 签名：`get_part_type(name: str) -> dict`

#### `list_decals`

List footprint decals in the JSON library.

- 签名：`list_decals() -> dict`
- 别名：`list_libraries`

#### `get_decal`

Read a decal from the JSON library.

- 签名：`get_decal(name: str) -> dict`

#### `pads_list_libraries`

List PADS library items from the live Application, or JSON part types offline.

- 签名：`pads_list_libraries(name: str = ) -> dict`
- 别名：`list_pads_libraries`

### symbol_library（2）

#### `list_symbols`

List schematic symbol names from the design and the JSON library.

- 签名：`list_symbols() -> dict`
- 别名：`list_symbol_libraries`

#### `create_symbol`

Save a schematic symbol description. pins are {name, x, y}.

- 签名：`create_symbol(name: str, pins: list[dict]) -> dict`

### footprint（4）

#### `create_decal`

Save a decal description. pads are {name, x, y, radius} in millimetres relative to the origin.

- 签名：`create_decal(name: str, pads: list[dict], body: dict | None = None) -> dict`

#### `layout_list_part_decals`

List PARTDECAL names and pad heuristics parsed from the Layout ASCII.

- 签名：`layout_list_part_decals() -> dict`

#### `layout_get_padstack`

Read pad coordinates for one PARTDECAL name from the Layout ASCII.

- 签名：`layout_get_padstack(name: str) -> dict`
- 别名：`get_padstack`

#### `layout_apply_decal_pins`

Copy PARTDECAL pads onto parts that have no pin geometry yet.

- 签名：`layout_apply_decal_pins() -> dict`

### variants（2）

#### `set_variant_dnp`

Mark a part do-not-place for a named assembly variant. kind is layout or logic.

- 签名：`set_variant_dnp(ref: str, variant: str, dnp: bool = True, kind: str = layout) -> dict`

#### `export_variant_bom`

BOM with that variant's DNP parts removed.

- 签名：`export_variant_bom(variant: str) -> dict`

### validation（4）

#### `validate_layout`

Check reference designators and that each net is a pin tree.

- 签名：`validate_layout() -> dict`

#### `validate_logic`

Check schematic reference designators and net pins.

- 签名：`validate_logic() -> dict`

#### `layout_integrity`

Run PADS Layout IntegrityTest and return Errors when COM is attached.

- 签名：`layout_integrity() -> dict`
- 别名：`integrity_test`

#### `layout_check_ascii`

Validate an ASCII file with Document.CheckASCII before import.

- 签名：`layout_check_ascii(path: str, ignore_net: str = ) -> dict`
