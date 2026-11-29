from __future__ import annotations

from datetime import datetime, time

from fastapi import HTTPException, status
from sqlalchemy import select

from core.pagination import PaginatedResponse
from db.models import (
    AttendanceCorrectionRequest,
    now_ist,
)
from schemas.attendance import (
    AttendanceCorrectionCreate,
    AttendanceCorrectionRead,
)


class AttendanceCorrectionsMixin:
    async def submit_correction(
        self,
        data: AttendanceCorrectionCreate,
    ) -> AttendanceCorrectionRead:
        record = await self.record_repo.get_by_id(data.attendance_record_id)
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendance record not found",
            )

        def parse_str_time(t: str | None) -> time | None:
            """Parse the 'HH:MM' strings submitted by the correction form."""
            if not t:
                return None
            try:
                parts = t.strip().split(":")
                if len(parts) != 2:
                    raise ValueError
                return time(int(parts[0]), int(parts[1]))
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="Time must use HH:MM format") from exc

        requested_in = parse_str_time(data.requested_punch_in)
        requested_out = parse_str_time(data.requested_punch_out)
        if requested_in is None and requested_out is None:
            raise HTTPException(status_code=400, detail="At least one corrected punch time is required")
        if requested_in and requested_out and requested_out <= requested_in:
            raise HTTPException(status_code=400, detail="Punch-out time must be later than punch-in time")

        existing = await self.session.scalar(
            select(AttendanceCorrectionRequest).where(
                AttendanceCorrectionRequest.attendance_record_id == record.id,
                AttendanceCorrectionRequest.status == "PENDING",
            )
        )
        if existing:
            raise HTTPException(
                status_code=409, detail="A correction request is already pending for this attendance record"
            )

        correction = AttendanceCorrectionRequest(
            attendance_record_id=record.id,
            requested_punch_in=requested_in,
            requested_punch_out=requested_out,
            reason=data.reason,
            status="PENDING",
            erp_correction_id=data.erp_correction_id,
            sync_status="PENDING_ERP_RECONCILIATION",
        )
        created = await self.record_repo.create_correction(correction)
        await self.session.commit()
        await self.session.refresh(created)
        return AttendanceCorrectionRead.model_validate(created)

    async def approve_correction(
        self,
        correction_id: int,
        actioned_by_user_id: int,
    ) -> AttendanceCorrectionRead:
        correction = await self.record_repo.get_correction_by_id_for_update(correction_id)
        if not correction:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Correction request not found")
        if correction.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Correction is not in PENDING state")

        # Self-approval prevention
        record = await self.record_repo.get_by_id(correction.attendance_record_id)
        if record:
            emp = await self.employee_repo.get_by_id(record.employee_id)
            if emp and emp.user_id == actioned_by_user_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Approvers cannot act on their own attendance corrections",
                )

        correction.status = "APPROVED"
        correction.actioned_by = actioned_by_user_id
        correction.actioned_at = now_ist()

        # Update attendance record: apply the corrected times and recompute
        # worked minutes. Status is simply PRESENT — a human approver has
        # confirmed the employee did attend; threshold logic does not re-run.
        if record:
            if correction.requested_punch_in:
                record.punch_in = correction.requested_punch_in
            if correction.requested_punch_out:
                record.punch_out = correction.requested_punch_out

            if record.punch_in and record.punch_out:
                start_dt = datetime.combine(record.attendance_date, record.punch_in)
                end_dt = datetime.combine(record.attendance_date, record.punch_out)
                if end_dt > start_dt:
                    total_min = int((end_dt - start_dt).total_seconds() / 60)
                    record.worked_minutes = max(0, total_min)
                    record.status = "PRESENT"
                else:
                    record.status = "PRESENT"
            else:
                record.status = "PRESENT"

        await self.session.commit()
        await self.session.refresh(correction)
        return AttendanceCorrectionRead.model_validate(correction)

    async def reject_correction(
        self,
        correction_id: int,
        actioned_by_user_id: int,
        rejection_reason: str | None = None,
    ) -> AttendanceCorrectionRead:
        correction = await self.record_repo.get_correction_by_id_for_update(correction_id)
        if not correction:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Correction request not found")
        if correction.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Correction is not in PENDING state")

        # Self-approval prevention
        record = await self.record_repo.get_by_id(correction.attendance_record_id)
        if record:
            emp = await self.employee_repo.get_by_id(record.employee_id)
            if emp and emp.user_id == actioned_by_user_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Approvers cannot act on their own attendance corrections",
                )

        correction.status = "REJECTED"
        correction.actioned_by = actioned_by_user_id
        correction.actioned_at = now_ist()
        correction.rejection_reason = rejection_reason
        await self.session.commit()
        await self.session.refresh(correction)
        return AttendanceCorrectionRead.model_validate(correction)

    async def list_corrections(
        self,
        status: str | None = None,
        employee_id: int | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
    ) -> list[AttendanceCorrectionRead]:
        corrections = await self.record_repo.list_corrections(
            status=status,
            employee_id=employee_id,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        return [AttendanceCorrectionRead.model_validate(c) for c in corrections]

    async def list_corrections_page(
        self,
        status: str | None = None,
        employee_id: int | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 25,
    ) -> PaginatedResponse[AttendanceCorrectionRead]:
        result = await self.record_repo.list_corrections_page(
            page=page,
            page_size=page_size,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
            status=status,
            employee_id=employee_id,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        items = [AttendanceCorrectionRead.model_validate(c) for c in result["items"]]

        return PaginatedResponse[AttendanceCorrectionRead](**dict(result, items=items))

