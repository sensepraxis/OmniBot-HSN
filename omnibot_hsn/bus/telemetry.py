"""会话遥测与回放记录。"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from omnibot_hsn.schemas.actions import OrchestratedNavOutput


class TelemetryRecorder:
    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.records: list[dict[str, Any]] = []

    def build_metrics(
        self,
        *,
        perception_ms: float,
        planning_ms: float,
        etiquette_ms: float,
        human_count: int,
        social_cost: float,
    ) -> dict[str, Any]:
        e2e = perception_ms + planning_ms + etiquette_ms
        return {
            "perception_ms": round(perception_ms, 2),
            "planning_ms": round(planning_ms, 2),
            "etiquette_ms": round(etiquette_ms, 2),
            "e2e_ms": round(e2e, 2),
            "human_count": human_count,
            "social_cost": social_cost,
        }

    def record(self, output: OrchestratedNavOutput) -> None:
        row = {
            "ts": time.time(),
            "turn_id": output.turn_id,
            "fsm_state": output.fsm_state.value,
            "event": output.etiquette_event,
            "metrics": output.metrics,
            "safety_ok": output.safety_ok,
        }
        self.records.append(row)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def summary(self) -> dict[str, Any]:
        if not self.records:
            return {"turns": 0}
        e2e = [r["metrics"].get("e2e_ms", 0) for r in self.records]
        return {
            "turns": len(self.records),
            "avg_e2e_ms": round(sum(e2e) / len(e2e), 2),
            "last_state": self.records[-1]["fsm_state"],
            "last_event": self.records[-1]["event"],
        }
