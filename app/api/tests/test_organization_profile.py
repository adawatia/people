from __future__ import annotations

import asyncio
import selectors
import sys
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from core.auth import get_jwt_strategy, get_user_db, get_user_manager
from core.database import async_session_maker
from db.models import AuditLog, Organization, User
from main import app
from schemas.org import UnitUpdate
from services.org_service import OrgService


def run_async(coro):
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))
    return asyncio.run(coro)


def _mint_token(user: User) -> str:
    async def _issue() -> str:
        async with async_session_maker() as session:
            async for user_db in get_user_db(session):
                async for manager in get_user_manager(user_db):
                    return await get_jwt_strategy().write_token(user)
        raise RuntimeError("Could not mint token")

    return run_async(_issue())


def test_technical_admin_can_update_organization_profile_with_audit():
    suffix = uuid.uuid4().hex[:6]

    async def _get_users() -> tuple[User, User]:
        async with async_session_maker() as session:
            admin = await session.scalar(select(User).where(User.is_superuser.is_(True)).limit(1))
            assert admin is not None
            regular = User(
                email=f"org.member.{suffix}@example.com",
                username=f"orgmember_{suffix}",
                first_name="Org",
                last_name="Member",
                hashed_password="x",
                is_active=True,
                is_verified=True,
                is_superuser=False,
            )
            session.add(regular)
            await session.commit()
            await session.refresh(regular)
            return admin, regular

    admin, regular = run_async(_get_users())
    admin_token = _mint_token(admin)
    regular_token = _mint_token(regular)

    with TestClient(app) as client:
        # Non-superuser is forbidden
        denied = client.patch(
            "/api/v1/org/organization",
            headers={"Authorization": f"Bearer {regular_token}"},
            json={"city": "Ludhiana"},
        )
        assert denied.status_code == 403

        # Blank name is rejected with 422
        invalid = client.patch(
            "/api/v1/org/organization",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"name": "   "},
        )
        assert invalid.status_code == 422

        # Super Admin can update profile fields; erp_id is ignored
        res = client.patch(
            "/api/v1/org/organization",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "name": "DATLABS",
                "short_name": "DAT",
                "industry": "Technology",
                "address_line1": "Guru Nanak Nagar, 33 Feet Road",
                "address_line2": "Mundian Kalan",
                "city": "Ludhiana",
                "state": "Punjab",
                "country": "India",
                "postal_code": "141015",
                "phone": "918437330408",
                "email": "sales@datlabs.in",
                "website": "datlabs.in",
                "tax_id": "123456789",
                "erp_id": "SHOULD_NOT_APPLY",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["name"] == "DATLABS"
        assert body["short_name"] == "DAT"
        assert body["city"] == "Ludhiana"
        assert body["tax_id"] == "123456789"
        assert body["erp_id"] != "SHOULD_NOT_APPLY"

    async def _verify_audit() -> None:
        async with async_session_maker() as session:
            org = await session.scalar(select(Organization).order_by(Organization.id.asc()))
            assert org is not None
            assert org.city == "Ludhiana"
            audit = await session.scalar(
                select(AuditLog)
                .where(AuditLog.action == "ORGANIZATION_PROFILE_UPDATED")
                .order_by(AuditLog.id.desc())
                .limit(1)
            )
            assert audit is not None
            assert audit.actor_user_id == admin.id

    run_async(_verify_audit())


def test_erp_unit_upsert_persists_full_address():
    suffix = uuid.uuid4().hex[:6]

    async def _run():
        async with async_session_maker() as session:
            service = OrgService(session)
            unit = await service.upsert_unit(
                f"UNIT-{suffix}",
                UnitUpdate(
                    name=f"Ludhiana Plant {suffix}",
                    code=f"LDH{suffix[:3].upper()}",
                    address_line1="Guru Nanak Nagar, 33 Feet Road",
                    address_line2="Mundian Kalan",
                    city="Ludhiana",
                    state="Punjab",
                    country="India",
                    postal_code="141015",
                    is_active=True,
                ),
            )
            return unit

    unit = run_async(_run())
    assert unit.address_line1 == "Guru Nanak Nagar, 33 Feet Road"
    assert unit.address_line2 == "Mundian Kalan"
    assert unit.city == "Ludhiana"
    assert unit.state == "Punjab"
    assert unit.country == "India"
    assert unit.postal_code == "141015"
