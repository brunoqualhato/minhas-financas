from datetime import datetime, timezone

from app.models import MarketReport, Notification


def test_reports_include_matching_delivery_status_and_keep_order(client, db):
    created_at = datetime(2026, 11, 1, 12, tzinfo=timezone.utc)
    reports = [
        MarketReport(kind="daily", period_key=f"daily:test-{index}", body="Resumo", created_at=created_at)
        for index in range(3)
    ]
    db.add_all(reports)
    db.flush()
    db.add_all([
        Notification(event_key=f"report:{reports[0].period_key}", category="report", title="Resumo", body="Resumo", status="sent"),
        Notification(event_key=f"report:{reports[1].period_key}", category="report", title="Resumo", body="Resumo", status="failed"),
        Notification(event_key="unrelated", category="report", title="Resumo", body="Resumo", status="pending"),
    ])
    db.commit()

    response = client.get("/api/reports")
    assert response.status_code == 200
    records = response.json()
    assert [record["id"] for record in records] == [report.id for report in reversed(reports)]
    assert [record["status"] for record in records] == ["unavailable", "failed", "sent"]
    assert all(record["body"] == "Resumo" for record in records)

    db.query(Notification).filter(Notification.status == "failed").update({"status": "retry"})
    db.commit()
    assert client.get("/api/reports").json()[1]["status"] == "retry"
