from __future__ import annotations

from datetime import date

from fastapi import HTTPException, status

from core.pagination import PaginatedResponse
from schemas.leaves import LeaveApplicationRead


class LeaveQueriesMixin:
    async def get_application(self, application_id: int, caller_user_id: int | None = None) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        read_obj = LeaveApplicationRead.model_validate(app)
        if app.leave_type:
            read_obj.leave_type_name = app.leave_type.name
            read_obj.leave_type_code = app.leave_type.code
        if app.employee:
            read_obj.employee_name = f"{app.employee.first_name} {app.employee.last_name or ''}".strip()
            read_obj.employee_code = app.employee.employee_code
            read_obj.employee_photo_url = app.employee.photo_url
        entity_type = "LEAVE_CANCELLATION" if app.status == "CANCELLATION_PENDING" else "LEAVE"
        caller_emp = (
            await self.employee_repo.get_by_user_id(caller_user_id) if caller_user_id is not None else None
        )
        summaries = await self.flow_service.serialize_instances_map(
            entity_type, [(app.id, app.employee)], caller_emp
        )
        read_obj.approval_summary = summaries.get(app.id)
        return read_obj

    async def list_applications(
        self,
        employee_id: int | None = None,
        status: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
    ) -> list[LeaveApplicationRead]:
        apps = await self.repo.list_applications(
            employee_id=employee_id,
            status=status,
            from_date=from_date,
            to_date=to_date,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        reads = []
        for a in apps:
            r = LeaveApplicationRead.model_validate(a)
            if a.leave_type:
                r.leave_type_name = a.leave_type.name
                r.leave_type_code = a.leave_type.code
            if a.employee:
                r.employee_name = f"{a.employee.first_name} {a.employee.last_name or ''}".strip()
                r.employee_code = a.employee.employee_code
                r.employee_photo_url = a.employee.photo_url
            reads.append(r)
        return reads

    async def list_applications_page(
        self,
        employee_id: int | None = None,
        status: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
        extra_ids: list[int] | None = None,
        only_ids: list[int] | None = None,
        caller_user_id: int | None = None,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 25,
    ) -> PaginatedResponse[LeaveApplicationRead]:
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "Start date must not be after end date")
        result = await self.repo.list_applications_page(
            page=page,
            page_size=page_size,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
            employee_id=employee_id,
            status=status,
            from_date=from_date,
            to_date=to_date,
            unit_ids=unit_ids,
            department_ids=department_ids,
            extra_ids=extra_ids,
            only_ids=only_ids,
        )
        apps = result["items"]
        caller_emp = (
            await self.employee_repo.get_by_user_id(caller_user_id) if caller_user_id is not None else None
        )
        leave_summaries = await self.flow_service.serialize_instances_map(
            "LEAVE",
            [(a.id, a.employee) for a in apps if a.status != "CANCELLATION_PENDING"],
            caller_emp,
        )
        cancel_summaries = await self.flow_service.serialize_instances_map(
            "LEAVE_CANCELLATION",
            [(a.id, a.employee) for a in apps if a.status == "CANCELLATION_PENDING"],
            caller_emp,
        )
        reads = []
        for a in apps:
            r = LeaveApplicationRead.model_validate(a)
            if a.leave_type:
                r.leave_type_name = a.leave_type.name
                r.leave_type_code = a.leave_type.code
            if a.employee:
                r.employee_name = f"{a.employee.first_name} {a.employee.last_name or ''}".strip()
                r.employee_code = a.employee.employee_code
                r.employee_photo_url = a.employee.photo_url
            r.approval_summary = (
                cancel_summaries.get(a.id) if a.status == "CANCELLATION_PENDING" else leave_summaries.get(a.id)
            )
            reads.append(r)
        return PaginatedResponse[LeaveApplicationRead](**dict(result, items=reads))

