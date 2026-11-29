"""Targeted regression tests for bug and edge-case fixes."""

import uuid
from datetime import time, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from core.database import async_session_maker
from core.employee_access import EmployeeAccessScope
from core.tokens import hash_refresh_token
from db.models import AuthSession, Employee, LeaveType, Shift, ShiftAssignment, User, now_ist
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
            refresh_token_hash=hash_refresh_token(stolen_raw),
            token_fingerprint="0" * 16,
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
