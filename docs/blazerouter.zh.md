# PADS Router（BlazeRouter）COM 说明

在装有 PADS VX.2.3 的 Windows 主机上，对 `powerbre.tlb` 做只读探测的结果。不含密钥。英文版见 [blazerouter.md](blazerouter.md)。

## 附着

| 项 | 值 |
| --- | --- |
| ProgID | `BlazeRouter.Application`（另有 `.62`） |
| CLSID | `{6915ECC7-6E3E-1014-8BBB-EDE9F991C0EA}` |
| LocalServer32 | `…\SDD_HOME\common\win32\bin\BlazeRouter.exe /Automation` |
| 类型库 | `…\SDD_HOME\Programs\powerbre.tlb` |
| Python | **32 位**（`py -3-32` + pywin32） |

Router 已在跑时优先 `GetActiveObject("BlazeRouter.Application")`；否则先 `Dispatch` ProgID，再试 CLSID。

## 许可证

`Application.IsLicenseAvailable(index)` / `IsLicenseAcquired(index)`。探测主机上索引 **0** 与 **15** 为 False，其余为 True。类型库未给出索引名称——把 False 当作「该槽位无可用 Router 许可」，回退到 `layout_autoroute`。

## 自动布线（`Document.Router` → `IBlazeRouterRouter`）

- `Router.Run = True` — 启动策略自动布线（布尔属性写入）；`False` 停止
- `Router.Route()` — 对**已选中**对象异步布线
- 另有：`Fanout()`、`Optimize()`、`LCTune()`、`Pause`
- 状态：`RouteComplete`、`UnroutedCount`、`CompletionPercent`、`PassStarted` / `PassComplete`

pads-mcp：`router_autoroute` 会设 `Run=True`（若指定了 `nets` 则先选中再调 `Route()`），轮询 `RouteComplete`，再 `Save`，最后 `refresh_layout`。

## DRC（`Document.Checker` → `IBlazeRouterChecker`）

- `Checker.Run = True` — 启动/停止检查（布尔属性写入）
- `CheckingFlags` — `BlazeChecking` 位掩码（Spacing、Keepout、Fabrication、Length、Connectivity 等）
- `SetCheckingBox(x1,y1,x2,y2)`
- 状态：`CheckerComplete`、`PassErrorCount` / `TotalErrorCount`
- 结果：`Document.Errors` / `IBlazeRouterError`

pads-mcp：`router_run_drc` 设 `Checker.Run=True`，轮询 `CheckerComplete`，返回 Errors。

## 策略

`Application.ActiveStrategy`，以及 Pass 集合（`Passes` / `StrategyPasses`）。`router_set_strategy` 依次尝试赋值 ActiveStrategy、Preference、ModelessCmd。

## 回退

BlazeRouter 未安装、无许可，或 COM 不可用（非 Windows / memory 会话）时，`router_*` 返回 `unsupported`，并指向 `layout_autoroute`（网格 A* → ASCII `*ROUTE*`）或 `layout_check`。
