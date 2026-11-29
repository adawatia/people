"""Targeted regression tests for bug and edge-case fixes."""

import uuid
from datetime import time, timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from core.database import async_session_maker
from core.employee_access import EmployeeAccessScope
from core.tokens import hash_refresh_token
from db.models import (
    AuthSession,
    Department,
    Employee,
    LeaveApplication,
    LeaveType,
    Organization,
    Shift,
    ShiftAssignment,
    Unit,
    User,
    now_ist,
)
from main import app
from schemas.leaves import LeaveApplicationCreate, LeaveTypeCreate
from services.auth_service import AuthService
from services.leave_service import LeaveService
from services.shift_service import ShiftService


def test_employee_access_scope_is_empty_vs_self_only():
    empty = EmployeeAccessScope()
    assert empty.is_empty is True
    assert empty.self_only is True

    self_scope = EmployeeAccessScope(employee_ids={42})
    assert self_scope.is_empty is False
    assert self_scope.self_only is True


@pytest.mark.asyncio
async def test_expired_rotated_refresh_token_triggers_reuse_detection():
    suffix = uuid.uuid4().hex[:8]
    async with async_session_maker() as session:
        user = User(
            username=f"reuse_{suffix}",
            email=f"reuse_{suffix}@example.com",
            hashed_password="x",
            is_active=True,
            is_verified=True,
        )
        session.add(user)
        await session.flush()

        service = AuthService(session)
        issued = await service.issue_session(user, user_agent="pytest", ip_address="127.0.0.1")
        live_session = await service.repo.get_by_token_hash(hash_refresh_token(issued.refresh_token))
        assert live_session is not None

        stolen_raw = f"stolen-{suffix}"
        expired_rotated = AuthSession(
            user_id=user.id,
            token_hash=hash_refresh_token(stolen_raw),
            expires_at=now_ist() - timedelta(minutes=5),
            absolute_expires_at=now_ist() + timedelta(hours=1),
            last_used_at=now_ist() - timedelta(minutes=10),
            revoked_at=now_ist() - timedelta(minutes=6),
            revoked_reason="rotated",
            replaced_by_id=live_session.id,
        )
        session.add(expired_rotated)
        await session.commit()

        with pytest.raises(HTTPException) as exc:
            await service.refresh(stolen_raw, ip_address="127.0.0.1")
        assert exc.value.status_code == 401
        assert "reuse" in exc.value.detail.lower()

        refreshed_live = await session.scalar(select(AuthSession).where(AuthSession.id == live_session.id))
        assert refreshed_live is not None
        assert refreshed_live.revoked_at is not None
        assert refreshed_live.revoked_reason == "reuse_detected"


@pytest.mark.asyncio
async def test_leave_type_case_insensitive_duplicate_and_inactive_apply():
    suffix = uuid.uuid4().hex[:6].upper()
    async with async_session_maker() as session:
        emp = Employee(employee_code=f"LT{suffix}", first_name="Leave", status="ACTIVE")
        session.add(emp)
        await session.flush()

        service = LeaveService(session)
        created = await service.create_type(LeaveTypeCreate(name=f"Casual {suffix}", code=f"c{suffix.lower()}"))
        assert created.code == f"C{suffix}"

        with pytest.raises(HTTPException) as dup_exc:
            await service.create_type(LeaveTypeCreate(name=f"Dup {suffix}", code=f" c{suffix.lower()} "))
        assert dup_exc.value.status_code == 400

        lt = await session.get(LeaveType, created.id)
        assert lt is not None
        lt.is_active = False
        await session.commit()

        today_ist = now_ist().date()
        with pytest.raises(HTTPException) as inactive_exc:
            await service.apply_leave(
                LeaveApplicationCreate(
                    employee_id=emp.id,
                    leave_type_id=created.id,
                    from_date=today_ist,
                    to_date=today_ist,
                    reason="Testing inactive leave type",
                )
            )
        assert inactive_exc.value.status_code == 400
        assert "inactive" in inactive_exc.value.detail.lower()


@pytest.mark.asyncio
async def test_cancel_future_shift_assignment_clamps_effective_to():
    suffix = uuid.uuid4().hex[:6]
    async with async_session_maker() as session:
        emp = Employee(employee_code=f"SH{suffix}", first_name="Shift", status="ACTIVE")
        shift = Shift(
            name=f"General {suffix}",
            code=f"GEN{suffix}",
            start_time=time(9, 0),
            end_time=time(18, 0),
            is_active=True,
        )
        session.add_all([emp, shift])
        await session.flush()

        future_start = now_ist().date() + timedelta(days=10)
        assignment = ShiftAssignment(
            employee_id=emp.id,
            shift_id=shift.id,
            effective_from=future_start,
            effective_to=future_start + timedelta(days=5),
            status="ACTIVE",
        )
        session.add(assignment)
        await session.commit()

        service = ShiftService(session)
        cancelled = await service.cancel_assignment(assignment.id)
        assert cancelled.status == "CANCELLED"
        assert cancelled.effective_to is not None
        assert cancelled.effective_to >= future_start


def test_indian_seeder_imports_and_preserves_users_table():
    from db.seeders.cleanup import PRESERVED_TABLES
    from db.seeders.runner import seed_indian_data

    assert callable(seed_indian_data)
    assert {"alembic_version", "users"} <= PRESERVED_TABLES


@pytest.mark.asyncio
async def test_attendance_calendar_and_summary_validate_month_and_year():
    suffix = uuid.uuid4().hex[:8]
    async with async_session_maker() as session:
        user = User(
            username=f"att_val_{suffix}",
            email=f"att_val_{suffix}@example.com",
            hashed_password="x",
            is_active=True,
            is_verified=True,
        )
        session.add(user)
        await session.flush()
        emp = Employee(employee_code=f"AV{suffix[:6]}", first_name="Att", status="ACTIVE", user_id=user.id)
        session.add(emp)
        await session.commit()
        issued = await AuthService(session).issue_session(user, user_agent="pytest", ip_address="127.0.0.1")
        token = issued.access_token
        emp_id = emp.id

    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {token}"}
        for endpoint in ("calendar", "summary"):
            res_bad_month = client.get(
                f"/api/v1/attendance/employee/{emp_id}/{endpoint}?year=2026&month=13",
                headers=headers,
            )
            assert res_bad_month.status_code == 422
            res_bad_year = client.get(
                f"/api/v1/attendance/employee/{emp_id}/{endpoint}?year=0&month=1",
                headers=headers,
            )
            assert res_bad_year.status_code == 422


@pytest.mark.asyncio
async def test_manager_cannot_apply_or_cancel_leave_for_another_employee():
    suffix = uuid.uuid4().hex[:8]
    async with async_session_maker() as session:
        org = await session.scalar(select(Organization).order_by(Organization.id.asc()))
        if org is None:
            org = Organization(name=f"Org {suffix}")
            session.add(org)
            await session.flush()
        unit = Unit(organization_id=org.id, name=f"Unit {suffix}", code=f"U{suffix[:6]}", is_active=True)
        session.add(unit)
        await session.flush()
        dept = Department(name=f"Dept {suffix}", code=f"D{suffix[:6]}", unit_id=unit.id, is_active=True)
        session.add(dept)
        await session.flush()

        mgr_user = User(
            username=f"mgr_{suffix}",
            email=f"mgr_{suffix}@example.com",
            hashed_password="x",
            is_active=True,
            is_verified=True,
        )
        sub_user = User(
            username=f"sub_{suffix}",
            email=f"sub_{suffix}@example.com",
            hashed_password="x",
            is_active=True,
            is_verified=True,
        )
        session.add_all([mgr_user, sub_user])
        await session.flush()

        mgr_emp = Employee(
            employee_code=f"MG{suffix[:6]}",
            first_name="Manager",
            status="ACTIVE",
            user_id=mgr_user.id,
            unit_id=unit.id,
            department_id=dept.id,
            business_role="DEPARTMENT_MANAGER",
            access_scope="DEPARTMENT",
            access_scope_id=dept.id,
        )
        sub_emp = Employee(
            employee_code=f"SB{suffix[:6]}",
            first_name="Sub",
            status="ACTIVE",
            user_id=sub_user.id,
            unit_id=unit.id,
            department_id=dept.id,
        )
        lt = LeaveType(name=f"Casual {suffix}", code=f"CL{suffix[:4].upper()}", is_active=True)
        session.add_all([mgr_emp, sub_emp, lt])
        await session.flush()

        today_ist = now_ist().date()
        leave_app = LeaveApplication(
            employee_id=sub_emp.id,
            leave_type_id=lt.id,
            from_date=today_ist + timedelta(days=2),
            to_date=today_ist + timedelta(days=2),
            days_count=1.0,
            reason="Personal errand",
            status="PENDING",
        )
        session.add(leave_app)
        await session.commit()

        issued = await AuthService(session).issue_session(mgr_user, user_agent="pytest", ip_address="127.0.0.1")
        mgr_token = issued.access_token
        sub_id = sub_emp.id
        lt_id = lt.id
        app_id = leave_app.id

    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {mgr_token}"}
        apply_res = client.post(
            "/api/v1/leaves/",
            headers=headers,
            json={
                "employee_id": sub_id,
                "leave_type_id": lt_id,
                "from_date": str(today_ist + timedelta(days=5)),
                "to_date": str(today_ist + timedelta(days=5)),
                "reason": "Applying on behalf of subordinate",
            },
        )
        assert apply_res.status_code == 403

        cancel_res = client.patch(
            f"/api/v1/leaves/{app_id}/cancel",
            headers=headers,
            json={"reason": "Cancelling someone else"},
        )
        assert cancel_res.status_code == 403
