"""物理安全护栏：障碍与人体近距一票否决。"""

from __future__ import annotations

import math
from typing import Any

from omnibot_hsn.config import OmniBotHSNConfig


class SafetyGuardrail:
    def __init__(self, config: OmniBotHSNConfig) -> None:
        self.config = config

    def check(
        self,
        front_obstacle_dist_m: float,
        robot_xy: tuple[float, float],
        humans: list[dict[str, Any]],
    ) -> tuple[bool, str]:
        if front_obstacle_dist_m < self.config.min_obstacle_dist_m:
            return False, f"前方障碍 {front_obstacle_dist_m:.2f}m < {self.config.min_obstacle_dist_m:.2f}m"
        for h in humans:
            dist = float(h.get("dist_to_robot_m") or math.hypot(h["x"] - robot_xy[0], h["y"] - robot_xy[1]))
            if dist < self.config.min_human_clearance_m:
                return False, f"人体近距 {h['id']} {dist:.2f}m < {self.config.min_human_clearance_m:.2f}m"
        return True, ""
