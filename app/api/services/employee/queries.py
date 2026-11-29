from __future__ import annotations

from fastapi import HTTPException, status

from db.models import Employee
from schemas.employees import (
    EmployeeWorkHistoryRead,
    PaginatedEmployeesResponse,
)


class EmployeeQueriesMixin:
    async def list_employees(
        self,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        unit_id: int | None = None,
        department_id: int | None = None,
        designation_id: int | None = None,
        status_filter: str | None = None,
        reporting_manager_id: int | None = None,
        allowed_employee_ids: set[int] | None = None,
        allowed_unit_ids: set[int] | None = None,
        allowed_department_ids: set[int] | None = None,
    ) -> PaginatedEmployeesResponse:
        employees, total = await self.repo.list_paginated(
            page=page,
            page_size=page_size,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
            unit_id=unit_id,
            department_id=department_id,
            designation_id=designation_id,
            status=status_filter,
            reporting_manager_id=reporting_manager_id,
            allowed_employee_ids=allowed_employee_ids,
            allowed_unit_ids=allowed_unit_ids,
            allowed_department_ids=allowed_department_ids,
        )
        items = [self.enrich_directory(e) for e in employees]
        import math

        total_pages = math.ceil(total / page_size) if total else 1
        return PaginatedEmployeesResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_prev=page > 1,
        )

    async def get_employee(self, employee_id: int) -> Employee:
        emp = await self.repo.get_by_id(employee_id)
        if not emp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Employee with ID {employee_id} not found",
            )
        return emp

    async def get_work_history(self, employee_id: int) -> list[EmployeeWorkHistoryRead]:
        await self.get_employee(employee_id)
        histories = await self.repo.get_work_history(employee_id)
        return [EmployeeWorkHistoryRead.model_validate(h) for h in histories]

    async def work_history_page(self, employee_id, page, page_size, **filters):
        return await self.repo.work_history_page(employee_id, page, page_size, **filters)

