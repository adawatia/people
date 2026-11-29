from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import current_business_user
from core.database import get_async_session
from core.employee_access import (
    EmployeeAccessScope,
    get_current_employee,
    get_permission_scope,
    require_employee_access,
)
from core.pagination import PaginatedResponse
from core.sorting import LeaveApplicationSort, LookupSort
from db.models import LeavePeriod, LeaveType, User
from schemas.leaves import (
    LeaveApplicationAction,
    LeaveApplicationCreate,
    LeaveApplicationRead,
    LeaveBalanceRead,
    LeaveCancellationAction,
    LeaveCancellationRequest,
    LeavePeriodRead,
    LeaveTypeRead,
)
from services.leave_service import LeaveService
from services.lookup_service import LookupService

router = APIRouter(prefix="/leaves", tags=["leaves"])
LEAVE_MANAGEMENT_PERMISSIONS = ("leave.manage", "leave.approve", "leave.reject")


async def _leave_management_scope(user: User, session: AsyncSession) -> EmployeeAccessScope:
    scope = EmployeeAccessScope()
    for permission in LEAVE_MANAGEMENT_PERMISSIONS:
        scope.include(await get_permission_scope(user, permission, session))
    return scope


# ── Leave Periods ─────────────────────────────────────────────────────────────
@router.get("/periods", response_model=PaginatedResponse[LeavePeriodRead])
async def list_leave_periods(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    sort_by: LookupSort | None = None,
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    _: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> PaginatedResponse[LeavePeriodRead]:
    return await LookupService(session).list_page(
        LeavePeriod,
        page=page,
        page_size=page_size,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        filters={},
    )


# ── Leave Types ───────────────────────────────────────────────────────────────
@router.get("/types", response_model=PaginatedResponse[LeaveTypeRead])
async def list_leave_types(
    is_active: bool | None = Query(True),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = None,
    sort_by: LookupSort | None = None,
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    _: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> PaginatedResponse[LeaveTypeRead]:
    return await LookupService(session).list_page(
        LeaveType,
        page=page,
        page_size=page_size,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        filters={"is_active": is_active},
    )


@router.get("/types/{type_id}", response_model=LeaveTypeRead)
async def get_leave_type(
    type_id: int,
    _: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveTypeRead:
    service = LeaveService(session)
    lt = await service.get_type(type_id)
    return LeaveTypeRead.model_validate(lt)


# ── Leave Balances ────────────────────────────────────────────────────────────
@router.get("/balance/employee/{emp_id}", response_model=list[LeaveBalanceRead])
async def get_leave_balance(
    emp_id: int,
    for_date: date | None = Query(None),
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> list[LeaveBalanceRead]:
    service = LeaveService(session)
    employee = await service.employee_repo.get_by_id(emp_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    # Employees may read their own ERP-synchronized balance; management/approvers
    # may read balances within their assigned scope.
    await require_employee_access(current_user, employee, LEAVE_MANAGEMENT_PERMISSIONS, session, allow_self=True)
    return await service.get_employee_leave_balances(emp_id, for_date=for_date)


# ── Leave Applications ────────────────────────────────────────────────────────
@router.get("/", response_model=PaginatedResponse[LeaveApplicationRead])
async def list_leave_applications(
    employee_id: int | None = None,
    status_filter: str | None = Query(None, alias="status"),
    from_date: date | None = None,
    to_date: date | None = None,
    search: str | None = None,
    sort_by: LeaveApplicationSort | None = None,
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    actionable_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> PaginatedResponse[LeaveApplicationRead]:
    service = LeaveService(session)
    scope = await _leave_management_scope(current_user, session)
    caller_emp = await get_current_employee(current_user, session)
    assigned_ids = list(
        set(await service.flow_service.repo.get_pending_entity_ids_for_employee("LEAVE", caller_emp.id))
        | set(await service.flow_service.repo.get_pending_entity_ids_for_employee("LEAVE_CANCELLATION", caller_emp.id))
    )
    only_ids: list[int] | None = None
    if employee_id is not None:
        employee = await service.employee_repo.get_by_id(employee_id)
        if employee is None:
            raise HTTPException(status_code=404, detail="Employee not found")
        await require_employee_access(
            current_user,
            employee,
            LEAVE_MANAGEMENT_PERMISSIONS,
            session,
            allow_self=True,
        )
    elif scope.self_only:
        if actionable_only:
            only_ids = assigned_ids
        else:
            employee_id = caller_emp.id
    return await service.list_applications_page(
        page=page,
        page_size=page_size,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        employee_id=employee_id,
        status=status_filter,
        from_date=from_date,
        to_date=to_date,
        unit_ids=None if scope.organization else scope.unit_ids,
        department_ids=None if scope.organization else scope.department_ids,
        extra_ids=assigned_ids if not scope.self_only else None,
        only_ids=only_ids,
        caller_user_id=current_user.id,
    )


@router.get("/{app_id}", response_model=LeaveApplicationRead)
async def get_leave_application(
    app_id: int,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveApplicationRead:
    service = LeaveService(session)
    application = await service.repo.get_application_by_id(app_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Leave application not found")
    await require_employee_access(
        current_user,
        application.employee,
        LEAVE_MANAGEMENT_PERMISSIONS,
        session,
        allow_self=True,
    )
    return await service.get_application(app_id)


@router.post("/", response_model=LeaveApplicationRead, status_code=status.HTTP_201_CREATED)
async def apply_leave(
    data: LeaveApplicationCreate,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveApplicationRead:
    service = LeaveService(session)
    employee = await service.employee_repo.get_by_id(data.employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    # Applying leave is a self-service employee capability (or HR with leave.manage).
    await require_employee_access(current_user, employee, "leave.manage", session, allow_self=True)
    return await service.apply_leave(data)


@router.patch("/{app_id}/approve", response_model=LeaveApplicationRead)
async def approve_leave(
    app_id: int,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveApplicationRead:
    service = LeaveService(session)
    application = await service.repo.get_application_by_id(app_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Leave application not found")
    eligible = await service.flow_service.is_user_eligible_for_pending_step(
        "LEAVE", app_id, current_user, application.employee
    )
    if eligible is False:
        raise HTTPException(status_code=403, detail="You are not assigned to approve the current workflow step.")
    if eligible is None:
        await require_employee_access(current_user, application.employee, "leave.approve", session)
    return await service.approve_leave(app_id, current_user.id)


@router.patch("/{app_id}/reject", response_model=LeaveApplicationRead)
async def reject_leave(
    app_id: int,
    action: LeaveApplicationAction,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveApplicationRead:
    service = LeaveService(session)
    application = await service.repo.get_application_by_id(app_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Leave application not found")
    eligible = await service.flow_service.is_user_eligible_for_pending_step(
        "LEAVE", app_id, current_user, application.employee
    )
    if eligible is False:
        raise HTTPException(status_code=403, detail="You are not assigned to reject the current workflow step.")
    if eligible is None:
        await require_employee_access(current_user, application.employee, "leave.reject", session)
    return await service.reject_leave(app_id, current_user.id, action.rejection_reason)


@router.patch("/{app_id}/cancel", response_model=LeaveApplicationRead)
async def cancel_leave(
    app_id: int,
    request: LeaveCancellationRequest | None = None,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveApplicationRead:
    service = LeaveService(session)
    application = await service.repo.get_application_by_id(app_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Leave application not found")
    await require_employee_access(current_user, application.employee, "leave.manage", session, allow_self=True)
    return await service.request_leave_cancellation(
        app_id,
        current_user.id,
        request.effective_date if request else None,
        request.reason if request else None,
    )


@router.patch("/{app_id}/cancellation/approve", response_model=LeaveApplicationRead)
async def approve_leave_cancellation(
    app_id: int,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveApplicationRead:
    service = LeaveService(session)
    application = await service.repo.get_application_by_id(app_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Leave application not found")
    eligible = await service.flow_service.is_user_eligible_for_pending_step(
        "LEAVE_CANCELLATION", app_id, current_user, application.employee
    )
    if eligible is False:
        raise HTTPException(status_code=403, detail="You are not assigned to approve the current workflow step.")
    if eligible is None:
        await require_employee_access(current_user, application.employee, "leave.approve", session)
    return await service.approve_leave_cancellation(app_id, current_user.id)


@router.patch("/{app_id}/cancellation/reject", response_model=LeaveApplicationRead)
async def reject_leave_cancellation(
    app_id: int,
    action: LeaveCancellationAction,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> LeaveApplicationRead:
    service = LeaveService(session)
    application = await service.repo.get_application_by_id(app_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Leave application not found")
    eligible = await service.flow_service.is_user_eligible_for_pending_step(
        "LEAVE_CANCELLATION", app_id, current_user, application.employee
    )
    if eligible is False:
        raise HTTPException(status_code=403, detail="You are not assigned to reject the current workflow step.")
    if eligible is None:
        await require_employee_access(current_user, application.employee, "leave.reject", session)
    return await service.reject_leave_cancellation(app_id, current_user.id, action.rejection_reason)
