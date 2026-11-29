from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import current_business_user, require_permission
from core.database import get_async_session
from db.models import User
from schemas.approval_flows import (
    ApprovalFlowAssignmentBulkCreate,
    ApprovalFlowAssignmentRead,
    ApprovalFlowCreate,
    ApprovalFlowPreviewRequest,
    ApprovalFlowPreviewResponse,
    ApprovalFlowRead,
    ApprovalFlowUpdate,
    ApprovalInstanceSummary,
    PendingApprovalCounts,
    WorkflowType,
)
from services.approval_flow_service import ApprovalFlowService

router = APIRouter(prefix="/approval-flows", tags=["approval-flows"])


@router.get("/", response_model=list[ApprovalFlowRead])
async def list_approval_flows(
    workflow_type: WorkflowType | None = None,
    current_user: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> list[ApprovalFlowRead]:
    service = ApprovalFlowService(session)
    return await service.list_flows(current_user, workflow_type=workflow_type)


@router.post("/", response_model=ApprovalFlowRead, status_code=status.HTTP_201_CREATED)
async def create_approval_flow(
    data: ApprovalFlowCreate,
    current_user: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> ApprovalFlowRead:
    service = ApprovalFlowService(session)
    return await service.create_flow(current_user, data)


@router.put("/{flow_id}", response_model=ApprovalFlowRead)
async def update_approval_flow(
    flow_id: int,
    data: ApprovalFlowUpdate,
    current_user: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> ApprovalFlowRead:
    service = ApprovalFlowService(session)
    return await service.update_flow(current_user, flow_id, data)


@router.delete("/{flow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_approval_flow(
    flow_id: int,
    current_user: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> Response:
    service = ApprovalFlowService(session)
    await service.delete_flow(current_user, flow_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/assignments", response_model=list[ApprovalFlowAssignmentRead])
async def list_flow_assignments(
    workflow_type: WorkflowType | None = None,
    current_user: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> list[ApprovalFlowAssignmentRead]:
    service = ApprovalFlowService(session)
    return await service.list_assignments(current_user, workflow_type=workflow_type)


@router.post("/assignments", response_model=list[ApprovalFlowAssignmentRead], status_code=status.HTTP_201_CREATED)
async def assign_flow_to_matrix(
    data: ApprovalFlowAssignmentBulkCreate,
    current_user: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> list[ApprovalFlowAssignmentRead]:
    service = ApprovalFlowService(session)
    return await service.assign_flow(current_user, data)


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_flow_assignment(
    assignment_id: int,
    current_user: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> Response:
    service = ApprovalFlowService(session)
    await service.delete_assignment(current_user, assignment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/preview", response_model=ApprovalFlowPreviewResponse)
async def preview_approval_flow(
    data: ApprovalFlowPreviewRequest,
    _: User = Depends(require_permission("workflow.manage")),
    session: AsyncSession = Depends(get_async_session),
) -> ApprovalFlowPreviewResponse:
    service = ApprovalFlowService(session)
    return await service.preview_flow(data)


@router.get("/my-pending-counts", response_model=PendingApprovalCounts)
async def my_pending_approval_counts(
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> PendingApprovalCounts:
    service = ApprovalFlowService(session)
    return await service.get_my_pending_counts(current_user)


@router.get("/instances/{entity_type}/{entity_id}", response_model=ApprovalInstanceSummary)
async def get_approval_instance(
    entity_type: WorkflowType,
    entity_id: int,
    current_user: User = Depends(current_business_user),
    session: AsyncSession = Depends(get_async_session),
) -> ApprovalInstanceSummary:
    service = ApprovalFlowService(session)
    return await service.get_instance_for_viewer(entity_type, entity_id, current_user)
