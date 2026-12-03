"""伴行控制器：领航 / 并肩 / 跟随 / 礼貌接近目标点生成。"""

from __future__ import annotations

import math
from typing import Any

from omnibot_hsn.config import OmniBotHSNConfig
from omnibot_hsn.schemas.actions import EscortMode


class EscortController:
    def __init__(self, config: OmniBotHSNConfig) -> None:
        self.config = config

    def resolve_goal(
        self,
        mode: EscortMode,
        robot_xy: tuple[float, float],
        base_goal: tuple[float, float] | None,
        humans: list[dict[str, Any]],
        companion_id: str | None,
        approach_target_id: str | None,
    ) -> dict[str, Any]:
        if mode == EscortMode.APPROACH:
            target = self._find(humans, approach_target_id) or self._nearest(humans, robot_xy)
            if not target:
                return {"goal": robot_xy, "note": "无接近目标，保持原地", "companion": None}
            # 停在个人区外缘（personal 边界）
            stop_r = self.config.personal_m + 0.15
            tx, ty = float(target["x"]), float(target["y"])
            dx, dy = robot_xy[0] - tx, robot_xy[1] - ty
            dist = math.hypot(dx, dy) or 1e-6
            gx = tx + dx / dist * stop_r
            gy = ty + dy / dist * stop_r
            return {
                "goal": (round(gx, 3), round(gy, 3)),
                "note": f"礼貌接近 {target['id']}，停在个人区外缘",
                "companion": target,
            }

        companion = self._find(humans, companion_id)
        if mode in {EscortMode.SIDE, EscortMode.FOLLOW, EscortMode.LEAD} and companion:
            cx, cy = float(companion["x"]), float(companion["y"])
            if base_goal:
                heading = math.atan2(base_goal[1] - cy, base_goal[0] - cx)
            else:
                speed = math.hypot(float(companion.get("vx", 0)), float(companion.get("vy", 0)))
                heading = math.atan2(float(companion.get("vy", 0)), float(companion.get("vx", 0))) if speed > 0.05 else 0.0

            if mode == EscortMode.SIDE:
                # 右侧并肩
                ox = math.cos(heading + math.pi / 2) * self.config.escort_side_offset_m
                oy = math.sin(heading + math.pi / 2) * self.config.escort_side_offset_m
                # 若有最终目标，朝目标方向推进
                if base_goal:
                    gx = (cx + base_goal[0]) / 2 + ox * 0.35
                    gy = (cy + base_goal[1]) / 2 + oy * 0.35
                    # 更偏向最终目标，同时保持侧向
                    gx = base_goal[0] + ox * 0.25
                    gy = base_goal[1] + oy * 0.25
                else:
                    gx, gy = cx + ox, cy + oy
                return {
                    "goal": (round(gx, 3), round(gy, 3)),
                    "note": f"并肩伴行 {companion['id']}",
                    "companion": companion,
                }

            if mode == EscortMode.FOLLOW:
                gx = cx - math.cos(heading) * self.config.escort_follow_gap_m
                gy = cy - math.sin(heading) * self.config.escort_follow_gap_m
                return {
                    "goal": (round(gx, 3), round(gy, 3)),
                    "note": f"跟随 {companion['id']}",
                    "companion": companion,
                }

            # LEAD
            if base_goal:
                return {
                    "goal": base_goal,
                    "note": f"领航 {companion['id']} 前往目标",
                    "companion": companion,
                }
            gx = cx + math.cos(heading) * self.config.escort_lead_gap_m
            gy = cy + math.sin(heading) * self.config.escort_lead_gap_m
            return {
                "goal": (round(gx, 3), round(gy, 3)),
                "note": f"领航位姿保持在 {companion['id']} 前方",
                "companion": companion,
            }

        if base_goal:
            return {"goal": base_goal, "note": "独立导航至目标", "companion": companion}
        return {"goal": robot_xy, "note": "无目标，待机", "companion": companion}

    @staticmethod
    def _find(humans: list[dict[str, Any]], hid: str | None) -> dict[str, Any] | None:
        if not hid:
            return None
        for h in humans:
            if h["id"] == hid:
                return h
        return None

    @staticmethod
    def _nearest(humans: list[dict[str, Any]], robot_xy: tuple[float, float]) -> dict[str, Any] | None:
        best = None
        best_d = 1e18
        for h in humans:
            d = math.hypot(h["x"] - robot_xy[0], h["y"] - robot_xy[1])
            if d < best_d:
                best, best_d = h, d
        return best
