import uuid

from fastapi import APIRouter, BackgroundTasks, Response, status

from app.core.deps import DB, CurrentUser, Patient
from app.schemas.common import Lang
from app.schemas.sessions import PainIn, PainOut, SessionIn, SessionReportOut
from app.services import session_service
from app.services.common import lang_of

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionReportOut, status_code=status.HTTP_201_CREATED,
             summary="Save a finished exercise (patients); sending the same client_id again returns 200",
             responses={200: {"description": "Already saved (same client_id)"}, 404: {"description": "not_found"},
                        422: {"description": "validation_error, unknown_mistake, too_many_sets, time_in_future"}})
def create_session(body: SessionIn, patient: Patient, db: DB, response: Response, background: BackgroundTasks):
    # the language model's summary is written after this answer is sent; until then the template's is saved
    report, created = session_service.create_session(db, patient, body, later=background.add_task)
    if not created:
        response.status_code = status.HTTP_200_OK
    return report


@router.post("/{session_id}/pain", response_model=PainOut, status_code=status.HTTP_201_CREATED,
             summary="The 0-10 pain score after the exercise (patients)",
             responses={409: {"description": "pain_already_logged"}})
def add_pain(session_id: uuid.UUID, body: PainIn, patient: Patient, db: DB):
    return session_service.add_pain(db, patient, session_id, body.pain, body.note)


@router.get("/{session_id}", response_model=SessionReportOut,
            summary="A session report: every rep, the mistakes and the summary (the patient or their therapist)")
def get_session(session_id: uuid.UUID, user: CurrentUser, db: DB, lang: Lang | None = None):
    return session_service.report(db, user, session_id, lang_of(user, lang))
