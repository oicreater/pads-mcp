# PADS MCP 工具一览（中文）

共 **142** 个工具。坐标单位为**毫米**，Y 向上。

英文版见 [TOOLS.md](TOOLS.md)。对话里可先调用 `search_tools` / `list_tool_categories` / `get_category_tools`。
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

列出 PADS MCP 的工具分类及各类工具数量。

- 签名：`list_tool_categories() -> dict`

#### `get_category_tools`

列出某一分类下的全部工具。

- 签名：`get_category_tools(category: str) -> dict`

#### `search_tools`

按 PADS 工具名、KiCad 别名或说明文字搜索工具。

- 签名：`search_tools(query: str) -> dict`
- 别名：`search`

#### `list_toolboxes`

列出命名工具箱，便于客户端不必一次加载全部工具。

- 签名：`list_toolboxes() -> dict`

#### `activate_toolbox`

返回某个工具箱中的工具列表；其余工具仍可直接调用。

- 签名：`activate_toolbox(name: str) -> dict`

### session（8）

#### `pads_status`

报告 PADS Logic / Layout 是否可达，以及当前打开的文档。

- 签名：`pads_status() -> dict`

#### `pads_reload_layout`

把当前 PADS Layout 设计重新读入服务器缓存。

- 签名：`pads_reload_layout() -> dict`

#### `pads_reload_logic`

把当前 PADS Logic 设计重新读入服务器缓存。

- 签名：`pads_reload_logic() -> dict`

#### `pads_screenshot`

截取 Windows 屏幕。可选 region 为像素：左、上、右、下。

- 签名：`pads_screenshot(region: list[float] | None = None) -> dict`
- 别名：`get_board_2d_view`

#### `pads_dialogs`

列出桌面上与 PADS 相关的可见对话框。

- 签名：`pads_dialogs() -> dict`

#### `pads_click_dialog`

向标题包含 title 的可见对话框发送回车。

- 签名：`pads_click_dialog(title: str, button: str = OK) -> dict`

#### `layout_select`

在活动 PADS Layout 中用 SelectObjects 选择或取消选择对象。

- 签名：`layout_select(object_type: int = 9999, value: str = , select: bool = True) -> dict`
- 别名：`select_objects`

#### `router_status`

附着 PADS Router（BlazeRouter）：版本、许可证探测、活动文档与策略。

- 签名：`router_status() -> dict`

### project（19）

#### `create_project`

创建空白的 Logic ASCII 与 Layout ASCII 文件。

- 签名：`create_project(directory: str, name: str) -> dict`
- 别名：`create_project`

#### `logic_open`

打开 PADS Logic ASCII/原理图导出的副本；不修改源文件。

- 签名：`logic_open(path: str) -> dict`
- 别名：`open_project`

#### `logic_save`

保存 Logic 设计。

- 签名：`logic_save(path: str | None = None) -> dict`

#### `logic_save_as`

将 Logic 设计另存到新路径。

- 签名：`logic_save_as(path: str) -> dict`
- 别名：`save_as`

#### `logic_export`

以 ASCII 文本返回 Logic 设计。

- 签名：`logic_export() -> dict`

#### `logic_undo`

从服务器最近一次备份恢复 Logic 设计。

- 签名：`logic_undo() -> dict`

#### `logic_status`

汇总服务器缓存中的 Logic 设计。

- 签名：`logic_status() -> dict`

#### `logic_is_dirty`

报告 Logic 缓存是否有未保存的服务器侧编辑。

- 签名：`logic_is_dirty() -> dict`
- 别名：`is_dirty`

#### `layout_open`

在会话中打开 PADS Layout ASCII 或板图导出。

- 签名：`layout_open(path: str) -> dict`
- 别名：`open_board`

#### `layout_save`

保存 Layout 设计。

- 签名：`layout_save(path: str | None = None) -> dict`
- 别名：`save_board`

#### `layout_save_as`

将 Layout 设计另存到新路径。

- 签名：`layout_save_as(path: str) -> dict`

#### `layout_export`

以 ASCII 文本返回 Layout 设计。

- 签名：`layout_export() -> dict`

#### `layout_undo`

从服务器最近一次备份恢复 Layout 设计。

- 签名：`layout_undo() -> dict`

#### `layout_status`

汇总服务器缓存中的 Layout 设计。

- 签名：`layout_status() -> dict`

#### `layout_is_dirty`

报告 Layout 缓存是否有未保存的服务器侧编辑。

- 签名：`layout_is_dirty() -> dict`

#### `layout_import_netlist`

用 ImportNetList 把网表导入活动 Layout。

- 签名：`layout_import_netlist(path: str) -> dict`
- 别名：`import_netlist`

#### `layout_eco_export`

用 ExportECOFile 导出 ECO。

- 签名：`layout_eco_export(path: str) -> dict`

#### `layout_eco_import`

用 ImportECOFile 导入 ECO。

- 签名：`layout_eco_import(path: str) -> dict`

#### `router_open`

在 PADS Router 中打开 `.pcb`（OpenDocument / OpenDocumentNoLock）。

- 签名：`router_open(path: str, no_lock: bool = False) -> dict`

### schematic（14）

#### `logic_list_parts`

列出原理图器件，可按图纸过滤。

- 签名：`logic_list_parts(sheet: str | None = None) -> dict`

#### `logic_get_part`

读取单个原理图器件。

-
#### `logic_live_parts`

从 PowerLogic COM 读取原生原理图门级坐标（Gate.PositionX/Y，毫米）。无 COM 时回退 ASCII 缓存。

- 签名：`logic_live_parts(sheet: str | None = None) -> dict`
- 别名：`live_logic_components`

#### `logic_live_pins`

从 PowerLogic COM 读取原理图管脚坐标。可选 ref 过滤单个器件。

- 签名：`logic_live_pins(ref: str | None = None) -> dict`

 签名：`logic_get_part(ref: str) -> dict`

#### `logic_list_nets`

列出原理图网络及其管脚。

- 签名：`logic_list_nets() -> dict`
- 别名：`get_nets_list`

#### `logic_get_net`

读取单个原理图网络。

- 签名：`logic_get_net(name: str) -> dict`

#### `logic_place_part`

在原理图上放置库器件。坐标单位为毫米。

- 签名：`logic_place_part(ref: str, part_type: str, x: float, y: float, rotation: float = 0, sheet: str = 1, pins: list[str] | None = None) -> dict`
- 别名：`add_schematic_component`

#### `logic_move_part`

移动原理图器件。

- 签名：`logic_move_part(ref: str, x: float, y: float) -> dict`

#### `logic_rotate_part`

设置原理图器件旋转角（度）。

- 签名：`logic_rotate_part(ref: str, rotation: float) -> dict`

#### `logic_delete_part`

删除原理图器件，并从网络中移除。

- 签名：`logic_delete_part(ref: str) -> dict`
- 别名：`delete_schematic_component`

#### `logic_set_attribute`

设置原理图器件属性，如 Value、MPN。

- 签名：`logic_set_attribute(ref: str, name: str, value: str) -> dict`
- 别名：`edit_schematic_component`

#### `logic_set_refdes`

重命名原理图位号。

- 签名：`logic_set_refdes(ref: str, new_ref: str) -> dict`

#### `logic_wire`

编辑原理图网络。action 为 connect、power、label 或 disconnect。

- 签名：`logic_wire(action: str, net: str, pins: list[str] | None = None, pin: str | None = None) -> dict`

#### `logic_draw`

在一次事务中放置多个器件和网络。

- 签名：`logic_draw(parts: list[dict], nets: list[dict]) -> dict`

### schematic_hierarchy（5）

#### `logic_list_sheets`

列出原理图图纸。

- 签名：`logic_list_sheets() -> dict`

#### `logic_add_sheet`

新增一张原理图图纸。

- 签名：`logic_add_sheet(sheet_id: str, name: str) -> dict`

#### `logic_set_active_sheet`

按名称或 id 激活 PowerLogic 图纸（需 COM）。

- 签名：`logic_set_active_sheet(sheet: str) -> dict`

#### `logic_delete_sheet`

按 id 删除原理图图纸。

- 签名：`logic_delete_sheet(sheet_id: str) -> dict`

#### `logic_rename_sheet`

重命名原理图图纸。

- 签名：`logic_rename_sheet(sheet_id: str, name: str) -> dict`

### board（16）

#### `layout_get_info`

板卡摘要、范围、规则与叠层。坐标为毫米。

- 签名：`layout_get_info() -> dict`
- 别名：`get_board_info`

#### `layout_set_outline`

设置板框。shape 为 rectangle、circle 或 polygon。

- 签名：`layout_set_outline(shape: str, x: float = 0, y: float = 0, width: float = 0, height: float = 0, radius: float = 0, points: list | None = None) -> dict`
- 别名：`add_board_outline`, `replace_board_outline`

#### `layout_clear_outline`

清除板框。

- 签名：`layout_clear_outline() -> dict`
- 别名：`clear_board_outline`

#### `layout_list_layers`

列出铜层。1 为顶层。

- 签名：`layout_list_layers() -> dict`
- 别名：`get_layer_list`

#### `layout_get_stackup`

读取叠层（厚度单位毫米）。

- 签名：`layout_get_stackup() -> dict`
- 别名：`get_stackup`

#### `layout_set_stackup`

替换叠层。每层含 name、type、thickness_mm，可选 er。

- 签名：`layout_set_stackup(layers: list[dict]) -> dict`
- 别名：`set_stackup_layer`

#### `layout_add_text`

在板上添加自由文本。

- 签名：`layout_add_text(x: float, y: float, text: str, height: float = 1.5, layer: int = 1) -> dict`
- 别名：`add_board_text`

#### `layout_list_graphics`

列出板图绘制：板框、铜皮、禁布区、线段等。

- 签名：`layout_list_graphics() -> dict`
- 别名：`list_graphics`

#### `layout_add_mounting_hole`

添加圆形安装孔标记。

- 签名：`layout_add_mounting_hole(x: float, y: float, radius: float) -> dict`
- 别名：`add_mounting_hole`

#### `layout_live_layers`

从 COM 的 LayerName/LayerType 列出铜层。

- 签名：`layout_live_layers() -> dict`
- 别名：`live_layer_list`

#### `layout_origin_grid`

通过 COM 读取或设置原点与网格（毫米）。

- 签名：`layout_origin_grid(origin: list[float] | None = None, grid: float | None = None) -> dict`

#### `layout_add_keepout`

添加禁布区多边形。points 为毫米 [x,y]。

- 签名：`layout_add_keepout(points: list, layer: int = 0) -> dict`
- 别名：`add_keepout`

#### `layout_list_keepouts`

列出 ASCII LINES/KEEPOUT 中的禁布区。

- 签名：`layout_list_keepouts() -> dict`

#### `mgc_get_outline`

从 MGCPCB 读取板框；否则回退 ASCII BOARD。

- 签名：`mgc_get_outline() -> dict`

#### `mgc_set_outline`

通过 MGCPCB PutBoardOutline 设置板框（若可达）。

- 签名：`mgc_set_outline(points: list) -> dict`

#### `mgc_get_stackup`

从 MGCPCB 读取物理叠层；否则 REMARK 回退。

- 签名：`mgc_get_stackup() -> dict`

### component（18）

#### `layout_list_components`

列出 PCB 器件。query 匹配位号或器件类型。

- 签名：`layout_list_components(query: str | None = None) -> dict`
- 别名：`get_component_list`

#### `layout_get_component`

读取单个 PCB 器件（含管脚坐标）。

- 签名：`layout_get_component(ref: str) -> dict`
- 别名：`get_component_properties`, `find_component`

#### `layout_get_pads`

读取某器件的焊盘，或某网络上的全部焊盘。

- 签名：`layout_get_pads(ref: str | None = None, net: str | None = None) -> dict`
- 别名：`get_component_pads`, `get_pads`, `get_net_pads`

#### `layout_place_component`

在 PCB 上放置器件。可用 pins 覆盖焊盘坐标。

- 签名：`layout_place_component(ref: str, part_type: str, x: float, y: float, rotation: float = 0, mirrored: bool = False, pins: list[dict] | None = None) -> dict`
- 别名：`place_component`

#### `layout_move_component`

移动 PCB 器件。在真实 PADS 会话中走 COM。

- 签名：`layout_move_component(ref: str, x: float, y: float) -> dict`
- 别名：`move_component`

#### `layout_batch_move`

批量移动器件。每项含 ref、x、y，可选 rotation。

- 签名：`layout_batch_move(moves: list[dict]) -> dict`
- 别名：`batch_move_components`

#### `layout_rotate_component`

设置 PCB 器件旋转角（度）。

- 签名：`layout_rotate_component(ref: str, rotation: float) -> dict`
- 别名：`rotate_component`

#### `layout_flip_component`

翻到另一面，或强制 bottom 为 True/False。

- 签名：`layout_flip_component(ref: str, bottom: bool | None = None) -> dict`

#### `layout_delete_component`

删除 PCB 器件及其连接。

- 签名：`layout_delete_component(ref: str) -> dict`
- 别名：`delete_component`

#### `layout_set_glued`

锁定或解锁器件。

- 签名：`layout_set_glued(ref: str, glued: bool) -> dict`

#### `layout_align`

对齐器件。mode 为 left、top 或 grid。

- 签名：`layout_align(refs: list[str], mode: str) -> dict`
- 别名：`align_components`

#### `layout_place_array`

按网格放置器件，位号为 prefix1、prefix2…

- 签名：`layout_place_array(prefix: str, part_type: str, x: float, y: float, columns: int, rows: int, pitch_x: float, pitch_y: float) -> dict`
- 别名：`place_component_array`

#### `layout_ratsnest`

按当前焊盘位置估算未布线管脚对长度。

- 签名：`layout_ratsnest() -> dict`
- 别名：`get_ratsnest`, `estimate_airwire_lengths`

#### `layout_check_placement`

标出互相重叠或超出板框的器件。

- 签名：`layout_check_placement() -> dict`
- 别名：`check_courtyard_overlaps`, `check_placement_clearance`

#### `layout_live_components`

从活动 COM 列出 PCB 器件；无 COM 时回退 ASCII 缓存。

- 签名：`layout_live_components() -> dict`
- 别名：`live_component_list`

#### `layout_live_pins`

从活动 COM 列出管脚；可用 ref 限制单个器件。

- 签名：`layout_live_pins(ref: str | None = None) -> dict`

#### `layout_set_orientation`

设置器件角度（度）。附着时走 COM Orientation。

- 签名：`layout_set_orientation(ref: str, rotation: float) -> dict`

#### `layout_set_glued_live`

锁定或解锁器件。附着时走 COM Glued。

- 签名：`layout_set_glued_live(ref: str, glued: bool) -> dict`

### routing（21）

#### `layout_list_nets`

列出 PCB 网络及管脚数、已布线段数。

- 签名：`layout_list_nets() -> dict`
- 别名：`get_nets_list`

#### `layout_get_net`

读取单个 PCB 网络（含走线点）。

- 签名：`layout_get_net(name: str) -> dict`

#### `layout_region`

列出矩形区域内的器件、走线与过孔。

- 签名：`layout_region(x1: float, y1: float, x2: float, y2: float) -> dict`

#### `layout_add_net`

创建空的 PCB 网络。

- 签名：`layout_add_net(name: str) -> dict`
- 别名：`add_net`

#### `layout_route`

沿 path 布线。每点为 [x,y] 或 [x,y,layer]；layer 可为 top/bottom。会补上焊盘中心；换层时插入过孔。

- 签名：`layout_route(net: str, pin_a: str, pin_b: str, path: list, width: float | None = None, via: str = STANDARDVIA) -> dict`
- 别名：`route_trace`, `route_pad_to_pad`

#### `layout_route_diff_pair`

布差分对。positive/negative 各含 net、from、to、path，可选 width。

- 签名：`layout_route_diff_pair(pair: str, positive: dict, negative: dict) -> dict`
- 别名：`route_differential_pair`

#### `layout_unroute`

拆除某网络的铜，或拆除一对管脚之间的铜。

- 签名：`layout_unroute(net: str | None = None, pin_a: str | None = None, pin_b: str | None = None) -> dict`
- 别名：`delete_trace`

#### `layout_query_traces`

列出走线段，可按网络或层过滤。

- 签名：`layout_query_traces(net: str | None = None, layer: int | None = None) -> dict`
- 别名：`query_traces`

#### `layout_summarize_vias`

统计过孔并列出位置。

- 签名：`layout_summarize_vias() -> dict`
- 别名：`summarize_vias`

#### `layout_add_pour`

在某网络上添加铜皮多边形。points 为毫米 [x,y] 对。

- 签名：`layout_add_pour(net: str, points: list, layer: int = 1) -> dict`
- 别名：`add_copper_pour`, `add_zone`

#### `layout_query_pours`

列出铜皮。

- 签名：`layout_query_pours() -> dict`
- 别名：`query_zones`

#### `layout_live_nets`

从活动 COM 列出 PCB 网络；无 COM 时回退 ASCII。

- 签名：`layout_live_nets() -> dict`
- 别名：`live_nets_list`

#### `layout_live_traces`

从 COM RouteSegments 列出走线段。

- 签名：`layout_live_traces(net: str | None = None) -> dict`

#### `layout_live_vias`

从 COM 列出过孔；无 COM 时回退 ASCII。

- 签名：`layout_live_vias() -> dict`

#### `layout_edit_pour`

按名称编辑铜皮；可选新点、网络或层。

- 签名：`layout_edit_pour(name: str, points: list | None = None, net: str | None = None, layer: int | None = None) -> dict`

#### `layout_delete_pour`

按名称删除铜皮。

- 签名：`layout_delete_pour(name: str) -> dict`

#### `router_autoroute`

菜单等价的 BlazeRouter 自动布线（Router.Run / Route）。dry_run 只列待布连接。

- 签名：`router_autoroute(nets: list[str] | None = None, dry_run: bool = False) -> dict`

#### `router_unroute`

对活动 BlazeRouter 文档执行 Document.Unroute。

- 签名：`router_unroute() -> dict`

#### `router_list_strategies`

列出活动策略及其 Passes。

- 签名：`router_list_strategies() -> dict`

#### `router_set_strategy`

按名称选择 BlazeRouter 策略（ActiveStrategy / Preference / ModelessCmd）。

- 签名：`router_set_strategy(name: str) -> dict`

#### `layout_autoroute`

无 Router 许可时的几何多网络自动布线：网格 A* 写入 ASCII *ROUTE*，再可 layout_check。

- 签名：`layout_autoroute(nets: list[str] | None = None, width: float | None = None, clearance: float | None = None, layers: list[str] | None = None, via: str = STANDARDVIA, grid: float | None = None, dry_run: bool = False) -> dict`
- 别名：`autoroute`, `auto_route`

### drc（8）

#### `layout_get_rules`

读取间距与线宽规则（毫米）。

- 签名：`layout_get_rules() -> dict`
- 别名：`get_design_rules`

#### `layout_set_rules`

设置规则（毫米）。键为 PADS 名，如 TRACK_TO_TRACK、REC_TRACK_WIDTH。

- 签名：`layout_set_rules(rules: dict) -> dict`
- 别名：`set_design_rules`

#### `layout_assign_net_class`

记录网络所属的网络类。

- 签名：`layout_assign_net_class(net: str, net_class: str) -> dict`
- 别名：`assign_net_to_class`, `create_netclass`

#### `layout_check`

按 ASCII 几何检查走线间距与最小线宽；不调用 PADS Router。

- 签名：`layout_check(net: str | None = None) -> dict`
- 别名：`run_drc`, `get_drc_violations`, `check_clearance`

#### `layout_impedance`

按叠层为目标阻抗建议微带线宽。

- 签名：`layout_impedance(z_ohm: float, height_mm: float | None = None, er: float | None = None, copper_mm: float | None = None) -> dict`

#### `layout_set_net_rules`

在 MISC 中附加按网络的间距/线宽提示。

- 签名：`layout_set_net_rules(net: str, rules: dict) -> dict`

#### `router_run_drc`

运行 BlazeRouter Checker DRC（Checker.Run），返回 Errors；不可用时提示 layout_check。

- 签名：`router_run_drc() -> dict`

#### `router_get_errors`

只读读取 BlazeRouter Document.Errors，不重新跑检查。

- 签名：`router_get_errors() -> dict`

### export（11）

#### `export_bom`

从 PCB 器件生成 BOM。variant 会跳过该装配变体中标为 DNP 的器件。

- 签名：`export_bom(variant: str | None = None) -> dict`
- 别名：`export_bom`

#### `export_netlist`

导出 PCB 网表。

- 签名：`export_netlist() -> dict`
- 别名：`export_netlist`

#### `export_pos`

贴片坐标（毫米）。

- 签名：`export_pos() -> dict`
- 别名：`export_position_file`, `export_pos`

#### `export_ascii`

导出 Logic 或 Layout ASCII。kind 为 layout 或 logic。

- 签名：`export_ascii(kind: str = layout) -> dict`

#### `export_gerber`

请求 PADS CAM 导出 Gerber。未附着到 PADS 时可能 unsupported。

- 签名：`export_gerber(path: str | None = None) -> dict`
- 别名：`export_gerber`, `export_gerbers`

#### `export_drill`

请求 PADS CAM 导出钻孔文件。

- 签名：`export_drill(path: str | None = None) -> dict`
- 别名：`export_drill`

#### `export_pdf`

请求 PADS CAM 导出 PDF。

- 签名：`export_pdf(path: str | None = None) -> dict`
- 别名：`export_pdf`, `export_pcb_pdf`

#### `export_dxf`

请求 PADS CAM 导出 DXF。

- 签名：`export_dxf(path: str | None = None) -> dict`
- 别名：`export_pcb_dxf`

#### `layout_export_netlist_com`

用 Document.ExportNetList 导出原生网表文件。

- 签名：`layout_export_netlist_com(path: str) -> dict`

#### `layout_export_rules_com`

用 Document.ExportRules 导出原生规则文件。

- 签名：`layout_export_rules_com(path: str) -> dict`

#### `export_ascii_sections`

按可选 PPcbASCIISections 掩码导出 Layout ASCII（-1 为全部）。

- 签名：`export_ascii_sections(path: str, sections: int = -1) -> dict`

### library（5）

#### `list_part_types`

列出板上已用器件类型及 JSON 库中的器件类型。

- 签名：`list_part_types() -> dict`
- 别名：`list_libraries`

#### `get_part_type`

从 JSON 库读取器件类型。

- 签名：`get_part_type(name: str) -> dict`

#### `list_decals`

列出 JSON 库中的封装（decal）。

- 签名：`list_decals() -> dict`
- 别名：`list_libraries`

#### `get_decal`

从 JSON 库读取封装。

- 签名：`get_decal(name: str) -> dict`

#### `pads_list_libraries`

列出 PADS 库项；离线时回退 JSON 器件类型。

- 签名：`pads_list_libraries(name: str = ) -> dict`
- 别名：`list_pads_libraries`

### symbol_library（2）

#### `list_symbols`

列出设计与 JSON 库中的原理图符号名。

- 签名：`list_symbols() -> dict`
- 别名：`list_symbol_libraries`

#### `create_symbol`

保存原理图符号描述。pins 为 {name, x, y}。

- 签名：`create_symbol(name: str, pins: list[dict]) -> dict`

### footprint（4）

#### `create_decal`

保存封装描述。pads 为相对原点的 {name, x, y, radius}（毫米）。

- 签名：`create_decal(name: str, pads: list[dict], body: dict | None = None) -> dict`

#### `layout_list_part_decals`

列出 ASCII PARTDECAL 名称及焊盘启发式结果。

- 签名：`layout_list_part_decals() -> dict`

#### `layout_get_padstack`

读取某个 PARTDECAL 的焊盘坐标。

- 签名：`layout_get_padstack(name: str) -> dict`
- 别名：`get_padstack`

#### `layout_apply_decal_pins`

把 PARTDECAL 焊盘复制到尚无管脚几何的器件上。

- 签名：`layout_apply_decal_pins() -> dict`

### variants（2）

#### `set_variant_dnp`

为命名装配变体将器件标为不贴（DNP）。kind 为 layout 或 logic。

- 签名：`set_variant_dnp(ref: str, variant: str, dnp: bool = True, kind: str = layout) -> dict`

#### `export_variant_bom`

导出去掉该变体 DNP 器件后的 BOM。

- 签名：`export_variant_bom(variant: str) -> dict`

### validation（4）

#### `validate_layout`

检查 Layout 位号，以及每个网络是否为管脚树。

- 签名：`validate_layout() -> dict`

#### `validate_logic`

检查原理图位号与网络管脚。

- 签名：`validate_logic() -> dict`

#### `layout_integrity`

运行 IntegrityTest 并返回 Errors（需 COM）。

- 签名：`layout_integrity() -> dict`
- 别名：`integrity_test`

#### `layout_check_ascii`

用 CheckASCII 在导入前检查 ASCII 文件。

- 签名：`layout_check_ascii(path: str, ignore_net: str = ) -> dict`
