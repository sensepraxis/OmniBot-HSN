"""决策与编排输出契约。"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class NavState(str, Enum):
    IDLE = "IDLE"
    APPROACHING = "APPROACHING"
    PLANNING = "PLANNING"
    NAVIGATING = "NAVIGATING"
    YIELDING = "YIELDING"
    PASSING = "PASSING"
    ESCORTING = "ESCORTING"
    SAFETY_HOLD = "SAFETY_HOLD"
    ARRIVED = "ARRIVED"


class EscortMode(str, Enum):
    NONE = "none"
    LEAD = "lead"
    SIDE = "side"
    FOLLOW = "follow"
    APPROACH = "approach"


class OrchestratedNavOutput(BaseModel):
    turn_id: int
    fsm_state: NavState
    escort_mode: EscortMode = EscortMode.NONE
    tts_text: str = ""
    expression: str = "smile"
    etiquette_event: str = ""
    safety_ok: bool = True
    safety_reason: str = ""
    path_xy: list[list[float]] = Field(default_factory=list)
    social_path_xy: list[list[float]] = Field(default_factory=list)
    geometric_path_xy: list[list[float]] = Field(default_factory=list)
    predicted_humans: list[dict[str, Any]] = Field(default_factory=list)
    proxemic_summary: dict[str, Any] = Field(default_factory=dict)
    costmap_meta: dict[str, Any] = Field(default_factory=dict)
    robot_state: dict[str, Any] = Field(default_factory=dict)
    timeline: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    observation: dict[str, Any] = Field(default_factory=dict)
