"""Comparativo persistido de cada importação de carteira."""
from alembic import op
import sqlalchemy as sa

revision = "a6b7c8d9e0f1"
down_revision = "f5a6b7c8d9e0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("portfolio_imports", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("summary", sa.JSON(), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table("portfolio_imports")
