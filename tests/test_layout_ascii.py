import json
import math

from pads_mcp.ascii.layout_doc import Connection, LayoutDoc, Signal, blank_layout
from pads_mcp.ascii.logic_doc import LogicDoc
from pads_mcp.checks.clearance import check_clearance
from pads_mcp.com.memory import MemorySession
from pads_mcp.service import PadsService
from pads_mcp.tools import TOOLS, search_tools
from pads_mcp.units import to_mm


def _service():
    return PadsService(MemorySession())


def test_vx23_progids_and_metric_unit():
    from pads_mcp.com.live import UNIT_MM, process_bits, progids

    assert UNIT_MM == 4
    assert progids("layout")[:2] == ["PowerPCB.Application", "PowerPCB.Application.62"]
    assert progids("logic")[:2] == ["PowerLogic.Application", "PowerLogic.Application.62"]
    assert process_bits() in {32, 64}


def test_basic_units_match_pads_spec():
    assert math.isclose(to_mm(457200, "BASIC"), 0.3048, rel_tol=1e-9)
    assert math.isclose(to_mm(381000, "BASIC"), 0.254, rel_tol=1e-9)
    assert math.isclose(to_mm(1_500_000, "BASIC"), 1.0, rel_tol=1e-9)


def test_blank_round_trip_and_outline():
    service = _service()
    service.set_outline("rectangle", x=0, y=0, width=50, height=30)
    doc = LayoutDoc.parse(service.session.layout_doc.dumps())
    points = doc.outline_points()
    assert points[0] == (0, 0)
    assert points[2] == (50, 30)
    assert doc.rule_mm("TRACK_TO_TRACK") == 0.2


def test_route_tree_clearance_and_undo():
    service = _service()
    service.place_component("R1", "RES0402", 0, 0, pins=[{"name": "1", "x": 0, "y": 0, "radius": 0.3}])
    service.place_component("R2", "RES0402", 10, 0, pins=[{"name": "1", "x": 10, "y": 0, "radius": 0.3}])
    service.place_component("R3", "RES0402", 10, 10, pins=[{"name": "1", "x": 10, "y": 10, "radius": 0.3}])
    routed = service.route("NET1", "R1.1", "R2.1", [[5, 0, "top"]], width=0.2)
    assert routed["check"] == []
    service.route("NET1", "R2.1", "R3.1", [[10, 5, "top"], [10, 8, "bottom"]], width=0.2)
    assert service.session.layout_doc.net_count == 1
    vias = service.summarize_vias()
    assert vias["count"] >= 1
    try:
        service.route("NET1", "R1.2", "R3.2", [[1, 1]])
        raised = False
    except ValueError:
        raised = True
    assert raised
    crowded = service.route("NET2", "R1.1", "R2.1", [[5, 0.05, "top"]], width=0.2)
    assert crowded["check"]
    service.undo_layout()
    assert all(item["net"] != "NET2" for item in service.session.layout_doc.tracks())


def test_rules_and_impedance():
    service = _service()
    service.set_rules({"TRACK_TO_TRACK": 0.15, "MIN_TRACK_WIDTH": 0.1})
    rules = service.get_rules()["rules"]
    assert math.isclose(rules["TRACK_TO_TRACK"], 0.15, rel_tol=1e-6)
    width = service.impedance(50)["width_mm"]
    assert width > 0


def test_logic_draw_and_variant_bom():
    service = _service()
    service.logic_draw(
        [
            {"ref": "R1", "part_type": "RES", "x": 10, "y": 20, "pins": ["1", "2"]},
            {"ref": "R2", "part_type": "RES", "x": 30, "y": 20, "pins": ["1", "2"]},
        ],
        [{"name": "VCC", "pins": ["R1.1", "R2.1"], "power": True}],
    )
    assert service.get_logic_net("VCC")["power"] is True
    service.set_dnp("R2", "proto", True, kind="logic")
    parsed = LogicDoc.parse(service.session.logic_doc.dumps())
    assert parsed.part("R2").attributes["DNP_proto"] == "yes"


def test_search_finds_kicad_alias():
    payload = json.loads(search_tools("route_trace"))
    names = [item["name"] for item in payload["tools"]]
    assert "layout_route" in names
    categories = json.loads(
        next(tool["fn"] for tool in TOOLS if tool["name"] == "list_tool_categories")()
    )
    assert categories["ok"] is True
    assert categories["categories"]["routing"] >= 5


def test_clearance_width():
    service = _service()
    service.place_component("R1", "RES0402", 0, 0)
    service.place_component("R2", "RES0402", 10, 0)
    service.route("NET1", "R1.1", "R2.1", [[5, 0]], width=0.05)
    findings = check_clearance(service.session.layout_doc)
    assert any(item["type"] == "width" for item in findings)


def test_server_registers_tools():
    from pads_mcp.server import build_server

    server = build_server()
    names = {tool.name for tool in server._tool_manager.list_tools()}
    assert "layout_route" in names
    assert "logic_draw" in names
    assert "search_tools" in names
    assert "layout_live_components" in names
    assert "logic_live_parts" in names
    assert "logic_live_pins" in names
    assert "layout_add_keepout" in names
    assert "mgc_get_stackup" in names
    assert len(names) >= 120


def test_logic_live_parts_falls_back_to_ascii():
    service = _service()
    service.logic_draw(
        [{"ref": "R1", "part_type": "RES", "x": 10, "y": 20, "rotation": 0, "sheet": "1"}],
        [{"name": "N1", "pins": ["R1.1", "R1.2"]}],
    )
    listed = service.list_logic_parts()
    assert listed["via"] == "ascii"
    assert listed["parts"][0]["x"] == 10
    assert listed["parts"][0]["y"] == 20
    live = service.live_logic_parts()
    assert live["via"] == "ascii"
    assert live["count"] == 1
    one = service.get_logic_part("R1")
    assert one["via"] == "ascii"
    assert one["x"] == 10
    pins = service.live_logic_pins("R1")
    assert pins.get("unsupported") is True or pins.get("via") == "ascii"


def test_keepout_pour_sheets_and_live_fallback():
    service = _service()
    service.add_keepout([[0, 0], [5, 0], [5, 5], [0, 5]], layer=0)
    assert service.list_keepouts()["count"] == 1
    service.add_pour("GND", [[0, 0], [10, 0], [10, 10], [0, 10]], layer=1)
    service.edit_pour("POUR_GND", points=[[0, 0], [8, 0], [8, 8], [0, 8]])
    assert any(item["name"] == "POUR_GND" for item in service.query_pours()["pours"])
    service.delete_pour("POUR_GND")
    assert service.query_pours()["pours"] == []
    service.add_sheet("2", "Power")
    service.rename_logic_sheet("2", "PWR")
    assert any(sheet["name"] == "PWR" for sheet in service.session.logic_doc.sheets)
    service.delete_logic_sheet("2")
    live = service.live_components()
    assert live["via"] == "ascii"
    select = service.select_objects()
    assert select.get("unsupported") is True
    mgc = service.mgc_get_stackup()
    assert mgc.get("unsupported") is True or "fallback" in mgc


def test_partdecal_pins_and_net_rules():
    text = blank_layout().replace(
        "*MISC*",
        "\n".join(
            [
                "*PARTDECAL*",
                "RES0402",
                "1 -0.5 0 0.2",
                "2 0.5 0 0.2",
                "",
                "*MISC*",
            ]
        ),
    )
    service = PadsService(MemorySession(LayoutDoc.parse(text)))
    decals = service.list_part_decals()["decals"]
    assert any(item["name"] == "RES0402" for item in decals)
    service.place_component("R1", "RES0402", 10, 10)
    assert service.apply_decal_pins()["count"] == 1
    pins = service.get_component("R1")["pins"]
    assert len(pins) == 2
    service.place_component("R2", "RES0402", 20, 10, pins=[{"name": "1", "x": 20, "y": 10, "radius": 0.2}])
    service.route("NET1", "R1.1", "R2.1", [[15, 10]], width=0.2)
    service.set_net_rules("NET1", {"TRACK_TO_TRACK": 0.2})
    assert any("PADS_MCP_NET_RULES NET1" in line for line in service.session.layout_doc.misc_lines)


def test_layout_autoroute_connects_unrouted_pair():
    service = _service()
    service.set_outline("rectangle", x=0, y=0, width=40, height=20)
    service.place_component(
        "R1",
        "RES0402",
        5,
        5,
        pins=[{"name": "1", "x": 5, "y": 5, "radius": 0.2}, {"name": "2", "x": 6, "y": 5, "radius": 0.2}],
    )
    service.place_component(
        "R2",
        "RES0402",
        25,
        5,
        pins=[{"name": "1", "x": 25, "y": 5, "radius": 0.2}, {"name": "2", "x": 26, "y": 5, "radius": 0.2}],
    )
    doc = service.session.layout_doc
    doc.signals.append(
        Signal(name="NETA", header="*SIGNAL* NETA 0", connections=[Connection(pin_a="R1.1", pin_b="R2.1")])
    )
    pending = service.layout_autoroute(dry_run=True)
    assert pending["count"] == 1
    result = service.layout_autoroute(width=0.2, clearance=0.15, grid=0.5)
    assert result["routed_count"] == 1
    assert result["failed_count"] == 0
    assert any(track["net"] == "NETA" for track in service.session.layout_doc.tracks())
    router = service.router_autoroute()
    assert router.get("unsupported") is True
    assert router.get("fallback") == "layout_autoroute"
    status = service.router_status()
    assert status.get("unsupported") is True
    assert status.get("fallback") == "layout_autoroute"
    assert service.router_run_drc().get("fallback") == "layout_check"
    assert any(t["name"] == "layout_autoroute" for t in TOOLS)
    assert any(t["name"] == "router_autoroute" for t in TOOLS)
    assert any("autoroute" in t.get("aliases", []) for t in TOOLS)


def test_router_tools_unsupported_in_memory():
    service = _service()
    for name in (
        "router_open",
        "router_unroute",
        "router_get_errors",
        "router_list_strategies",
        "router_set_strategy",
    ):
        fn = getattr(service, name)
        result = fn("demo") if name in {"router_open", "router_set_strategy"} else fn()
        assert result.get("unsupported") is True


def test_validate_rejects_missing_part():
    doc = LayoutDoc.parse(blank_layout())
    doc.add_part("R1", "RES", 0, 0)
    doc.signals.append(
        Signal(name="N", header="*SIGNAL* N 0", connections=[Connection(pin_a="R9.1", pin_b="R1.1")])
    )
    assert doc.validate()
