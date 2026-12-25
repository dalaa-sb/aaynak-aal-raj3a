import io
import os
import tempfile

# Set before the app is imported: settings are read once, at import time
os.environ.update(
    ENVIRONMENT="development",
    JWT_SECRET="t" * 64,
    UPLOAD_DIR=tempfile.mkdtemp(),
    INTERNAL_API_KEY="",
)

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient
from PIL import Image

from backend.security.rate_limit import limiter
from config import db as db_module
import server


@pytest.fixture
def db(monkeypatch):
    database = AsyncMongoMockClient()["test"]
    monkeypatch.setattr(db_module, "_db", database)
    return database


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setattr(limiter, "enabled", False)
    return TestClient(server.app)  # no lifespan: no real database is contacted


@pytest.fixture
def signup(client):
    def send(username="officer1", **fields):
        picture = io.BytesIO()
        Image.new("RGB", (40, 40), "navy").save(picture, "PNG")
        data = {"username": username, "password": "Passw0rd123", "full_name": "Test Officer",
                "email": f"{username}@example.com", **fields}
        return client.post("/api/auth/signup", data=data,
                           files={"id_image": ("id.png", picture.getvalue(), "image/png")})
    return send
