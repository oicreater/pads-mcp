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
    assert len(names) >= 90


def test_validate_rejects_missing_part():
    doc = LayoutDoc.parse(blank_layout())
    doc.add_part("R1", "RES", 0, 0)
    doc.signals.append(
        Signal(name="N", header="*SIGNAL* N 0", connections=[Connection(pin_a="R9.1", pin_b="R1.1")])
    )
    assert doc.validate()
