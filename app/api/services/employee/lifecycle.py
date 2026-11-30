from __future__ import annotations

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select, update

from core.audit import add_audit_event
from core.business_roles import (
    ROLE_COLUMN_FIELDS,
    merge_role_columns,
    resolve_business_access,
    role_columns,
)
from db.models import AuthSession, Department, Designation, Employee, EmployeeWorkHistory, Unit, User, now_ist
from schemas.employees import (
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
)


class EmployeeLifecycleMixin:
    async def create_employee(self, data: EmployeeCreate, *, commit: bool = True) -> EmployeeRead:
        # 1. Validate employee code uniqueness
        existing_code = await self.repo.get_by_code(data.employee_code)
        if existing_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Employee code '{data.employee_code}' already exists",
            )

        # 2. Validate official email uniqueness if provided
        if data.official_email:
            existing_email = await self.repo.get_by_email(data.official_email)
            if existing_email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Official email '{data.official_email}' already in use by another employee",
                )

        # 3. Validate user link if provided
        if data.user_id is not None:
            existing_user_link = await self.repo.get_by_user_id(data.user_id)
            if existing_user_link:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"User ID {data.user_id} is already linked to employee {existing_user_link.employee_code}",
                )
            user = await self.session.get(User, data.user_id)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"User with ID {data.user_id} not found",
                )

        # 4. Validate Department & Unit
        unit_id = data.unit_id
        if data.department_id is not None:
            dept = await self.session.get(Department, data.department_id)
            if not dept:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Department with ID {data.department_id} not found",
                )
            if not dept.is_active:
                raise HTTPException(status_code=409, detail=f"Department '{dept.name}' is inactive")
            if unit_id is not None and dept.unit_id != unit_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Department '{dept.name}' does not belong to Unit ID {unit_id}",
                )
            if unit_id is None:
                unit_id = dept.unit_id

        if unit_id is not None:
            unit = await self.session.get(Unit, unit_id)
            if not unit:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Unit with ID {unit_id} not found",
                )
            if not unit.is_active:
                raise HTTPException(status_code=409, detail=f"Unit '{unit.name}' is inactive")

        # 5. Validate Designation
        designation_title = data.designation
        if data.designation_id is not None:
            desig = await self.session.get(Designation, data.designation_id)
            if not desig:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Designation with ID {data.designation_id} not found",
                )
            if not desig.is_active:
                raise HTTPException(status_code=409, detail=f"Designation '{desig.name}' is inactive")
            designation_title = desig.name
        elif designation_title:
            # Look up designation by name to link ID if exists
            stmt = select(Designation).where(Designation.name == designation_title)
            desig_match = (await self.session.execute(stmt)).scalar_one_or_none()
            if desig_match:
                if not desig_match.is_active:
                    raise HTTPException(status_code=409, detail=f"Designation '{desig_match.name}' is inactive")
                data.designation_id = desig_match.id

        # 6. Validate Reporting Manager
        if data.reporting_manager_id is not None:
            manager = await self.session.get(Employee, data.reporting_manager_id)
            if not manager:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Reporting manager with ID {data.reporting_manager_id} not found",
                )

        # 7. Create Employee
        payload = data.model_dump()
        payload["unit_id"] = unit_id
        payload["designation"] = designation_title
        # Persist the explicit business role and access scope; `role` stays the
        # compatibility mirror. An explicit business_role wins, otherwise the
        # legacy role drives the defaults (unit HR, department manager, owner).
        payload.update(
            role_columns(
                payload.get("business_role") or payload.get("role"),
                access_scope=payload.get("access_scope"),
                access_scope_id=payload.get("access_scope_id"),
                unit_id=unit_id,
                department_id=data.department_id,
            )
        )
        emp = Employee(**payload)
        await self.repo.create(emp)
        add_audit_event(
            self.session,
            actor=None,
            action="EMPLOYEE_CREATED",
            entity_type="employee",
            entity_id=str(emp.id),
            filters={"source": "ERP", "created_fields": sorted(data.model_fields_set)},
        )
        if emp.business_role:
            add_audit_event(
                self.session,
                actor=None,
                action="EMPLOYEE_ROLE_GRANTED",
                entity_type="employee",
                entity_id=str(emp.id),
                filters={
                    "business_role": emp.business_role,
                    "scope_type": emp.access_scope,
                    "scope_id": emp.access_scope_id,
                },
            )

        # Record initial work history
        initial_history = EmployeeWorkHistory(
            employee_id=emp.id,
            unit_id=unit_id,
            department_id=data.department_id,
            designation_id=data.designation_id,
            from_date=data.date_of_joining or now_ist().date(),
            remarks="Initial Appointment",
        )
        await self.repo.add_work_history(initial_history)

        if commit:
            await self.session.commit()
        else:
            await self.session.flush()
        refreshed = await self.get_employee(emp.id)
        return self.enrich(refreshed)

    async def update_employee(self, employee_id: int, data: EmployeeUpdate, *, commit: bool = True) -> EmployeeRead:
        emp = await self.get_employee(employee_id)
        update_data = data.model_dump(exclude_unset=True)

        # Check official email uniqueness if changing
        if update_data.get("official_email"):
            existing_email = await self.repo.get_by_email(update_data["official_email"])
            if existing_email and existing_email.id != employee_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Official email '{update_data['official_email']}' is already in use",
                )

        # Check reporting manager
        if "reporting_manager_id" in update_data and update_data["reporting_manager_id"] is not None:
            mgr_id = update_data["reporting_manager_id"]
            if mgr_id == employee_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="An employee cannot be their own reporting manager",
                )
            # Cycle detection (walk up manager chain)
            current_mgr_id = mgr_id
            visited = {employee_id}
            while current_mgr_id:
                if current_mgr_id in visited:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Circular reporting hierarchy detected",
                    )
                visited.add(current_mgr_id)
                mgr_emp = await self.session.get(Employee, current_mgr_id)
                if not mgr_emp:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Reporting manager with ID {mgr_id} not found",
                    )
                current_mgr_id = mgr_emp.reporting_manager_id

        # Track movements for internal work history
        has_movement = False
        old_unit = emp.unit_id
        old_dept = emp.department_id
        old_desig = emp.designation_id

        # Check Department & Unit changes
        if "department_id" in update_data and update_data["department_id"] is not None:
            dept = await self.session.get(Department, update_data["department_id"])
            if not dept:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Department with ID {update_data['department_id']} not found",
                )
            if not dept.is_active:
                raise HTTPException(status_code=409, detail=f"Department '{dept.name}' is inactive")
            target_unit = update_data.get("unit_id", emp.unit_id)
            if target_unit is not None and dept.unit_id != target_unit:
                # auto-align unit to department
                update_data["unit_id"] = dept.unit_id

        if {"unit_id", "department_id"} & update_data.keys():
            target_unit_id = update_data.get("unit_id", emp.unit_id)
            target_department_id = update_data.get("department_id", emp.department_id)
            if target_department_id is not None:
                target_department = await self.session.get(Department, target_department_id)
                if not target_department:
                    raise HTTPException(status_code=404, detail=f"Department with ID {target_department_id} not found")
                if not target_department.is_active:
                    raise HTTPException(status_code=409, detail=f"Department '{target_department.name}' is inactive")
                if target_unit_id is not None and target_department.unit_id != target_unit_id:
                    raise HTTPException(status_code=400, detail="Department does not belong to the selected unit")
                target_unit_id = target_department.unit_id
                update_data["unit_id"] = target_unit_id
            if target_unit_id is not None:
                unit = await self.session.get(Unit, target_unit_id)
                if not unit:
                    raise HTTPException(status_code=404, detail=f"Unit with ID {target_unit_id} not found")
                if not unit.is_active:
                    raise HTTPException(status_code=409, detail=f"Unit '{unit.name}' is inactive")

        if "designation_id" in update_data and update_data["designation_id"] is not None:
            desig = await self.session.get(Designation, update_data["designation_id"])
            if not desig:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Designation with ID {update_data['designation_id']} not found",
                )
            if not desig.is_active:
                raise HTTPException(status_code=409, detail=f"Designation '{desig.name}' is inactive")
            update_data["designation"] = desig.name

        # Authorization assignment. `role` remains the field the ERP writes, so
        # a role-only update still produces coherent scope columns, moving an HR
        # admin from unit to organization scope keeps the HR role, and an
        # explicit business_role of "EMPLOYEE"/null removes the elevation.
        # A transfer of an elevated employee is reconciled too, so a unit HR
        # admin's scope follows them instead of lingering on the old unit.
        previous_access = resolve_business_access(emp)
        assignment_touched = bool(ROLE_COLUMN_FIELDS & update_data.keys())
        moved_with_scope = previous_access.is_elevated and bool({"unit_id", "department_id"} & update_data.keys())
        role_assignment_changed = assignment_touched or moved_with_scope
        if role_assignment_changed:
            update_data.update(merge_role_columns(emp, update_data))

        # Apply updates
        for key, val in update_data.items():
            setattr(emp, key, val)

        if role_assignment_changed:
            current_access = resolve_business_access(emp)
            if current_access != previous_access:
                add_audit_event(
                    self.session,
                    actor=None,
                    action="EMPLOYEE_ROLE_CHANGED",
                    entity_type="employee",
                    entity_id=str(emp.id),
                    filters={
                        "business_role": current_access.business_role,
                        "scope_type": current_access.scope_type,
                        "scope_id": current_access.scope_id,
                        "previous_business_role": previous_access.business_role,
                        "previous_scope_type": previous_access.scope_type,
                        "previous_scope_id": previous_access.scope_id,
                    },
                )

        # Check if movement occurred
        new_unit = emp.unit_id
        new_dept = emp.department_id
        new_desig = emp.designation_id
        if (new_unit != old_unit) or (new_dept != old_dept) or (new_desig != old_desig):
            # Close previous active work history
            histories = await self.repo.get_work_history(emp.id)
            today = now_ist().date()
            if histories:
                last_history = histories[0]
                if last_history.to_date is None:
                    last_history.to_date = today

            movement_history = EmployeeWorkHistory(
                employee_id=emp.id,
                unit_id=new_unit,
                department_id=new_dept,
                designation_id=new_desig,
                from_date=today,
                remarks="Position / Department Update",
            )
            await self.repo.add_work_history(movement_history)

        if commit:
            await self.session.commit()
        else:
            await self.session.flush()
        self.session.expire_all()
        refreshed = await self.get_employee(employee_id)
        return self.enrich(refreshed)

    async def deactivate_employee(
        self,
        employee_id: int,
        exit_date: date | None = None,
        exit_reason: str | None = None,
        *,
        commit: bool = True,
    ) -> EmployeeRead:
        emp = await self.get_employee(employee_id)
        previous_status = emp.status
        emp.status = "INACTIVE"
        emp.exit_date = exit_date or now_ist().date()
        emp.exit_reason = exit_reason or "Deactivated by Administrator"
        if emp.user_id:
            user = await self.session.get(User, emp.user_id)
            if user:
                user.is_active = False
            await self.session.execute(
                update(AuthSession)
                .where(AuthSession.user_id == emp.user_id, AuthSession.revoked_at.is_(None))
                .values(revoked_at=now_ist())
            )
        if previous_status != "INACTIVE":
            add_audit_event(
                self.session,
                actor=None,
                action="EMPLOYEE_DEACTIVATED",
                entity_type="employee",
                entity_id=str(emp.id),
                filters={"previous_status": previous_status, "status": "INACTIVE"},
            )
        if commit:
            await self.session.commit()
        else:
            await self.session.flush()
        self.session.expire_all()
        refreshed = await self.get_employee(employee_id)
        return self.enrich(refreshed)

    async def activate_employee(self, employee_id: int, *, commit: bool = True) -> EmployeeRead:
        emp = await self.get_employee(employee_id)
        previous_status = emp.status
        emp.status = "ACTIVE"
        emp.exit_date = None
        emp.exit_reason = None
        if emp.user_id:
            user = await self.session.get(User, emp.user_id)
            if user:
                user.is_active = True
        if previous_status != "ACTIVE":
            add_audit_event(
                self.session,
                actor=None,
                action="EMPLOYEE_ACTIVATED",
                entity_type="employee",
                entity_id=str(emp.id),
                filters={"previous_status": previous_status, "status": "ACTIVE"},
            )
        if commit:
            await self.session.commit()
        else:
            await self.session.flush()
        self.session.expire_all()
        refreshed = await self.get_employee(employee_id)
        return self.enrich(refreshed)

    async def delete_employee(self, employee_id: int) -> None:
        emp = await self.get_employee(employee_id)
        await self.session.execute(
            update(Employee).where(Employee.reporting_manager_id == employee_id).values(reporting_manager_id=None)
        )
        await self.repo.delete(emp)
        await self.session.commit()

