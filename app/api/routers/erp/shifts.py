"""ERP-owned shift and employee shift-assignment synchronization."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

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
from core.erp_sync import ErpReferenceMap
from schemas.shifts import (
    BulkShiftAssignmentCreate,
    ErpBulkShiftAssignmentCreate,
    ErpShiftAssignmentCreate,
    ErpShiftAssignmentRead,
    ShiftAssignmentCreate,
    ShiftRead,
    ShiftUpsert,
)
from services.shift_service import ShiftService

router = APIRouter(prefix="/integrations/erp/shifts", tags=["erp-shifts"])


@router.put(
    "/by-erp-id/{erp_id}",
    response_model=ShiftRead,
    summary="Idempotently upsert an ERP shift",
    dependencies=[Depends(require_erp_scope("shifts:write"))],
)
async def upsert_shift(
    erp_id: str, data: ShiftUpsert, session: Annotated[AsyncSession, Depends(get_async_session)]
) -> ShiftRead:
    return await ShiftService(session).upsert_shift(erp_id, data)


@router.post(
    "/assignments",
    response_model=ErpShiftAssignmentRead,
    status_code=status.HTTP_201_CREATED,
    summary="ERP assign employee shift",
    dependencies=[Depends(require_erp_scope("shifts:write"))],
)
async def assign_shift(
    data: ErpShiftAssignmentCreate, session: Annotated[AsyncSession, Depends(get_async_session)]
) -> ErpShiftAssignmentRead:
    refs = await ErpReferenceMap.create(session, employee=[data.employee_erp_id], shift=[data.shift_erp_id])
    read = await ShiftService(session).assign_shift(ShiftAssignmentCreate(
        employee_id=refs.resolve_employees(data.employee_erp_id, required=True),
        shift_id=refs.resolve_shifts(data.shift_erp_id, required=True),
        effective_from=data.effective_from, effective_to=data.effective_to,
    ))
    return ErpShiftAssignmentRead(
        employee_erp_id=data.employee_erp_id,
        shift_erp_id=data.shift_erp_id,
        effective_from=read.effective_from,
        effective_to=read.effective_to,
        status=read.status,
        shift_name=read.shift_name,
        shift_code=read.shift_code,
        start_time=read.start_time,
        end_time=read.end_time,
        employee_name=read.employee_name,
        employee_code=read.employee_code,
    )


@router.post(
    "/assignments/bulk",
    response_model=ErpBatchResult,
    summary="ERP bulk assign shifts",
    description=(
        "Assigns one shift to many employees. Request-level problems (unknown "
        "shift_erp_id, inconsistent unit_erp_id/department_erp_id, unresolved "
        "employee_erp_ids) reject the "
        "whole request; each employee is otherwise isolated so one ineligible "
        "employee does not block the rest. Existing overlapping assignments are "
        "closed, not rejected. Result keys use employee.erp_id."
    ),
)
async def bulk_assign_shifts(
    response: Response,
    data: ErpBulkShiftAssignmentCreate,
    batch_id: Annotated[str, Depends(resolve_batch_id)],
    principal: Annotated[ErpPrincipal, Depends(require_erp_scope("shifts:write"))],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ErpBatchResult:
    service = ShiftService(session)
    # Request-level validation first: if the shift itself is unusable, no item
    # can succeed, and a 4xx is more truthful than a page of failures.
    refs = await ErpReferenceMap.create(
        session,
        employee=data.employee_erp_ids,
        shift=[data.shift_erp_id],
        department=[data.department_erp_id] if data.department_erp_id else [],
        unit=[data.unit_erp_id] if data.unit_erp_id else [],
    )
    local_data = BulkShiftAssignmentCreate(
        shift_id=refs.resolve_shifts(data.shift_erp_id, required=True),
        effective_from=data.effective_from, effective_to=data.effective_to,
        employee_ids=[refs.resolve_employees(key, required=True) for key in data.employee_erp_ids],
        department_id=refs.resolve_departments(data.department_erp_id, required=True) if data.department_erp_id else None,
        unit_id=refs.resolve_units(data.unit_erp_id, required=True) if data.unit_erp_id else None,
    )
    shift, employees = await service.resolve_bulk_assignment_targets(local_data, require_erp_identity=True)
    result = new_batch("shifts.assignments.bulk", batch_id, len(employees))
    for employee in employees:
        if employee.erp_id is None:  # defensive: ERP target resolution filters this case
            raise RuntimeError("ERP bulk assignment target is missing its ERP identity")
        item_key = employee.erp_id
        try:
            async with session.begin_nested():
                await service.stage_bulk_assignment(employee, shift, local_data, None)
            result.add_accepted(item_key, None)
        except Exception as exc:
            log_erp_item_failure(item_key, exc, result.batch_id, result.endpoint)
            code, message, retryable = classify_erp_error(exc)
            result.add_failure(item_key, code=code, message=message, retryable=retryable)
    apply_batch_status(response, result)
    await record_batch(session, result, client_id=principal.client_id, http_status=response.status_code)
    await session.commit()
    return result


@router.patch(
    "/assignments/by-erp-id/{employee_erp_id}/shift/{shift_erp_id}/from/{effective_from}/cancel",
    response_model=ErpShiftAssignmentRead,
    summary="Cancel shift assignment by ERP identities",
    dependencies=[Depends(require_erp_scope("shifts:write"))],
)
async def cancel_shift_assignment(
    employee_erp_id: str,
    shift_erp_id: str,
    effective_from: date,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ErpShiftAssignmentRead:
    refs = await ErpReferenceMap.create(session, employee=[employee_erp_id], shift=[shift_erp_id])
    employee_id = refs.resolve_employees(employee_erp_id, required=True)
    shift_id = refs.resolve_shifts(shift_erp_id, required=True)
    read = await ShiftService(session).cancel_assignment_by_erp_identity(employee_id, shift_id, effective_from)
    return ErpShiftAssignmentRead(
        employee_erp_id=employee_erp_id,
        shift_erp_id=shift_erp_id,
        effective_from=read.effective_from,
        effective_to=read.effective_to,
        status=read.status,
        shift_name=read.shift_name,
        shift_code=read.shift_code,
        start_time=read.start_time,
        end_time=read.end_time,
        employee_name=read.employee_name,
        employee_code=read.employee_code,
    )
