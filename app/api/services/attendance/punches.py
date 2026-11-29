from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from db.models import (
    AttendancePunch,
    Employee,
    now_ist,
)
from schemas.attendance import (
    AttendancePunchCreate,
    AttendancePunchRead,
    BulkPunchCreate,
)


class AttendancePunchesMixin:
    async def record_punch(self, data: AttendancePunchCreate) -> AttendancePunchRead:
        """Ingest a single raw punch (from biometric device, web, or ERP).

        Idempotent: duplicate pushes (same employee/time/type, or the same
        erp_event_id) return the existing punch instead of creating another.
        The matching shift window is resolved now and stored on the punch so
        later processing does not need to re-derive it.
        """
        emp: Employee | None = None
        if data.employee_id:
            emp = await self.employee_repo.get_by_id(data.employee_id)
        elif data.employee_code:
            emp = await self.employee_repo.get_by_code(data.employee_code)

        if not emp:
            ident = data.employee_id or data.employee_code
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Employee '{ident}' not found",
            )

        # Duplicate check (ignore duplicate biometric pushes within the same second)
        duplicate = await self.punch_repo.find_duplicate(
            employee_id=emp.id,
            punch_time=data.punch_time,
            punch_type=data.punch_type,
        )
        if data.erp_event_id:
            duplicate = (
                await self.session.scalar(
                    select(AttendancePunch).where(AttendancePunch.erp_event_id == data.erp_event_id)
                )
                or duplicate
            )
        if duplicate:
            return AttendancePunchRead.model_validate(duplicate)

        # Resolve shift for this punch timestamp
        shift_window = await self.shift_service.resolve_shift_for_timestamp(
            employee_id=emp.id,
            timestamp=data.punch_time,
        )

        punch = AttendancePunch(
            employee_id=emp.id,
            punch_time=data.punch_time,
            punch_type=data.punch_type.upper(),
            device_id=data.device_id,
            source=data.source.upper(),
            erp_event_id=data.erp_event_id,
            last_synced_at=now_ist() if data.erp_event_id else None,
            latitude=data.latitude,
            longitude=data.longitude,
            shift_id=shift_window.shift_id if shift_window else None,
            shift_start=shift_window.shift_start if shift_window else None,
            shift_end=shift_window.shift_end if shift_window else None,
            is_processed=False,
        )
        try:
            async with self.session.begin_nested():
                created = await self.punch_repo.create(punch)
                await self.session.flush()
        except IntegrityError:
            if data.erp_event_id:
                existing = await self.session.scalar(
                    select(AttendancePunch).where(AttendancePunch.erp_event_id == data.erp_event_id)
                )
                if existing is not None:
                    return AttendancePunchRead.model_validate(existing)
            raise
        await self.session.commit()
        await self.session.refresh(created)
        return AttendancePunchRead.model_validate(created)

    async def record_bulk_punches(self, data: BulkPunchCreate) -> list[AttendancePunchRead]:
        """Ingest many punches at once; individual failures are skipped, not fatal.

        Biometric devices push batches that may contain unknown employees or
        duplicates — those entries are dropped silently so one bad row never
        blocks the rest of the sync.
        """
        results: list[AttendancePunchRead] = []
        for item in data.punches:
            try:
                res = await self.record_punch(item)
                results.append(res)
            except HTTPException:
                continue
        return results

    async def list_punches(
        self,
        employee_id: int | None = None,
        from_time: datetime | None = None,
        to_time: datetime | None = None,
        is_processed: bool | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
    ) -> list[AttendancePunchRead]:
        punches = await self.punch_repo.list_punches(
            employee_id=employee_id,
            from_time=from_time,
            to_time=to_time,
            is_processed=is_processed,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        return [AttendancePunchRead.model_validate(p) for p in punches]

    async def list_punches_page(self, **filters):
        return await self.punch_repo.list_punches_page(**filters)

