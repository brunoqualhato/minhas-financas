"""Perfil automático para os ativos já cadastrados."""
from alembic import op

revision = "e4f5a6b7c8d9"
down_revision = "d3e4f5a6b7c8"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        INSERT INTO alert_rules (asset_id, kind, threshold, enabled, triggered, cycle)
        SELECT id, 'automatic', 3, true, false, 0 FROM assets
        WHERE NOT EXISTS (
            SELECT 1 FROM alert_rules WHERE asset_id = assets.id AND kind = 'automatic'
        )
    """)


def downgrade():
    op.execute("DELETE FROM alert_rules WHERE kind = 'automatic'")
