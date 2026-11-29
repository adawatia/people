from __future__ import annotations

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.models import (
    ApprovalFlow,
    ApprovalFlowAssignment,
    ApprovalFlowStep,
    ApprovalInstance,
    ApprovalStepExecution,
)


class ApprovalFlowRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def _flow_options(self):
        return (
            selectinload(ApprovalFlow.steps).selectinload(ApprovalFlowStep.specific_employee),
            selectinload(ApprovalFlow.assignments),
        )

    def _assignment_options(self):
        return (
            selectinload(ApprovalFlowAssignment.flow)
            .selectinload(ApprovalFlow.steps)
            .selectinload(ApprovalFlowStep.specific_employee),
            selectinload(ApprovalFlowAssignment.designation),
        )

    def _instance_options(self):
        return (
            selectinload(ApprovalInstance.steps).selectinload(ApprovalStepExecution.resolved_approver),
            selectinload(ApprovalInstance.steps).selectinload(ApprovalStepExecution.acted_by_employee),
        )

    async def list_flows(
        self,
        workflow_type: str | None = None,
        include_inactive: bool = False,
    ) -> list[ApprovalFlow]:
        stmt = select(ApprovalFlow).options(*self._flow_options()).order_by(
            ApprovalFlow.workflow_type.asc(),
            ApprovalFlow.id.asc(),
        )
        if workflow_type is not None:
            stmt = stmt.where(ApprovalFlow.workflow_type == workflow_type)
        if not include_inactive:
            stmt = stmt.where(ApprovalFlow.is_active.is_(True))
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_flow_by_id(self, flow_id: int) -> ApprovalFlow | None:
        stmt = select(ApprovalFlow).options(*self._flow_options()).where(ApprovalFlow.id == flow_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_active_flow_for_scope(
        self,
        workflow_type: str,
        scope_type: str,
        scope_id: int | None,
    ) -> ApprovalFlow | None:
        stmt = (
            select(ApprovalFlow)
            .options(*self._flow_options())
            .where(
                ApprovalFlow.workflow_type == workflow_type,
                ApprovalFlow.scope_type == scope_type,
                ApprovalFlow.is_active.is_(True),
            )
            .order_by(ApprovalFlow.id.desc())
        )
        if scope_id is None:
            stmt = stmt.where(ApprovalFlow.scope_id.is_(None))
        else:
            stmt = stmt.where(ApprovalFlow.scope_id == scope_id)
        return (await self.session.execute(stmt)).scalars().first()

    async def create_flow(self, flow: ApprovalFlow) -> ApprovalFlow:
        self.session.add(flow)
        await self.session.flush()
        return flow

    async def delete_flow(self, flow: ApprovalFlow) -> None:
        await self.session.delete(flow)
        await self.session.flush()

    async def list_assignments(
        self,
        workflow_type: str | None = None,
    ) -> list[ApprovalFlowAssignment]:
        stmt = (
            select(ApprovalFlowAssignment)
            .options(*self._assignment_options())
            .where(ApprovalFlowAssignment.is_active.is_(True))
            .order_by(
                ApprovalFlowAssignment.workflow_type.asc(),
                ApprovalFlowAssignment.scope_type.asc(),
                ApprovalFlowAssignment.requester_role.asc(),
                ApprovalFlowAssignment.id.asc(),
            )
        )
        if workflow_type is not None:
            stmt = stmt.where(ApprovalFlowAssignment.workflow_type == workflow_type)
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_assignment_by_id(self, assignment_id: int) -> ApprovalFlowAssignment | None:
        stmt = (
            select(ApprovalFlowAssignment)
            .options(*self._assignment_options())
            .where(ApprovalFlowAssignment.id == assignment_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def find_active_assignment(
        self,
        workflow_type: str,
        scope_type: str,
        scope_id: int | None,
        requester_role: str,
        designation_id: int | None,
    ) -> ApprovalFlowAssignment | None:
        stmt = select(ApprovalFlowAssignment).where(
            ApprovalFlowAssignment.workflow_type == workflow_type,
            ApprovalFlowAssignment.scope_type == scope_type,
            ApprovalFlowAssignment.requester_role == requester_role,
            ApprovalFlowAssignment.is_active.is_(True),
        )
        if scope_id is None:
            stmt = stmt.where(ApprovalFlowAssignment.scope_id.is_(None))
        else:
            stmt = stmt.where(ApprovalFlowAssignment.scope_id == scope_id)
        if designation_id is None:
            stmt = stmt.where(ApprovalFlowAssignment.designation_id.is_(None))
        else:
            stmt = stmt.where(ApprovalFlowAssignment.designation_id == designation_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_active_assignments_for_workflow(
        self,
        workflow_type: str,
        *,
        unit_id: int | None = None,
        department_id: int | None = None,
    ) -> list[ApprovalFlowAssignment]:
        scope_clauses = [ApprovalFlowAssignment.scope_type == "ORGANIZATION"]
        if unit_id is not None:
            scope_clauses.append(
                and_(ApprovalFlowAssignment.scope_type == "UNIT", ApprovalFlowAssignment.scope_id == unit_id)
            )
        if department_id is not None:
            scope_clauses.append(
                and_(ApprovalFlowAssignment.scope_type == "DEPARTMENT", ApprovalFlowAssignment.scope_id == department_id)
            )
        stmt = (
            select(ApprovalFlowAssignment)
            .join(ApprovalFlow, ApprovalFlow.id == ApprovalFlowAssignment.flow_id)
            .where(
                ApprovalFlowAssignment.workflow_type == workflow_type,
                ApprovalFlowAssignment.is_active.is_(True),
                ApprovalFlow.is_active.is_(True),
                or_(*scope_clauses),
            )
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def create_assignment(self, assignment: ApprovalFlowAssignment) -> ApprovalFlowAssignment:
        self.session.add(assignment)
        await self.session.flush()
        return assignment

    async def delete_assignment(self, assignment: ApprovalFlowAssignment) -> None:
        await self.session.delete(assignment)
        await self.session.flush()

    async def get_instance(self, entity_type: str, entity_id: int) -> ApprovalInstance | None:
        stmt = (
            select(ApprovalInstance)
            .options(*self._instance_options())
            .where(ApprovalInstance.entity_type == entity_type, ApprovalInstance.entity_id == entity_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_instance_for_update(self, entity_type: str, entity_id: int) -> ApprovalInstance | None:
        stmt = (
            select(ApprovalInstance)
            .options(*self._instance_options())
            .where(ApprovalInstance.entity_type == entity_type, ApprovalInstance.entity_id == entity_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_instances_map(self, entity_type: str, entity_ids: list[int]) -> dict[int, ApprovalInstance]:
        if not entity_ids:
            return {}
        stmt = (
            select(ApprovalInstance)
            .options(*self._instance_options())
            .where(ApprovalInstance.entity_type == entity_type, ApprovalInstance.entity_id.in_(entity_ids))
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        return {row.entity_id: row for row in rows}

    async def create_instance(self, instance: ApprovalInstance) -> ApprovalInstance:
        self.session.add(instance)
        await self.session.flush()
        return instance

    async def get_pending_entity_ids_for_employee(
        self,
        entity_type: str,
        employee_id: int,
    ) -> list[int]:
        stmt = (
            select(ApprovalInstance.entity_id)
            .join(ApprovalStepExecution, ApprovalStepExecution.instance_id == ApprovalInstance.id)
            .where(
                ApprovalInstance.entity_type == entity_type,
                ApprovalInstance.status == "PENDING",
                ApprovalStepExecution.status == "PENDING",
                ApprovalStepExecution.resolved_approver_employee_id == employee_id,
            )
        )
        return list((await self.session.execute(stmt)).scalars().all())
