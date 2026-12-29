"""Tests that the thresholds saved on the Settings page decide which alerts are raised."""
import pytest

READING = {"camera_id": "CAM-01", "zone": "check_in_a", "person_count": 5, "density": 0.1}
EVENT = {"track_id": "TRK-0001", "camera_id": "CAM-03", "zone": "security_1", "event_type": "exit"}


@pytest.fixture
def admin(sign_in):
    return sign_in("boss", "admin")


def alert_types(client, admin):
    return {a["alert_type"] for a in client.get("/api/alerts/", headers=admin).json()}


def save(client, admin, **changes):
    current = client.get("/api/settings/", headers=admin).json()
    values = {k: v for k, v in current.items() if not k.startswith("_")}
    return client.patch("/api/settings/thresholds", headers=admin, json={**values, **changes})


def test_defaults_are_unchanged(client, admin):
    for count, expected in ((14, set()), (15, {"queue_warning"}), (30, {"queue_warning", "queue_critical"})):
        client.post("/api/queue/ingest", json={**READING, "person_count": count})
        assert alert_types(client, admin) == expected


def test_saved_queue_limits_are_used(client, admin):
    assert save(client, admin, queue_warning=3, queue_critical=5).status_code == 200
    client.post("/api/queue/ingest", json=READING)
    assert alert_types(client, admin) == {"queue_critical"}


def test_saved_density_limit_is_used(client, admin):
    save(client, admin, density_warning=5, density_critical=8)
    client.post("/api/queue/ingest", json=READING)
    assert alert_types(client, admin) == {"density_warning"}


def test_saved_stay_limits_are_used(client, admin):
    client.post("/api/tracking/ingest", json={**EVENT, "duration_seconds": 180})
    assert alert_types(client, admin) == set()
    save(client, admin, loiter_minutes=1, max_stay_minutes=2)
    client.post("/api/tracking/ingest", json={**EVENT, "duration_seconds": 180})
    assert alert_types(client, admin) == {"loitering", "overstay"}


def test_ai_module_gets_the_saved_values(client, admin):
    save(client, admin, confidence_threshold=0.7)
    assert client.get("/api/settings/detection").json()["confidence_threshold"] == 0.7


def test_critical_below_warning_is_refused(client, admin):
    assert save(client, admin, queue_warning=50, queue_critical=10).status_code == 422
