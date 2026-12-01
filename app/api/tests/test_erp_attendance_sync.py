"""ERP attendance ingestion: identity, corrections, conflicts, and races.

Requires the PostgreSQL test database. Concurrency cases open two real sessions
against it; they are not simulated with mocks.
"""

import asyncio
import uuid
from datetime import date, time

import pytest
from sqlalchemy import select

from core.database import async_session_maker
from core.erp_sync import acquire_erp_upsert_locks
from db.models import AttendanceRecord, AuditLog, Employee, Shift
from routers.erp.attendance import sync_records
from schemas.attendance import ErpAttendanceRecordCreate

DAY = date(2026, 12, 7)


async def _employee(session, suffix=None) -> Employee:
    suffix = suffix or uuid.uuid4().hex[:8]
    employee = Employee(employee_code=f"AT{suffix}", erp_id=f"employee-{suffix}", first_name="Attend")
    session.add(employee)
    await session.flush()
    return employee


def _record(employee: Employee, erp_id: str, **overrides) -> ErpAttendanceRecordCreate:
    payload = {
        "employee_erp_id": employee.erp_id,
        "erp_record_id": erp_id,
        "attendance_date": DAY,
        "status": "PRESENT",
        "punch_in": time(9, 0),
        "punch_out": time(18, 0),
        "worked_minutes": 480,
    }
    payload.update(overrides)
    return ErpAttendanceRecordCreate(**payload)


def _items(result, status):
    return [item for item in result.items if item.status == status]


@pytest.mark.asyncio
async def test_replaying_an_identical_record_is_a_duplicate_without_a_second_row():
    async with async_session_maker() as session:
        employee = await _employee(session)
        await session.commit()
        erp_id = f"att-{uuid.uuid4().hex}"

        first = await sync_records([_record(employee, erp_id)], session)
        assert [item.key for item in _items(first, "accepted")] == [erp_id]

        replay = await sync_records([_record(employee, erp_id)], session)
        assert [item.key for item in _items(replay, "duplicate")] == [erp_id]
        rows = (
            await session.execute(
                select(AttendanceRecord).where(AttendanceRecord.erp_record_id == erp_id)
            )
        ).scalars().all()
        assert len(rows) == 1


@pytest.mark.asyncio
async def test_changed_values_with_the_same_id_are_an_audited_correction():
    async with async_session_maker() as session:
        employee = await _employee(session)
        await session.commit()
        erp_id = f"att-{uuid.uuid4().hex}"
        await sync_records([_record(employee, erp_id)], session)

        corrected = await sync_records([_record(employee, erp_id, worked_minutes=420)], session)
        assert [item.key for item in _items(corrected, "accepted")] == [erp_id]
        row = await session.scalar(select(AttendanceRecord).where(AttendanceRecord.erp_record_id == erp_id))
        await session.refresh(row)
        assert row.worked_minutes == 420

        audit = await session.scalar(
            select(AuditLog).where(
                AuditLog.action == "ERP_ATTENDANCE_CORRECTED",
                AuditLog.filters_json.like(f"%{erp_id}%"),
            )
        )
        assert audit is not None
        assert "worked_minutes" in audit.filters_json


@pytest.mark.asyncio
async def test_a_different_erp_id_cannot_take_over_an_occupied_employee_date():
    async with async_session_maker() as session:
        employee = await _employee(session)
        await session.commit()
        first_id = f"att-{uuid.uuid4().hex}"
        second_id = f"att-{uuid.uuid4().hex}"
        await sync_records([_record(employee, first_id)], session)

        conflict = await sync_records([_record(employee, second_id, status="ABSENT")], session)
        failed = _items(conflict, "failed")
        assert [item.key for item in failed] == [second_id]
        assert failed[0].code == "ATTENDANCE_RECORD_CONFLICT"
        assert failed[0].retryable is False

        row = await session.scalar(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id == employee.id, AttendanceRecord.attendance_date == DAY
            )
        )
        assert row.erp_record_id == first_id and row.status == "PRESENT"


@pytest.mark.asyncio
async def test_an_erp_record_id_cannot_move_to_another_date():
    async with async_session_maker() as session:
        employee = await _employee(session)
        await session.commit()
        erp_id = f"att-{uuid.uuid4().hex}"
        await sync_records([_record(employee, erp_id)], session)

        moved = await sync_records(
            [_record(employee, erp_id, attendance_date=date(2026, 12, 8))], session
        )
        failed = _items(moved, "failed")
        assert failed[0].code == "ERP_RECORD_ID_CONFLICT"
        assert failed[0].retryable is False


@pytest.mark.asyncio
async def test_erp_adopts_an_hrms_created_row_for_the_same_day():
    async with async_session_maker() as session:
        employee = await _employee(session)
        existing = AttendanceRecord(
            employee_id=employee.id, attendance_date=DAY, status="ON_LEAVE", source="HRMS"
        )
        session.add(existing)
        await session.commit()
        erp_id = f"att-{uuid.uuid4().hex}"

        result = await sync_records([_record(employee, erp_id, status="ABSENT", worked_minutes=0)], session)
        assert [item.key for item in _items(result, "accepted")] == [erp_id]
        await session.refresh(existing)
        assert existing.erp_record_id == erp_id
        assert existing.source == "ERP" and existing.status == "ABSENT"

        audit = await session.scalar(
            select(AuditLog).where(
                AuditLog.action == "ERP_ATTENDANCE_ADOPTED",
                AuditLog.filters_json.like(f"%{erp_id}%"),
            )
        )
        assert audit is not None and "ON_LEAVE" in audit.filters_json


@pytest.mark.asyncio
async def test_an_omitted_shift_does_not_clear_the_existing_one():
    async with async_session_maker() as session:
        employee = await _employee(session)
        shift = Shift(erp_id=f"shift-{uuid.uuid4().hex}", name=f"Shift {uuid.uuid4().hex[:6]}", start_time=time(9, 0), end_time=time(18, 0))
        session.add(shift)
        await session.commit()
        erp_id = f"att-{uuid.uuid4().hex}"

        await sync_records([_record(employee, erp_id, shift_erp_id=shift.erp_id)], session)
        result = await sync_records([_record(employee, erp_id, worked_minutes=400)], session)
        assert [item.key for item in _items(result, "accepted")] == [erp_id]
        row = await session.scalar(select(AttendanceRecord).where(AttendanceRecord.erp_record_id == erp_id))
        await session.refresh(row)
        assert row.shift_id == shift.id and row.worked_minutes == 400


@pytest.mark.asyncio
async def test_unknown_employee_fails_and_unknown_shift_is_retryable():
    async with async_session_maker() as session:
        employee = await _employee(session)
        await session.commit()

        result = await sync_records(
            [
                _record(employee, f"att-{uuid.uuid4().hex}", shift_erp_id="UNKNOWN-SHIFT"),
                ErpAttendanceRecordCreate(
                    employee_code="NO-SUCH-EMPLOYEE",
                    erp_record_id=f"att-{uuid.uuid4().hex}",
                    attendance_date=DAY,
                    status="PRESENT",
                ),
            ],
            session,
        )
        failed = _items(result, "failed")
        assert {item.code for item in failed} == {"UNKNOWN_SHIFT_ERP_ID", "EMPLOYEE_NOT_FOUND"}
        assert {item.retryable for item in failed} == {False, True}
        assert result.accepted_count == 0 and result.received_count == 2


@pytest.mark.asyncio
async def test_concurrent_identical_chunks_produce_one_row_one_duplicate():
    async with async_session_maker() as session:
        employee = await _employee(session)
        await session.commit()
        employee_erp_id = employee.erp_id
    erp_id = f"att-{uuid.uuid4().hex}"

    async def worker():
        async with async_session_maker() as session:
            return await sync_records(
                [
                    ErpAttendanceRecordCreate(
                        employee_erp_id=employee_erp_id,
                        erp_record_id=erp_id,
                        attendance_date=DAY,
                        status="PRESENT",
                        worked_minutes=480,
                    )
                ],
                session,
            )

    results = await asyncio.gather(worker(), worker())
    statuses = sorted(result.items[0].status for result in results)
    assert statuses == ["accepted", "duplicate"]

    async with async_session_maker() as session:
        rows = (
            await session.execute(select(AttendanceRecord).where(AttendanceRecord.erp_record_id == erp_id))
        ).scalars().all()
        assert len(rows) == 1


@pytest.mark.asyncio
async def test_mixed_batch_commits_valid_items_and_a_retry_is_idempotent():
    async with async_session_maker() as session:
        employee = await _employee(session)
        await session.commit()
        good = f"att-{uuid.uuid4().hex}"
        bad = f"att-{uuid.uuid4().hex}"

        result = await sync_records(
            [
                _record(employee, good),
                # Different day: a second id for the *same* day could never be
                # accepted, even after the shift is fixed.
                _record(employee, bad, attendance_date=date(2026, 12, 9), shift_erp_id="UNKNOWN-SHIFT"),
            ],
            session,
        )
        assert result.accepted_count == 1 and result.failed_count == 1
        assert [item.key for item in _items(result, "accepted")] == [good]

        # Retrying the whole page after fixing the bad row is safe.
        retry = await sync_records(
            [_record(employee, good), _record(employee, bad, attendance_date=date(2026, 12, 9))], session
        )
        assert [item.key for item in _items(retry, "duplicate")] == [good]
        assert [item.key for item in _items(retry, "accepted")] == [bad]


@pytest.mark.asyncio
async def test_explicit_null_shift_clears_the_assignment_and_replays_as_duplicate():
    async with async_session_maker() as session:
        employee = await _employee(session)
        shift = Shift(erp_id=f"shift-{uuid.uuid4().hex}", name="Clear shift", start_time=time(9), end_time=time(18))
        session.add(shift)
        await session.commit()
        erp_id = f"att-{uuid.uuid4().hex}"
        await sync_records([_record(employee, erp_id, shift_erp_id=shift.erp_id)], session)
        cleared = await sync_records([_record(employee, erp_id, shift_erp_id=None)], session)
        assert cleared.accepted_count == 1 and cleared.failed_count == 0
        row = await session.scalar(select(AttendanceRecord).where(AttendanceRecord.erp_record_id == erp_id))
        assert row.shift_id is None
        replay = await sync_records([_record(employee, erp_id, shift_erp_id=None)], session)
        assert replay.duplicate_count == 1 and replay.failed_count == 0


@pytest.mark.asyncio
async def test_waiting_correction_reads_the_record_after_acquiring_the_lock(monkeypatch):
    from routers.erp import attendance

    async with async_session_maker() as writer:
        employee = await _employee(writer)
        await writer.commit()
        erp_id = f"att-{uuid.uuid4().hex}"
        await acquire_erp_upsert_locks(writer, "attendance", [f"{employee.id}:{DAY.isoformat()}"])
        writer.add(AttendanceRecord(
            employee_id=employee.id, attendance_date=DAY, erp_record_id=erp_id,
            source="ERP", status="PRESENT", punch_in=time(9), punch_out=time(18), worked_minutes=480,
        ))
        await writer.flush()
        waiting = asyncio.Event()

        async def wait_for_lock(session, entity, keys):
            waiting.set()
            await acquire_erp_upsert_locks(session, entity, keys)

        monkeypatch.setattr(attendance, "acquire_erp_upsert_locks", wait_for_lock)

        async def correct():
            async with async_session_maker() as session:
                return await sync_records([_record(employee, erp_id, worked_minutes=420)], session)

        task = asyncio.create_task(correct())
        try:
            await asyncio.wait_for(waiting.wait(), timeout=10)
            await writer.commit()
            result = await asyncio.wait_for(task, timeout=10)
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        assert result.accepted_count == 1 and result.duplicate_count == 0 and result.failed_count == 0
        row = await writer.scalar(select(AttendanceRecord).where(AttendanceRecord.erp_record_id == erp_id))
        await writer.refresh(row)
        assert row.worked_minutes == 420
