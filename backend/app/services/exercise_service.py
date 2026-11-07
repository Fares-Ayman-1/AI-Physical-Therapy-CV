"""The exercise library, in the reader's language. Read-only in the app (seeded by the team)."""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import not_found
from app.models import Exercise, ExerciseError
from app.services.common import error_texts


def _texts(ex: Exercise, lang: str):
    return next((t for t in ex.translations if t.lang == lang), ex.translations[0])


def list_exercises(db: Session, lang: str, limit: int, offset: int, include_inactive: bool) -> tuple[list[dict], int]:
    q = select(Exercise).options(selectinload(Exercise.translations))
    if not include_inactive:
        q = q.where(Exercise.is_active)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(Exercise.code).limit(limit).offset(offset)).all()
    return [{**_base(ex), "name": _texts(ex, lang).name} for ex in rows], total


def _base(ex: Exercise) -> dict:
    return {"id": ex.id, "code": ex.code, "camera_view": ex.camera_view, "measured_joint": ex.measured_joint,
            "default_target_angle": ex.default_target_angle, "is_active": ex.is_active}


def get_exercise(db: Session, exercise_id: uuid.UUID, lang: str) -> dict:
    ex = db.scalar(select(Exercise).where(Exercise.id == exercise_id)
                   .options(selectinload(Exercise.translations), selectinload(Exercise.errors)))
    if ex is None:
        raise not_found("Exercise")
    t = _texts(ex, lang)
    texts = error_texts(db, lang)
    mistakes = [{"code": e.code, "dimension": e.dimension, "weight": e.weight,
                 "label": texts.get(e.id, (e.code, ""))[0], "message": texts.get(e.id, ("", ""))[1]}
                for e in sorted(ex.errors, key=lambda e: -e.weight)]
    return {**_base(ex), "name": t.name, "purpose": t.purpose, "muscles": t.muscles, "steps": t.steps,
            "setup_hint": t.setup_hint, "demo_video_url": ex.demo_video_url, "rules": ex.rules,
            "rules_version": ex.rules_version, "mistakes": mistakes}


def error_ids_by_code(db: Session, exercise_id: uuid.UUID) -> dict[str, uuid.UUID]:
    return dict(db.execute(select(ExerciseError.code, ExerciseError.id)
                           .where(ExerciseError.exercise_id == exercise_id)).all())
