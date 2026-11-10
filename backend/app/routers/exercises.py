import uuid

from fastapi import APIRouter, Query

from app.core.deps import DB, CurrentUser, Paging
from app.schemas.common import Lang, Page
from app.schemas.exercises import ExerciseDetailOut, ExerciseOut
from app.services import exercise_service
from app.services.common import lang_of

router = APIRouter(prefix="/exercises", tags=["exercises"])


@router.get("", response_model=Page[ExerciseOut],
            summary="The exercise library (planned exercises only for therapists)")
def list_exercises(user: CurrentUser, db: DB, page: Paging, lang: Lang | None = None,
                   include_inactive: bool = Query(False, description="Therapists: also planned, inactive exercises.")):
    data, total = exercise_service.list_exercises(db, lang_of(user, lang), page.limit, page.offset,
                                                  include_inactive and user.role == "therapist")
    return {"data": data, "pagination": {"limit": page.limit, "offset": page.offset, "total": total}}


@router.get("/{exercise_id}", response_model=ExerciseDetailOut,
            summary="One exercise: guide texts, rules for the live session, and its mistakes")
def get_exercise(exercise_id: uuid.UUID, user: CurrentUser, db: DB, lang: Lang | None = None):
    return exercise_service.get_exercise(db, exercise_id, lang_of(user, lang))
