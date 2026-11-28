"""AI fields per rep

Models B (exercise recognition) and E (movement confidence) run in the browser once per finished rep; their
answers are kept for the physiotherapist's session report: the exercise the rep looks like (one of model B's 7
classes), its probability, and the movement confidence (0-1). Empty for older sessions.

Revision ID: 0007
Revises: 0006
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: Union[str, Sequence[str], None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CLASSES = ("squat", "sit_to_stand", "shoulder_abduction", "shoulder_flexion", "elbow_flexion", "knee_extension",
           "other")


def upgrade() -> None:
    op.add_column("rep_results", sa.Column("ai_exercise", sa.String(length=32), nullable=True))
    op.add_column("rep_results", sa.Column("ai_exercise_p", sa.Numeric(precision=4, scale=3), nullable=True))
    op.add_column("rep_results", sa.Column("confidence", sa.Numeric(precision=4, scale=3), nullable=True))
    allowed = ", ".join(f"'{c}'" for c in CLASSES)
    op.create_check_constraint(op.f("ck_rep_results_ai_exercise_allowed"), "rep_results", f"ai_exercise IN ({allowed})")
    op.create_check_constraint(op.f("ck_rep_results_ai_exercise_p_range"), "rep_results", "ai_exercise_p BETWEEN 0 AND 1")
    op.create_check_constraint(op.f("ck_rep_results_confidence_range"), "rep_results", "confidence BETWEEN 0 AND 1")
    op.create_check_constraint(op.f("ck_rep_results_ai_exercise_with_p"), "rep_results",
                               "(ai_exercise IS NULL) = (ai_exercise_p IS NULL)")


def downgrade() -> None:
    for name in ("ai_exercise_with_p", "confidence_range", "ai_exercise_p_range", "ai_exercise_allowed"):
        op.drop_constraint(op.f(f"ck_rep_results_{name}"), "rep_results", type_="check")
    op.drop_column("rep_results", "confidence")
    op.drop_column("rep_results", "ai_exercise_p")
    op.drop_column("rep_results", "ai_exercise")
