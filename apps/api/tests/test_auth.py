from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import CSRF, login, make_user


def test_health_is_public(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.json() == {"status": "ok", "version": "0.1.0"}


def test_login_sets_httponly_cookie_and_me(client: TestClient) -> None:
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin1234"}, headers=CSRF)
    assert r.status_code == 200
    assert r.json()["role"] == "admin"
    cookie = r.headers["set-cookie"]
    assert "sa_session=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert "Secure" not in cookie
    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["username"] == "admin"
    assert "sa_session=" in me.headers.get("set-cookie", "")


def test_wrong_password_and_unauthenticated(client: TestClient) -> None:
    r = client.post("/api/auth/login", json={"username": "admin", "password": "nope"}, headers=CSRF)
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"
    r = client.get("/api/auth/me")
    assert r.status_code == 401
    assert set(r.json()) == {"detail", "code"}


def test_csrf_header_required_for_unsafe_methods(client: TestClient) -> None:
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin1234"})
    assert r.status_code == 403
    assert r.json()["code"] == "csrf_failed"
    login(client)
    assert client.delete("/api/watchlist/1").status_code == 403
    assert client.delete("/api/watchlist/1", headers=CSRF).status_code == 204


def test_logout_invalidates_session(admin: TestClient) -> None:
    assert admin.post("/api/auth/logout", headers=CSRF).status_code == 204
    assert admin.get("/api/auth/me").status_code == 401


def test_password_change(admin: TestClient) -> None:
    r = admin.post("/api/auth/password", json={"current_password": "bad", "new_password": "newpass123"}, headers=CSRF)
    assert r.status_code == 400
    r = admin.post(
        "/api/auth/password", json={"current_password": "admin1234", "new_password": "newpass123"}, headers=CSRF
    )
    assert r.status_code == 204
    admin.post("/api/auth/logout", headers=CSRF)
    login(admin, "admin", "newpass123")


def test_admin_user_management_and_roles(admin: TestClient) -> None:
    trader = make_user(admin, "tina", "trader")
    researcher = make_user(admin, "rex", "researcher")
    assert {u["username"] for u in admin.get("/api/admin/users").json()} == {"admin", "tina", "rex"}
    dup = admin.post(
        "/api/admin/users",
        json={"username": "TINA", "display_name": "x", "password": "password123", "role": "trader"},
        headers=CSRF,
    )
    assert dup.status_code == 409

    r = admin.patch(f"/api/admin/users/{researcher['id']}", json={"display_name": "Rex R."}, headers=CSRF)
    assert r.json()["display_name"] == "Rex R."
    assert admin.patch("/api/admin/users/1", json={"is_active": False}, headers=CSRF).status_code == 400

    admin.post("/api/auth/logout", headers=CSRF)
    login(admin, "rex", "password123")
    assert admin.get("/api/admin/users").status_code == 403
    pos = {"symbol": "BTCUSDT", "side": "long", "weight_pct": 10}
    assert admin.post("/api/portfolio/positions", json=pos, headers=CSRF).status_code == 403
    assert admin.get("/api/portfolio/positions").status_code == 200

    admin.post("/api/auth/logout", headers=CSRF)
    login(admin, "tina", "password123")
    r = admin.post("/api/portfolio/positions", json=pos, headers=CSRF)
    assert r.status_code == 200
    pid = r.json()["id"]
    r = admin.patch(f"/api/portfolio/positions/{pid}", json={"weight_pct": 12.5, "entry_price": 90000}, headers=CSRF)
    assert r.json()["weight_pct"] == 12.5 and r.json()["entry_price"] == 90000
    assert admin.delete(f"/api/portfolio/positions/{pid}", headers=CSRF).status_code == 204
    assert trader["role"] == "trader"


def test_deactivated_user_loses_session(admin: TestClient) -> None:
    from fastapi.testclient import TestClient as TC

    u = make_user(admin, "dan", "trader")
    other = TC(admin.app, base_url="http://127.0.0.1")
    login(other, "dan", "password123")
    assert other.get("/api/auth/me").status_code == 200
    admin.patch(f"/api/admin/users/{u['id']}", json={"is_active": False}, headers=CSRF)
    assert other.get("/api/auth/me").status_code == 401
    r = other.post("/api/auth/login", json={"username": "dan", "password": "password123"}, headers=CSRF)
    assert r.status_code == 403


def test_cli_create_admin_and_prod_cookie(monkeypatch, client: TestClient) -> None:
    from sniffalpha.cli import main
    from sniffalpha.config import get_settings

    assert main(["create-admin", "--username", "boss", "--password", "bosspass123"]) == 0
    assert main(["create-admin", "--username", "boss", "--password", "short"]) == 2
    monkeypatch.setenv("SNIFFALPHA_ENV", "prod")
    get_settings.cache_clear()
    r = client.post("/api/auth/login", json={"username": "boss", "password": "bosspass123"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["role"] == "admin"
    assert "Secure" in r.headers["set-cookie"]


def test_bootstrap_admin_only_when_empty(client: TestClient) -> None:
    from sniffalpha.db import SessionLocal
    from sniffalpha.services.users import bootstrap_admin

    with SessionLocal() as db:
        assert bootstrap_admin(db, "another-password") is None
