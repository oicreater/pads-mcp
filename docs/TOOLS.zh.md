# PADS MCP 工具一览（中文）

共 **98** 个工具。坐标单位为**毫米**，Y 向上。

英文版见 [TOOLS.md](TOOLS.md)。对话里可先调用 `search_tools` / `list_tool_categories` / `get_category_tools`。
`search_tools` 也认 KiCad 别名（例如 `route_trace` → `layout_route`）。

## 分类汇总

| 分类 | 英文键 | 数量 |
| --- | --- | ---: |
| 发现 | `discovery` | 5 |
| 会话 | `session` | 6 |
| 工程 | `project` | 15 |
| 原理图 | `schematic` | 12 |
| 原理图层次 | `schematic_hierarchy` | 2 |
| 板框与层 | `board` | 9 |
| 器件 | `component` | 14 |
| 布线 | `routing` | 11 |
| 规则与检查 | `drc` | 5 |
| 导出 | `export` | 8 |
| 器件库 | `library` | 4 |
| 符号库 | `symbol_library` | 2 |
| 封装 | `footprint` | 1 |
| 装配变体 | `variants` | 2 |
| 校验 | `validation` | 2 |

## 工具箱（Toolbox）

用 `list_toolboxes` / `activate_toolbox` 切换常用子集：

- **常用**（`essential`）：`pads_status`, `logic_status`, `layout_status`, `logic_list_parts`, `layout_list_components`, `layout_list_nets`, `layout_route`, `layout_check`, `logic_draw`, `layout_save`, `logic_save`
- **原理图**（`schematic`）：`logic_open`, `logic_list_parts`, `logic_get_part`, `logic_list_nets`, `logic_place_part`, `logic_wire`, `logic_draw`, `logic_list_sheets`
- **布局**（`layout`）：`layout_open`, `layout_get_info`, `layout_set_outline`, `layout_list_components`, `layout_move_component`, `layout_place_component`, `layout_get_pads`
- **布线**（`routing`）：`layout_list_nets`, `layout_get_net`, `layout_region`, `layout_route`, `layout_route_diff_pair`, `layout_unroute`, `layout_check`
- **库**（`library`）：`list_part_types`, `get_part_type`, `list_decals`, `list_symbols`, `create_symbol`, `create_decal`
- **导出**（`export`）：`export_ascii`, `export_netlist`, `export_bom`, `export_pos`, `export_gerber`, `export_drill`, `export_pdf`, `export_dxf`

## 工具明细

### 发现（`discovery`，5）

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

### 会话（`session`，6）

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

### 工程（`project`，15）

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

### 原理图（`schematic`，12）

#### `logic_list_parts`

列出原理图器件，可按图纸过滤。

- 签名：`logic_list_parts(sheet: str | None = None) -> dict`

#### `logic_get_part`

读取单个原理图器件。

- 签名：`logic_get_part(ref: str) -> dict`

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

### 原理图层次（`schematic_hierarchy`，2）

#### `logic_list_sheets`

列出原理图图纸。

- 签名：`logic_list_sheets() -> dict`

#### `logic_add_sheet`

新增一张原理图图纸。

- 签名：`logic_add_sheet(sheet_id: str, name: str) -> dict`

### 板框与层（`board`，9）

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

### 器件（`component`，14）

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

### 布线（`routing`，11）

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

### 规则与检查（`drc`，5）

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

### 导出（`export`，8）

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

### 器件库（`library`，4）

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

### 符号库（`symbol_library`，2）

#### `list_symbols`

列出设计与 JSON 库中的原理图符号名。

- 签名：`list_symbols() -> dict`
- 别名：`list_symbol_libraries`

#### `create_symbol`

保存原理图符号描述。pins 为 {name, x, y}。

- 签名：`create_symbol(name: str, pins: list[dict]) -> dict`

### 封装（`footprint`，1）

#### `create_decal`

保存封装描述。pads 为相对原点的 {name, x, y, radius}（毫米）。

- 签名：`create_decal(name: str, pads: list[dict], body: dict | None = None) -> dict`

### 装配变体（`variants`，2）

#### `set_variant_dnp`

为命名装配变体将器件标为不贴（DNP）。kind 为 layout 或 logic。

- 签名：`set_variant_dnp(ref: str, variant: str, dnp: bool = True, kind: str = layout) -> dict`

#### `export_variant_bom`

导出去掉该变体 DNP 器件后的 BOM。

- 签名：`export_variant_bom(variant: str) -> dict`

### 校验（`validation`，2）

#### `validate_layout`

检查 Layout 位号，以及每个网络是否为管脚树。

- 签名：`validate_layout() -> dict`

#### `validate_logic`

检查原理图位号与网络管脚。

- 签名：`validate_logic() -> dict`

