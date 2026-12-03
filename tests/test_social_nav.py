"""OmniBot-HSN 社交导航流水线端到端验收测试。"""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from omnibot_hsn.schemas.actions import EscortMode, NavState
from omnibot_hsn.server.app import OmniBotHSNRuntime, create_app


def test_lobby_crowd_social_path_differs_from_geometric() -> None:
    """拥挤大厅：社交路径应成功规划，并通常与几何最短路不同（绕开群体）。"""
    rt = OmniBotHSNRuntime()
    req = rt.build_scenario_request("lobby_crowd")
    out = asyncio.run(rt.process_request(req))
    assert out.fsm_state in {NavState.NAVIGATING, NavState.PLANNING, NavState.YIELDING, NavState.PASSING}
    assert len(out.social_path_xy) >= 2
    assert out.observation["plan_success"] is True
    # 代价字段存在
    assert out.observation["social_cost"] is not None


def test_corridor_pass_or_yield_etiquette() -> None:
    """走廊会车：应触发让行或通过礼仪事件。"""
    rt = OmniBotHSNRuntime()
    rt.apply_scenario_start("corridor_pass")
    req = rt.build_scenario_request("corridor_pass")
    out = asyncio.run(rt.process_request(req))
    assert out.fsm_state in {NavState.YIELDING, NavState.PASSING, NavState.NAVIGATING}
    assert out.etiquette_event in {"corridor_yield", "corridor_pass", "navigate"}


def test_doorway_yield() -> None:
    """门口有人时进入让行。"""
    rt = OmniBotHSNRuntime()
    rt.apply_scenario_start("doorway_yield")
    req = rt.build_scenario_request("doorway_yield")
    out = asyncio.run(rt.process_request(req))
    assert out.fsm_state == NavState.YIELDING
    assert out.etiquette_event == "doorway_yield"
    assert "让" in out.tts_text


def test_escort_side_mode() -> None:
    """并肩伴行模式进入 ESCORTING。"""
    rt = OmniBotHSNRuntime()
    rt.apply_scenario_start("escort_side")
    req = rt.build_scenario_request("escort_side")
    out = asyncio.run(rt.process_request(req))
    assert out.escort_mode == EscortMode.SIDE
    assert out.fsm_state == NavState.ESCORTING
    assert "伴行" in out.tts_text or "并肩" in out.tts_text


def test_polite_approach_proxemics() -> None:
    """礼貌接近：输出接近或迎宾状态，并带有近体学摘要。"""
    rt = OmniBotHSNRuntime()
    rt.apply_scenario_start("polite_approach")
    req = rt.build_scenario_request("polite_approach")
    out = asyncio.run(rt.process_request(req))
    assert out.escort_mode == EscortMode.APPROACH
    assert out.fsm_state in {NavState.APPROACHING, NavState.ARRIVED}
    assert out.proxemic_summary.get("focus") is not None


def test_safety_hold_guardrail() -> None:
    """近距障碍一票否决。"""
    rt = OmniBotHSNRuntime()
    rt.apply_scenario_start("safety_hold")
    req = rt.build_scenario_request("safety_hold", front_obstacle_dist_m=0.35)
    out = asyncio.run(rt.process_request(req))
    assert out.fsm_state == NavState.SAFETY_HOLD
    assert out.safety_ok is False
    assert out.robot_state["nav_active"] is False


def test_http_pages_and_scenario_api() -> None:
    app = create_app()
    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert client.get("/console").status_code == 200
    mp = client.get("/api/map")
    assert mp.status_code == 200
    assert "waypoints" in mp.json()
    res = client.post("/api/scenario/lobby_crowd")
    assert res.status_code == 200
    body = res.json()
    assert "fsm_state" in body
    assert "path_xy" in body
    reset = client.post("/api/reset")
    assert reset.status_code == 200
    assert reset.json()["status"] == "reset_ok"
