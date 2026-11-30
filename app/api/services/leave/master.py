from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select

from core.audit import add_audit_event, changed_fields
from db.models import (
    LeaveAllocation,
    LeaveBalance,
    LeaveLedgerEntry,
    LeavePeriod,
    LeaveType,
    now_ist,
)
from schemas.leaves import (
    LeaveAllocationCreate,
    LeaveAllocationRead,
    LeaveBalanceRead,
    LeavePeriodCreate,
    LeavePeriodRead,
    LeaveTypeCreate,
    LeaveTypeRead,
    LeaveTypeUpdate,
)


class LeaveMasterMixin:
    # ── Leave Periods ──────────────────────────────────────────────────────────

    async def create_period(self, data: LeavePeriodCreate) -> LeavePeriodRead:
        if data.to_date < data.from_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="to_date must be greater than or equal to from_date",
            )
        period = LeavePeriod(**data.model_dump())
        created = await self.repo.create_period(period)
        add_audit_event(
            self.session,
            actor=None,
            action="ERP_LEAVE_PERIOD_CREATED",
            entity_type="leave_period",
            entity_id=str(created.id),
            filters={"source": "ERP", "created_fields": sorted(data.model_fields_set)},
        )
        await self.session.commit()
        await self.session.refresh(created)
        return LeavePeriodRead.model_validate(created)

    async def list_periods(self) -> list[LeavePeriodRead]:
        periods = await self.repo.list_periods()
        return [LeavePeriodRead.model_validate(p) for p in periods]

    # ── Leave Types ────────────────────────────────────────────────────────────

    async def create_type(self, data: LeaveTypeCreate) -> LeaveTypeRead:
        normalized_code = data.code.strip().upper()
        existing = await self.repo.get_type_by_code(normalized_code)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Leave type code '{normalized_code}' already exists",
            )
        leave_type = LeaveType(**data.model_dump())
        leave_type.code = normalized_code
        created = await self.repo.create_type(leave_type)
        add_audit_event(
            self.session,
            actor=None,
            action="ERP_LEAVE_TYPE_CREATED",
            entity_type="leave_type",
            entity_id=str(created.id),
            filters={"source": "ERP", "created_fields": sorted(data.model_fields_set)},
        )
        await self.session.commit()
        await self.session.refresh(created)
        return LeaveTypeRead.model_validate(created)

    async def list_types(self, is_active: bool | None = None) -> list[LeaveTypeRead]:
        types = await self.repo.list_types(is_active=is_active)
        return [LeaveTypeRead.model_validate(t) for t in types]

    async def get_type(self, type_id: int) -> LeaveType:
        lt = await self.repo.get_type_by_id(type_id)
        if not lt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Leave type with ID {type_id} not found",
            )
        return lt

    async def update_type(self, type_id: int, data: LeaveTypeUpdate) -> LeaveTypeRead:
        lt = await self.get_type(type_id)
        update_data = data.model_dump(exclude_unset=True)
        if update_data.get("code"):
            update_data["code"] = update_data["code"].strip().upper()
            existing = await self.repo.get_type_by_code(update_data["code"])
            if existing and existing.id != type_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Leave type code '{update_data['code']}' already exists",
                )
        audit_fields = changed_fields(lt, update_data)
        for key, val in update_data.items():
            setattr(lt, key, val)
        if audit_fields:
            add_audit_event(
                self.session,
                actor=None,
                action="LEAVE_TYPE_UPDATED",
                entity_type="leave_type",
                entity_id=str(lt.id),
                filters={"updated_fields": audit_fields},
            )
        await self.session.commit()
        await self.session.refresh(lt)
        return LeaveTypeRead.model_validate(lt)

    # ── Leave Allocations & Ledger ─────────────────────────────────────────────

    async def allocate_leaves(self, data: LeaveAllocationCreate) -> LeaveAllocationRead:
        emp = await self.employee_repo.get_by_id(data.employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

        leave_type = await self.get_type(data.leave_type_id)
        if not leave_type.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Leave type is inactive")
        period = await self.repo.get_period_by_id(data.leave_period_id)
        if not period:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave period not found")

        existing = await self.repo.find_allocation(data.employee_id, data.leave_type_id, data.leave_period_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Leaves have already been allocated to this employee for this period",
            )

        total = float(data.new_leaves_allocated + data.carry_forwarded_leaves)
        alloc = LeaveAllocation(
            employee_id=data.employee_id,
            leave_type_id=data.leave_type_id,
            leave_period_id=data.leave_period_id,
            new_leaves_allocated=data.new_leaves_allocated,
            carry_forwarded_leaves=data.carry_forwarded_leaves,
            total_leaves_allocated=total,
            notes=data.notes,
        )
        created_alloc = await self.repo.create_allocation(alloc)

        # Credit double-entry ledger
        credit_entry = LeaveLedgerEntry(
            employee_id=data.employee_id,
            leave_type_id=data.leave_type_id,
            transaction_type="ALLOCATION",
            transaction_id=created_alloc.id,
            leaves=total,
            from_date=period.from_date,
            to_date=period.to_date,
            is_carry_forward=data.carry_forwarded_leaves > 0,
            is_expired=False,
        )
        await self.repo.create_ledger_entry(credit_entry)

        # The ledger is the immutable audit trail, while ``leave_balances`` is
        # the current-year read model used by employee pages and reports. Keep
        # both projections in one transaction so the new allocation is visible.
        balance = await self.session.scalar(
            select(LeaveBalance).where(
                LeaveBalance.employee_id == data.employee_id,
                LeaveBalance.leave_type_id == data.leave_type_id,
                LeaveBalance.year == period.from_date.year,
            )
        )
        if balance is None:
            self.session.add(
                LeaveBalance(
                    employee_id=data.employee_id,
                    leave_type_id=data.leave_type_id,
                    year=period.from_date.year,
                    allocated=Decimal(str(total)),
                )
            )
        else:
            balance.allocated += Decimal(str(total))

        await self.session.commit()
        refreshed = await self.repo.get_allocation(created_alloc.id)
        read_obj = LeaveAllocationRead.model_validate(refreshed)
        if refreshed:
            if refreshed.employee:
                read_obj.employee_name = f"{refreshed.employee.first_name} {refreshed.employee.last_name or ''}".strip()
                read_obj.employee_code = refreshed.employee.employee_code
                read_obj.employee_photo_url = refreshed.employee.photo_url
            if refreshed.leave_type:
                read_obj.leave_type_name = refreshed.leave_type.name
            if refreshed.leave_period:
                read_obj.leave_period_name = refreshed.leave_period.name
        return read_obj

    async def list_allocations(
        self,
        employee_id: int | None = None,
        leave_period_id: int | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
    ) -> list[LeaveAllocationRead]:
        allocs = await self.repo.list_allocations(
            employee_id=employee_id,
            leave_period_id=leave_period_id,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        reads = []
        for a in allocs:
            r = LeaveAllocationRead.model_validate(a)
            if a.employee:
                r.employee_name = f"{a.employee.first_name} {a.employee.last_name or ''}".strip()
                r.employee_code = a.employee.employee_code
                r.employee_photo_url = a.employee.photo_url
            if a.leave_type:
                r.leave_type_name = a.leave_type.name
            if a.leave_period:
                r.leave_period_name = a.leave_period.name
            reads.append(r)
        return reads

    async def get_employee_leave_balances(
        self,
        employee_id: int,
        for_date: date | None = None,
    ) -> list[LeaveBalanceRead]:
        target_date = for_date or now_ist().date()
        balances = await self.repo.list_balances(employee_id, target_date.year)
        results: list[LeaveBalanceRead] = []
        for balance in balances:
            lt = balance.leave_type
            results.append(
                LeaveBalanceRead(
                    employee_id=employee_id,
                    leave_type_id=lt.id,
                    leave_type_name=lt.name,
                    leave_type_code=lt.code,
                    allocated=float(balance.allocated),
                    used=float(balance.used),
                    pending=float(balance.pending),
                    available=max(0.0, float(balance.allocated) - float(balance.used) - float(balance.pending)),
                )
            )

        return results

    async def _get_leave_balance(
        self, employee_id: int, leave_type_id: int, year: int, *, for_update: bool = False
    ) -> LeaveBalance | None:
        statement = select(LeaveBalance).where(
            LeaveBalance.employee_id == employee_id,
            LeaveBalance.leave_type_id == leave_type_id,
            LeaveBalance.year == year,
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return await self.session.scalar(statement)

    # ── Leave Application Workflow ─────────────────────────────────────────────

