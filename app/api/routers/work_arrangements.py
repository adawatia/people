from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import current_business_user
from core.database import get_async_session
from core.employee_access import (
    get_current_employee,
    get_permission_scope,
    require_employee_access,
)
from core.pagination import PaginatedResponse
from core.sorting import WorkArrangementSort
from db.models import User
from schemas.work_arrangements import (
    WorkArrangementAction,
    WorkArrangementCreate,
    WorkArrangementRead,
)
from services.work_arrangement_service import WorkArrangementService

router = APIRouter(prefix="/work-arrangements", tags=["work-arrangements"])


@router.get("/", response_model=PaginatedResponse[WorkArrangementRead])
async def list_work_arrangements(
    employee_id: int | None = None,
    status_filter: str | None = Query(None, alias="status"),
    arrangement_type: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    search: str | None = None,
    sort_by: WorkArrangementSort | None = None,
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    actionable_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> PaginatedResponse[WorkArrangementRead]:
    service = WorkArrangementService(session)
    scope = await get_permission_scope(current_user, "work_arrangement.manage", session)
    scope.include(await get_permission_scope(current_user, "work_arrangement.approve", session))
    scope.include(await get_permission_scope(current_user, "work_arrangement.reject", session))
    caller_emp = await get_current_employee(current_user, session)
    assigned_ids = await service.flow_service.repo.get_pending_entity_ids_for_employee(
        "WORK_ARRANGEMENT", caller_emp.id
    )
    only_ids: list[int] | None = None
    if employee_id is not None:
        employee = await service.employee_repo.get_by_id(employee_id)
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found")
        await require_employee_access(
            current_user,
            employee,
            (
                "work_arrangement.manage",
                "work_arrangement.approve",
                "work_arrangement.reject",
            ),
            session,
            allow_self=True,
        )
    elif scope.self_only:
        if actionable_only:
            only_ids = assigned_ids
        else:
            employee_id = caller_emp.id

    return await service.list_requests_page(
        page=page,
        page_size=page_size,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        employee_id=employee_id,
        status=status_filter,
        arrangement_type=arrangement_type,
        from_date=from_date,
        to_date=to_date,
        unit_ids=None if scope.organization else scope.unit_ids,
        department_ids=None if scope.organization else scope.department_ids,
        extra_ids=assigned_ids if not scope.self_only else None,
        only_ids=only_ids,
        caller_user_id=current_user.id,
    )


@router.get("/{req_id}", response_model=WorkArrangementRead)
async def get_work_arrangement(
    req_id: int,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> WorkArrangementRead:
    service = WorkArrangementService(session)
    request = await service.repo.get_by_id(req_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Work arrangement request not found")
    await require_employee_access(
        current_user,
        request.employee,
        (
            "work_arrangement.manage",
            "work_arrangement.approve",
            "work_arrangement.reject",
        ),
        session,
        allow_self=True,
    )
    return WorkArrangementRead.model_validate(request)


@router.post("/", response_model=WorkArrangementRead, status_code=status.HTTP_201_CREATED)
async def create_work_arrangement(
    data: WorkArrangementCreate,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> WorkArrangementRead:
    service = WorkArrangementService(session)
    employee = await service.employee_repo.get_by_id(data.employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    await require_employee_access(
        current_user,
        employee,
        "work_arrangement.manage",
        session,
        allow_self=True,
    )
    return await service.create_request(data)


@router.patch("/{req_id}/approve", response_model=WorkArrangementRead)
async def approve_work_arrangement(
    req_id: int,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> WorkArrangementRead:
    service = WorkArrangementService(session)
    request = await service.get_request(req_id)
    employee = await service.employee_repo.get_by_id(request.employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    eligible = await service.flow_service.is_user_eligible_for_pending_step(
        "WORK_ARRANGEMENT", req_id, current_user, employee
    )
    if eligible is False:
        raise HTTPException(status_code=403, detail="You are not assigned to approve the current workflow step.")
    if eligible is None:
        await require_employee_access(current_user, employee, "work_arrangement.approve", session)
    return await service.approve_request(req_id, current_user.id)


@router.patch("/{req_id}/reject", response_model=WorkArrangementRead)
async def reject_work_arrangement(
    req_id: int,
    action: WorkArrangementAction,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> WorkArrangementRead:
    service = WorkArrangementService(session)
    request = await service.get_request(req_id)
    employee = await service.employee_repo.get_by_id(request.employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    eligible = await service.flow_service.is_user_eligible_for_pending_step(
        "WORK_ARRANGEMENT", req_id, current_user, employee
    )
    if eligible is False:
        raise HTTPException(status_code=403, detail="You are not assigned to reject the current workflow step.")
    if eligible is None:
        await require_employee_access(current_user, employee, "work_arrangement.reject", session)
    return await service.reject_request(req_id, current_user.id, action.rejection_reason)


@router.patch("/{req_id}/cancel", response_model=WorkArrangementRead)
async def cancel_work_arrangement(
    req_id: int,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> WorkArrangementRead:
    service = WorkArrangementService(session)
    request = await service.get_request(req_id)
    employee = await service.employee_repo.get_by_id(request.employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    await require_employee_access(
        current_user,
        employee,
        "work_arrangement.manage",
        session,
        allow_self=True,
    )
    return await service.cancel_request(req_id, current_user.id)
