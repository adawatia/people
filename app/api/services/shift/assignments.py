from __future__ import annotations

from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy import or_, select

from db.models import Department, Employee, Shift, ShiftAssignment, Unit, now_ist
from schemas.shifts import (
    BulkShiftAssignmentCreate,
    ShiftAssignmentCreate,
    ShiftAssignmentRead,
)


class ShiftAssignmentsMixin:
    @staticmethod
    def to_assignment_read(assignment: ShiftAssignment) -> ShiftAssignmentRead:
        r = ShiftAssignmentRead.model_validate(assignment)
        if assignment.shift:
            r.shift_name = assignment.shift.name
            r.shift_code = assignment.shift.code
            r.start_time = (
                assignment.shift.start_time.strftime("%H:%M")
                if hasattr(assignment.shift.start_time, "strftime")
                else str(assignment.shift.start_time)
            )
            r.end_time = (
                assignment.shift.end_time.strftime("%H:%M")
                if hasattr(assignment.shift.end_time, "strftime")
                else str(assignment.shift.end_time)
            )
        if assignment.employee:
            r.employee_name = f"{assignment.employee.first_name} {assignment.employee.last_name or ''}".strip()
            r.employee_code = assignment.employee.employee_code
        return r

    async def assign_shift(
        self,
        data: ShiftAssignmentCreate,
        assigned_by_user_id: int | None = None,
    ) -> ShiftAssignmentRead:
        emp = await self.employee_repo.get_by_id(data.employee_id)
        if not emp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Employee with ID {data.employee_id} not found",
            )
        await self._ensure_employee_operational(emp)
        if data.effective_to and data.effective_to < data.effective_from:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="effective_to date must be greater than or equal to effective_from",
            )

        shift = await self.get_shift(data.shift_id)
        await self._ensure_active_shift_unit(shift)
        if shift.unit_id is not None and emp.unit_id != shift.unit_id:
            raise HTTPException(status_code=400, detail="Shift unit does not match the employee's unit")

        # Overlap check: an employee may hold only one shift assignment at a
        # time — two active windows would make punch resolution ambiguous.
        overlap = await self.repo.find_overlapping_assignment(
            employee_id=data.employee_id,
            effective_from=data.effective_from,
            effective_to=data.effective_to,
        )
        if overlap:
            shift_info = overlap.shift.name if overlap.shift else f"ID {overlap.shift_id}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Employee already has an active shift '{shift_info}' overlapping with this period",
            )

        assignment = ShiftAssignment(
            employee_id=data.employee_id,
            shift_id=data.shift_id,
            effective_from=data.effective_from,
            effective_to=data.effective_to,
            assigned_by=assigned_by_user_id,
            status="ACTIVE",
        )
        created = await self.repo.create_assignment(assignment)
        # Backfill the employee's default shift so punches outside any
        # assignment window still have a sensible fallback.
        if emp.shift_id is None:
            emp.shift_id = data.shift_id

        await self.session.commit()
        refreshed = await self.repo.get_assignment_by_id(created.id)
        return self.to_assignment_read(refreshed)

    async def resolve_bulk_assignment_targets(
        self, data: BulkShiftAssignmentCreate, *, require_erp_identity: bool = False
    ) -> tuple[Shift, list[Employee]]:
        """Validate request-level inputs and resolve the employees to assign.

        Everything here is a property of the request (shift exists and is
        assignable, unit/department consistent, the selection is non-empty and
        resolvable), so a failure rejects the page before any employee is
        touched. Per-employee problems are raised later by
        ``stage_bulk_assignment`` and reported item by item.
        """
        shift = await self.get_shift(data.shift_id)
        await self._ensure_active_shift_unit(shift)

        if data.unit_id is not None:
            await self._ensure_active_unit(data.unit_id)
        if data.department_id is not None:
            department = await self._ensure_active_department(data.department_id)
            if data.unit_id is not None and department.unit_id != data.unit_id:
                raise HTTPException(status_code=400, detail="Department does not belong to the selected unit")

        emp_ids = set(data.employee_ids)
        if data.department_id is not None or data.unit_id is not None:
            stmt = (
                select(Employee.id)
                .outerjoin(Unit, Employee.unit_id == Unit.id)
                .outerjoin(Department, Employee.department_id == Department.id)
                .where(
                    Employee.status == "ACTIVE",
                    *([Employee.erp_id.is_not(None)] if require_erp_identity else []),
                    or_(Employee.unit_id.is_(None), Unit.is_active.is_(True)),
                    or_(Employee.department_id.is_(None), Department.is_active.is_(True)),
                )
            )
            if data.department_id is not None:
                stmt = stmt.where(Employee.department_id == data.department_id)
            if data.unit_id is not None:
                stmt = stmt.where(Employee.unit_id == data.unit_id)
            matched = (await self.session.execute(stmt)).scalars().all()
            emp_ids.update(matched)

        if not emp_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No employees specified or matched for bulk shift assignment",
            )

        employees = await self.employee_repo.get_by_ids(sorted(emp_ids))
        found_ids = {employee.id for employee in employees}
        missing_ids = sorted(emp_ids - found_ids)
        if missing_ids:
            raise HTTPException(status_code=404, detail=f"Employees not found: {missing_ids}")
        return shift, employees

    async def stage_bulk_assignment(
        self,
        employee: Employee,
        shift: Shift,
        data: BulkShiftAssignmentCreate,
        assigned_by_user_id: int | None = None,
    ) -> ShiftAssignmentRead:
        """Stage one bulk assignment in the caller's transaction (no commit).

        Bulk assignment closes overlapping assignments instead of failing: HR
        reassigning a whole department should succeed even when people already
        hold a shift.
        """
        await self._ensure_employee_operational(employee)
        if shift.unit_id is not None and employee.unit_id != shift.unit_id:
            raise HTTPException(status_code=400, detail="Shift unit does not match every selected employee")

        while True:
            overlap = await self.repo.find_overlapping_assignment(
                employee_id=employee.id,
                effective_from=data.effective_from,
                effective_to=data.effective_to,
            )
            if not overlap:
                break
            if overlap.effective_from < data.effective_from:
                # Existing assignment started earlier: end it the day before
                # the new one begins, preserving its history.
                overlap.effective_to = data.effective_from - timedelta(days=1)
            else:
                # Existing assignment starts inside the new period: deactivate
                # it entirely in favour of the new shift.
                overlap.status = "INACTIVE"
            await self.session.flush()

        assignment = ShiftAssignment(
            employee_id=employee.id,
            shift_id=data.shift_id,
            effective_from=data.effective_from,
            effective_to=data.effective_to,
            assigned_by=assigned_by_user_id,
            status="ACTIVE",
        )
        created = await self.repo.create_assignment(assignment)
        # Backfill the employee's default shift so punches outside any
        # assignment window still have a sensible fallback.
        if employee.shift_id is None:
            employee.shift_id = data.shift_id
        return self.assignment_read_for(created, employee, shift)

    @staticmethod
    def assignment_read_for(
        assignment: ShiftAssignment, employee: Employee, shift: Shift
    ) -> ShiftAssignmentRead:
        """Read model for an assignment whose relationships may not be loaded."""
        return ShiftAssignmentRead(
            id=assignment.id,
            employee_id=assignment.employee_id,
            shift_id=assignment.shift_id,
            effective_from=assignment.effective_from,
            effective_to=assignment.effective_to,
            status=assignment.status,
            created_at=assignment.created_at,
            shift_name=shift.name,
            shift_code=shift.code,
            start_time=shift.start_time.strftime("%H:%M") if hasattr(shift.start_time, "strftime") else str(shift.start_time),
            end_time=shift.end_time.strftime("%H:%M") if hasattr(shift.end_time, "strftime") else str(shift.end_time),
            employee_name=f"{employee.first_name} {employee.last_name or ''}".strip(),
            employee_code=employee.employee_code,
        )

    async def bulk_assign_shifts(
        self,
        data: BulkShiftAssignmentCreate,
        assigned_by_user_id: int | None = None,
    ) -> list[ShiftAssignmentRead]:
        shift, employees = await self.resolve_bulk_assignment_targets(data)
        reads = [
            await self.stage_bulk_assignment(employee, shift, data, assigned_by_user_id)
            for employee in employees
        ]
        await self.session.commit()
        return reads

    async def list_assignments(
        self,
        shift_id: int | None = None,
        employee_id: int | None = None,
        status: str | None = None,
    ) -> list[ShiftAssignmentRead]:
        items = await self.repo.list_assignments(shift_id=shift_id, employee_id=employee_id, status=status)
        return [self.to_assignment_read(a) for a in items]

    async def get_assignment(self, assignment_id: int) -> ShiftAssignmentRead:
        assignment = await self.repo.get_assignment_by_id(assignment_id)
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Shift assignment with ID {assignment_id} not found",
            )
        return self.to_assignment_read(assignment)

    async def cancel_assignment(
        self,
        assignment_id: int,
        cancelled_by_user_id: int | None = None,
    ) -> ShiftAssignmentRead:
        assignment = await self.repo.get_assignment_by_id(assignment_id)
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Shift assignment with ID {assignment_id} not found",
            )
        assignment.status = "CANCELLED"
        assignment.effective_to = max(assignment.effective_from, now_ist().date())
        await self.session.commit()
        refreshed = await self.repo.get_assignment_by_id(assignment_id)
        return self.to_assignment_read(refreshed)

    async def cancel_assignment_by_erp_identity(
        self, employee_id: int, shift_id: int, effective_from: date
    ) -> ShiftAssignmentRead:
        """Cancel an assignment using its ERP-owned identities and start date."""
        match_conditions = (
            ShiftAssignment.employee_id == employee_id,
            ShiftAssignment.shift_id == shift_id,
            ShiftAssignment.effective_from == effective_from,
        )
        active_ids = list(
            (
                await self.session.scalars(
                    select(ShiftAssignment.id)
                    .where(*match_conditions, ShiftAssignment.status == "ACTIVE")
                    .order_by(ShiftAssignment.id.desc())
                    .limit(2)
                )
            ).all()
        )
        if len(active_ids) > 1:
            raise HTTPException(status_code=409, detail="Multiple active assignments match the supplied ERP identities")
        if active_ids:
            return await self.cancel_assignment(active_ids[0])

        cancelled_id = await self.session.scalar(
            select(ShiftAssignment.id)
            .where(*match_conditions, ShiftAssignment.status == "CANCELLED")
            .order_by(ShiftAssignment.id.desc())
            .limit(1)
        )
        if cancelled_id is None:
            raise HTTPException(status_code=404, detail="Shift assignment not found for the supplied ERP identities")
        assignment = await self.repo.get_assignment_by_id(cancelled_id)
        return self.to_assignment_read(assignment)

    async def assignments_page(self, scope, **filters):
        page = await self.repo.assignments_page(scope, **filters)
        page["items"] = [self.to_assignment_read(assignment) for assignment in page["items"]]
        return page

