"""A physiotherapist's patients and their plans, progress, sessions and notes. Therapists only; every route checks
that the patient is the caller's own (404 otherwise)."""
import uuid

from fastapi import APIRouter, Query, Request, status

from app.core.deps import DB, Paging, Therapist
from app.core.ratelimit import NEW_PATIENTS_LIMIT, limiter, user_key
from app.schemas.common import Lang, Message, Page
from app.schemas.patients import (
    NoteIn,
    NoteOut,
    PatientCreateIn,
    PatientListItem,
    PatientOut,
    PatientUpdateIn,
    ProgressOut,
    SessionListItem,
)
from app.schemas.plans import PlanIn, PlanOut
from app.services import patient_service as patients
from app.services import plan_service as plans
from app.services.common import lang_of, owned_profile

router = APIRouter(prefix="/patients", tags=["patients"])


def _page(data, total, page):
    return {"data": data, "pagination": {"limit": page.limit, "offset": page.offset, "total": total}}


@router.get("", response_model=Page[PatientListItem], summary="My patients, with week, adherence and status")
def list_patients(therapist: Therapist, db: DB, page: Paging,
                  search: str | None = Query(None, max_length=80, description="Part of a name or condition.")):
    return _page(*patients.list_patients(db, therapist, search, page.limit, page.offset), page)


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED,
             summary="Add a patient; an invitation e-mail is sent",
             responses={409: {"description": "email_in_use"}, 429: {"description": "rate_limited (per therapist)"}})
@limiter.limit(NEW_PATIENTS_LIMIT, key_func=user_key)
def create_patient(request: Request, body: PatientCreateIn, therapist: Therapist, db: DB):
    return patients.create_patient(db, therapist, body)


@router.get("/{patient_id}", response_model=PatientOut, summary="One of my patients")
def get_patient(patient_id: uuid.UUID, therapist: Therapist, db: DB):
    return patients.get_patient(db, therapist, patient_id)


@router.patch("/{patient_id}", response_model=PatientOut, summary="Change a patient's details")
def update_patient(patient_id: uuid.UUID, body: PatientUpdateIn, therapist: Therapist, db: DB):
    return patients.update_patient(db, therapist, patient_id, body)


@router.post("/{patient_id}/invitation", response_model=Message, status_code=status.HTTP_202_ACCEPTED,
             summary="Send the invitation e-mail again", responses={409: {"description": "already_joined"}})
def resend_invitation(patient_id: uuid.UUID, therapist: Therapist, db: DB):
    patients.resend_invitation(db, therapist, patient_id)
    return Message(message="The invitation was sent again.")


@router.get("/{patient_id}/progress", response_model=ProgressOut,
            summary="Best angle, accuracy and pain per plan week, for each exercise")
def progress(patient_id: uuid.UUID, therapist: Therapist, db: DB, lang: Lang | None = None):
    owned_profile(db, therapist, patient_id)
    return patients.progress(db, patient_id, lang_of(therapist, lang))


@router.get("/{patient_id}/sessions", response_model=Page[SessionListItem],
            summary="A patient's sessions, newest first")
def sessions(patient_id: uuid.UUID, therapist: Therapist, db: DB, page: Paging, lang: Lang | None = None):
    owned_profile(db, therapist, patient_id)
    return _page(*patients.list_sessions(db, patient_id, lang_of(therapist, lang), page.limit, page.offset), page)


@router.get("/{patient_id}/plans", response_model=Page[PlanOut], summary="A patient's plans, newest first")
def list_plans(patient_id: uuid.UUID, therapist: Therapist, db: DB, page: Paging, lang: Lang | None = None):
    return _page(*plans.list_plans(db, therapist, patient_id, lang_of(therapist, lang), page.limit, page.offset),
                 page)


@router.post("/{patient_id}/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED,
             summary="Create a draft plan", responses={422: {"description": "validation_error or unknown_exercise"}})
def create_plan(patient_id: uuid.UUID, body: PlanIn, therapist: Therapist, db: DB, lang: Lang | None = None):
    return plans.create_plan(db, therapist, patient_id, body, lang_of(therapist, lang))


@router.get("/{patient_id}/notes", response_model=Page[NoteOut], summary="My private notes on a patient")
def list_notes(patient_id: uuid.UUID, therapist: Therapist, db: DB, page: Paging):
    return _page(*patients.list_notes(db, therapist, patient_id, page.limit, page.offset), page)


@router.post("/{patient_id}/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED,
             summary="Add a private note, optionally about one session")
def add_note(patient_id: uuid.UUID, body: NoteIn, therapist: Therapist, db: DB):
    return patients.add_note(db, therapist, patient_id, body.body, body.session_id)
