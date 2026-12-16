import math
from fastapi.testclient import TestClient

from backend.database import LocalCollection
from backend.main import app
from backend.routers.complaints import calculate_distance

client = TestClient(app)


def test_root_and_health():
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert r_root.json()["status"] == "operational"

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "healthy"


def test_local_collection_upsert_and_operators():
    col = LocalCollection("test_items")
    col.update_one(
        {"email": "admin@example.com"},
        {"$set": {"role": "admin"}, "$inc": {"logins": 1}},
        upsert=True,
    )
    doc = col.find_one({"email": "admin@example.com"})
    assert doc is not None
    assert doc["role"] == "admin"
    assert doc["logins"] == 1

    col.update_one({"email": "admin@example.com"}, {"$push": {"tags": "ops"}})
    assert col.find_one({"email": "admin@example.com"})["tags"] == ["ops"]

    col.update_one({"email": "admin@example.com"}, {"$pull": {"tags": "ops"}})
    assert col.find_one({"email": "admin@example.com"})["tags"] == []


def test_register_login_and_duplicate_rejection():
    payload = {
        "first_name": "Asha",
        "last_name": "Verma",
        "email": "asha.unique.test@example.com",
        "password": "StrongPassword123!",
        "role": "admin",  # public registration must force citizen
    }
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["role"] == "citizen"
    assert body["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "asha.unique.test@example.com"

    dup = client.post("/api/auth/register", json=payload)
    assert dup.status_code == 400


def test_admin_login_via_env(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "admin@civicpulse.org")
    monkeypatch.setenv("ADMIN_PASSWORD", "EnvSecretPass2026!")

    bad = client.post(
        "/api/auth/login",
        json={"email": "admin@civicpulse.org", "password": "wrong"},
    )
    assert bad.status_code == 401

    good = client.post(
        "/api/auth/login",
        json={"email": "admin@civicpulse.org", "password": "EnvSecretPass2026!"},
    )
    assert good.status_code == 200
    assert good.json()["user"]["role"] == "admin"


def test_list_complaints_and_haversine_distance():
    res = client.get("/api/complaints/")
    assert res.status_code == 200
    assert isinstance(res.json(), list)

    assert calculate_distance(28.61, 77.20, 28.61, 77.20) == 0.0
    assert math.isclose(calculate_distance(0.0, 0.0, 1.0, 0.0), 111194.9, rel_tol=1e-3)
