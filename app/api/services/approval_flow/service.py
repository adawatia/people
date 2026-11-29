from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from repositories.approval_flow_repo import ApprovalFlowRepository
from repositories.employee_repo import EmployeeRepository
from services.approval_flow.admin import ApprovalFlowAdminMixin
from services.approval_flow.execution import ApprovalFlowExecutionMixin
from services.approval_flow.resolution import ApprovalFlowResolutionMixin
from services.approval_flow.serialization import ApprovalFlowSerializationMixin


class ApprovalFlowService(
    ApprovalFlowAdminMixin,
    ApprovalFlowResolutionMixin,
    ApprovalFlowExecutionMixin,
    ApprovalFlowSerializationMixin,
):
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ApprovalFlowRepository(session)
        self.employee_repo = EmployeeRepository(session)
