"""Tests that failures are handled, and leave a trace instead of disappearing."""
import asyncio

import pytest

from backend.security.tokens import create_session_token
from backend.services import alert_service, audit_service
from config.settings import UPLOAD_DIR, ZONES
from scripts import seed_demo_data


@pytest.fixture
def admin():
    token, _ = create_session_token(username="boss", role="admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("path", ["/api/reports/not-an-id", "/api/reports/" + "0" * 24])
def test_unknown_report_is_not_found(client, admin, path):
    assert client.get(path, headers=admin).status_code == 404


def test_failed_audit_write_is_logged_and_does_not_raise(monkeypatch, caplog):
    monkeypatch.setattr(audit_service, "get_db", lambda: None)
    asyncio.run(audit_service.log_action(action="user.deleted"))
    assert "Could not write audit event user.deleted" in caplog.text


def test_alert_is_saved_when_the_live_push_fails(client, db, monkeypatch, caplog):
    class BrokenManager:
        async def broadcast(self, data):
            raise RuntimeError("connection lost")

    monkeypatch.setattr(alert_service, "ws_manager", BrokenManager())
    response = client.post("/api/alerts/", json={
        "camera_id": "CAM-01", "zone": "check_in_a", "alert_type": "crowd_density",
        "severity": "high", "message": "Test"})
    assert response.status_code == 200
    assert asyncio.run(db.alerts.count_documents({})) == 1
    assert "Could not broadcast alert" in caplog.text


def test_deleting_a_user_removes_their_id_image(client, db, signup, admin):
    signup()
    image = UPLOAD_DIR / asyncio.run(db.users.find_one({"username": "officer1"}))["id_image_path"]
    assert image.exists()
    assert client.delete("/api/auth/users/officer1", headers=admin).status_code == 200
    assert not image.exists()


def test_demo_data_only_uses_the_apps_zones(db):
    async def seed_over_old_demo_data():
        await db.zone_status.insert_one({"zone": "baggage_claim", "demo": True})
        await seed_demo_data.wipe_demo()
        await seed_demo_data._seed_queue_snapshots(hours=1)
        await seed_demo_data._seed_zone_status()
        return await db.zone_status.distinct("zone")

    assert set(asyncio.run(seed_over_old_demo_data())) == set(ZONES)
