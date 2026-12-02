from __future__ import annotations

from collections.abc import Iterator

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from sniffalpha.config import get_settings
from sniffalpha.db import Base, get_db
from sniffalpha.deps import get_current_user
from sniffalpha.errors import ApiError, install_error_handlers
from sniffalpha.llm import keys
from sniffalpha.llm.providers import MockProvider, ProviderError
from sniffalpha.llm.providers.anthropic import AnthropicProvider
from sniffalpha.llm.providers.gemini import GeminiProvider
from sniffalpha.llm.providers.openai_provider import OpenAIProvider
from sniffalpha.models import LlmCredential, User
from sniffalpha.routers import llm as llm_router
from sniffalpha.security import decrypt_secret, reset_fernet

CSRF = {"X-Requested-With": "sniffalpha"}
USER_KEY = "user-gemini-key-AAAA1111"
ORG_KEY = "org-gemini-key-BBBB2222"
ENV_KEY = "env-gemini-key-CCCC3333"


@pytest.fixture(autouse=True)
def llm_env(monkeypatch: pytest.MonkeyPatch, tmp_path) -> Iterator[None]:
    for name in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "SNIFFALPHA_LLM_PROVIDER"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SNIFFALPHA_MASTER_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("SNIFFALPHA_DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    reset_fernet()
    yield
    get_settings.cache_clear()
    reset_fernet()


def use_settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> None:
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()


@pytest.fixture
def session_factory() -> sessionmaker[Session]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as s:
        yield s


@pytest.fixture
def users(db: Session) -> dict[str, User]:
    out = {}
    for name, role in (("admin", "admin"), ("trader", "trader"), ("researcher", "researcher")):
        u = User(username=name, display_name=name, role=role, password_hash=None)
        db.add(u)
        out[name] = u
    db.commit()
    return out


@pytest.fixture
def client(session_factory: sessionmaker[Session], users: dict[str, User]) -> TestClient:
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(llm_router.router)

    def _db() -> Iterator[Session]:
        with session_factory() as s:
            yield s

    def _user(request: Request) -> User:
        name = request.headers.get("X-Test-User")
        if not name:
            raise ApiError(401, "unauthorized", "請先登入")
        with session_factory() as s:
            return s.scalar(select(User).where(User.username == name))

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = _user
    return TestClient(app)


def as_user(name: str) -> dict[str, str]:
    return {**CSRF, "X-Test-User": name}


def add_cred(db: Session, scope: str, provider: str, key: str, user: User) -> None:
    keys.save_credential(db, user, scope, provider, key)


class TestResolution:
    def test_user_key_beats_org_and_env(self, db, users, monkeypatch):
        use_settings(monkeypatch, GEMINI_API_KEY=ENV_KEY)
        add_cred(db, "org", "gemini", ORG_KEY, users["admin"])
        add_cred(db, "user", "gemini", USER_KEY, users["trader"])
        assert keys.resolve_key(db, users["trader"].id, "gemini") == (USER_KEY, "user")

    def test_org_key_beats_env(self, db, users, monkeypatch):
        use_settings(monkeypatch, GEMINI_API_KEY=ENV_KEY)
        add_cred(db, "org", "gemini", ORG_KEY, users["admin"])
        add_cred(db, "user", "gemini", USER_KEY, users["admin"])
        assert keys.resolve_key(db, users["trader"].id, "gemini") == (ORG_KEY, "org")

    def test_env_key_is_last(self, db, users, monkeypatch):
        use_settings(monkeypatch, GEMINI_API_KEY=ENV_KEY)
        assert keys.resolve_key(db, users["trader"].id, "gemini") == (ENV_KEY, "env")
        assert keys.key_source(db, users["trader"].id, "gemini") == "env"

    def test_other_users_key_is_not_used(self, db, users):
        add_cred(db, "user", "anthropic", USER_KEY, users["admin"])
        assert keys.resolve_key(db, users["trader"].id, "anthropic") == (None, None)

    def test_keys_are_per_provider(self, db, users):
        add_cred(db, "user", "openai", USER_KEY, users["trader"])
        assert keys.resolve_key(db, users["trader"].id, "gemini") == (None, None)
        assert keys.resolve_key(db, users["trader"].id, "openai") == (USER_KEY, "user")

    def test_mock_needs_no_key(self, db, users):
        assert keys.resolve_key(db, users["trader"].id, "mock") == (None, None)
        assert isinstance(keys.resolve_provider(db, users["trader"]), MockProvider)


class TestResolveProvider:
    @pytest.mark.parametrize(
        ("name", "cls", "model_env", "model"),
        [
            ("gemini", GeminiProvider, "GEMINI_MODEL", "gemini-test"),
            ("anthropic", AnthropicProvider, "ANTHROPIC_MODEL", "claude-test"),
            ("openai", OpenAIProvider, "OPENAI_MODEL", "gpt-test"),
        ],
    )
    def test_builds_configured_provider(self, db, users, monkeypatch, name, cls, model_env, model):
        use_settings(monkeypatch, SNIFFALPHA_LLM_PROVIDER=name, **{model_env: model})
        add_cred(db, "user", name, USER_KEY, users["trader"])
        provider = keys.resolve_provider(db, users["trader"])
        assert isinstance(provider, cls)
        assert provider.name == name
        assert provider.model == model
        assert provider.is_mock is False

    def test_explicit_provider_overrides_setting(self, db, users):
        add_cred(db, "org", "anthropic", ORG_KEY, users["admin"])
        provider = keys.resolve_provider(db, users["researcher"], provider="anthropic")
        assert isinstance(provider, AnthropicProvider)
        assert provider.model == "claude-opus-5-5"
        assert isinstance(keys.resolve_provider(db, users["researcher"], provider="mock"), MockProvider)

    def test_missing_key_raises_user_facing_error(self, db, users, monkeypatch):
        use_settings(monkeypatch, SNIFFALPHA_LLM_PROVIDER="gemini")
        with pytest.raises(ProviderError) as exc:
            keys.resolve_provider(db, users["trader"])
        assert "Gemini" in str(exc.value)
        assert "設定" in str(exc.value)

    def test_unknown_provider(self, db, users):
        with pytest.raises(ProviderError):
            keys.resolve_provider(db, users["trader"], provider="llama")

    def test_gemini_default_model(self, db, users):
        add_cred(db, "user", "gemini", USER_KEY, users["trader"])
        assert keys.resolve_provider(db, users["trader"], provider="gemini").model == "gemini-flash-latest"


class TestStorage:
    def test_key_is_encrypted_at_rest(self, db, users):
        add_cred(db, "user", "gemini", USER_KEY, users["trader"])
        row = db.scalar(select(LlmCredential))
        assert USER_KEY not in row.encrypted_key
        assert decrypt_secret(row.encrypted_key) == USER_KEY
        assert row.key_last4 == "1111"

    def test_saving_again_replaces_the_slot(self, db, users):
        add_cred(db, "user", "gemini", USER_KEY, users["trader"])
        add_cred(db, "user", "gemini", "  replaced-key-9999\n", users["trader"])
        rows = db.scalars(select(LlmCredential)).all()
        assert len(rows) == 1
        assert rows[0].key_last4 == "9999"
        assert keys.resolve_key(db, users["trader"].id, "gemini") == ("replaced-key-9999", "user")

    def test_org_slot_overwrite_records_new_owner(self, db, users):
        admin2 = User(username="admin2", display_name="admin2", role="admin", password_hash=None)
        db.add(admin2)
        db.commit()
        add_cred(db, "org", "openai", ORG_KEY, users["admin"])
        add_cred(db, "org", "openai", "second-org-key-7777", admin2)
        [row] = keys.list_credentials(db, users["researcher"])
        assert keys.credential_out(row)["created_by"] == "admin2"
        assert row.key_last4 == "7777"

    def test_whitespace_inside_key_rejected(self, db, users):
        with pytest.raises(ApiError) as exc:
            add_cred(db, "user", "gemini", "abcd efgh ijkl", users["trader"])
        assert exc.value.status == 422

    def test_non_admin_cannot_save_org_key(self, db, users):
        with pytest.raises(ApiError) as exc:
            add_cred(db, "org", "gemini", ORG_KEY, users["trader"])
        assert exc.value.status == 403
        assert db.scalar(select(LlmCredential)) is None


class TestStatus:
    def test_status_shape(self, db, users, monkeypatch):
        use_settings(monkeypatch, OPENAI_API_KEY=ENV_KEY)
        add_cred(db, "org", "anthropic", ORG_KEY, users["admin"])
        status = keys.llm_status(db, users["trader"])
        assert status["default_provider"] == "mock"
        rows = {p["provider"]: p for p in status["providers"]}
        assert list(rows) == ["mock", "gemini", "anthropic", "openai"]
        assert rows["mock"] == {"provider": "mock", "available": True, "key_source": None, "model": "mock-v1"}
        assert rows["gemini"] == {
            "provider": "gemini",
            "available": False,
            "key_source": None,
            "model": "gemini-flash-latest",
        }
        assert rows["anthropic"]["key_source"] == "org" and rows["anthropic"]["available"] is True
        assert rows["openai"]["key_source"] == "env"


class TestRouter:
    def test_requires_login(self, client):
        assert client.get("/api/llm/status").status_code == 401
        assert client.get("/api/llm/credentials").status_code == 401

    def test_status_endpoint(self, client):
        r = client.get("/api/llm/status", headers=as_user("trader"))
        assert r.status_code == 200
        assert r.json()["default_provider"] == "mock"

    @pytest.mark.parametrize("method", ["PUT", "POST"])
    def test_save_returns_only_last4(self, client, method):
        r = client.request(
            method,
            "/api/llm/credentials",
            json={"scope": "user", "provider": "gemini", "api_key": USER_KEY},
            headers=as_user("trader"),
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert set(body) == {"id", "scope", "provider", "key_last4", "created_at", "created_by"}
        assert body["key_last4"] == "1111"
        assert body["created_by"] == "trader"
        assert body["created_at"].endswith("Z")
        assert USER_KEY not in r.text

    def test_list_returns_own_and_org_keys_masked(self, client):
        client.put(
            "/api/llm/credentials",
            json={"scope": "org", "provider": "gemini", "api_key": ORG_KEY},
            headers=as_user("admin"),
        )
        client.put(
            "/api/llm/credentials",
            json={"scope": "user", "provider": "openai", "api_key": USER_KEY},
            headers=as_user("admin"),
        )
        client.put(
            "/api/llm/credentials",
            json={"scope": "user", "provider": "gemini", "api_key": USER_KEY},
            headers=as_user("trader"),
        )
        r = client.get("/api/llm/credentials", headers=as_user("trader"))
        assert r.status_code == 200
        items = r.json()
        assert sorted((i["scope"], i["provider"]) for i in items) == [("org", "gemini"), ("user", "gemini")]
        assert ORG_KEY not in r.text and USER_KEY not in r.text
        status = client.get("/api/llm/status", headers=as_user("trader")).json()
        gemini = next(p for p in status["providers"] if p["provider"] == "gemini")
        assert gemini["key_source"] == "user"

    def test_org_key_admin_only(self, client):
        body = {"scope": "org", "provider": "gemini", "api_key": ORG_KEY}
        r = client.put("/api/llm/credentials", json=body, headers=as_user("trader"))
        assert r.status_code == 403
        assert r.json()["code"] == "forbidden"
        assert client.put("/api/llm/credentials", json=body, headers=as_user("admin")).status_code == 200

    def test_rejects_short_key_without_echoing_it(self, client):
        r = client.put(
            "/api/llm/credentials",
            json={"scope": "user", "provider": "gemini", "api_key": "abc"},
            headers=as_user("trader"),
        )
        assert r.status_code == 422
        assert "abc" not in r.json()["detail"]

    def test_rejects_unknown_provider(self, client):
        r = client.put(
            "/api/llm/credentials",
            json={"scope": "user", "provider": "mock", "api_key": USER_KEY},
            headers=as_user("trader"),
        )
        assert r.status_code == 422

    def test_delete_permissions(self, client):
        own = client.put(
            "/api/llm/credentials",
            json={"scope": "user", "provider": "gemini", "api_key": USER_KEY},
            headers=as_user("trader"),
        ).json()
        org = client.put(
            "/api/llm/credentials",
            json={"scope": "org", "provider": "gemini", "api_key": ORG_KEY},
            headers=as_user("admin"),
        ).json()
        assert (
            client.delete(f"/api/llm/credentials/{own['id']}", headers=as_user("researcher")).status_code
            == 403
        )
        assert (
            client.delete(f"/api/llm/credentials/{org['id']}", headers=as_user("trader")).status_code == 403
        )
        assert (
            client.delete(f"/api/llm/credentials/{own['id']}", headers=as_user("trader")).status_code == 204
        )
        assert client.delete(f"/api/llm/credentials/{org['id']}", headers=as_user("admin")).status_code == 204
        assert client.delete(f"/api/llm/credentials/{org['id']}", headers=as_user("admin")).status_code == 404
        assert client.get("/api/llm/credentials", headers=as_user("trader")).json() == []

    def test_admin_can_delete_any_user_key(self, client):
        own = client.put(
            "/api/llm/credentials",
            json={"scope": "user", "provider": "openai", "api_key": USER_KEY},
            headers=as_user("trader"),
        ).json()
        assert client.delete(f"/api/llm/credentials/{own['id']}", headers=as_user("admin")).status_code == 204


def test_main_app_mounts_router_behind_csrf():
    from sniffalpha.main import create_app

    app = create_app()
    assert {"/api/llm/status", "/api/llm/credentials", "/api/llm/credentials/{credential_id}"} <= set(
        app.openapi()["paths"]
    )
    c = TestClient(app)
    for method in ("PUT", "POST"):
        r = c.request(
            method, "/api/llm/credentials", json={"scope": "user", "provider": "gemini", "api_key": USER_KEY}
        )
        assert r.status_code == 403
        assert r.json()["code"] == "csrf_failed"
    assert c.delete("/api/llm/credentials/1").status_code == 403
