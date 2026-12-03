"""社交代价地图：静态障碍 + 近体学代价 + 群体中心惩罚 + 预测占用。"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from omnibot_hsn.config import OmniBotHSNConfig


class SocialCostmapBuilder:
    def __init__(self, config: OmniBotHSNConfig) -> None:
        self.config = config
        self.map_data = json.loads(Path(config.map_path).read_text(encoding="utf-8"))
        self.width_m = float(self.map_data["width_m"])
        self.height_m = float(self.map_data["height_m"])
        self.res = float(config.grid_resolution_m)
        self.cols = int(math.ceil(self.width_m / self.res))
        self.rows = int(math.ceil(self.height_m / self.res))
        self._static = self._build_static_layer()

    def _build_static_layer(self) -> list[list[float]]:
        grid = [[0.0 for _ in range(self.cols)] for _ in range(self.rows)]
        for obs in self.map_data.get("obstacles", []):
            self._paint_rect(grid, obs["x"], obs["y"], obs["w"], obs["h"], self.config.obstacle_cost)
        return grid

    def _paint_rect(
        self,
        grid: list[list[float]],
        x: float,
        y: float,
        w: float,
        h: float,
        value: float,
    ) -> None:
        c0 = max(0, int(x / self.res))
        r0 = max(0, int(y / self.res))
        c1 = min(self.cols - 1, int((x + w) / self.res))
        r1 = min(self.rows - 1, int((y + h) / self.res))
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                grid[r][c] = max(grid[r][c], value)

    def world_to_grid(self, x: float, y: float) -> tuple[int, int]:
        c = int(max(0, min(self.cols - 1, x / self.res)))
        r = int(max(0, min(self.rows - 1, y / self.res)))
        return c, r

    def grid_to_world(self, c: int, r: int) -> tuple[float, float]:
        return (c + 0.5) * self.res, (r + 0.5) * self.res

    def is_blocked(self, c: int, r: int, grid: list[list[float]] | None = None) -> bool:
        layer = grid if grid is not None else self._static
        if not (0 <= c < self.cols and 0 <= r < self.rows):
            return True
        return layer[r][c] >= self.config.obstacle_cost * 0.5

    def build(
        self,
        humans: list[dict[str, Any]],
        predicted: list[dict[str, Any]],
        groups: dict[str, list[str]],
    ) -> tuple[list[list[float]], dict[str, Any]]:
        grid = [row[:] for row in self._static]
        personal = self.config.personal_m
        social = self.config.social_m
        weight = self.config.social_cost_weight

        # 当前行人近体学代价
        for h in humans:
            self._splat_gaussian(grid, h["x"], h["y"], personal, weight * 3.5)
            self._splat_gaussian(grid, h["x"], h["y"], social, weight * 1.2)

        # 预测轨迹占用
        for pred in predicted:
            for i, (px, py) in enumerate(pred.get("trajectory", [])):
                fade = 1.0 - i / max(len(pred["trajectory"]), 1)
                self._splat_gaussian(grid, px, py, personal * 0.85, weight * 2.0 * fade)

        # 群体中心：惩罚穿群
        id_map = {h["id"]: h for h in humans}
        for gid, members in groups.items():
            if len(members) < 2:
                continue
            xs = [id_map[m]["x"] for m in members if m in id_map]
            ys = [id_map[m]["y"] for m in members if m in id_map]
            if not xs:
                continue
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
            self._splat_gaussian(grid, cx, cy, personal * 1.4, weight * 4.5)

        meta = {
            "cols": self.cols,
            "rows": self.rows,
            "resolution_m": self.res,
            "width_m": self.width_m,
            "height_m": self.height_m,
            "max_cost": round(max(max(row) for row in grid), 3),
            "human_count": len(humans),
            "group_count": len(groups),
        }
        return grid, meta

    def _splat_gaussian(
        self,
        grid: list[list[float]],
        x: float,
        y: float,
        radius_m: float,
        peak: float,
    ) -> None:
        c0, r0 = self.world_to_grid(x, y)
        rad = max(1, int(radius_m / self.res) + 1)
        sigma = max(radius_m / 2.2, 1e-3)
        for r in range(max(0, r0 - rad), min(self.rows, r0 + rad + 1)):
            for c in range(max(0, c0 - rad), min(self.cols, c0 + rad + 1)):
                if self._static[r][c] >= self.config.obstacle_cost * 0.5:
                    continue
                wx, wy = self.grid_to_world(c, r)
                d2 = (wx - x) ** 2 + (wy - y) ** 2
                cost = peak * math.exp(-d2 / (2 * sigma * sigma))
                grid[r][c] += cost

    def downsample_heatmap(self, grid: list[list[float]], max_side: int = 48) -> list[list[float]]:
        """前端可视化用低分辨率热力（归一化到 0~1）。"""
        step_c = max(1, self.cols // max_side)
        step_r = max(1, self.rows // max_side)
        cap = self.config.obstacle_cost * 0.4
        heat: list[list[float]] = []
        for r in range(0, self.rows, step_r):
            row: list[float] = []
            for c in range(0, self.cols, step_c):
                v = grid[r][c]
                if v >= self.config.obstacle_cost * 0.5:
                    row.append(1.0)
                else:
                    row.append(round(min(1.0, v / max(cap, 1e-6)), 3))
            heat.append(row)
        return heat

    def waypoints(self) -> dict[str, Any]:
        return self.map_data.get("waypoints", {})

    def scenarios(self) -> dict[str, Any]:
        return self.map_data.get("scenarios", {})

    def obstacles(self) -> list[dict[str, Any]]:
        return list(self.map_data.get("obstacles", []))

    def doorways(self) -> list[dict[str, Any]]:
        return list(self.map_data.get("doorways", []))
