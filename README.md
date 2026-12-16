# pads-mcp

PADS Logic 和 PADS Layout 的 MCP 服务。工具分类对齐 [KiCad MCP](https://github.com/mixelpixx/KiCAD-MCP-Server)：工程、原理图、板框、器件、布线、规则、导出、库、发现。它通过 `PowerLogic.Application` 和 `PowerPCB.Application` 驱动本机已经安装的 PADS。

在装有 PADS 的 Windows 上运行。先打开 PADS Logic 或 PADS Layout，再启动本服务。服务附着到已经在跑的实例；没有实例时才会启动 PADS。不要同时用两个客户端驱动同一份设计。

```
AI 客户端 ⇄ pads-mcp (stdio) ⇄ COM 或 ASCII ⇄ PADS Logic / PADS Layout
```

## 安装

已在 PADS VX.2.3 上对过类型库。COM 服务器是 32 位的（`PowerPCB.Application.62`、`PowerLogic.Application.62`，安装目录 `C:\MentorGraphics\PADSVX.2.3`）。64 位 Python 调用 `GetActiveObject` 会得到 `MK_E_UNAVAILABLE`，所以 MCP 进程要用 32 位 Python。

```powershell
py -3-32 -m pip install -e ".[windows]"
py -3-32 -m pads_mcp
```

`.[windows]` 会带上仍有 win32 wheel 的 `cryptography`（`<45`）。不要先装到 45 及以上，否则 32 位 pip 会去源码编译并因缺少 `i686-pc-windows-msvc` 失败。

Cursor 的 MCP 配置把 `command` 指到那个 32 位解释器：

```json
{
  "mcpServers": {
    "pads": {
      "command": "py",
      "args": ["-3-32", "-m", "pads_mcp"]
    }
  }
}
```

先打开 PADS，再连上服务。坐标单位用类型库里的 `ppcbUnitMetric` / `plogUnitMetric`，序号是 4。对模型暴露的坐标一律是毫米，Y 向上。文件里的 BASIC 单位按 1 mm = 1 500 000 换算（12 mil 间距是 457200）。

ASCII 导出调用的是 `Document.ExportASCII`：Layout 为 `(路径, sections=-1, ver=0, expandAttrs=0)`，Logic 为 `(路径, ver=0)`。打开文件用 `Application.OpenDocument`。

## 两类写操作

| 做什么 | 怎么做 |
| --- | --- |
| 查询器件、网络、管脚；移动、旋转、翻面、锁定、保存；SelectObjects / IntegrityTest / ExportNetList | COM（无会话时） |
| 原理图连线、走线、过孔、间距和线宽规则、叠层、板框、禁布区 | 导出 ASCII，改完再导回 |
| 真板框多边形 / 物理叠层 / Router DRC·自动布线 | MGCPCB 或 BlazeRouter COM；无 Router 时用 `layout_autoroute` / `layout_check` |

每次 ASCII 导入前都会把上一份文本放进 `work/history/`。导入后如果 PADS 里的器件数或网络数和文件不一致，就重新打开备份，不把那次编辑留下。`logic_open` 打开的是原理图副本。

`layout_check` 用走线和焊盘几何做间距检查，不调用 PADS Router，也不需要 Router 许可。有 PADS Router 许可时用 `router_autoroute` / `router_run_drc`（BlazeRouter COM：`Router.Run` / `Checker.Run`）；否则用 `layout_autoroute` 做网格 A* 写入 ASCII `*ROUTE*`。详见 [docs/blazerouter.md](docs/blazerouter.md) / [中文](docs/blazerouter.zh.md)。

原生原理图器件坐标走 PowerLogic COM 的 **`Gate.PositionX/Y`**（不是 Component）；`logic_list_parts` / `logic_live_parts` 在 COM 会话下直接读毫米坐标，无需先 ExportASCII。Gerber、钻孔、PDF、DXF 只在活动文档真有 CAM 导出方法时才会生成；否则工具返回 `unsupported`。

## 发现工具

和 KiCad MCP 一样，先搜再调用：

- `list_tool_categories`
- `get_category_tools`
- `search_tools`
- `list_toolboxes` / `activate_toolbox`

`search_tools` 同时认 KiCad 里的名字。例如 `route_trace` 会指到 `layout_route`，`run_drc` 会指到 `layout_check`。

完整工具名单、签名和别名见 [docs/TOOLS.md](docs/TOOLS.md)；中文版见 [docs/TOOLS.zh.md](docs/TOOLS.zh.md)。

## Cursor Skill

仓库内技能：[`.cursor/skills/pads-mcp/SKILL.md`](.cursor/skills/pads-mcp/SKILL.md)。

在 Cursor **Agent** 对话里用 `/pads-mcp` 或写「用 pads MCP …」，Agent 会按该 skill 只走 MCP 服务器 `pads`（先 `pads_status`，再 `search_tools` / 具体工具）。把该目录复制到 `%USERPROFILE%\.cursor\skills\pads-mcp\` 后，任意工程对话都能调用。

## 没有照搬的部分

JLCPCB、DigiKey、Freerouting、Eagle 导入、KiCad IPC、STEP/VRML 不属于 PADS 的 COM 或 ASCII，这里不做。PADS 也没有 KiCad 那种独立的装配变体文件；`set_variant_dnp` 用器件属性标记不贴，`export_variant_bom` 按这个标记过滤。

没有解析到封装焊盘时，器件在原点处按一个圆形焊盘参加间距检查。把管脚坐标放进 `layout_place_component` 的 `pins` 后，检查用的就是这些坐标。
