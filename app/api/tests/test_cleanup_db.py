import argparse
import sys
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url

import cleanup_db
from core.database import async_session_maker
from db.models import Organization, User


def _args(**overrides) -> argparse.Namespace:
    defaults = {
        "fresh": False,
        "execute": False,
        "confirm": "",
        "allow_remote": False,
        "allow_production": False,
        "delete_super_admin": False,
        "reseed_bootstrap": False,
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


def test_fresh_expands_in_local_development(monkeypatch):
    monkeypatch.setattr(
        cleanup_db,
        "get_settings",
        lambda: SimpleNamespace(is_development=True, environment="development"),
    )
    args = _args(fresh=True)
    url = make_url("postgresql+psycopg://user:pass@localhost:5432/hrms")

    cleanup_db.resolve_fresh_shortcut(args, url)

    assert args.execute is True
    assert args.confirm == cleanup_db.CONFIRMATION
    assert args.delete_super_admin is True
    assert args.reseed_bootstrap is True


def test_fresh_refuses_non_development_without_flag(monkeypatch):
    monkeypatch.setattr(
        cleanup_db,
        "get_settings",
        lambda: SimpleNamespace(is_development=False, environment="production"),
    )
    args = _args(fresh=True)
    url = make_url("postgresql+psycopg://user:pass@localhost:5432/hrms")

    with pytest.raises(cleanup_db.CleanupRefused, match="ENVIRONMENT='production'"):
        cleanup_db.resolve_fresh_shortcut(args, url)


def test_fresh_refuses_remote_host_without_flag(monkeypatch):
    monkeypatch.setattr(
        cleanup_db,
        "get_settings",
        lambda: SimpleNamespace(is_development=True, environment="development"),
    )
    args = _args(fresh=True)
    url = make_url("postgresql+psycopg://user:pass@db.example.com:5432/hrms")

    with pytest.raises(cleanup_db.CleanupRefused, match="remote host"):
        cleanup_db.resolve_fresh_shortcut(args, url)


def test_fresh_wipes_and_recreates_from_env(monkeypatch):
    async def _seed_extra():
        async with async_session_maker() as session:
            session.add(
                User(
                    email="temp.user@example.com",
                    username="tempuser",
                    first_name="Temp",
                    last_name="User",
                    hashed_password="x",
                    is_active=True,
                    is_verified=True,
                    is_superuser=False,
                )
            )
            await session.commit()

    cleanup_db._run_async(_seed_extra())

    monkeypatch.setattr(sys, "argv", ["cleanup_db.py", "--fresh"])
    monkeypatch.setenv("ORGANIZATION_NAME", "Fresh Env Org")
    monkeypatch.setenv("ORGANIZATION_CODE", "FEO")
    monkeypatch.setenv("SUPER_ADMIN_USERNAME", "freshadmin")
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "freshadmin@example.com")
    monkeypatch.setenv("SUPER_ADMIN_PASSWORD", "FreshAdmin@123!")
    cleanup_db.get_settings.cache_clear()
    try:
        exit_code = cleanup_db.main()
        assert exit_code == 0

        async def _verify():
            async with async_session_maker() as session:
                users = list(await session.scalars(select(User)))
                orgs = list(await session.scalars(select(Organization)))
                return users, orgs

        users, orgs = cleanup_db._run_async(_verify())
        assert len(users) == 1
        assert users[0].username == "freshadmin"
        assert users[0].email == "freshadmin@example.com"
        assert users[0].is_superuser is True
        assert len(orgs) == 1
        assert orgs[0].name == "Fresh Env Org"
        assert orgs[0].short_name == "FEO"
    finally:
        cleanup_db.get_settings.cache_clear()
