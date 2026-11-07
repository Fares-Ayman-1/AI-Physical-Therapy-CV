"""dashboard views

Two read-only views the dashboards and progress charts read from:
- v_sessions: every session with its patient, therapist, plan week, exercise code, minutes, target and pain;
- v_open_alerts: unresolved alerts with the rule, severity, patient name and treating therapist.

Revision ID: 0006
Revises: 0005
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE VIEW v_sessions AS
        SELECT s.id               AS session_id,
               p.patient_id,
               pp.therapist_id,
               p.id               AS plan_id,
               pe.week_no,
               e.code             AS exercise_code,
               s.started_at,
               round(extract(epoch FROM s.ended_at - s.started_at) / 60) AS minutes,
               s.reps_total,
               s.reps_correct,
               s.best_angle,
               pe.target_angle,
               s.score,
               pl.pain
        FROM sessions s
        JOIN plan_exercises pe   ON pe.id = s.plan_exercise_id
        JOIN plans p             ON p.id = pe.plan_id
        JOIN patient_profiles pp ON pp.user_id = p.patient_id
        JOIN exercises e         ON e.id = pe.exercise_id
        LEFT JOIN pain_logs pl   ON pl.session_id = s.id
    """)
    op.execute("""
        CREATE VIEW v_open_alerts AS
        SELECT a.id AS alert_id, a.patient_id, pp.therapist_id, u.full_name AS patient_name,
               r.code AS rule_code, r.name AS rule_name, r.severity, a.message, a.created_at
        FROM alerts a
        JOIN alert_rules r       ON r.id = a.rule_id
        JOIN patient_profiles pp ON pp.user_id = a.patient_id
        JOIN users u             ON u.id = a.patient_id
        WHERE a.resolved_at IS NULL
    """)


def downgrade() -> None:
    op.execute("DROP VIEW v_open_alerts")
    op.execute("DROP VIEW v_sessions")
