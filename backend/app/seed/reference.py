"""Load the exercise library and the alert rules. Safe to run again: rows are matched by their codes and updated."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import AlertRule, Exercise, ExerciseError, ExerciseErrorTranslation, ExerciseTranslation
from app.seed.library import ALERT_RULES, EXERCISES


def _upsert(db: Session, model, rows: list[dict], keys: list[str]) -> None:
    if not rows:
        return
    stmt = insert(model).values(rows)
    stmt = stmt.on_conflict_do_update(index_elements=keys,
                                      set_={c: stmt.excluded[c] for c in rows[0] if c not in keys})
    db.execute(stmt)


def seed_reference(db: Session) -> dict:
    for ex in EXERCISES:
        rules = {**ex["rules"], "errors": [e["detect"] for e in ex["errors"]]} if ex["errors"] else ex["rules"]
        _upsert(db, Exercise, [{"code": ex["code"], "camera_view": ex["camera_view"],
                                "measured_joint": ex["measured_joint"],
                                "default_target_angle": ex["default_target_angle"], "rules": rules,
                                "rules_version": ex.get("rules_version", 1), "is_active": ex["is_active"]}],
                ["code"])
        exercise_id = db.scalar(select(Exercise.id).where(Exercise.code == ex["code"]))
        _upsert(db, ExerciseTranslation, [{"exercise_id": exercise_id, "lang": lang, **texts}
                                          for lang, texts in ex["texts"].items()], ["exercise_id", "lang"])
        for err in ex["errors"]:
            _upsert(db, ExerciseError, [{"exercise_id": exercise_id, "code": err["code"],
                                         "dimension": err["dimension"], "weight": err["weight"]}],
                    ["exercise_id", "code"])
            error_id = db.scalar(select(ExerciseError.id).where(ExerciseError.exercise_id == exercise_id,
                                                                ExerciseError.code == err["code"]))
            _upsert(db, ExerciseErrorTranslation,
                    [{"exercise_error_id": error_id, "lang": lang, "label": label, "message": message}
                     for lang, (label, message) in err["texts"].items()], ["exercise_error_id", "lang"])
    _upsert(db, AlertRule, ALERT_RULES, ["code"])
    db.commit()
    return {"exercises": len(EXERCISES), "alert_rules": len(ALERT_RULES)}
