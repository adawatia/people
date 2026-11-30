"""ERP bulk lookups stay bounded while item outcomes retain their ordering."""

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import event, select

from core.database import async_session_maker, auth_engine
from db.models import AttendanceRecord, Employee
from routers.erp.attendance import sync_records
from routers.erp.overtime import ErpOvertimeRecord, sync_overtime_bulk
from schemas.attendance import ErpAttendanceRecordCreate


@pytest.mark.asyncio(loop_scope="module")
async def test_attendance_bulk_preserves_retries_failures_and_chunk_lookup_count():
    suffix = uuid.uuid4().hex[:8]
    async with async_session_maker() as session:
        employee = Employee(erp_id=f"employee-{suffix}", employee_code=f"PA{suffix}", first_name="Bulk")
        session.add(employee)
        await session.commit()
        employee_id = employee.id
        employee_code = employee.employee_code
        employee_erp_id = employee.erp_id

        day = date(2026, 4, 1)
        first = f"att-{suffix}-first"
        second = f"att-{suffix}-second"
        result = await sync_records([
            ErpAttendanceRecordCreate(employee_code=employee_code, erp_record_id=first,
                                      attendance_date=day, status="PRESENT"),
            ErpAttendanceRecordCreate(employee_code=employee_code, erp_record_id=first,
                                      attendance_date=day, status="PRESENT"),
            ErpAttendanceRecordCreate(employee_code=employee_code, erp_record_id=f"att-{suffix}-bad",
                                      attendance_date=day + timedelta(days=1), shift_erp_id="UNKNOWN-SHIFT", status="ABSENT"),
            ErpAttendanceRecordCreate(employee_code=employee_code, erp_record_id=second,
                                      attendance_date=day, status="ABSENT"),
        ], session)
        accepted = [item for item in result.items if item.status == "accepted"]
        duplicates = [item for item in result.items if item.status == "duplicate"]
        failed = [item for item in result.items if item.status == "failed"]
        assert [item.key for item in accepted] == [first]
        assert [item.key for item in duplicates] == [first]
        assert len(failed) == 2
        # A second ERP record id may not silently take over an occupied date.
        conflict = next(item for item in failed if item.key == second)
        assert conflict.code == "ATTENDANCE_RECORD_CONFLICT" and conflict.retryable is False
        assert next(item for item in failed if item.key.endswith("bad")).code == "UNKNOWN_SHIFT_ERP_ID"
        record = await session.scalar(select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee_id, AttendanceRecord.attendance_date == day
        ))
        assert record is not None and record.erp_record_id == first and record.status == "PRESENT"

        selects = 0

        def count_select(_connection, _cursor, statement, _parameters, _context, _many):
            nonlocal selects
            if statement.lstrip().upper().startswith("SELECT"):
                selects += 1

        event.listen(auth_engine.sync_engine, "before_cursor_execute", count_select)
        try:
            retry = await sync_records([
                ErpAttendanceRecordCreate(employee_erp_id=employee_erp_id, erp_record_id=first,
                                          attendance_date=day, status="PRESENT")
                for _ in range(500)
            ] + [
                ErpAttendanceRecordCreate(employee_erp_id=employee_erp_id, erp_record_id=f"att-{suffix}-next",
                                          attendance_date=day + timedelta(days=1), status="PRESENT")
            ], session)
        finally:
            event.remove(auth_engine.sync_engine, "before_cursor_execute", count_select)
        retry_duplicates = [item for item in retry.items if item.status == "duplicate"]
        retry_accepted = [item for item in retry.items if item.status == "accepted"]
        assert len(retry_duplicates) == 500 and len(retry_accepted) == 1
        assert not [item for item in retry.items if item.status == "failed"]
        assert selects <= 12


@pytest.mark.asyncio(loop_scope="module")
async def test_overtime_bulk_preserves_savepoints_and_chunk_lookup_count():
    suffix = uuid.uuid4().hex[:8]
    async with async_session_maker() as session:
        employee = Employee(erp_id=f"employee-{suffix}", employee_code=f"PO{suffix}", first_name="Bulk")
        attendance = AttendanceRecord(employee=employee, erp_record_id=f"attendance-{suffix}", attendance_date=date(2026, 4, 1), status="PRESENT")
        session.add_all([employee, attendance])
        await session.commit()
        employee_erp_id = employee.erp_id
        attendance_erp_record_id = attendance.erp_record_id

        first = f"ot-{suffix}-first"
        result = await sync_overtime_bulk([
            ErpOvertimeRecord(employee_erp_id=employee_erp_id, attendance_erp_record_id=attendance_erp_record_id,
                              erp_event_id=first, calculated_minutes=60),
            ErpOvertimeRecord(employee_erp_id=employee_erp_id, attendance_erp_record_id=attendance_erp_record_id,
                              erp_event_id=first, calculated_minutes=60),
            ErpOvertimeRecord(employee_erp_id=employee_erp_id, attendance_erp_record_id=attendance_erp_record_id,
                              erp_event_id=f"ot-{suffix}-bad", calculated_minutes=60, status="APPROVED"),
            ErpOvertimeRecord(employee_erp_id=employee_erp_id, attendance_erp_record_id=attendance_erp_record_id,
                              erp_event_id=f"ot-{suffix}-second", calculated_minutes=30),
        ], session)
        assert len([i for i in result.items if i.status == "accepted"]) == 2
        assert len([i for i in result.items if i.status == "duplicate"]) == 1
        assert len([i for i in result.items if i.status == "failed"]) == 1

        selects = 0

        def count_select(_connection, _cursor, statement, _parameters, _context, _many):
            nonlocal selects
            if statement.lstrip().upper().startswith("SELECT"):
                selects += 1

        event.listen(auth_engine.sync_engine, "before_cursor_execute", count_select)
        try:
            retry = await sync_overtime_bulk([
                ErpOvertimeRecord(employee_erp_id=employee_erp_id, attendance_erp_record_id=attendance_erp_record_id,
                                  erp_event_id=first, calculated_minutes=60)
                for _ in range(500)
            ] + [
                ErpOvertimeRecord(employee_erp_id=employee_erp_id, attendance_erp_record_id=attendance_erp_record_id,
                                  erp_event_id=f"ot-{suffix}-next", calculated_minutes=15)
            ], session)
        finally:
            event.remove(auth_engine.sync_engine, "before_cursor_execute", count_select)
        retry_duplicates = [item for item in retry.items if item.status == "duplicate"]
        retry_accepted = [item for item in retry.items if item.status == "accepted"]
        assert len(retry_duplicates) == 500 and len(retry_accepted) == 1
        assert not [item for item in retry.items if item.status == "failed"]
        assert selects <= 10
