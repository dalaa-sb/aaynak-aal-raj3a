"""
Session checks against the database.

A JWT alone stays valid until it expires. These checks end a session early when
the user logs out, is deleted, or gets a new password.
"""
from datetime import datetime, timezone
from typing import Optional

from backend.security.tokens import decode_token
from backend.services import user_service
from config.db import get_db

REVOKED = "revoked_sessions"


async def ensure_indexes():
    # MongoDB removes each entry once its token would have expired anyway
    await get_db()[REVOKED].create_index("expires_at", expireAfterSeconds=0)


async def get_session(token: str) -> Optional[dict]:
    """Return the session a token belongs to, or None if it is no longer valid."""
    payload = decode_token(token, expected_type="session")
    if not payload:
        return None
    user = await user_service.get_by_username(payload.get("sub"))
    if not user or payload.get("ver", 0) != user.get("session_version", 0):
        return None
    if await get_db()[REVOKED].find_one({"_id": payload.get("jti")}):
        return None
    return {
        "username": user["username"],
        "role": user["role"],  # from the database, so a role change applies at once
        "exp": payload.get("exp"),
        "jti": payload.get("jti"),
    }


async def end_session(session: dict) -> None:
    await get_db()[REVOKED].update_one(
        {"_id": session["jti"]},
        {"$set": {"expires_at": datetime.fromtimestamp(session["exp"], timezone.utc)}},
        upsert=True,
    )
