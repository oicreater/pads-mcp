# PADS Router (BlazeRouter) COM notes

Read-only probe against PADS VX.2.3 on a Windows host with `powerbre.tlb`. No secrets. Chinese: [blazerouter.zh.md](blazerouter.zh.md).

## Attach

| Key | Value |
| --- | --- |
| ProgID | `BlazeRouter.Application` (also `.62`) |
| CLSID | `{6915ECC7-6E3E-1014-8BBB-EDE9F991C0EA}` |
| LocalServer32 | `…\SDD_HOME\common\win32\bin\BlazeRouter.exe /Automation` |
| Typelib | `…\SDD_HOME\Programs\powerbre.tlb` |
| Python | **32-bit** (`py -3-32` + pywin32) |

Prefer `GetActiveObject("BlazeRouter.Application")` when Router is already open; otherwise `Dispatch` ProgID then CLSID.

## License

`Application.IsLicenseAvailable(index)` / `IsLicenseAcquired(index)`. On the probed host, indices **0** and **15** returned False; others True. Indices are not named in the typelib — treat False as “no useful Router license for that slot” and fall back to `layout_autoroute`.

## Autoroute (`Document.Router` → `IBlazeRouterRouter`)

- `Router.Run = True` — start strategy autoroute (Boolean propput); `False` stops
- `Router.Route()` — async route of **selected** objects
- Also: `Fanout()`, `Optimize()`, `LCTune()`, `Pause`
- Status: `RouteComplete`, `UnroutedCount`, `CompletionPercent`, `PassStarted` / `PassComplete`

pads-mcp: `router_autoroute` sets `Run=True` (or `Route()` when `nets` are selected), polls `RouteComplete`, `Save`s, then `refresh_layout`.

## DRC (`Document.Checker` → `IBlazeRouterChecker`)

- `Checker.Run = True` — start/stop check (Boolean propput)
- `CheckingFlags` — `BlazeChecking` bitmask (Spacing, Keepout, Fabrication, Length, Connectivity, …)
- `SetCheckingBox(x1,y1,x2,y2)`
- Status: `CheckerComplete`, `PassErrorCount` / `TotalErrorCount`
- Results: `Document.Errors` / `IBlazeRouterError`

pads-mcp: `router_run_drc` sets `Checker.Run=True`, polls `CheckerComplete`, returns Errors.

## Strategies

`Application.ActiveStrategy` plus pass collections (`Passes` / `StrategyPasses`). `router_set_strategy` tries ActiveStrategy assignment, then Preference / ModelessCmd.

## Fallback

When BlazeRouter is missing, unlicensed, or COM is unavailable (non-Windows / memory session), `router_*` returns `unsupported` and points to `layout_autoroute` (grid A* → ASCII `*ROUTE*`) or `layout_check`.
