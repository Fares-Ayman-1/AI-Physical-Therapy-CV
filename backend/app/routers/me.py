"""The signed-in patient's own data. Patients only."""
from fastapi import APIRouter, status

from app.core.deps import DB, Paging, Patient
from app.schemas.auth import UserOut
from app.schemas.common import Lang, Page
from app.schemas.me import ConsentIn, SettingsIn, SettingsOut, TodayOut
from app.schemas.patients import ProgressOut, SessionListItem
from app.schemas.plans import PlanOut
from app.services import me_service, patient_service
from app.services.common import lang_of

router = APIRouter(prefix="/me", tags=["me (patient)"])


@router.get("/today", response_model=TodayOut, summary="Today's exercises from the current plan week")
def today(patient: Patient, db: DB, lang: Lang | None = None):
    return me_service.today_view(db, patient, lang_of(patient, lang))


@router.get("/plan", response_model=PlanOut, summary="My active plan",
            responses={404: {"description": "No active plan"}})
def plan(patient: Patient, db: DB, lang: Lang | None = None):
    return me_service.my_plan(db, patient, lang_of(patient, lang))


@router.get("/progress", response_model=ProgressOut, summary="My best angle, accuracy and pain per week")
def progress(patient: Patient, db: DB, lang: Lang | None = None):
    return patient_service.progress(db, patient.id, lang_of(patient, lang))


@router.get("/sessions", response_model=Page[SessionListItem], summary="My sessions, newest first")
def sessions(patient: Patient, db: DB, page: Paging, lang: Lang | None = None):
    data, total = patient_service.list_sessions(db, patient.id, lang_of(patient, lang), page.limit, page.offset)
    return {"data": data, "pagination": {"limit": page.limit, "offset": page.offset, "total": total}}


@router.get("/settings", response_model=SettingsOut, summary="My language, voice and display settings")
def get_settings(patient: Patient, db: DB):
    return me_service.get_settings(db, patient)


@router.patch("/settings", response_model=SettingsOut, summary="Change my settings (only the fields sent)")
def update_settings(body: SettingsIn, patient: Patient, db: DB):
    return me_service.update_settings(db, patient, body)


@router.post("/consents", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             summary="Give the welcome-screen consent (both boxes)")
def consents(body: ConsentIn, patient: Patient, db: DB):
    me_service.give_consent(db, patient)
    return UserOut.model_validate(patient).model_copy(update={"needs_consent": False})
