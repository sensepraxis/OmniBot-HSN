"""社交路径规划：网格 A*，对比几何最短路与社交代价路径。"""

from __future__ import annotations

import heapq
import math
from typing import Any

from omnibot_hsn.config import OmniBotHSNConfig
from omnibot_hsn.social.social_costmap import SocialCostmapBuilder


class SocialPathPlanner:
    def __init__(self, config: OmniBotHSNConfig, costmap: SocialCostmapBuilder) -> None:
        self.config = config
        self.costmap = costmap

    def plan(
        self,
        start_xy: tuple[float, float],
        goal_xy: tuple[float, float],
        social_grid: list[list[float]],
        prefer_right: bool = True,
    ) -> dict[str, Any]:
        geo = self._astar(start_xy, goal_xy, social_grid, use_social=False, prefer_right=prefer_right)
        soc = self._astar(start_xy, goal_xy, social_grid, use_social=True, prefer_right=prefer_right)
        return {
            "geometric_path_xy": geo["path"],
            "social_path_xy": soc["path"],
            "path_xy": soc["path"],
            "geometric_cost": geo["cost"],
            "social_cost": soc["cost"],
            "expanded": soc["expanded"],
            "success": bool(soc["path"]),
        }

    def _astar(
        self,
        start_xy: tuple[float, float],
        goal_xy: tuple[float, float],
        grid: list[list[float]],
        use_social: bool,
        prefer_right: bool,
    ) -> dict[str, Any]:
        sc, sr = self.costmap.world_to_grid(*start_xy)
        gc, gr = self.costmap.world_to_grid(*goal_xy)
        if self.costmap.is_blocked(sc, sr, grid) or self.costmap.is_blocked(gc, gr, grid):
            # 若起终点落在障碍上，尝试邻域松弛
            sc, sr = self._nearest_free(sc, sr, grid)
            gc, gr = self._nearest_free(gc, gr, grid)

        def h(c: int, r: int) -> float:
            return math.hypot(c - gc, r - gr)

        open_heap: list[tuple[float, int, int, int]] = []
        heapq.heappush(open_heap, (h(sc, sr), 0, sc, sr))
        came: dict[tuple[int, int], tuple[int, int] | None] = {(sc, sr): None}
        gscore: dict[tuple[int, int], float] = {(sc, sr): 0.0}
        expanded = 0
        found = False

        neighbors = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        if prefer_right:
            neighbors = [(1, 0), (1, 1), (1, -1), (0, 1), (0, -1), (-1, 0), (-1, 1), (-1, -1)]

        while open_heap and expanded < 12000:
            _, _, c, r = heapq.heappop(open_heap)
            expanded += 1
            if c == gc and r == gr:
                found = True
                break
            for dc, dr in neighbors:
                nc, nr = c + dc, r + dr
                if not (0 <= nc < self.costmap.cols and 0 <= nr < self.costmap.rows):
                    continue
                cell = grid[nr][nc]
                if cell >= self.config.obstacle_cost * 0.5:
                    continue
                step = math.hypot(dc, dr)
                social_pen = cell if use_social else 0.0
                # 右侧通行轻微偏好：向左（-y 在本地图是上）不额外惩罚；对向避让时偏向 +y 偏移在 etiquette 中处理
                tentative = gscore[(c, r)] + step + social_pen * 0.08
                key = (nc, nr)
                if tentative < gscore.get(key, 1e18):
                    gscore[key] = tentative
                    came[key] = (c, r)
                    f = tentative + h(nc, nr)
                    heapq.heappush(open_heap, (f, expanded, nc, nr))

        path: list[list[float]] = []
        cost = gscore.get((gc, gr), 1e18)
        if found:
            cur: tuple[int, int] | None = (gc, gr)
            rev: list[tuple[int, int]] = []
            while cur is not None:
                rev.append(cur)
                cur = came.get(cur)
            rev.reverse()
            path = [[round(x, 3), round(y, 3)] for x, y in (self.costmap.grid_to_world(c, r) for c, r in rev)]
            # 保证首尾贴近真实起终点
            if path:
                path[0] = [round(start_xy[0], 3), round(start_xy[1], 3)]
                path[-1] = [round(goal_xy[0], 3), round(goal_xy[1], 3)]
        return {"path": path, "cost": round(cost if found else -1, 3), "expanded": expanded}

    def _nearest_free(self, c: int, r: int, grid: list[list[float]]) -> tuple[int, int]:
        if not self.costmap.is_blocked(c, r, grid):
            return c, r
        for rad in range(1, 8):
            for dc in range(-rad, rad + 1):
                for dr in range(-rad, rad + 1):
                    nc, nr = c + dc, r + dr
                    if 0 <= nc < self.costmap.cols and 0 <= nr < self.costmap.rows:
                        if not self.costmap.is_blocked(nc, nr, grid):
                            return nc, nr
        return c, r
