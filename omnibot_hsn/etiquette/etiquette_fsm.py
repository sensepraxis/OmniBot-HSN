"""礼仪仲裁：会车让行、门口避让、接近礼仪与状态机切换。"""

from __future__ import annotations

import math
from typing import Any

from omnibot_hsn.config import OmniBotHSNConfig
from omnibot_hsn.schemas.actions import EscortMode, NavState
from omnibot_hsn.schemas.events import ProxemicZone


class EtiquetteArbiter:
    def __init__(self, config: OmniBotHSNConfig) -> None:
        self.config = config
        self.state = NavState.IDLE

    def reset(self) -> None:
        self.state = NavState.IDLE

    def decide(
        self,
        *,
        escort_mode: EscortMode,
        safety_ok: bool,
        safety_reason: str,
        path_ok: bool,
        path_len: int,
        proxemic: dict[str, Any],
        humans: list[dict[str, Any]],
        robot_xy: tuple[float, float],
        goal_xy: tuple[float, float],
        doorways: list[dict[str, Any]],
        prefer_right: bool,
    ) -> dict[str, Any]:
        if not safety_ok:
            self.state = NavState.SAFETY_HOLD
            return self._pack(
                event="safety_hold",
                tts="前方过近，我先停下保证安全。",
                expression="alert",
                speed=0.0,
                yield_pose=None,
                extra={"safety_reason": safety_reason},
            )

        focus = proxemic.get("focus")
        # 门口让行
        door_event = self._check_doorway_yield(humans, robot_xy, doorways)
        if door_event:
            self.state = NavState.YIELDING
            return self._pack(
                event="doorway_yield",
                tts="门口有人进出，我先让一下。",
                expression="blink_ack",
                speed=0.0,
                yield_pose=door_event["wait_xy"],
                extra=door_event,
            )

        # 走廊对向会车
        pass_event = self._check_corridor_pass(humans, robot_xy, goal_xy, prefer_right)
        if pass_event and pass_event["should_yield"]:
            self.state = NavState.YIELDING
            return self._pack(
                event="corridor_yield",
                tts="对向有人，我靠右减速让行。",
                expression="blink_ack",
                speed=0.15,
                yield_pose=pass_event["offset_xy"],
                extra=pass_event,
            )
        if pass_event and pass_event.get("passing"):
            self.state = NavState.PASSING
            return self._pack(
                event="corridor_pass",
                tts="谢谢，我继续前行。",
                expression="smile",
                speed=0.4,
                yield_pose=None,
                extra=pass_event,
            )

        if escort_mode == EscortMode.APPROACH:
            zone = (focus or {}).get("proxemic_zone", ProxemicZone.FAR.value)
            if zone in {ProxemicZone.INTIMATE.value, ProxemicZone.PERSONAL.value}:
                self.state = NavState.ARRIVED
                name = (focus or {}).get("id", "访客")
                return self._pack(
                    event="polite_greet",
                    tts=f"您好，我是礼行智导服务机器人，很高兴为您服务。",
                    expression="smile",
                    speed=0.0,
                    yield_pose=None,
                    extra={"zone": zone, "visitor": name},
                )
            self.state = NavState.APPROACHING
            return self._pack(
                event="approach",
                tts="我这边过来啦，请稍等。",
                expression="smile",
                speed=0.35,
                yield_pose=None,
                extra={"zone": zone},
            )

        if escort_mode in {EscortMode.SIDE, EscortMode.FOLLOW, EscortMode.LEAD}:
            self.state = NavState.ESCORTING
            mode_cn = {"side": "并肩", "follow": "跟随", "lead": "领航"}[escort_mode.value]
            return self._pack(
                event=f"escort_{escort_mode.value}",
                tts=f"好的，我们{mode_cn}前往目标。",
                expression="smile",
                speed=0.45 if escort_mode != EscortMode.FOLLOW else 0.4,
                yield_pose=None,
                extra={},
            )

        if path_ok and path_len > 1:
            # 到达判定
            if math.hypot(goal_xy[0] - robot_xy[0], goal_xy[1] - robot_xy[1]) < 0.45:
                self.state = NavState.ARRIVED
                return self._pack(
                    event="arrived",
                    tts="我们已经到达目标位置。",
                    expression="smile",
                    speed=0.0,
                    yield_pose=None,
                    extra={},
                )
            self.state = NavState.NAVIGATING
            return self._pack(
                event="navigate",
                tts="已按社交路径规划出发，尽量不打扰周围行人。",
                expression="smile",
                speed=0.5,
                yield_pose=None,
                extra={},
            )

        self.state = NavState.PLANNING if path_ok else NavState.IDLE
        return self._pack(
            event="idle" if path_ok else "plan_fail",
            tts="我在这儿，需要我带路或伴行吗？" if path_ok else "当前无法规划到目标，请换一个目的地。",
            expression="smile",
            speed=0.0,
            yield_pose=None,
            extra={},
        )

    def _check_doorway_yield(
        self,
        humans: list[dict[str, Any]],
        robot_xy: tuple[float, float],
        doorways: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        for door in doorways:
            dx = door["x"] + door["w"] / 2
            dy = door["y"] + door["h"] / 2
            if math.hypot(robot_xy[0] - dx, robot_xy[1] - dy) > 3.2:
                continue
            for h in humans:
                if math.hypot(h["x"] - dx, h["y"] - dy) < 1.6:
                    # 在门外侧等待
                    wait_x = door["x"] - 1.1
                    wait_y = dy
                    return {
                        "door_id": door["id"],
                        "human_id": h["id"],
                        "wait_xy": (round(wait_x, 3), round(wait_y, 3)),
                    }
        return None

    def _check_corridor_pass(
        self,
        humans: list[dict[str, Any]],
        robot_xy: tuple[float, float],
        goal_xy: tuple[float, float],
        prefer_right: bool,
    ) -> dict[str, Any] | None:
        # 仅在走廊区域（约 x>=9.5）检测对向会车，避免大厅误触发
        if robot_xy[0] < 9.5:
            return None
        to_goal = (goal_xy[0] - robot_xy[0], goal_xy[1] - robot_xy[1])
        goal_norm = math.hypot(*to_goal) or 1e-6
        to_unit = (to_goal[0] / goal_norm, to_goal[1] / goal_norm)
        for h in humans:
            rel = (h["x"] - robot_xy[0], h["y"] - robot_xy[1])
            dist = math.hypot(*rel)
            if dist < 0.8 or dist > 4.5:
                continue
            # 对向：行人速度在目标方向上的分量明显为负
            closing_speed = h["vx"] * to_unit[0] + h["vy"] * to_unit[1]
            toward = rel[0] * to_unit[0] + rel[1] * to_unit[1]
            lateral = abs(rel[0] * (-to_unit[1]) + rel[1] * to_unit[0])
            if toward <= 0.2 or lateral > 1.8:
                continue
            if closing_speed < -0.2:
                side = 0.55 if prefer_right else -0.55
                ox = robot_xy[0]
                oy = robot_xy[1] + side
                should_yield = dist < 2.8
                return {
                    "human_id": h["id"],
                    "dist_m": round(dist, 3),
                    "should_yield": should_yield,
                    "passing": not should_yield,
                    "offset_xy": (round(ox, 3), round(oy, 3)),
                }
        return None

    def _pack(
        self,
        *,
        event: str,
        tts: str,
        expression: str,
        speed: float,
        yield_pose: tuple[float, float] | None,
        extra: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "state": self.state,
            "event": event,
            "tts": tts,
            "expression": expression,
            "speed": speed,
            "yield_pose": yield_pose,
            "extra": extra,
        }
