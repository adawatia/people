"""HMAC client configuration is mandatory in every runtime environment."""

import json

import pytest

from core.settings import Settings

ENVIRONMENTS = ["development", "dev", "test", "local", "uat", "production", "Production"]
VALID_CLIENT = {"secret": "s" * 48, "scopes": ["attendance:write"]}


def settings(environment, clients):
    return Settings(
        _env_file=None,
        ENVIRONMENT=environment,
        ERP_API_CLIENTS=clients,
        JWT_SECRET="j" * 48,
        DATABASE_URL="postgresql+asyncpg://test:test@localhost/people_test",
        SUPER_ADMIN_PASSWORD="Secure-test-password-123!",
        AUTH_THROTTLE_BACKEND="redis",
        REDIS_URL="redis://localhost:6379/0",
        MFA_ENCRYPTION_KEY="11" * 32,
        MFA_ENABLED=True,
        MFA_REQUIRED_FOR_SUPER_ADMIN=True,
    )


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_valid_hmac_clients_allow_runtime_startup(environment):
    settings(environment, json.dumps({"erp-client": VALID_CLIENT})).validate_runtime_secrets()


@pytest.mark.parametrize("environment", ENVIRONMENTS)
@pytest.mark.parametrize(
    "clients",
    [
        "", "not-json", "{}", "[]", "null",
        json.dumps({"bad client": VALID_CLIENT}),
        json.dumps({"c" * 101: VALID_CLIENT}),
        json.dumps({"": VALID_CLIENT}),
        json.dumps({"erp": None}),
        json.dumps({"erp": {"secret": "short", "scopes": ["*"]}}),
        json.dumps({"erp": {"secret": 10**40, "scopes": ["*"]}}),
        json.dumps({"erp": {"secret": "s" * 48, "scopes": []}}),
        json.dumps({"erp": {"secret": "s" * 48, "scopes": "*"}}),
        json.dumps({"erp": {"secret": "s" * 48, "scopes": [" "]}}),
        json.dumps({"erp": {"secret": "s" * 48, "scopes": [1]}}),
    ],
)
def test_invalid_hmac_clients_prevent_runtime_startup(environment, clients):
    with pytest.raises(RuntimeError, match="ERP_API_CLIENTS"):
        settings(environment, clients).validate_runtime_secrets()


def test_development_still_allows_other_development_defaults():
    Settings(
        _env_file=None, ENVIRONMENT="local", ERP_API_CLIENTS=json.dumps({"erp": VALID_CLIENT})
    ).validate_runtime_secrets()


def test_production_still_rejects_other_development_defaults():
    config = settings("production", json.dumps({"erp": VALID_CLIENT}))
    config.jwt_secret = "hrms-jwt-secret-key-32chars-min-2026-auth"
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        config.validate_runtime_secrets()


@pytest.mark.parametrize("client_id", ["a", "c" * 100, "ERP.primary-1_local:sync"])
def test_client_id_and_secret_boundaries_are_accepted(client_id):
    clients = {client_id: {"secret": "s" * 32, "scopes": ["*"]}}
    settings("development", json.dumps(clients)).validate_runtime_secrets()
