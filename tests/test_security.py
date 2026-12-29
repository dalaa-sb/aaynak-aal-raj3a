"""Tests for the ways an outsider could get into the system."""
import asyncio

import pytest

from backend.security import internal_auth
from backend.security.tokens import create_session_token
from config.settings import is_weak_secret, load_jwt_secret

EXAMPLE_SECRET = "replace_with_secure_64_character_secret_generated_via_token_hex_32"


def user(db, username="officer1"):
    return asyncio.run(db.users.find_one({"username": username}))


def verify(client, code, username="officer1"):
    return client.post("/api/auth/verify-email", json={"username": username, "code": code})


def test_public_signup_cannot_create_an_admin(signup, db):
    response = signup(role="admin")
    assert response.status_code == 403
    assert user(db) is None


def test_public_signup_creates_security_staff(signup, db):
    response = signup()
    assert response.status_code == 200, response.text
    assert user(db)["role"] == "security"


def test_security_staff_cannot_use_admin_endpoints(client):
    token, _ = create_session_token(username="officer1", role="security")
    response = client.get("/api/auth/users", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_correct_code_verifies_the_account(signup, client, db):
    signup()
    assert verify(client, user(db)["verification_code"]).status_code == 200
    assert user(db)["email_verified"] is True


def test_code_stops_working_after_five_wrong_guesses(signup, client, db):
    signup()
    code = user(db)["verification_code"]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert verify(client, wrong).status_code == 400
    assert verify(client, code).status_code == 400
    assert user(db)["email_verified"] is False


def test_a_new_code_works_after_too_many_guesses(signup, client, db):
    signup()
    code = user(db)["verification_code"]
    for _ in range(5):
        verify(client, "000000" if code != "000000" else "111111")
    client.post("/api/auth/resend-verification", json={"username": "officer1"})
    assert verify(client, user(db)["verification_code"]).status_code == 200


def test_signup_errors_do_not_repeat_the_password(signup):
    response = signup(password="onlyletters")
    assert response.status_code == 422
    assert "onlyletters" not in response.text
    assert "letters and digits" in response.text


@pytest.mark.parametrize("secret", ["", "short", EXAMPLE_SECRET, "CHANGE_ME" * 8])
def test_weak_jwt_secret_is_never_used(secret):
    assert is_weak_secret(secret)
    with pytest.raises(RuntimeError):
        load_jwt_secret(secret, "production")
    with pytest.warns(UserWarning):
        assert load_jwt_secret(secret, "development") != secret


def test_strong_jwt_secret_is_kept():
    assert load_jwt_secret("a1" * 32, "production") == "a1" * 32


def test_ingest_without_a_key_is_refused_in_production(client, monkeypatch):
    monkeypatch.setattr(internal_auth, "ENVIRONMENT", "production")
    assert client.post("/api/queue/ingest", json={}).status_code in (422, 503)
    with pytest.raises(internal_auth.HTTPException) as error:
        internal_auth.require_internal_auth(None)
    assert error.value.status_code == 503


def test_health_does_not_reveal_database_errors(client, monkeypatch):
    def broken():
        raise RuntimeError("mongodb://admin:hunter2@db.internal")
    monkeypatch.setattr("server.get_db", broken)
    response = client.get("/health")
    assert response.json() == {"status": "error", "database": "unavailable"}


@pytest.mark.parametrize("path", [
    "/api/dashboard/summary", "/api/alerts/", "/api/alerts/statuses", "/api/queue/",
    "/api/queue/current", "/api/tracking/", "/api/tracking/zones", "/api/map/zones",
    "/api/reports/", "/api/settings/", "/api/audit/", "/api/auth/users",
])
def test_operational_data_needs_a_login(client, path):
    assert client.get(path).status_code == 401


def test_signed_in_staff_can_read_operational_data(client):
    token, _ = create_session_token(username="officer1", role="security")
    headers = {"Authorization": f"Bearer {token}"}
    for path in ("/api/alerts/", "/api/queue/current", "/api/tracking/zones"):
        assert client.get(path, headers=headers).status_code == 200


@pytest.mark.parametrize("path", ["/api/alerts/", "/api/queue/ingest", "/api/tracking/ingest"])
def test_only_the_ai_module_can_post_detections(client, monkeypatch, path):
    monkeypatch.setattr(internal_auth, "INTERNAL_API_KEY", "ai-key")
    assert client.post(path, json={}).status_code == 401
    assert client.post(path, json={}, headers={"X-Internal-Auth": "wrong"}).status_code == 403
