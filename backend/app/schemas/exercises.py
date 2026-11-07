import uuid
from typing import Any

from app.schemas.common import Num, Out


class ExerciseOut(Out):
    id: uuid.UUID
    code: str
    name: str
    camera_view: str
    measured_joint: str
    default_target_angle: Num | None
    is_active: bool


class MistakeOut(Out):
    code: str
    dimension: str
    weight: Num
    label: str
    message: str


class ExerciseDetailOut(ExerciseOut):
    purpose: str | None
    muscles: list[str]
    steps: list[str]
    setup_hint: str | None
    demo_video_url: str | None
    rules: dict[str, Any]
    rules_version: int
    mistakes: list[MistakeOut]
