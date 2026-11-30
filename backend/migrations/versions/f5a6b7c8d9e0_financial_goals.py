"""Objetivo financeiro e histórico de aportes reconciliados."""
from alembic import op
import sqlalchemy as sa

revision = "f5a6b7c8d9e0"
down_revision = "e4f5a6b7c8d9"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("financial_goals", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("config", sa.JSON(), nullable=False),
                    sa.Column("baseline", sa.JSON(), nullable=False),
                    sa.Column("created_on", sa.Date(), nullable=False))
    op.create_table("goal_contributions", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("goal_id", sa.Integer(), sa.ForeignKey("financial_goals.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("reference", sa.String(80), unique=True, nullable=False),
                    sa.Column("amount", sa.Numeric(22, 2), nullable=False),
                    sa.Column("paid_on", sa.Date(), nullable=False),
                    sa.Column("capital", sa.Numeric(22, 2), nullable=False))
    op.create_index("ix_goal_contributions_goal_id", "goal_contributions", ["goal_id"])


def downgrade():
    op.drop_table("goal_contributions")
    op.drop_table("financial_goals")
