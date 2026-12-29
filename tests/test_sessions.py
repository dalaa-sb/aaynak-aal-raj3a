"""Tests that a session ends when it should, and that attacks found by hand stay fixed."""
import asyncio
import time

import pytest
from starlette.websockets import WebSocketDisconnect

import server
from backend.security.passwords import hash_password

ALERTS = "/api/alerts/"
KEY = {"camera_id": "CAM-01", "zone": "check_in_a"}


@pytest.fixture
def admin(sign_in):
    return sign_in("boss", "admin")


@pytest.fixture
def staff(sign_in):
    return sign_in("officer1", "security")


def test_deleted_user_loses_access_at_once(client, admin, staff):
    assert client.get(ALERTS, headers=staff).status_code == 200
    client.delete("/api/auth/users/officer1", headers=admin)
    assert client.get(ALERTS, headers=staff).status_code == 401


def test_new_password_ends_old_sessions(client, admin, staff):
    issued = client.post("/api/auth/admin-reset", headers=admin, json={"target_username": "officer1"})
    client.post("/api/auth/confirm-reset", json={
        "reset_token": issued.json()["reset_token"], "new_password": "Fresh12345"})
    assert client.get(ALERTS, headers=staff).status_code == 401
    login = client.post("/api/auth/login", json={"username": "officer1", "password": "Fresh12345"})
    fresh = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get(ALERTS, headers=fresh).status_code == 200


def test_logout_ends_only_that_session(client, admin, staff):
    client.post("/api/auth/logout", headers=staff)
    assert client.get(ALERTS, headers=staff).status_code == 401
    assert client.get(ALERTS, headers=admin).status_code == 200


def test_role_change_applies_to_open_sessions(client, db, admin):
    asyncio.run(db.users.update_one({"username": "boss"}, {"$set": {"role": "security"}}))
    assert client.get("/api/auth/users", headers=admin).status_code == 403


def test_live_feed_closes_when_the_user_is_deleted(client, admin, staff, monkeypatch):
    async def use_the_test_database():
        pass

    monkeypatch.setattr(server, "connect_db", use_the_test_database)
    monkeypatch.setattr(server, "close_db", use_the_test_database)
    token = staff["Authorization"].removeprefix("Bearer ")
    with client:  # one event loop for both requests
        with client.websocket_connect(f"/ws?token={token}") as feed:
            client.delete("/api/auth/users/officer1", headers=admin)
            with pytest.raises(WebSocketDisconnect) as closed:
                feed.receive_text()
    assert closed.value.code == 1008


@pytest.mark.parametrize("name", ["boss", "BOSS"])
def test_admin_cannot_delete_their_own_account(client, admin, name):
    assert client.delete(f"/api/auth/users/{name}", headers=admin).status_code == 400
    assert client.get("/api/auth/me", headers=admin).status_code == 200


def test_login_takes_as_long_for_unknown_users(client, db):
    asyncio.run(db.users.insert_one({"username": "officer1", "password_hash": hash_password("Passw0rd123")}))

    def seconds(username):
        start = time.perf_counter()
        client.post("/api/auth/login", json={"username": username, "password": "wrong"})
        return time.perf_counter() - start

    assert seconds("nobody") > seconds("officer1") / 2


def test_bulk_dismiss_leaves_resolved_alerts_alone(client, admin):
    alert = client.post(ALERTS, json={**KEY, "alert_type": "x", "severity": "low", "message": "m"}).json()
    client.patch(f"/api/alerts/{alert['id']}/status", headers=admin, json={"status": "resolved"})
    done = client.patch("/api/alerts/bulk-dismiss", headers=admin, json={"status": "resolved"})
    assert done.json() == {"affected": 0}
    assert client.get(ALERTS, headers=admin).json()[0]["status"] == "resolved"


def test_bulk_dismiss_records_who_and_when(client, admin):
    client.post(ALERTS, json={**KEY, "alert_type": "x", "severity": "low", "message": "m"})
    client.patch("/api/alerts/bulk-dismiss", headers=admin, json={})
    last = client.get(ALERTS, headers=admin).json()[0]["status_history"][-1]
    assert last["by"] == "boss" and last["at"]


@pytest.mark.parametrize("bad", [{"person_count": -50}, {"density": 9}, {"zone": "<b>x</b>"}])
def test_impossible_camera_readings_are_refused(client, bad):
    reading = {**KEY, "person_count": 5, "density": 0.1, **bad}
    assert client.post("/api/queue/ingest", json=reading).status_code == 422


@pytest.mark.parametrize("limit", ["-5", "0", "9" * 21])
def test_report_list_limit_is_checked(client, staff, limit):
    assert client.get(f"/api/reports/suspicious?limit={limit}", headers=staff).status_code == 422
