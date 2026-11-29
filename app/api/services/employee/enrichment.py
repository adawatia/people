from __future__ import annotations

from core.business_roles import (
    resolve_business_access,
)
from db.models import Employee
from schemas.employees import (
    EmployeeDirectoryRead,
    EmployeeRead,
)


class EmployeeEnrichmentMixin:
    def enrich(self, emp: Employee) -> EmployeeRead:
        """Constructs EmployeeRead with nested readable names and computed full_name."""
        data = EmployeeRead.model_validate(emp)
        # Report the *resolved* authorization identity, so a row that only
        # carries the legacy role column still describes the access it has.
        access = resolve_business_access(emp)
        data.business_role = access.business_role
        data.access_scope = access.scope_type
        data.access_scope_id = access.scope_id
        # Compute full name
        full_name_parts = [p for p in (emp.first_name, emp.last_name) if p]
        data.full_name = " ".join(full_name_parts) if full_name_parts else emp.employee_code

        if emp.department:
            data.department_name = emp.department.name
        if emp.unit:
            data.unit_name = emp.unit.name
        if emp.shift:
            data.shift_name = emp.shift.name
        if emp.designation_rel:
            data.designation_name = emp.designation_rel.name
        elif emp.designation:
            data.designation_name = emp.designation

        if emp.reporting_manager:
            mgr_parts = [p for p in (emp.reporting_manager.first_name, emp.reporting_manager.last_name) if p]
            data.reporting_manager_name = " ".join(mgr_parts) if mgr_parts else emp.reporting_manager.employee_code

        return data

    def enrich_directory(self, emp: Employee) -> EmployeeDirectoryRead:
        """Return the non-sensitive projection used by the people directory."""
        full_name_parts = [part for part in (emp.first_name, emp.last_name) if part]
        manager_name = None
        if emp.reporting_manager:
            manager_name = (
                " ".join(part for part in (emp.reporting_manager.first_name, emp.reporting_manager.last_name) if part)
                or emp.reporting_manager.employee_code
            )
        return EmployeeDirectoryRead(
            id=emp.id,
            employee_code=emp.employee_code,
            role=emp.role,
            first_name=emp.first_name,
            last_name=emp.last_name,
            official_email=emp.official_email,
            photo_url=emp.photo_url,
            designation=emp.designation,
            designation_id=emp.designation_id,
            date_of_joining=emp.date_of_joining,
            employment_type=emp.employment_type,
            status=emp.status,
            department_id=emp.department_id,
            unit_id=emp.unit_id,
            shift_id=emp.shift_id,
            reporting_manager_id=emp.reporting_manager_id,
            overtime_eligible=emp.overtime_eligible,
            full_name=" ".join(full_name_parts) if full_name_parts else emp.employee_code,
            department_name=emp.department.name if emp.department else None,
            unit_name=emp.unit.name if emp.unit else None,
            shift_name=emp.shift.name if emp.shift else None,
            designation_name=emp.designation_rel.name if emp.designation_rel else emp.designation,
            reporting_manager_name=manager_name,
        )

