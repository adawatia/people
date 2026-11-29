from __future__ import annotations

from datetime import date, timedelta

from fastapi import HTTPException, status

from core.pagination import PaginatedResponse
from schemas.attendance import (
    AttendanceRecordRead,
    AttendanceSummaryRead,
)


class AttendanceQueriesMixin:
    async def list_attendance(
        self,
        employee_id: int | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        status_filter: str | None = None,
        page: int = 1,
        page_size: int = 50,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
    ) -> list[AttendanceRecordRead]:
        records = await self.record_repo.list_records(
            employee_id=employee_id,
            from_date=from_date,
            to_date=to_date,
            status=status_filter,
            page=page,
            page_size=page_size,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        return [AttendanceRecordRead.model_validate(r) for r in records]

    async def list_attendance_page(
        self,
        employee_id: int | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        status_filter: str | None = None,
        page: int = 1,
        page_size: int = 25,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "desc",
    ) -> PaginatedResponse[AttendanceRecordRead]:
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "Start date must not be after end date")
        result = await self.record_repo.list_records_page(
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
            employee_id=employee_id,
            from_date=from_date,
            to_date=to_date,
            status=status_filter,
            page=page,
            page_size=page_size,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        pending_ids = await self.record_repo.pending_correction_ids([r.id for r in result["items"]])
        items = [
            AttendanceRecordRead.model_validate(r).model_copy(update={"has_pending_correction": r.id in pending_ids})
            for r in result["items"]
        ]

        return PaginatedResponse[AttendanceRecordRead](**dict(result, items=items))

    async def get_attendance_record(self, record_id: int) -> AttendanceRecordRead:
        record = await self.record_repo.get_by_id(record_id)
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Attendance record with ID {record_id} not found",
            )
        return AttendanceRecordRead.model_validate(record)

    async def get_employee_calendar(
        self,
        emp_id: int,
        year: int,
        month: int,
    ) -> list[AttendanceRecordRead]:
        from_date = date(year, month, 1)
        if month == 12:
            to_date = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            to_date = date(year, month + 1, 1) - timedelta(days=1)

        records = await self.record_repo.get_month_records(emp_id, from_date, to_date)
        pending_ids = await self.record_repo.pending_correction_ids([r.id for r in records])
        return [
            AttendanceRecordRead.model_validate(r).model_copy(update={"has_pending_correction": r.id in pending_ids})
            for r in records
        ]

    async def get_attendance_summary(
        self,
        emp_id: int,
        year: int,
        month: int,
    ) -> AttendanceSummaryRead:
        from_date = date(year, month, 1)
        if month == 12:
            to_date = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            to_date = date(year, month + 1, 1) - timedelta(days=1)

        records = await self.record_repo.get_month_records(emp_id, from_date, to_date)

        total_working_days = sum(1 for r in records if r.status not in ("WEEKLY_OFF", "HOLIDAY"))
        summary = AttendanceSummaryRead(
            employee_id=emp_id,
            month=month,
            year=year,
            total_working_days=total_working_days,
            total_present=sum(1 for r in records if r.status == "PRESENT"),
            total_absent=sum(1 for r in records if r.status == "ABSENT"),
            total_leave=sum(1 for r in records if r.status == "ON_LEAVE"),
            total_half_day=sum(1 for r in records if r.status == "HALF_DAY"),
            total_holiday=sum(1 for r in records if r.status == "HOLIDAY"),
            total_weekly_off=sum(1 for r in records if r.status == "WEEKLY_OFF"),
            total_late=sum(1 for r in records if r.status == "LATE" or (r.late_minutes and r.late_minutes > 0)),
            total_early_exit=sum(1 for r in records if r.early_exit_minutes and r.early_exit_minutes > 0),
            total_missed_punch=sum(1 for r in records if r.status == "MISSED_PUNCH"),
            total_overtime_minutes=sum(r.overtime_minutes for r in records),
        )
        present = summary.total_present + sum(1 for r in records if r.status == "HALF_DAY") * 0.5
        if total_working_days > 0:
            summary.attendance_percentage = round(present / total_working_days * 100, 1)
        return summary

