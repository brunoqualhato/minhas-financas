import os
from pathlib import Path
import sqlite3
import subprocess
import sys


def test_default_profile_backfills_existing_assets_and_preserves_manual_rules(tmp_path):
    database = tmp_path / "profiles.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{database}"}

    def migrate(target):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", target],
            cwd=Path(__file__).resolve().parents[1], env=env,
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0, result.stderr

    migrate("d3e4f5a6b7c8")
    with sqlite3.connect(database) as connection:
        connection.execute("""
            INSERT INTO assets (ticker, name, asset_class, watchlist, quantity, average_price, created_at)
            VALUES ('TEST3', 'Teste', 'acao', 'Principal', 1, 10, '2026-11-28')
        """)
        connection.execute("""
            INSERT INTO alert_rules (asset_id, kind, threshold, enabled, triggered, cycle)
            VALUES (1, 'price_above', 20, false, false, 0)
        """)
    migrate("head")
    migrate("head")
    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT kind, threshold, enabled FROM alert_rules ORDER BY id"
        ).fetchall() == [('price_above', 20, 0), ('automatic', 3, 1)]
