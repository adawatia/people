"""HTTP contracts for the independent internal and mounted ERP applications."""

import hashlib
import hmac
import json
import subprocess
import sys
import time
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from core import erp_auth
from core.database import get_async_session
from core.erp_nonce_store import NonceStore, NonceStoreError
from core.settings import Settings
from main import app, erp_app, limiter


@pytest.fixture
def client(monkeypatch):
    async def session():
        yield None

    monkeypatch.setitem(erp_app.dependency_overrides, get_async_session, session)
    # Do not start the shared database/background-task lifespan for HTTP wiring tests.
    return TestClient(app)


def test_schemas_and_docs_are_separate(client):
    erp_app.openapi_schema = None
    internal = client.get("/openapi.json").json()
    external = client.get("/erp/openapi.json").json()
    assert external["info"]["title"] == "ERP Sync API"
    assert {"url": "/erp"} in external["servers"]
    assert all(path.startswith("/v1/") for path in external["paths"])
    assert len(external["paths"]) == 29
    assert "/v1/employees/by-erp-id/{erp_id}/password-reset" in external["paths"]
    assert all(not path.startswith("/erp") and "integrations/erp" not in path for path in internal["paths"])
    assert all(tag["name"].startswith("erp-") for tag in external["tags"])
    assert all(not tag["name"].startswith("erp-") for tag in internal["tags"])
    assert "SuperAdminOAuth2" not in external["components"]["securitySchemes"]
    assert "ErpHmac" not in internal["components"]["securitySchemes"]
    assert "LoginResponse" not in external["components"]["schemas"]
    for path in ("/erp/docs", "/erp/redoc"):
        response = client.get(path)
        assert response.status_code == 200
        assert "/erp/openapi.json" in response.text
    assert client.get("/").json() == {"message": "HRMS API"}
    assert client.get("/api/v1/integrations/erp/sync/status").status_code == 404
    assert client.get("/erp/v1/auth/super-admin/login").status_code == 404


@pytest.mark.parametrize("expose", [False, True])
def test_production_docs_are_erp_only(expose):
    # Import with production settings in a separate process, without touching
    # the shared app or requiring production secrets/Redis for a docs-only test.
    script = f'''
from core.settings import Settings
import core.settings
settings = Settings(_env_file=None, ENVIRONMENT="Production", EXPOSE_API_DOCS={expose!r})
Settings.validate_runtime_secrets = lambda self: None
core.settings.get_settings = lambda: settings
from fastapi.testclient import TestClient
from main import app
client = TestClient(app)
for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
    assert client.get(path).status_code == 404, path
for path in ("/erp/docs", "/erp/redoc", "/erp/openapi.json"):
    assert client.get(path).status_code == 200, path
schema = client.get("/erp/openapi.json").json()
assert set(schema["components"]["securitySchemes"]) == {{"ErpHmac"}}
assert "X-API-Key" not in str(schema)
'''
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("environment", "expose", "enabled"),
    [("development", False, True), ("local", False, True), ("uat", False, False), ("uat", True, True)],
)
def test_nonproduction_internal_docs_policy(environment, expose, enabled):
    settings = Settings(_env_file=None, ENVIRONMENT=environment, EXPOSE_API_DOCS=expose)
    assert settings.internal_docs_enabled is enabled


def test_erp_cors_and_rate_limit_run_on_child_once(client, monkeypatch):
    check = Mock(wraps=limiter._check_request_limit)
    monkeypatch.setattr(limiter, "_check_request_limit", check)
    response = client.get("/erp/v1/sync/status", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 403
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["X-Request-ID"]
    assert check.call_count == 1
    assert check.call_args.args[0].app is erp_app
    check.reset_mock()
    assert client.get("/api/v1/employees/").status_code == 401
    assert check.call_count == 1
    assert check.call_args.args[0].app is app
    preflight = client.options(
        "/erp/v1/sync/status",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert preflight.status_code == 200
    monkeypatch.setattr(limiter._limiter, "hit", lambda *args, **kwargs: False)
    limited = client.get("/erp/v1/sync/status")
    assert limited.status_code == 429
    assert "X-Request-ID" in limited.headers


@pytest.mark.parametrize("environment", ["development", "dev", "test", "local", "uat", "production"])
@pytest.mark.parametrize("erp_id", ["test", "employee%20one", "caf%C3%A9"])
def test_mounted_hmac_uses_full_path_query_and_shared_nonce_store(client, monkeypatch, environment, erp_id):
    secret = "s" * 48
    config = SimpleNamespace(
        is_development=environment in {"development", "dev", "test", "local"},
        erp_api_clients=json.dumps({"mount-test": {"secret": secret, "scopes": ["employees:write"]}}),
        erp_signature_max_age_seconds=300,
    )
    store = NonceStore()
    monkeypatch.setattr(erp_auth, "get_settings", lambda: config)
    monkeypatch.setattr(erp_auth, "get_global_nonce_store", lambda: store)
    audit = AsyncMock()
    monkeypatch.setattr(erp_auth, "record_audit_event", audit)
    path = f"/erp/v1/employees/by-erp-id/{erp_id}?source=erp&key=a%2Fb"
    body = b"[]"  # Authenticated requests reach payload validation without executing a DB write.

    def headers(target=path):
        timestamp, nonce = str(int(time.time())), uuid.uuid4().hex
        canonical = f"PUT\n{target}\n{timestamp}\n{nonce}\n{hashlib.sha256(body).hexdigest()}"
        return {
            "Content-Type": "application/json",
            "X-ERP-Client-ID": "mount-test",
            "X-ERP-Timestamp": timestamp,
            "X-ERP-Nonce": nonce,
            "X-ERP-Signature": hmac.new(secret.encode(), canonical.encode(), hashlib.sha256).hexdigest(),
        }

    # An obsolete configured key must never bypass HMAC, including in development.
    monkeypatch.setenv("ERP_API_KEY", "obsolete-static-key")
    assert client.put(path, content=body, headers={"X-API-Key": "obsolete-static-key"}).status_code == 403
    incomplete = headers()
    del incomplete["X-ERP-Signature"]
    incomplete["X-API-Key"] = "obsolete-static-key"
    assert client.put(path, content=body, headers=incomplete).status_code == 403
    invalid = headers()
    invalid.update({"X-ERP-Signature": "0" * 64, "X-API-Key": "obsolete-static-key"})
    assert client.put(path, content=body, headers=invalid).status_code == 403
    signed = headers()
    signed["X-API-Key"] = "obsolete-static-key"
    accepted = client.put(path, content=body, headers=signed)
    assert accepted.status_code == 422
    audit.assert_awaited_once()
    assert client.put(path, content=body, headers=signed).status_code == 409
    assert client.put(path, content=body, headers=headers("/v1/employees/by-erp-id/test")).status_code == 403
    config.erp_api_clients = json.dumps({"mount-test": {"secret": secret, "scopes": ["sync:read"]}})
    assert client.put(path, content=body, headers=headers()).status_code == 403
    store.consume = AsyncMock(side_effect=NonceStoreError("unavailable"))
    assert client.put(path, content=body, headers=headers()).status_code == 503


@pytest.mark.parametrize("environment", ["development", "dev", "test", "local", "uat", "production"])
def test_erp_schema_only_advertises_hmac_in_every_environment(client, monkeypatch, environment):
    import main

    monkeypatch.setattr(main, "settings", Settings(_env_file=None, ENVIRONMENT=environment))
    monkeypatch.setattr(erp_app, "openapi_schema", None)
    schema = client.get("/erp/openapi.json").json()
    assert set(schema["components"]["securitySchemes"]) == {"ErpHmac"}
    assert "X-API-Key" not in str(schema)
    assert "ErpDevApiKey" not in str(schema)
    for path in schema["paths"].values():
        for operation in path.values():
            assert operation["security"] == [{"ErpHmac": []}]
