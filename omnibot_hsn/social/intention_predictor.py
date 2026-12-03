"""短时轨迹预测：匀速外推 + 门口进出意图修正。"""

from __future__ import annotations

from typing import Any

from omnibot_hsn.config import OmniBotHSNConfig


class IntentionPredictor:
    def __init__(self, config: OmniBotHSNConfig) -> None:
        self.config = config

    def predict(self, humans: list[dict[str, Any]], steps: int = 5) -> list[dict[str, Any]]:
        dt = self.config.predict_horizon_sec / max(steps, 1)
        out: list[dict[str, Any]] = []
        for h in humans:
            vx, vy = float(h["vx"]), float(h["vy"])
            if h.get("intent") == "exit_door" and abs(vx) + abs(vy) < 0.05:
                vx, vy = -0.35, 0.0
            traj = []
            x, y = float(h["x"]), float(h["y"])
            for i in range(1, steps + 1):
                x2 = x + vx * dt * i
                y2 = y + vy * dt * i
                traj.append([round(x2, 3), round(y2, 3)])
            out.append(
                {
                    "id": h["id"],
                    "trajectory": traj,
                    "horizon_sec": self.config.predict_horizon_sec,
                    "intent": h.get("intent") or ("moving" if (abs(vx) + abs(vy)) > 0.05 else "standing"),
                }
            )
        return out
