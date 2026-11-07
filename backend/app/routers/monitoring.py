"""The physiotherapist's dashboard, alerts and alert rules. Therapists only; alerts are always their own patients'."""
import uuid
from typing import Literal

from fastapi import APIRouter, Query

from app.core.deps import DB, Paging, Therapist
from app.schemas.common import Lang, Page
from app.schemas.monitoring import AlertOut, AlertRuleOut, DashboardOut, ResolveIn
from app.services import alert_service, dashboard_service
from app.services.common import lang_of

router = APIRouter(tags=["monitoring"])


@router.get("/dashboard", response_model=DashboardOut, summary="KPIs, alerts needing attention, recent sessions")
def dashboard(therapist: Therapist, db: DB, lang: Lang | None = None):
    return dashboard_service.dashboard(db, therapist, lang_of(therapist, lang))


@router.get("/alerts", response_model=Page[AlertOut], summary="My patients' alerts, most severe first")
def list_alerts(therapist: Therapist, db: DB, page: Paging,
                status: Literal["open", "resolved"] = "open",
                rule: str | None = Query(None, max_length=40, description="Only this rule, e.g. high_pain.")):
    data, total = alert_service.list_alerts(db, therapist, status, rule, page.limit, page.offset)
    return {"data": data, "pagination": {"limit": page.limit, "offset": page.offset, "total": total}}


@router.post("/alerts/{alert_id}/resolve", response_model=AlertOut, summary="Mark an alert resolved, with a note",
             responses={409: {"description": "already_resolved"}})
def resolve(alert_id: uuid.UUID, body: ResolveIn, therapist: Therapist, db: DB):
    return alert_service.resolve(db, therapist, alert_id, body.note)


@router.get("/alert-rules", response_model=Page[AlertRuleOut],
            summary="The alert rules and their thresholds (examples, to be agreed with a physiotherapist)")
def alert_rules(therapist: Therapist, db: DB, page: Paging):
    rules = alert_service.list_rules(db)
    return {"data": rules[page.offset:page.offset + page.limit],
            "pagination": {"limit": page.limit, "offset": page.offset, "total": len(rules)}}
