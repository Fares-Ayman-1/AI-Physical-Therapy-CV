"""clinical score per session

Model D runs in the browser at the end of a mini squat or shoulder-raise session and gives KIMORE's clinical score
(10 to 50, higher = better); it is kept for the physiotherapist's session report only, as a trial. Empty for other
exercises and older sessions.

Revision ID: 0008
Revises: 0007
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: Union[str, Sequence[str], None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("clinical_score", sa.Numeric(precision=3, scale=1), nullable=True))
    op.create_check_constraint(op.f("ck_sessions_clinical_score_range"), "sessions", "clinical_score BETWEEN 0 AND 50")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_sessions_clinical_score_range"), "sessions", type_="check")
    op.drop_column("sessions", "clinical_score")
