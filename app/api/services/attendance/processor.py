from __future__ import annotations

from datetime import date, datetime, time, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select

from db.models import (
    IST,
    AttendanceRecord,
    Employee,
    LeaveApplication,
    WorkArrangementRequest,
)
from schemas.attendance import (
    ProcessAttendanceRequest,
    ProcessAttendanceResponse,
)
from services.shift_service import ShiftService


class AttendanceProcessorMixin:
    async def process_attendance_for_employee_date(
        self,
        employee: Employee,
        target_date: date,
    ) -> tuple[AttendanceRecord, bool]:
        """
        Processes attendance for a single employee on target_date:
        - Resolves shift assignments and cross-midnight windows.
        - Gathers punches within shift margins.
        - Calculates worked_minutes, overtime, late arrival, early exit.
        - Checks approved leave and holidays before marking absent.
        - Creates or updates AttendanceRecord.
        """
        existing_record = await self.record_repo.get_by_employee_and_date(employee.id, target_date)
        is_created = existing_record is None

        # ERP-finalized records are the source of truth and must not be replaced
        # by the local calculation pass.
        if existing_record and existing_record.sync_status == "ERP_CONFIRMED":
            return existing_record, False

        # 1. Resolve Shift
        assignments = await self.shift_service.repo.list_active_assignments_for_date(employee.id, target_date)
        shift = assignments[0].shift if assignments and assignments[0].shift else None
        if not shift and employee.shift_id:
            shift = await self.shift_service.repo.get_by_id(employee.shift_id)

        # 2. Gather Punches (use IST-aware bounds for TIMESTAMPTZ comparison)
        if shift:
            window = self.shift_service.get_shift_window(shift, target_date)
            from_time = window.actual_start if window.actual_start.tzinfo else window.actual_start.replace(tzinfo=IST)
            to_time = window.actual_end if window.actual_end.tzinfo else window.actual_end.replace(tzinfo=IST)
            punches = await self.punch_repo.list_punches(
                employee_id=employee.id,
                from_time=from_time,
                to_time=to_time,
            )
        else:
            window = None
            day_start = datetime.combine(target_date, time(0, 0, 0), tzinfo=IST)
            day_end = datetime.combine(target_date, time(23, 59, 59), tzinfo=IST)
            punches = await self.punch_repo.list_punches(
                employee_id=employee.id,
                from_time=day_start,
                to_time=day_end,
            )

        # 3. Check Holiday / Weekly Off
        is_hol_or_off, is_weekly_off, _ = await self.holiday_service.is_holiday_or_weekly_off(employee.id, target_date)

        # 4. Check Approved Leaves
        leave_stmt = select(LeaveApplication).where(
            LeaveApplication.employee_id == employee.id,
            LeaveApplication.status == "APPROVED",
            LeaveApplication.from_date <= target_date,
            LeaveApplication.to_date >= target_date,
        )
        leave_app = (await self.session.execute(leave_stmt)).scalars().first()

        # 4b. Check Approved Work Arrangements (WFH / OD / Field Work)
        wa_stmt = select(WorkArrangementRequest).where(
            WorkArrangementRequest.employee_id == employee.id,
            WorkArrangementRequest.status == "APPROVED",
            WorkArrangementRequest.from_date <= target_date,
            WorkArrangementRequest.to_date >= target_date,
        )
        work_arr = (await self.session.execute(wa_stmt)).scalars().first()

        # 5. Evaluate Status & Times
        punch_in_val: time | None = None
        punch_out_val: time | None = None
        worked_minutes = 0
        overtime_minutes = 0
        late_minutes = 0
        early_exit_minutes = 0
        status_val: str

        if punches:
            in_punches = [p for p in punches if p.punch_type == "IN"]
            out_punches = [p for p in punches if p.punch_type == "OUT"]

            first_in = min((p.punch_time for p in in_punches), default=None)
            if not first_in:
                first_in = min((p.punch_time for p in punches), default=None)

            last_out = max((p.punch_time for p in out_punches), default=None)
            if not last_out and len(punches) > 1:
                last_out = max((p.punch_time for p in punches), default=None)

            if first_in:
                if first_in.tzinfo is not None:
                    # Convert to India wall-clock, then drop the tzinfo so the
                    # result compares cleanly against the shift's naive window.
                    first_in = ShiftService._local_naive(first_in)
                punch_in_val = first_in.time()

            if last_out:
                if last_out.tzinfo is not None:
                    last_out = ShiftService._local_naive(last_out)

            if last_out and first_in and last_out > first_in:
                punch_out_val = last_out.time()
                total_span_minutes = int((last_out - first_in).total_seconds() / 60)
                break_min = shift.break_minutes if (shift and total_span_minutes > shift.break_minutes) else 0
                worked_minutes = max(0, total_span_minutes - break_min)
                worked_hours = worked_minutes / 60.0

                # Thresholds (shift-specific when configured, else sane defaults):
                # below absent_th the employee essentially did not work a day;
                # below half_day_th they worked, but not a full day.
                absent_th = float(shift.absent_threshold_hours) if shift else 2.0
                half_day_th = float(shift.half_day_threshold_hours) if shift else 4.0

                if worked_hours < absent_th:
                    status_val = "ABSENT"
                elif worked_hours < half_day_th:
                    status_val = "HALF_DAY"
                else:
                    status_val = "PRESENT"

                # Late check
                if shift and window:
                    late_cutoff = window.shift_start + timedelta(minutes=shift.late_entry_grace_minutes)
                    if first_in > late_cutoff:
                        late_minutes = max(0, int((first_in - window.shift_start).total_seconds() / 60))

                # Early exit check
                if shift and window:
                    early_cutoff = window.shift_end - timedelta(minutes=shift.early_exit_grace_minutes)
                    if last_out < early_cutoff:
                        early_exit_minutes = max(0, int((window.shift_end - last_out).total_seconds() / 60))

                # Overtime check
                if shift and window:
                    scheduled_minutes = (
                        int((window.shift_end - window.shift_start).total_seconds() / 60) - shift.break_minutes
                    )
                    if worked_minutes > scheduled_minutes:
                        overtime_minutes = worked_minutes - scheduled_minutes
            else:
                # Exactly one punch in the window: we can tell when they
                # arrived or left, but not both — flag for manual correction.
                status_val = "MISSED_PUNCH"
                worked_minutes = 0

        else:
            # No punches at all — fall through the exemption ladder:
            # approved leave beats WFH/OD, which beats holiday/weekly off.
            if leave_app:
                status_val = "ON_LEAVE"
            elif work_arr:
                # On-duty/field work counts as a full standard day (480 min);
                # plain WFH shows no worked time unless punches exist.
                status_val = "WORK_FROM_HOME" if work_arr.arrangement_type == "WORK_FROM_HOME" else "PRESENT"
                worked_minutes = 480 if status_val == "PRESENT" else 0
            elif is_hol_or_off:
                status_val = "WEEKLY_OFF" if is_weekly_off else "HOLIDAY"
            else:
                status_val = "ABSENT"

        # 6. Persist AttendanceRecord
        if existing_record:
            record = existing_record
            record.status = status_val
            record.punch_in = punch_in_val
            record.punch_out = punch_out_val
            record.worked_minutes = worked_minutes
            record.overtime_minutes = overtime_minutes
            record.late_minutes = late_minutes
            record.early_exit_minutes = early_exit_minutes
            record.shift_id = shift.id if shift else None
        else:
            record = AttendanceRecord(
                employee_id=employee.id,
                attendance_date=target_date,
                shift_id=shift.id if shift else None,
                status=status_val,
                punch_in=punch_in_val,
                punch_out=punch_out_val,
                worked_minutes=worked_minutes,
                overtime_minutes=overtime_minutes,
                late_minutes=late_minutes,
                early_exit_minutes=early_exit_minutes,
                source="HRMS",
            )
            record = await self.record_repo.create(record)

        # Mark punches processed and linked so they are not consumed again
        # by a later processing run.
        for p in punches:
            p.attendance_record_id = record.id
            p.is_processed = True

        return record, is_created

    async def process_attendance_batch(
        self,
        req: ProcessAttendanceRequest,
    ) -> ProcessAttendanceResponse:
        """
        Executes attendance processing across employees and dates.
        """
        if req.to_date < req.from_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="to_date must be greater than or equal to from_date",
            )

        employees: list[Employee] = []
        if req.employee_id:
            emp = await self.employee_repo.get_by_id(req.employee_id)
            if emp:
                employees = [emp]
        else:
            page = 1
            page_size = 500
            while True:
                batch = await self.employee_repo.list_employees(
                    unit_id=req.unit_id,
                    status="ACTIVE",
                    page=page,
                    page_size=page_size,
                )
                employees.extend(batch)
                if len(batch) < page_size:
                    break
                page += 1

        total_processed = 0
        created_count = 0
        updated_count = 0

        curr_date = req.from_date
        while curr_date <= req.to_date:
            for emp in employees:
                _, created = await self.process_attendance_for_employee_date(emp, curr_date)
                total_processed += 1
                if created:
                    created_count += 1
                else:
                    updated_count += 1
            curr_date += timedelta(days=1)

        await self.session.commit()

        return ProcessAttendanceResponse(
            message="Attendance batch processing completed successfully",
            from_date=req.from_date,
            to_date=req.to_date,
            processed_records=total_processed,
            created_records=created_count,
            updated_records=updated_count,
        )

