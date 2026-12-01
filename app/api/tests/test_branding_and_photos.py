from __future__ import annotations

import asyncio
import base64
import selectors
import sys
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from core.auth import get_jwt_strategy, get_user_db, get_user_manager
from core.database import async_session_maker, auth_engine
from db.models import Department, Employee, Organization, Unit, User
from main import app
from routers.erp.employees import _apply_employee_upsert
from schemas.employees import EmployeeUpsert
from utils.image_validation import validate_image_source

# Valid 1x1 transparent PNG
SAMPLE_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
SAMPLE_PNG_B64 = base64.b64encode(SAMPLE_PNG_BYTES).decode("ascii")
SAMPLE_PNG_DATA_URI = f"data:image/png;base64,{SAMPLE_PNG_B64}"


def run_async(coro):
    if sys.platform == "win32":
        return asyncio.run(coro, loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()))
    return asyncio.run(coro)


def test_validate_image_source_supports_oracle_base64_urls_and_blocks_unsafe_inputs():
    # Standard PNG data URI
    assert validate_image_source(SAMPLE_PNG_DATA_URI) == SAMPLE_PNG_DATA_URI
    # Raw Base64 PNG (e.g. Oracle BLOB UTL_ENCODE.BASE64_ENCODE with 64-col CRLF wrapping)
    wrapped_b64 = "\r\n".join(SAMPLE_PNG_B64[i:i + 64] for i in range(0, len(SAMPLE_PNG_B64), 64))
    assert validate_image_source(wrapped_b64) == SAMPLE_PNG_DATA_URI
    # HTTPS and local relative paths
    assert validate_image_source("  https://cdn.example.com/logo.png  ") == "https://cdn.example.com/logo.png"
    assert validate_image_source("/brand/company.png") == "/brand/company.png"
    assert validate_image_source("   ") is None

    # Unsafe or oversized inputs rejected
    with pytest.raises(ValueError):
        validate_image_source("data:image/svg+xml;base64,PHN2Zy8+")
    with pytest.raises(ValueError):
        validate_image_source("http://cdn.example.com/logo.png")
    with pytest.raises(ValueError):
        validate_image_source("javascript:alert(1)")
    with pytest.raises(ValueError):
        validate_image_source(base64.b64encode(b"not-an-image").decode("ascii"))
    oversized = b"\x89PNG\r\n\x1a\n" + (b"A" * (260 * 1024))
    with pytest.raises(ValueError):
        validate_image_source(base64.b64encode(oversized).decode("ascii"))


def test_erp_employee_photo_upsert_and_profile_visibility():
    suffix = uuid.uuid4().hex[:6]

    async def seed_and_upsert() -> dict[str, object]:
        async with async_session_maker() as session:
            org = await session.scalar(select(Organization).order_by(Organization.id.asc()))
            if org is None:
                org = Organization(name=f"Photo Org {suffix}", short_name=f"PO_{suffix}")
                session.add(org)
                await session.flush()

            unit = Unit(organization_id=org.id, erp_id=f"photo-unit-{suffix}", name=f"Photo Unit {suffix}", code=f"PU_{suffix}")
            session.add(unit)
            await session.flush()

            dept = Department(unit_id=unit.id, erp_id=f"photo-dept-{suffix}", name=f"Photo Dept {suffix}", code=f"PD_{suffix}")
            session.add(dept)
            await session.flush()

            async for user_db in get_user_db(session):
                async for user_manager in get_user_manager(user_db):
                    emp_id = await _apply_employee_upsert(
                        f"ERP-PHOTO-{suffix}",
                        EmployeeUpsert(
                            erp_id=f"ERP-PHOTO-{suffix}",
                            employee_code=f"EMPPH_{suffix}",
                            first_name="Asha",
                            last_name="Nair",
                            official_email=f"asha.{suffix}@example.com",
                            phone_number=f"9{int(suffix, 16):09d}",
                            initial_password="StrongPassword!123",
                            unit_erp_id=unit.erp_id,
                            department_erp_id=dept.erp_id,
                            # Raw Oracle-style Base64 string without data: prefix
                            photo_url=SAMPLE_PNG_B64,
                        ),
                        user_manager,
                        session,
                    )
                    await session.commit()

                    emp = await session.get(Employee, emp_id)
                    assert emp is not None and emp.user_id is not None
                    assert emp.photo_url == SAMPLE_PNG_DATA_URI
                    user = await session.get(User, emp.user_id)
                    assert user is not None
                    user.must_change_password = False
                    await session.commit()

                    token = await get_jwt_strategy().write_token(user)
                    break
                break
        await auth_engine.dispose()
        return {"token": token, "emp_id": emp_id, "erp_id": f"ERP-PHOTO-{suffix}"}

    seeded = run_async(seed_and_upsert())
    headers = {"Authorization": f"Bearer {seeded['token']}"}

    with TestClient(app) as client:
        me_resp = client.get("/api/v1/users/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["photo_url"] == SAMPLE_PNG_DATA_URI

        emp_resp = client.get(f"/api/v1/employees/{seeded['emp_id']}", headers=headers)
        assert emp_resp.status_code == 200
        assert emp_resp.json()["photo_url"] == SAMPLE_PNG_DATA_URI

        list_resp = client.get("/api/v1/employees/", headers=headers)
        assert list_resp.status_code == 200
        matching_items = [item for item in list_resp.json()["items"] if item["id"] == seeded["emp_id"]]
        assert len(matching_items) == 1
        assert matching_items[0]["photo_url"] == SAMPLE_PNG_DATA_URI

    # Oversized > 250 KB Base64 payload rejected before full decode
    oversized_b64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"A" * (260 * 1024)).decode("ascii")
    with pytest.raises(ValueError):
        validate_image_source(oversized_b64)

    # Now verify ERP can update photo_url to HTTPS URL, preserve when omitted, and clear back to None
    async def update_and_clear() -> None:
        async with async_session_maker() as session:
            async for user_db in get_user_db(session):
                async for user_manager in get_user_manager(user_db):
                    await _apply_employee_upsert(
                        str(seeded["erp_id"]),
                        EmployeeUpsert(photo_url="https://cdn.example.com/photos/asha.jpg"),
                        user_manager,
                        session,
                    )
                    await session.commit()
                    emp = await session.get(Employee, int(seeded["emp_id"]))
                    assert emp is not None
                    assert emp.photo_url == "https://cdn.example.com/photos/asha.jpg"

                    await _apply_employee_upsert(
                        str(seeded["erp_id"]),
                        EmployeeUpsert(last_name="Sharma"),
                        user_manager,
                        session,
                    )
                    await session.commit()
                    await session.refresh(emp)
                    assert emp.last_name == "Sharma"
                    assert emp.photo_url == "https://cdn.example.com/photos/asha.jpg"

                    await _apply_employee_upsert(
                        str(seeded["erp_id"]),
                        EmployeeUpsert(photo_url=None),
                        user_manager,
                        session,
                    )
                    await session.commit()
                    await session.refresh(emp)
                    assert emp.photo_url is None
                    break
                break
        await auth_engine.dispose()

    run_async(update_and_clear())


def test_organization_branding_permissions_and_persistence():
    suffix = uuid.uuid4().hex[:6]

    async def seed() -> dict[str, str]:
        async with async_session_maker() as session:
            org = await session.scalar(select(Organization).order_by(Organization.id.asc()))
            if org is None:
                org = Organization(name=f"Brand Org {suffix}", short_name=f"BO_{suffix}")
                session.add(org)
                await session.flush()

            unit = Unit(organization_id=org.id, name=f"Brand Unit {suffix}", code=f"BU_{suffix}")
            session.add(unit)
            await session.flush()

            dept = Department(unit_id=unit.id, name=f"Brand Dept {suffix}", code=f"BD_{suffix}")
            session.add(dept)
            await session.flush()

            async def mk_user(tag: str, *, superuser: bool = False, role: str | None = None, scope: str = "SELF", scope_id: int | None = None):
                u = User(
                    username=f"{tag}_{suffix}",
                    email=f"{tag}_{suffix}@example.com",
                    hashed_password="fake",
                    first_name=tag.title(),
                    last_name="User",
                    is_active=True,
                    is_verified=True,
                    is_superuser=superuser,
                )
                session.add(u)
                await session.flush()
                if not superuser:
                    e = Employee(
                        user_id=u.id,
                        employee_code=f"EBR_{tag}_{suffix}",
                        first_name=tag.title(),
                        last_name="Emp",
                        role=role or "EMPLOYEE",
                        business_role=role,
                        access_scope=scope,
                        access_scope_id=scope_id,
                        unit_id=unit.id,
                        department_id=dept.id,
                        status="ACTIVE",
                    )
                    session.add(e)
                    await session.flush()
                return u

            emp_u = await mk_user("emp")
            dm_u = await mk_user("dm", role="DEPARTMENT_MANAGER", scope="DEPARTMENT", scope_id=dept.id)
            owner_u = await mk_user("owner", role="ORGANIZATION_OWNER", scope="ORGANIZATION")
            unit_hr_u = await mk_user("uhr", role="HR_ADMIN", scope="UNIT", scope_id=unit.id)
            org_hr_u = await mk_user("ohr", role="HR_ADMIN", scope="ORGANIZATION")
            sa_u = await mk_user("sa", superuser=True)
            await session.commit()

            strat = get_jwt_strategy()
            tokens = {
                "emp": await strat.write_token(emp_u),
                "dm": await strat.write_token(dm_u),
                "owner": await strat.write_token(owner_u),
                "unit_hr": await strat.write_token(unit_hr_u),
                "org_hr": await strat.write_token(org_hr_u),
                "sa": await strat.write_token(sa_u),
            }
        await auth_engine.dispose()
        return tokens

    tokens = run_async(seed())
    with TestClient(app) as client:
        for denied in ("emp", "dm", "owner", "unit_hr"):
            resp = client.patch(
                "/api/v1/org/organization/branding",
                headers={"Authorization": f"Bearer {tokens[denied]}"},
                json={"logo_url": SAMPLE_PNG_DATA_URI},
            )
            assert resp.status_code == 403, denied

        # Invalid SVG / http rejected cleanly
        bad_resp = client.patch(
            "/api/v1/org/organization/branding",
            headers={"Authorization": f"Bearer {tokens['org_hr']}"},
            json={"logo_url": "data:image/svg+xml;base64,PHN2Zy8+"},
        )
        assert bad_resp.status_code == 422

        # Org HR can upload logo
        ok_resp = client.patch(
            "/api/v1/org/organization/branding",
            headers={"Authorization": f"Bearer {tokens['org_hr']}"},
            json={"logo_url": SAMPLE_PNG_DATA_URI},
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["logo_url"] == SAMPLE_PNG_DATA_URI

        # Organization read exposes saved logo_url
        get_resp = client.get(
            "/api/v1/org/organization",
            headers={"Authorization": f"Bearer {tokens['emp']}"},
        )
        assert get_resp.status_code == 200
        assert get_resp.json()["logo_url"] == SAMPLE_PNG_DATA_URI

        # Super Admin can remove logo_url
        clear_resp = client.patch(
            "/api/v1/org/organization/branding",
            headers={"Authorization": f"Bearer {tokens['sa']}"},
            json={"logo_url": None},
        )
        assert clear_resp.status_code == 200
        assert clear_resp.json()["logo_url"] is None
