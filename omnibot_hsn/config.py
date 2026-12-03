"""全局配置：近体学阈值、规划分辨率、安全护栏与服务端口。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv_if_exists(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv_if_exists(PROJECT_ROOT / ".env")


@dataclass(slots=True)
class OmniBotHSNConfig:
    host: str = os.getenv("OMNIBOT_HSN_HOST", "127.0.0.1")
    port: int = int(os.getenv("OMNIBOT_HSN_PORT", "8200"))

    # 近体学分区 (Hall 1966, 米)
    intimate_m: float = float(os.getenv("OMNIBOT_HSN_INTIMATE_M", "0.45"))
    personal_m: float = float(os.getenv("OMNIBOT_HSN_PERSONAL_M", "1.20"))
    social_m: float = float(os.getenv("OMNIBOT_HSN_SOCIAL_M", "3.60"))
    public_m: float = float(os.getenv("OMNIBOT_HSN_PUBLIC_M", "7.50"))

    # 规划
    grid_resolution_m: float = float(os.getenv("OMNIBOT_HSN_GRID_RES_M", "0.25"))
    predict_horizon_sec: float = float(os.getenv("OMNIBOT_HSN_PREDICT_HORIZON_SEC", "2.5"))
    social_cost_weight: float = float(os.getenv("OMNIBOT_HSN_SOCIAL_COST_W", "2.4"))
    obstacle_cost: float = 1000.0

    # 伴行
    escort_side_offset_m: float = float(os.getenv("OMNIBOT_HSN_ESCORT_SIDE_M", "0.85"))
    escort_follow_gap_m: float = float(os.getenv("OMNIBOT_HSN_ESCORT_FOLLOW_M", "1.35"))
    escort_lead_gap_m: float = float(os.getenv("OMNIBOT_HSN_ESCORT_LEAD_M", "1.50"))
    max_linear_vel_mps: float = float(os.getenv("OMNIBOT_HSN_MAX_VEL_MPS", "0.70"))

    # 安全护栏
    min_obstacle_dist_m: float = float(os.getenv("OMNIBOT_HSN_MIN_OBSTACLE_M", "0.55"))
    min_human_clearance_m: float = float(os.getenv("OMNIBOT_HSN_MIN_HUMAN_M", "0.50"))

    map_path: Path = PROJECT_ROOT / "data" / "campus_map.json"
    telemetry_log_path: Path = PROJECT_ROOT / "logs" / "session_replay.jsonl"


DEFAULT_CONFIG = OmniBotHSNConfig()
