"""感知与请求数据契约。"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ProxemicZone(str, Enum):
    INTIMATE = "intimate"
    PERSONAL = "personal"
    SOCIAL = "social"
    PUBLIC = "public"
    FAR = "far"


class HumanPose(BaseModel):
    id: str
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    group: str | None = None
    role: str | None = None
    intent: str | None = None


class NavRequest(BaseModel):
    """工作台注入的导航 / 交互请求帧。"""

    scenario_hint: str = ""
    transcript: str = ""
    goal_id: str | None = None
    goal_xy: tuple[float, float] | None = None
    escort_mode: str = "none"
    companion_id: str | None = None
    approach_target_id: str | None = None
    humans: list[HumanPose] = Field(default_factory=list)
    front_obstacle_dist_m: float = 2.5
    crowd_density: float = 0.0
    prefer_right_pass: bool = True
    extra: dict[str, Any] = Field(default_factory=dict)
