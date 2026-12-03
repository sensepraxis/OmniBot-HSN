"""近体学分区：按 Hall 距离判定当前与目标人的社交距离带。"""

from __future__ import annotations

import math
from typing import Any

from omnibot_hsn.config import OmniBotHSNConfig
from omnibot_hsn.schemas.events import ProxemicZone


class ProxemicAnalyzer:
    def __init__(self, config: OmniBotHSNConfig) -> None:
        self.config = config

    def classify(self, dist_m: float) -> ProxemicZone:
        if dist_m <= self.config.intimate_m:
            return ProxemicZone.INTIMATE
        if dist_m <= self.config.personal_m:
            return ProxemicZone.PERSONAL
        if dist_m <= self.config.social_m:
            return ProxemicZone.SOCIAL
        if dist_m <= self.config.public_m:
            return ProxemicZone.PUBLIC
        return ProxemicZone.FAR

    def analyze(
        self,
        robot_xy: tuple[float, float],
        humans: list[dict[str, Any]],
        focus_id: str | None = None,
    ) -> dict[str, Any]:
        rx, ry = robot_xy
        zones: dict[str, int] = {z.value: 0 for z in ProxemicZone}
        focus: dict[str, Any] | None = None

        for h in humans:
            dist = float(h.get("dist_to_robot_m") or math.hypot(h["x"] - rx, h["y"] - ry))
            zone = self.classify(dist)
            zones[zone.value] += 1
            item = {**h, "proxemic_zone": zone.value, "dist_m": round(dist, 3)}
            if focus_id and h["id"] == focus_id:
                focus = item
            elif focus is None and (h.get("role") in {"visitor", "companion"} or focus_id is None):
                if focus is None or dist < float(focus.get("dist_m", 1e9)):
                    focus = item

        return {
            "zones": zones,
            "focus": focus,
            "thresholds": {
                "intimate_m": self.config.intimate_m,
                "personal_m": self.config.personal_m,
                "social_m": self.config.social_m,
                "public_m": self.config.public_m,
            },
        }
