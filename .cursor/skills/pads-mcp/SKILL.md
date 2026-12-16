---
name: pads-mcp
description: >-
  Drive PADS Logic and PADS Layout through the Cursor MCP server named "pads".
  Use when the user mentions PADS, PowerPCB, PowerLogic, pads-mcp, /pads-mcp,
  or asks to place, move, route, check, or export a PADS schematic or PCB.
metadata:
  surfaces:
    - ide
---

# PADS MCP

## Mission

Use the Cursor MCP server **`pads`** for all PADS Logic / PADS Layout work.
Do not invent COM calls, ASCII edits, or shell scripts that bypass that server.
Do not use other EDA MCP servers (for example KiCad) for PADS tasks.

## When this skill applies

- User says `/pads-mcp`, 「用 pads MCP」, PADS, PowerPCB, PowerLogic, or pads-mcp
- User wants schematic or PCB actions on a machine that runs PADS VX

## Preconditions

1. MCP `pads` must be connected (Settings → MCP). If tools are missing, tell the user to reload MCP or restart Cursor, and confirm `~/.cursor/mcp.json` has:

```json
"pads": {
  "command": "py",
  "args": ["-3-32", "-m", "pads_mcp"]
}
```

2. Prefer PADS already open with the target design. `pads` attaches to the running instance; otherwise it may start a blank session.

3. Coordinates are millimetres, Y up. Never send mils or inches unless the user explicitly asks and you convert.

## Workflow

1. Call `pads_status` once at the start of a PADS task. Confirm `backend` is `com` (or memory only when the user asked for offline fixtures) and the expected Logic/Layout document is open.
2. If unsure which tool to use, call `search_tools` with a short query, or `get_category_tools` for one category. Full reference: `docs/TOOLS.md` in the pads-mcp repo.
3. Prefer toolbox presets when the task matches: `activate_toolbox` with `essential`, `schematic`, `layout`, `routing`, `library`, or `export`.
4. Make the smallest tool calls that finish the ask. Re-read with list/get tools after writes when the user needs confirmation.
5. On ASCII/import failures, report the error and history rollback; do not retry blindly with larger edits.

## Tool map (short)

| Need | Start with |
| --- | --- |
| Connectivity | `pads_status` |
| Live COM queries | `layout_live_components`, `layout_live_nets`, `layout_live_layers`, `logic_live_parts`, `logic_live_pins`, `layout_select` |
| Open / save | `logic_open`, `layout_open`, `logic_save`, `layout_save` |
| Schematic parts / nets | `logic_list_parts`, `logic_get_part`, `logic_place_part`, `logic_wire`, `logic_draw` |
| Board outline / stackup / keepout | `layout_set_outline`, `layout_add_keepout`, `mgc_get_stackup` |
| Place / move parts | `layout_list_components`, `layout_place_component`, `layout_move_component` |
| Route / unroute | `layout_route`, `layout_route_diff_pair`, `layout_unroute` |
| Autoroute (Router license) | `router_status`, `router_open`, `router_autoroute`, `router_unroute`, `router_list_strategies` |
| Autoroute (no Router) | `layout_autoroute` then `layout_check` |
| Clearance / rules | `layout_check`, `router_run_drc`, `layout_integrity`, `layout_get_rules`, `layout_set_rules` |
| Export | `export_bom`, `layout_export_netlist_com`, `export_ascii`, `export_gerber`, … |

KiCad-style names work in `search_tools` (for example `route_trace` → `layout_route`, `run_drc` → `layout_check`, `autoroute` → `layout_autoroute`).

## Safety

- Do not drive the same design from two clients at once.
- `logic_open` may work on a copy; say so if a path looks like a history/copy file.
- Destructive deletes, `router_unroute`, and full-board `router_autoroute` need the user intent clear in the latest message; prefer `dry_run=True` first when unsure.
- Gerber/drill/PDF/DXF may return `unsupported` when PADS CAM methods are absent; report that instead of faking files.
- Do not pretend BlazeRouter succeeded when `router_*` returns `unsupported` — use `layout_autoroute` instead.

## How the user invokes this

In Cursor chat (Agent mode):

- `/pads-mcp` then the task, or
- 「用 pads MCP：…」

Example: `/pads-mcp 先 pads_status，再列出板上所有器件`
