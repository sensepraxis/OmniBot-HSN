"""行为编排：把规划、礼仪与安全结果合成为可下发输出。"""

from __future__ import annotations

import math
from typing import Any

from omnibot_hsn.hal.simulator_hal import SimulatorRobotHAL
from omnibot_hsn.schemas.actions import EscortMode, NavState, OrchestratedNavOutput


class BehaviorOrchestrator:
    def __init__(self, hal: SimulatorRobotHAL) -> None:
        self.hal = hal

    def execute(
        self,
        *,
        turn_id: int,
        escort_mode: EscortMode,
        decision: dict[str, Any],
        plan: dict[str, Any],
        predicted: list[dict[str, Any]],
        proxemic: dict[str, Any],
        costmap_meta: dict[str, Any],
        heatmap: list[list[float]],
        perception: dict[str, Any],
        metrics: dict[str, Any],
        safety_ok: bool,
        safety_reason: str,
        goal_id: str | None,
    ) -> OrchestratedNavOutput:
        state: NavState = decision["state"]
        path = list(plan.get("path_xy") or [])
        yield_pose = decision.get("yield_pose")

        # 若礼仪要求临时等待点，插入短路径
        if yield_pose and state in {NavState.YIELDING, NavState.PASSING}:
            path = [
                [round(self.hal.x, 3), round(self.hal.y, 3)],
                [float(yield_pose[0]), float(yield_pose[1])],
            ]

        # 更新 HAL
        if state == NavState.SAFETY_HOLD or decision.get("speed", 0) <= 0.01:
            self.hal.stop_nav(hold=True)
            self.hal.speak(bool(decision.get("tts")))
        else:
            # 沿路径前进一步（仿真）
            if len(path) >= 2:
                nx, ny = path[min(2, len(path) - 1)]
                yaw = math.degrees(math.atan2(ny - self.hal.y, nx - self.hal.x))
                self.hal.set_pose(float(nx), float(ny), yaw)
            self.hal.start_nav(goal_id, speed=float(decision.get("speed", 0.4)))
            self.hal.speak(True)

        timeline = [
            "感知行人",
            "近体学评估",
            "意图预测",
            "社交代价地图",
            "路径规划",
            f"礼仪:{decision.get('event')}",
        ]
        if not safety_ok:
            timeline.append("安全护栏拦截")

        return OrchestratedNavOutput(
            turn_id=turn_id,
            fsm_state=state,
            escort_mode=escort_mode,
            tts_text=decision.get("tts", ""),
            expression=decision.get("expression", "smile"),
            etiquette_event=decision.get("event", ""),
            safety_ok=safety_ok,
            safety_reason=safety_reason,
            path_xy=path,
            social_path_xy=list(plan.get("social_path_xy") or []),
            geometric_path_xy=list(plan.get("geometric_path_xy") or []),
            predicted_humans=predicted,
            proxemic_summary=proxemic,
            costmap_meta={**costmap_meta, "heatmap": heatmap},
            robot_state=self.hal.get_robot_snapshot(),
            timeline=timeline,
            metrics=metrics,
            observation={
                "human_count": perception.get("count", 0),
                "crowd_density": perception.get("crowd_density", 0),
                "groups": perception.get("groups", {}),
                "nearest": perception.get("nearest"),
                "humans": perception.get("humans", []),
                "plan_success": plan.get("success", False),
                "geometric_cost": plan.get("geometric_cost"),
                "social_cost": plan.get("social_cost"),
                "decision_extra": decision.get("extra", {}),
            },
        )
