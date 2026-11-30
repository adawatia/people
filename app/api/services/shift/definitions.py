from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError

from core.audit import add_audit_event, changed_fields
from core.erp_sync import acquire_erp_upsert_lock, resolve_unit_id
from db.models import Department, Employee, Shift, Unit
from schemas.shifts import (
    ShiftCreate,
    ShiftRead,
    ShiftUpdate,
    ShiftUpsert,
)


class ShiftDefinitionsMixin:
    async def list_shifts(self, unit_id: int | None = None, is_active: bool | None = True) -> list[ShiftRead]:
        shifts = await self.repo.list_shifts(unit_id=unit_id, is_active=is_active)
        return [ShiftRead.model_validate(s) for s in shifts]

    async def get_shift(self, shift_id: int) -> Shift:
        shift = await self.repo.get_by_id(shift_id)
        if not shift:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Shift with ID {shift_id} not found",
            )
        return shift

    async def create_shift(self, data: ShiftCreate) -> ShiftRead:
        """Create a shift; start > end (e.g. 22:00 → 06:00) means a night shift."""
        if data.unit_id is not None:
            unit = await self.session.get(Unit, data.unit_id)
            if unit is None:
                raise HTTPException(status_code=404, detail=f"Unit {data.unit_id} not found")
            if data.is_active and not unit.is_active:
                raise HTTPException(status_code=409, detail=f"An active shift cannot be assigned to inactive unit '{unit.name}'")
        payload = self._shift_payload(data)
        shift = Shift(**payload)
        created = await self.repo.create_shift(shift)
        await self.session.commit()
        await self.session.refresh(created)
        return ShiftRead.model_validate(created)

    def _shift_payload(self, data: ShiftCreate) -> dict:
        start = self.parse_time(data.start_time)
        end = self.parse_time(data.end_time)
        if start == end:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Shift start time and end time cannot be identical",
            )

        # start_time > end_time is the convention for a shift that crosses
        # midnight; get_shift_window uses this to push the end into the next day.
        is_cross_midnight = start > end
        payload = data.model_dump()
        payload["start_time"] = start
        payload["end_time"] = end
        payload["is_cross_midnight"] = is_cross_midnight
        return payload

    async def update_shift(self, shift_id: int, data: ShiftUpdate) -> ShiftRead:
        shift = await self.get_shift(shift_id)
        update_data = data.model_dump(exclude_unset=True)
        if update_data.get("is_active") is True:
            await self._ensure_active_unit(shift.unit_id)

        if "start_time" in update_data:
            update_data["start_time"] = self.parse_time(update_data["start_time"])
        if "end_time" in update_data:
            update_data["end_time"] = self.parse_time(update_data["end_time"])

        start = update_data.get("start_time", shift.start_time)
        end = update_data.get("end_time", shift.end_time)
        if start == end:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Shift start time and end time cannot be identical",
            )
        update_data["is_cross_midnight"] = start > end

        for key, val in update_data.items():
            setattr(shift, key, val)

        await self.session.commit()
        await self.session.refresh(shift)
        return ShiftRead.model_validate(shift)

    async def _ensure_active_unit(self, unit_id: int | None) -> Unit | None:
        if unit_id is None:
            return None
        unit = await self.session.get(Unit, unit_id)
        if unit is None:
            raise HTTPException(status_code=404, detail=f"Unit {unit_id} not found")
        if not unit.is_active:
            raise HTTPException(status_code=409, detail=f"Unit '{unit.name}' is inactive")
        return unit

    async def _ensure_active_department(self, department_id: int) -> Department:
        department = await self.session.get(Department, department_id)
        if department is None:
            raise HTTPException(status_code=404, detail=f"Department {department_id} not found")
        if not department.is_active:
            raise HTTPException(status_code=409, detail=f"Department '{department.name}' is inactive")
        await self._ensure_active_unit(department.unit_id)
        return department

    async def _ensure_active_shift_unit(self, shift: Shift) -> None:
        if not shift.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Shift '{shift.name}' is inactive and cannot be assigned",
            )
        await self._ensure_active_unit(shift.unit_id)

    async def _ensure_employee_operational(self, employee: Employee) -> None:
        if employee.status != "ACTIVE":
            raise HTTPException(status_code=409, detail="An inactive employee cannot receive a shift assignment")
        if employee.department is not None and not employee.department.is_active:
            raise HTTPException(status_code=409, detail=f"Department '{employee.department.name}' is inactive")
        unit = employee.unit
        if employee.unit_id is not None and unit is None:
            unit = await self.session.get(Unit, employee.unit_id)
        if unit is not None and not unit.is_active:
            raise HTTPException(status_code=409, detail=f"Unit '{unit.name}' is inactive")
        if employee.department is not None and employee.department.unit_id != employee.unit_id:
            await self._ensure_active_unit(employee.department.unit_id)

    async def upsert_shift(self, erp_id: str, data: ShiftUpsert) -> ShiftRead:
        await acquire_erp_upsert_lock(self.session, "shift", erp_id)
        required_fields = (
            "name",
            "start_time",
            "end_time",
            "grace_minutes",
            "break_minutes",
            "is_cross_midnight",
            "is_active",
            "begin_check_in_before_minutes",
            "allow_check_out_after_minutes",
            "late_entry_grace_minutes",
            "early_exit_grace_minutes",
            "half_day_threshold_hours",
            "absent_threshold_hours",
            "enable_auto_attendance",
        )
        for field in required_fields:
            if field in data.model_fields_set and getattr(data, field) is None:
                raise HTTPException(status_code=422, detail=f"{field} cannot be null")
        if "name" in data.model_fields_set and not data.name:
            raise HTTPException(status_code=422, detail="name cannot be empty")
        shift = await self.repo.get_by_erp_id(erp_id)
        created = shift is None
        fields = data.model_dump(exclude_unset=True, exclude={"unit_erp_id"})
        if "unit_erp_id" in data.model_fields_set:
            fields["unit_id"] = await resolve_unit_id(self.session, data.unit_erp_id)
        audit_aliases = {"unit_id": "unit_erp_id"}
        audit_fields = sorted(data.model_fields_set) if created else []
        target_unit_id = fields.get("unit_id", shift.unit_id if shift is not None else None)
        target_active = fields.get("is_active", shift.is_active if shift is not None else True)
        unit = await self.session.get(Unit, target_unit_id) if target_unit_id is not None else None
        if target_unit_id is not None and unit is None:
            raise HTTPException(status_code=404, detail=f"Unit {target_unit_id} not found")
        activation_or_move = shift is None or (
            ("is_active" in fields and fields["is_active"] is True)
            or ("unit_id" in fields and fields["unit_id"] != shift.unit_id)
        )
        if target_active and activation_or_move and unit is not None and not unit.is_active:
            raise HTTPException(status_code=409, detail=f"An active shift cannot be assigned to inactive unit '{unit.name}'")
        try:
            if shift is None:
                if not fields.get("name") or not fields.get("start_time") or not fields.get("end_time"):
                    raise HTTPException(
                        status_code=422, detail="name, start_time and end_time are required when creating a shift"
                    )
                shift = Shift(erp_id=erp_id, **self._shift_payload(ShiftCreate.model_validate(fields)))
                await self.repo.create_shift(shift)
            else:
                if "start_time" in fields:
                    fields["start_time"] = self.parse_time(fields["start_time"])
                if "end_time" in fields:
                    fields["end_time"] = self.parse_time(fields["end_time"])
                start = fields.get("start_time", shift.start_time)
                end = fields.get("end_time", shift.end_time)
                if start == end:
                    raise HTTPException(status_code=400, detail="Shift start time and end time cannot be identical")
                fields["is_cross_midnight"] = start > end
                audit_fields = changed_fields(shift, fields, aliases=audit_aliases)
                for key, value in fields.items():
                    setattr(shift, key, value)
            if created or audit_fields:
                add_audit_event(
                    self.session,
                    actor=None,
                    action="ERP_SHIFT_CREATED" if created else "ERP_SHIFT_UPDATED",
                    entity_type="shift",
                    entity_id=str(shift.id),
                    filters={"source": "ERP", "updated_fields": sorted(audit_fields)},
                )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise HTTPException(status_code=409, detail="Shift conflicts with existing master data") from exc
        except (ValueError, IndexError) as exc:
            await self.session.rollback()
            raise HTTPException(status_code=422, detail="Invalid shift time") from exc
        await self.session.refresh(shift)
        return ShiftRead.model_validate(shift)

    async def definitions_page(self, **filters):
        return await self.repo.definitions_page(**filters)

