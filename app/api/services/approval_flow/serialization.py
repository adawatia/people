from __future__ import annotations

from sqlalchemy import select

from db.models import (
    ApprovalFlow,
    ApprovalFlowAssignment,
    ApprovalInstance,
    Department,
    Employee,
    Unit,
)
from schemas.approval_flows import (
    ApprovalFlowAssignmentRead,
    ApprovalFlowRead,
    ApprovalFlowStepRead,
    ApprovalInstanceSummary,
    ApprovalStepExecutionRead,
)

APPROVER_LABELS = {
    "REPORTING_MANAGER": "Reporting Manager",
    "SKIP_LEVEL_MANAGER": "Skip-Level Manager",
    "SPECIFIC_EMPLOYEE": "Assigned Approver",
    "DEPARTMENT_MANAGER": "Department Manager",
    "UNIT_HR": "Unit HR",
    "ORG_HR": "Organization HR",
}


def _employee_name(emp: Employee | None) -> str | None:
    if not emp:
        return None
    return f"{emp.first_name} {emp.last_name or ''}".strip() or emp.employee_code


def _department_approver_type_for_workflow(workflow_type: str) -> str | None:
    if workflow_type in ("LEAVE", "LEAVE_CANCELLATION"):
        return "LEAVE"
    if workflow_type == "WORK_ARRANGEMENT":
        return "WORK_ARRANGEMENT"
    return None

class ApprovalFlowSerializationMixin:
    async def _scope_names(
        self,
        items: list[tuple[str, int | None]],
    ) -> tuple[dict[int, str], dict[int, str]]:
        unit_ids = {sid for stype, sid in items if stype == "UNIT" and sid}
        dept_ids = {sid for stype, sid in items if stype == "DEPARTMENT" and sid}
        units: dict[int, str] = {}
        depts: dict[int, str] = {}
        if unit_ids:
            rows = (await self.session.execute(select(Unit).where(Unit.id.in_(unit_ids)))).scalars().all()
            units = {u.id: u.name for u in rows}
        if dept_ids:
            rows = (await self.session.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all()
            depts = {d.id: d.name for d in rows}
        return units, depts

    def _serialize_steps(self, flow: ApprovalFlow) -> list[ApprovalFlowStepRead]:
        return [
            ApprovalFlowStepRead(
                id=step.id,
                step_order=step.step_order,
                approver_type=step.approver_type,  # type: ignore[arg-type]
                specific_employee_id=step.specific_employee_id,
                specific_employee_name=_employee_name(step.specific_employee),
                specific_employee_code=step.specific_employee.employee_code if step.specific_employee else None,
                label=step.label,
            )
            for step in sorted(flow.steps, key=lambda s: s.step_order)
        ]

    def _serialize_flow(
        self,
        flow: ApprovalFlow,
        units: dict[int, str],
        depts: dict[int, str],
    ) -> ApprovalFlowRead:
        scope_name = None
        if flow.scope_type == "UNIT" and flow.scope_id:
            scope_name = units.get(flow.scope_id)
        elif flow.scope_type == "DEPARTMENT" and flow.scope_id:
            scope_name = depts.get(flow.scope_id)
        elif flow.scope_type == "ORGANIZATION":
            scope_name = "Organization"

        active_assignments = [a for a in (flow.assignments or []) if a.is_active]
        return ApprovalFlowRead(
            id=flow.id,
            workflow_type=flow.workflow_type,  # type: ignore[arg-type]
            name=flow.name,
            description=flow.description,
            scope_type=flow.scope_type,  # type: ignore[arg-type]
            scope_id=flow.scope_id,
            scope_name=scope_name,
            is_active=flow.is_active,
            version=flow.version,
            assignments_count=len(active_assignments),
            created_at=flow.created_at,
            updated_at=flow.updated_at,
            steps=self._serialize_steps(flow),
        )

    def _serialize_assignment(
        self,
        assignment: ApprovalFlowAssignment,
        units: dict[int, str],
        depts: dict[int, str],
    ) -> ApprovalFlowAssignmentRead:
        scope_name = None
        if assignment.scope_type == "UNIT" and assignment.scope_id:
            scope_name = units.get(assignment.scope_id)
        elif assignment.scope_type == "DEPARTMENT" and assignment.scope_id:
            scope_name = depts.get(assignment.scope_id)
        elif assignment.scope_type == "ORGANIZATION":
            scope_name = "Organization"

        return ApprovalFlowAssignmentRead(
            id=assignment.id,
            workflow_type=assignment.workflow_type,  # type: ignore[arg-type]
            flow_id=assignment.flow_id,
            flow_name=assignment.flow.name,
            flow_version=assignment.flow.version,
            flow_steps=self._serialize_steps(assignment.flow),
            scope_type=assignment.scope_type,  # type: ignore[arg-type]
            scope_id=assignment.scope_id,
            scope_name=scope_name,
            requester_role=assignment.requester_role,  # type: ignore[arg-type]
            designation_id=assignment.designation_id,
            designation_name=assignment.designation.name if assignment.designation else None,
            is_active=assignment.is_active,
            created_at=assignment.created_at,
            updated_at=assignment.updated_at,
        )

    async def serialize_instance(
        self,
        instance: ApprovalInstance,
        caller_employee: Employee | None,
        requester: Employee | None = None,
    ) -> ApprovalInstanceSummary:
        current_step = next((s for s in instance.steps if s.status == "PENDING"), None)
        can_act = False
        if current_step is not None and caller_employee is not None and requester is not None:
            can_act = await self._is_employee_eligible_for_step(
                current_step, caller_employee, requester, workflow_type=instance.entity_type
            )
        return ApprovalInstanceSummary(
            id=instance.id,
            entity_type=instance.entity_type,
            entity_id=instance.entity_id,
            flow_name=instance.flow_name,
            current_step_order=instance.current_step_order,
            total_steps=instance.total_steps,
            status=instance.status,
            current_step_label=current_step.label if current_step else None,
            current_approver_type=current_step.approver_type if current_step else None,
            can_current_user_act=can_act,
            steps=[
                ApprovalStepExecutionRead(
                    id=step.id,
                    step_order=step.step_order,
                    approver_type=step.approver_type,
                    label=step.label,
                    status=step.status,
                    resolved_approver_employee_id=step.resolved_approver_employee_id,
                    resolved_approver_name=_employee_name(step.resolved_approver),
                    acted_by_employee_id=step.acted_by_employee_id,
                    acted_by_name=_employee_name(step.acted_by_employee),
                    acted_at=step.acted_at,
                    remarks=step.remarks,
                )
                for step in sorted(instance.steps, key=lambda x: x.step_order)
            ],
        )

    async def serialize_instances_map(
        self,
        entity_type: str,
        items: list[tuple[int, Employee | None]],
        caller_employee: Employee | None,
    ) -> dict[int, ApprovalInstanceSummary]:
        ids = [entity_id for entity_id, _ in items]
        instance_map = await self.repo.get_instances_map(entity_type, ids)
        requester_map = {entity_id: emp for entity_id, emp in items}
        summaries: dict[int, ApprovalInstanceSummary] = {}
        for entity_id, instance in instance_map.items():
            summaries[entity_id] = await self.serialize_instance(
                instance, caller_employee, requester_map.get(entity_id)
            )
        return summaries

