"""OmniBot-HSN 运行时组装与 FastAPI + WebSocket 服务。"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from omnibot_hsn.bus.telemetry import TelemetryRecorder
from omnibot_hsn.config import DEFAULT_CONFIG, PROJECT_ROOT, OmniBotHSNConfig
from omnibot_hsn.etiquette.etiquette_fsm import EtiquetteArbiter
from omnibot_hsn.expression.behavior_orchestrator import BehaviorOrchestrator
from omnibot_hsn.expression.safety_guardrail import SafetyGuardrail
from omnibot_hsn.hal.simulator_hal import SimulatorRobotHAL
from omnibot_hsn.perception.pedestrian_tracker import PedestrianTracker
from omnibot_hsn.planning.escort_controller import EscortController
from omnibot_hsn.planning.social_planner import SocialPathPlanner
from omnibot_hsn.schemas.actions import EscortMode, OrchestratedNavOutput
from omnibot_hsn.schemas.events import HumanPose, NavRequest
from omnibot_hsn.social.intention_predictor import IntentionPredictor
from omnibot_hsn.social.proxemics import ProxemicAnalyzer
from omnibot_hsn.social.social_costmap import SocialCostmapBuilder


class OmniBotHSNRuntime:
    def __init__(self, config: OmniBotHSNConfig | None = None) -> None:
        self.config = config or DEFAULT_CONFIG
        self.costmap = SocialCostmapBuilder(self.config)
        lobby = self.costmap.waypoints().get("Lobby", {"x": 2.5, "y": 6.0})
        self.hal = SimulatorRobotHAL(start_xy=(float(lobby["x"]), float(lobby["y"])))
        self.tracker = PedestrianTracker()
        self.proxemics = ProxemicAnalyzer(self.config)
        self.predictor = IntentionPredictor(self.config)
        self.planner = SocialPathPlanner(self.config, self.costmap)
        self.escort = EscortController(self.config)
        self.etiquette = EtiquetteArbiter(self.config)
        self.guardrail = SafetyGuardrail(self.config)
        self.orchestrator = BehaviorOrchestrator(self.hal)
        self.telemetry = TelemetryRecorder(self.config.telemetry_log_path)
        self.turn_counter = 0

    def reset_all(self) -> dict[str, Any]:
        lobby = self.costmap.waypoints().get("Lobby", {"x": 2.5, "y": 6.0})
        self.hal.reset_to_lobby((float(lobby["x"]), float(lobby["y"])))
        self.etiquette.reset()
        self.turn_counter = 0
        return {
            "status": "reset_ok",
            "fsm_state": self.etiquette.state.value,
            "robot_state": self.hal.get_robot_snapshot(),
        }

    def _resolve_goal_xy(self, req: NavRequest) -> tuple[tuple[float, float] | None, str | None]:
        if req.goal_xy:
            return (float(req.goal_xy[0]), float(req.goal_xy[1])), req.goal_id
        if req.goal_id:
            wp = self.costmap.waypoints().get(req.goal_id)
            if wp:
                return (float(wp["x"]), float(wp["y"])), req.goal_id
        return None, req.goal_id

    async def process_request(self, req: NavRequest) -> OrchestratedNavOutput:
        self.turn_counter += 1
        self.hal.update_environment(req.front_obstacle_dist_m)
        robot_xy = (self.hal.x, self.hal.y)

        t0 = time.perf_counter()
        perception = self.tracker.process(req.humans, robot_xy)
        focus_id = req.companion_id or req.approach_target_id
        proxemic = self.proxemics.analyze(robot_xy, perception["humans"], focus_id=focus_id)
        predicted = self.predictor.predict(perception["humans"])
        t1 = time.perf_counter()

        social_grid, costmap_meta = self.costmap.build(
            perception["humans"], predicted, perception["groups"]
        )
        heatmap = self.costmap.downsample_heatmap(social_grid)

        try:
            escort_mode = EscortMode(req.escort_mode)
        except ValueError:
            escort_mode = EscortMode.NONE

        base_goal, goal_id = self._resolve_goal_xy(req)
        escort_res = self.escort.resolve_goal(
            escort_mode,
            robot_xy,
            base_goal,
            perception["humans"],
            req.companion_id,
            req.approach_target_id,
        )
        goal_xy = escort_res["goal"]

        plan = self.planner.plan(
            robot_xy,
            goal_xy,
            social_grid,
            prefer_right=req.prefer_right_pass,
        )
        t2 = time.perf_counter()

        safety_ok, safety_reason = self.guardrail.check(
            req.front_obstacle_dist_m, robot_xy, perception["humans"]
        )
        decision = self.etiquette.decide(
            escort_mode=escort_mode,
            safety_ok=safety_ok,
            safety_reason=safety_reason,
            path_ok=bool(plan.get("success")),
            path_len=len(plan.get("path_xy") or []),
            proxemic=proxemic,
            humans=perception["humans"],
            robot_xy=robot_xy,
            goal_xy=goal_xy,
            doorways=self.costmap.doorways(),
            prefer_right=req.prefer_right_pass,
        )
        t3 = time.perf_counter()

        metrics = self.telemetry.build_metrics(
            perception_ms=(t1 - t0) * 1000.0,
            planning_ms=(t2 - t1) * 1000.0,
            etiquette_ms=(t3 - t2) * 1000.0,
            human_count=perception["count"],
            social_cost=float(plan.get("social_cost") or 0),
        )

        output = self.orchestrator.execute(
            turn_id=self.turn_counter,
            escort_mode=escort_mode,
            decision=decision,
            plan=plan,
            predicted=predicted,
            proxemic=proxemic,
            costmap_meta=costmap_meta,
            heatmap=heatmap,
            perception=perception,
            metrics=metrics,
            safety_ok=safety_ok,
            safety_reason=safety_reason,
            goal_id=goal_id,
        )
        # 补充伴行说明到 observation
        output.observation["escort_note"] = escort_res.get("note")
        output.observation["goal_xy"] = list(goal_xy)
        output.observation["goal_id"] = goal_id
        output.observation["scenario_hint"] = req.scenario_hint
        output.observation["transcript"] = req.transcript
        self.telemetry.record(output)
        return output

    def apply_scenario_start(self, scenario_key: str) -> None:
        """按剧本重置位姿（可指定 robot_start）。"""
        self.etiquette.reset()
        scenarios = self.costmap.scenarios()
        preset = scenarios.get(scenario_key) or {}
        start = preset.get("robot_start")
        if start:
            self.hal.reset_to_lobby((float(start["x"]), float(start["y"])))
        else:
            lobby = self.costmap.waypoints().get("Lobby", {"x": 2.5, "y": 6.0})
            self.hal.reset_to_lobby((float(lobby["x"]), float(lobby["y"])))

    def build_scenario_request(
        self,
        scenario_key: str,
        front_obstacle_dist_m: float | None = None,
    ) -> NavRequest:
        scenarios = self.costmap.scenarios()
        preset = scenarios.get(scenario_key) or scenarios.get("lobby_crowd") or {}
        humans = [HumanPose(**h) for h in preset.get("humans", [])]
        obstacle = front_obstacle_dist_m
        if obstacle is None:
            obstacle = float(preset.get("force_obstacle_m", 2.5))
        return NavRequest(
            scenario_hint=preset.get("hint", ""),
            transcript=preset.get("title", scenario_key),
            goal_id=preset.get("goal"),
            escort_mode=preset.get("escort_mode", "none"),
            companion_id=preset.get("companion_id"),
            approach_target_id=preset.get("approach_target_id"),
            humans=humans,
            front_obstacle_dist_m=obstacle,
            prefer_right_pass=True,
        )


def create_app(config: OmniBotHSNConfig | None = None) -> FastAPI:
    app = FastAPI(
        title="OmniBot-HSN 礼行智导",
        version="0.1.0",
        description="服务机器人人机交互与社交导航系统",
    )
    runtime = OmniBotHSNRuntime(config=config)
    app.state.runtime = runtime

    web_dir: Path = PROJECT_ROOT / "web"
    if web_dir.exists():
        app.mount("/static", StaticFiles(directory=str(web_dir)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(web_dir / "index.html")

    @app.get("/console")
    async def console_page() -> FileResponse:
        return FileResponse(web_dir / "console.html")

    @app.get("/api/map")
    async def get_map() -> dict[str, Any]:
        return {
            "name": runtime.costmap.map_data.get("name"),
            "width_m": runtime.costmap.width_m,
            "height_m": runtime.costmap.height_m,
            "resolution_m": runtime.costmap.res,
            "obstacles": runtime.costmap.obstacles(),
            "doorways": runtime.costmap.doorways(),
            "waypoints": runtime.costmap.waypoints(),
            "scenarios": {
                k: {
                    "title": v.get("title"),
                    "hint": v.get("hint"),
                    "goal": v.get("goal"),
                    "escort_mode": v.get("escort_mode"),
                }
                for k, v in runtime.costmap.scenarios().items()
            },
        }

    @app.get("/api/status")
    async def get_status() -> dict[str, Any]:
        return {
            "fsm_state": runtime.etiquette.state.value,
            "turn_counter": runtime.turn_counter,
            "robot_state": runtime.hal.get_robot_snapshot(),
            "telemetry": runtime.telemetry.summary(),
            "product": "礼行智导",
            "engine": "OmniBot-HSN",
        }

    @app.post("/api/reset")
    async def reset_system() -> dict[str, Any]:
        return runtime.reset_all()

    @app.post("/api/navigate")
    async def navigate(payload: NavRequest) -> OrchestratedNavOutput:
        return await runtime.process_request(payload)

    @app.post("/api/scenario/{scenario_key}")
    async def trigger_scenario(
        scenario_key: str,
        front_obstacle_dist_m: float | None = None,
    ) -> OrchestratedNavOutput:
        # 每个剧本从指定起点开始，保证可重复演示
        runtime.turn_counter = 0
        runtime.apply_scenario_start(scenario_key)
        req = runtime.build_scenario_request(scenario_key, front_obstacle_dist_m)
        return await runtime.process_request(req)

    @app.get("/api/telemetry")
    async def get_telemetry() -> dict[str, Any]:
        return runtime.telemetry.summary()

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        await ws.send_json(
            {
                "type": "connected",
                "fsm_state": runtime.etiquette.state.value,
                "robot_state": runtime.hal.get_robot_snapshot(),
                "engine": "OmniBot-HSN",
            }
        )
        try:
            while True:
                msg = await ws.receive_json()
                action = msg.get("type", "navigate")
                if action == "reset":
                    res = runtime.reset_all()
                    await ws.send_json({"type": "reset_ack", "data": res})
                elif action == "scenario":
                    key = msg.get("scenario_key", "lobby_crowd")
                    obstacle = msg.get("front_obstacle_dist_m")
                    runtime.turn_counter = 0
                    runtime.apply_scenario_start(key)
                    req = runtime.build_scenario_request(
                        key,
                        float(obstacle) if obstacle is not None else None,
                    )
                    if obstacle is not None:
                        req.front_obstacle_dist_m = float(obstacle)
                    out = await runtime.process_request(req)
                    await ws.send_json({"type": "nav_output", "data": out.model_dump()})
                else:
                    payload = msg.get("payload", {})
                    out = await runtime.process_request(NavRequest(**payload))
                    await ws.send_json({"type": "nav_output", "data": out.model_dump()})
        except WebSocketDisconnect:
            return

    return app


app = create_app()
