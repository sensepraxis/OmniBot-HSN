"""仿真底盘 HAL：位姿、导航目标与环境传感。"""

from __future__ import annotations

from typing import Any


class SimulatorRobotHAL:
    def __init__(self, start_xy: tuple[float, float] = (2.5, 6.0)) -> None:
        self.x, self.y = start_xy
        self.yaw_deg: float = 0.0
        self.nav_active: bool = False
        self.nav_target_id: str | None = None
        self.is_speaking: bool = False
        self.front_obstacle_dist_m: float = 2.5
        self.linear_vel_mps: float = 0.0

    def reset_to_lobby(self, start_xy: tuple[float, float] = (2.5, 6.0)) -> None:
        self.x, self.y = start_xy
        self.yaw_deg = 0.0
        self.nav_active = False
        self.nav_target_id = None
        self.is_speaking = False
        self.front_obstacle_dist_m = 2.5
        self.linear_vel_mps = 0.0

    def update_environment(self, front_obstacle_dist_m: float) -> None:
        self.front_obstacle_dist_m = front_obstacle_dist_m

    def set_pose(self, x: float, y: float, yaw_deg: float | None = None) -> None:
        self.x, self.y = x, y
        if yaw_deg is not None:
            self.yaw_deg = yaw_deg

    def start_nav(self, target_id: str | None, speed: float = 0.45) -> None:
        self.nav_active = True
        self.nav_target_id = target_id
        self.linear_vel_mps = speed

    def stop_nav(self, hold: bool = False) -> None:
        self.nav_active = False
        self.linear_vel_mps = 0.0
        if not hold:
            self.nav_target_id = None

    def speak(self, active: bool = True) -> None:
        self.is_speaking = active

    def get_robot_snapshot(self) -> dict[str, Any]:
        return {
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "yaw_deg": round(self.yaw_deg, 1),
            "nav_active": self.nav_active,
            "nav_target_id": self.nav_target_id,
            "is_speaking": self.is_speaking,
            "front_obstacle_dist_m": round(self.front_obstacle_dist_m, 3),
            "linear_vel_mps": round(self.linear_vel_mps, 3),
            "pose_label": f"({self.x:.1f}, {self.y:.1f}) · {self.yaw_deg:.0f}°",
        }
