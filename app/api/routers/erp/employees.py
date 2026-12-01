from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi_users.exceptions import InvalidPasswordException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import UserManager, get_user_manager
from core.database import get_async_session
from core.erp_auth import ErpPrincipal, require_erp_scope
from core.erp_batch import (
    ErpBatchResult,
    apply_batch_status,
    classify_erp_error,
    log_erp_item_failure,
    new_batch,
    record_batch,
    resolve_batch_id,
)
from core.erp_sync import (
    ErpReferenceMap,
    acquire_erp_upsert_lock,
    acquire_erp_upsert_locks,
    resolve_department_id,
    resolve_designation_id,
    resolve_employee_id,
    resolve_shift_id,
    resolve_unit_id,
)
from core.mobile import normalize_indian_mobile
from db.models import Employee, User
from schemas.employees import (
    EmployeeBulkUpsert,
    EmployeeCreate,
    EmployeeDeactivateRequest,
    EmployeeOnboardingCreate,
    EmployeeRead,
    EmployeeUpdate,
    EmployeeUpsert,
)
from services.employee_service import EmployeeService

router = APIRouter(prefix="/employees", tags=["erp-employees"])


async def _apply_employee_upsert(
    erp_id: str,
    data: EmployeeUpsert,
    user_manager: UserManager,
    session: AsyncSession,
    references: ErpReferenceMap | None = None,
) -> int:
    """Apply one ERP employee upsert and return the employee id.

    Shared by the single and bulk endpoints so both paths enforce exactly the
    same identity, status-transition and login-provisioning rules. Neither
    commits nor rolls back: the caller decides the transaction boundary, which
    is what lets the bulk endpoint isolate a failing employee in a savepoint.
    """
    if data.erp_id is not None and data.erp_id != erp_id:
        raise HTTPException(status_code=422, detail="erp_id in the body must match the URL")
    references = references or await ErpReferenceMap.create(
        session,
        unit=[data.unit_erp_id] if data.unit_erp_id else [],
        department=[data.department_erp_id] if data.department_erp_id else [],
        designation=[data.designation_erp_id] if data.designation_erp_id else [],
        shift=[data.shift_erp_id] if data.shift_erp_id else [],
        employee=[data.reporting_manager_erp_id] if data.reporting_manager_erp_id else [],
    )
    resolved_refs = {
        "unit_id": references.resolve_units(data.unit_erp_id, required=True) if data.unit_erp_id else None,
        "department_id": references.resolve_departments(data.department_erp_id, required=True) if data.department_erp_id else None,
        "designation_id": references.resolve_designations(data.designation_erp_id, required=True) if data.designation_erp_id else None,
        "shift_id": references.resolve_shifts(data.shift_erp_id, required=True) if data.shift_erp_id else None,
        "reporting_manager_id": references.resolve_employees(data.reporting_manager_erp_id, required=True) if data.reporting_manager_erp_id else None,
    }
    existing = await session.scalar(select(Employee).where(Employee.erp_id == erp_id))
    if existing is None:
        fields = data.model_dump(exclude_unset=True)
        fields["erp_id"] = erp_id
        if fields.get("status", "ACTIVE") != "ACTIVE":
            raise HTTPException(status_code=422, detail="New employees must be ACTIVE; deactivate after creation")
        try:
            onboarding = EmployeeOnboardingCreate.model_validate(fields)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors()) from exc
        employee = await _create_employee_from_erp(onboarding, user_manager, session, commit=False, resolved_refs=resolved_refs)
        return employee.id

    if "employee_code" in data.model_fields_set and not data.employee_code:
        raise HTTPException(status_code=422, detail="employee_code cannot be empty")
    if data.employee_code is not None and data.employee_code != existing.employee_code:
        raise HTTPException(status_code=409, detail="employee_code cannot change for an existing ERP employee")
    if "first_name" in data.model_fields_set and not data.first_name:
        raise HTTPException(status_code=422, detail="first_name cannot be empty")
    for field in ("role", "employment_type", "overtime_eligible"):
        if field in data.model_fields_set and getattr(data, field) is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null")
    employee_id = existing.id
    linked_user_id = existing.user_id

    update_fields = data.model_dump(
        exclude={
            "erp_id",
            "employee_code",
            "user_id",
            "create_user_account",
            "username",
            "initial_password",
            "unit_erp_id",
            "department_erp_id",
            "designation_erp_id",
            "shift_erp_id",
            "reporting_manager_erp_id",
        },
        exclude_unset=True,
    )
    reference_field_names = {
        "unit_id": "unit_erp_id",
        "department_id": "department_erp_id",
        "designation_id": "designation_erp_id",
        "shift_id": "shift_erp_id",
        "reporting_manager_id": "reporting_manager_erp_id",
    }
    update_fields.update(
        {
            local_field: resolved_refs[local_field]
            for local_field, erp_field in reference_field_names.items()
            if erp_field in data.model_fields_set
        }
    )
    previous_status = existing.status
    requested_status = update_fields.pop("status", None)
    effective_status = requested_status or previous_status
    if {"exit_date", "exit_reason"} & data.model_fields_set and effective_status != "INACTIVE":
        raise HTTPException(status_code=422, detail="exit fields require INACTIVE status")
    exit_date = update_fields.pop("exit_date", None) if requested_status != previous_status else None
    exit_reason = update_fields.pop("exit_reason", None) if requested_status != previous_status else None
    if "status" in data.model_fields_set and requested_status not in {"ACTIVE", "INACTIVE"}:
        raise HTTPException(status_code=422, detail="status must be ACTIVE or INACTIVE")
    if requested_status == "ACTIVE" and previous_status == "ACTIVE":
        update_fields.pop("exit_date", None)
        update_fields.pop("exit_reason", None)
    mobile_number = None
    if "phone_number" in data.model_fields_set and not data.phone_number:
        raise HTTPException(status_code=422, detail="phone_number cannot be empty for a linked login")
    if update_fields.get("phone_number"):
        try:
            mobile_number = normalize_indian_mobile(update_fields["phone_number"])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    service = EmployeeService(session)
    if update_fields:
        await service.update_employee(employee_id, EmployeeUpdate(**update_fields), commit=False)
    linked_user = await session.get(User, linked_user_id) if linked_user_id else None
    if linked_user:
        for field in ("first_name", "last_name"):
            if field in update_fields:
                setattr(linked_user, field, update_fields[field])
        if mobile_number:
            linked_user.mobile_number = mobile_number
    if requested_status is not None and requested_status != previous_status:
        if requested_status == "INACTIVE":
            await service.deactivate_employee(
                employee_id, exit_date=exit_date, exit_reason=exit_reason, commit=False
            )
        elif requested_status == "ACTIVE":
            await service.activate_employee(employee_id, commit=False)
    return employee_id


@router.put(
    "/by-erp-id/{erp_id}",
    response_model=EmployeeRead,
    summary="Idempotently upsert an ERP employee",
    description=(
        "Creates the linked login only on the first request. Later requests update ERP-owned employee fields "
        "without changing the account password."
    ),
    dependencies=[Depends(require_erp_scope("employees:write"))],
)
async def upsert_employee_from_erp(
    erp_id: str,
    data: EmployeeUpsert,
    user_manager: UserManager = Depends(get_user_manager),
    session: AsyncSession = Depends(get_async_session),
) -> EmployeeRead:
    await acquire_erp_upsert_lock(session, "employee", erp_id)
    try:
        employee_id = await _apply_employee_upsert(erp_id, data, user_manager, session)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Employee or linked login conflicts with existing data") from exc
    session.expire_all()
    service = EmployeeService(session)
    return service.enrich(await service.get_employee(employee_id))


@router.put(
    "/bulk",
    response_model=ErpBatchResult,
    summary="Idempotently upsert multiple ERP employees",
    description=(
        "Applies the same rules as the single upsert endpoint to a page of employees identified by erp_id. "
        "Each item is isolated in a savepoint and reported in the batch envelope, so one invalid employee "
        "does not abort the page. Retries are idempotent: an existing erp_id is updated and an existing "
        "login keeps its password."
    ),
)
async def upsert_employees_bulk(
    response: Response,
    payload: EmployeeBulkUpsert,
    batch_id: str = Depends(resolve_batch_id),
    principal: ErpPrincipal = Depends(require_erp_scope("employees:write")),
    user_manager: UserManager = Depends(get_user_manager),
    session: AsyncSession = Depends(get_async_session),
) -> ErpBatchResult:
    result = new_batch("employees.bulk", batch_id, len(payload.employees))
    # One lock statement for the whole page instead of one per employee.
    await acquire_erp_upsert_locks(session, "employee", [item.erp_id for item in payload.employees])
    reference_map = await ErpReferenceMap.create(
        session,
        unit={item.unit_erp_id for item in payload.employees if item.unit_erp_id},
        department={item.department_erp_id for item in payload.employees if item.department_erp_id},
        designation={item.designation_erp_id for item in payload.employees if item.designation_erp_id},
        shift={item.shift_erp_id for item in payload.employees if item.shift_erp_id},
        employee={item.reporting_manager_erp_id for item in payload.employees if item.reporting_manager_erp_id},
    )
    for item in payload.employees:
        try:
            # A savepoint per employee: a rejected row rolls back only itself,
            # so the rest of the page can still be accepted in one transaction.
            async with session.begin_nested():
                employee_id = await _apply_employee_upsert(item.erp_id, item, user_manager, session, reference_map)
                await session.flush()
            result.add_accepted(item.erp_id, employee_id)
        except Exception as exc:
            log_erp_item_failure(item.erp_id, exc, result.batch_id, result.endpoint)
            code, message, retryable = classify_erp_error(exc)
            result.add_failure(item.erp_id, code=code, message=message, retryable=retryable)
    apply_batch_status(response, result)
    await record_batch(session, result, client_id=principal.client_id, http_status=response.status_code)
    await session.commit()
    return result


@router.patch(
    "/by-erp-id/{erp_id}/deactivate",
    response_model=EmployeeRead,
    summary="Deactivate employee by ERP identity",
    description="Deactivates the employee identified by the ERP-owned erp_id; no HRMS numeric employee ID is required.",
    dependencies=[Depends(require_erp_scope("employees:write"))],
)
async def deactivate_employee_from_erp(
    erp_id: str,
    payload: EmployeeDeactivateRequest | None = None,
    session: Annotated[AsyncSession, Depends(get_async_session)] = None,
) -> EmployeeRead:
    employee = await session.scalar(select(Employee).where(Employee.erp_id == erp_id))
    if employee is None:
        from core.erp_sync import UnresolvedErpReferenceError
        raise UnresolvedErpReferenceError("employee", erp_id)
    return await EmployeeService(session).deactivate_employee(
        employee.id,
        exit_date=payload.exit_date if payload else None,
        exit_reason=payload.exit_reason if payload else None,
    )


@router.patch(
    "/by-erp-id/{erp_id}/activate",
    response_model=EmployeeRead,
    summary="Activate employee by ERP identity",
    description="Activates the employee identified by the ERP-owned erp_id; no HRMS numeric employee ID is required.",
    dependencies=[Depends(require_erp_scope("employees:write"))],
)
async def activate_employee_from_erp(
    erp_id: str, session: Annotated[AsyncSession, Depends(get_async_session)]
) -> EmployeeRead:
    employee = await session.scalar(select(Employee).where(Employee.erp_id == erp_id))
    if employee is None:
        from core.erp_sync import UnresolvedErpReferenceError
        raise UnresolvedErpReferenceError("employee", erp_id)
    return await EmployeeService(session).activate_employee(employee.id)


async def _create_employee_from_erp(
    data: EmployeeOnboardingCreate,
    user_manager: UserManager,
    session: AsyncSession,
    commit: bool = True,
    resolved_refs: dict[str, int | None] | None = None,
) -> Employee:
    """Provision the employee and linked login from the ERP source of truth."""
    if not data.phone_number or not data.initial_password:
        raise HTTPException(status_code=422, detail="ERP must provide phone_number and initial_password")
    email = data.official_email or f"{data.username or data.employee_code}@invalid.local"
    username = (data.username or data.employee_code).strip().lower().replace(" ", ".")
    existing = await session.scalar(select(User).where((User.username == username) | (User.email == email)))
    if existing:
        raise HTTPException(status_code=409, detail="ERP employee login already exists")
    try:
        await user_manager.validate_password(
            data.initial_password,
            User(email=email, username=username, first_name=data.first_name, last_name=data.last_name),
        )
    except InvalidPasswordException as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_PASSWORD", "reason": exc.reason},
        ) from exc
    try:
        mobile_number = normalize_indian_mobile(data.phone_number)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    user = User(
        username=username,
        email=email,
        first_name=data.first_name,
        last_name=data.last_name,
        mobile_number=mobile_number,
        is_active=True,
        is_verified=True,
        must_change_password=True,
        hashed_password=user_manager.password_helper.hash(data.initial_password),
    )
    try:
        session.add(user)
        await session.flush()
        employee_data = data.model_dump(
            exclude={"create_user_account", "username", "initial_password", "unit_erp_id", "department_erp_id", "designation_erp_id", "shift_erp_id", "reporting_manager_erp_id", "unit_id", "department_id", "designation_id", "shift_id", "reporting_manager_id"}, exclude_unset=True
        )
        # Keep internal IDs out of the ERP request model: its fields deliberately
        # reject local identities, including during Pydantic serialization.
        employee_data["user_id"] = user.id
        employee_data.update(resolved_refs or {
            "unit_id": await resolve_unit_id(session, data.unit_erp_id),
            "department_id": await resolve_department_id(session, data.department_erp_id),
            "designation_id": await resolve_designation_id(session, data.designation_erp_id),
            "shift_id": await resolve_shift_id(session, data.shift_erp_id),
            "reporting_manager_id": await resolve_employee_id(session, data.reporting_manager_erp_id),
        })
        employee = await EmployeeService(session).create_employee(EmployeeCreate(**employee_data), commit=False)
        if commit:
            await session.commit()
    except IntegrityError as exc:
        # A nested caller rolls back only its own savepoint; rolling back the
        # outer transaction here would discard employees already accepted in
        # the same bulk page.
        if commit:
            await session.rollback()
            raise HTTPException(
                status_code=409,
                detail="An employee or login with the same code, mobile number, email, or username already exists",
            ) from exc
        raise
    return employee
