"""行人感知：将近邻行人整理为跟踪帧并估计群体结构。"""

from __future__ import annotations

import math
from typing import Any

from omnibot_hsn.schemas.events import HumanPose


class PedestrianTracker:
    def process(self, humans: list[HumanPose], robot_xy: tuple[float, float]) -> dict[str, Any]:
        rx, ry = robot_xy
        tracked: list[dict[str, Any]] = []
        for h in humans:
            dist = math.hypot(h.x - rx, h.y - ry)
            speed = math.hypot(h.vx, h.vy)
            heading = math.degrees(math.atan2(h.vy, h.vx)) if speed > 1e-3 else 0.0
            tracked.append(
                {
                    "id": h.id,
                    "x": h.x,
                    "y": h.y,
                    "vx": h.vx,
                    "vy": h.vy,
                    "speed": round(speed, 3),
                    "heading_deg": round(heading, 1),
                    "dist_to_robot_m": round(dist, 3),
                    "group": h.group,
                    "role": h.role,
                    "intent": h.intent,
                }
            )
        tracked.sort(key=lambda item: item["dist_to_robot_m"])

        groups: dict[str, list[str]] = {}
        for item in tracked:
            gid = item.get("group")
            if gid:
                groups.setdefault(gid, []).append(item["id"])

        nearest = tracked[0] if tracked else None
        return {
            "humans": tracked,
            "count": len(tracked),
            "groups": groups,
            "nearest": nearest,
            "crowd_density": round(min(1.0, len(tracked) / 8.0), 3),
        }
