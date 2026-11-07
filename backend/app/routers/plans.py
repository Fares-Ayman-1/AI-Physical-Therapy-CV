import uuid

from fastapi import APIRouter

from app.core.deps import DB, Therapist
from app.schemas.common import Lang
from app.schemas.plans import PlanIn, PlanOut
from app.services import plan_service as plans
from app.services.common import lang_of

router = APIRouter(prefix="/plans", tags=["plans"])


@router.get("/{plan_id}", response_model=PlanOut, summary="One plan of one of my patients")
def get_plan(plan_id: uuid.UUID, therapist: Therapist, db: DB, lang: Lang | None = None):
    return plans.get_plan(db, therapist, plan_id, lang_of(therapist, lang))


@router.put("/{plan_id}", response_model=PlanOut, summary="Replace the plan's weeks (locked weeks stay as they are)",
            responses={409: {"description": "week_locked or plan_closed"}})
def update_plan(plan_id: uuid.UUID, body: PlanIn, therapist: Therapist, db: DB, lang: Lang | None = None):
    return plans.update_plan(db, therapist, plan_id, body, lang_of(therapist, lang))


@router.post("/{plan_id}/publish", response_model=PlanOut,
             summary="Publish a draft to the patient; their previous active plan is completed",
             responses={409: {"description": "not_a_draft or empty_plan"}})
def publish_plan(plan_id: uuid.UUID, therapist: Therapist, db: DB, lang: Lang | None = None):
    return plans.publish_plan(db, therapist, plan_id, lang_of(therapist, lang))
