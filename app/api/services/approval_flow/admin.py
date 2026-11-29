from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select

from core.audit import add_audit_event
from core.employee_access import get_permission_scope
from db.models import (
    ApprovalFlow,
    ApprovalFlowAssignment,
    ApprovalFlowStep,
    Department,
    Designation,
    Employee,
    Unit,
    User,
)
from schemas.approval_flows import (
    ApprovalFlowAssignmentBulkCreate,
    ApprovalFlowAssignmentRead,
    ApprovalFlowCreate,
    ApprovalFlowRead,
    ApprovalFlowUpdate,
)
from services.approval_flow.serialization import APPROVER_LABELS


class ApprovalFlowAdminMixin:
    async def _validate_scope_write_access(
        self,
        user: User,
        scope_type: str,
        scope_id: int | None,
    ) -> None:
        scope = await get_permission_scope(user, "workflow.manage", self.session)
        if scope.organization:
            if scope_type == "UNIT":
                if not scope_id:
                    raise HTTPException(status_code=400, detail="Unit scope requires a unit id")
                unit = await self.session.get(Unit, scope_id)
                if not unit:
                    raise HTTPException(status_code=404, detail="Unit not found")
            elif scope_type == "DEPARTMENT":
                if not scope_id:
                    raise HTTPException(status_code=400, detail="Department scope requires a department id")
                dept = await self.session.get(Department, scope_id)
                if not dept:
                    raise HTTPException(status_code=404, detail="Department not found")
            return

        if scope_type == "ORGANIZATION":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only organization-scoped HR can manage organization-wide approval flows.",
            )
        if scope_type == "UNIT":
            if scope_id not in scope.unit_ids:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this unit.")
            unit = await self.session.get(Unit, scope_id)
            if not unit:
                raise HTTPException(status_code=404, detail="Unit not found")
            return
        if scope_type == "DEPARTMENT":
            dept = await self.session.get(Department, scope_id)
            if not dept:
                raise HTTPException(status_code=404, detail="Department not found")
            if dept.unit_id not in scope.unit_ids and dept.id not in scope.department_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to this department.",
                )

    async def _validate_step_employees(self, steps_in) -> None:
        emp_ids = {s.specific_employee_id for s in steps_in if s.specific_employee_id is not None}
        if not emp_ids:
            return
        rows = (await self.session.execute(select(Employee).where(Employee.id.in_(emp_ids)))).scalars().all()
        found = {e.id: e for e in rows}
        for eid in emp_ids:
            emp = found.get(eid)
            if emp is None or emp.status != "ACTIVE":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Selected approver employee #{eid} was not found or is inactive.",
                )

    async def list_flows(
        self,
        user: User,
        workflow_type: str | None = None,
    ) -> list[ApprovalFlowRead]:
        scope = await get_permission_scope(user, "workflow.manage", self.session)
        flows = await self.repo.list_flows(workflow_type=workflow_type, include_inactive=False)
        if not scope.organization:
            if not (scope.unit_ids or scope.department_ids):
                return []
            dept_ids_in_units: set[int] = set()
            if scope.unit_ids:
                dept_rows = (
                    await self.session.execute(select(Department.id).where(Department.unit_id.in_(scope.unit_ids)))
                ).scalars().all()
                dept_ids_in_units = set(dept_rows)
            allowed_depts = scope.department_ids | dept_ids_in_units
            flows = [
                f
                for f in flows
                if (f.scope_type == "UNIT" and f.scope_id in scope.unit_ids)
                or (f.scope_type == "DEPARTMENT" and f.scope_id in allowed_depts)
            ]
        units, depts = await self._scope_names([(f.scope_type, f.scope_id) for f in flows])
        return [self._serialize_flow(flow, units, depts) for flow in flows]

    async def create_flow(self, user: User, data: ApprovalFlowCreate) -> ApprovalFlowRead:
        if not data.template_only:
            await self._validate_scope_write_access(user, data.scope_type, data.scope_id)
        await self._validate_step_employees(data.steps)

        if not data.template_only:
            existing_assignment = await self.repo.find_active_assignment(
                data.workflow_type,
                data.scope_type,
                data.scope_id,
                data.requester_role,
                data.designation_id,
            )
            if existing_assignment:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An active approval flow already exists for this workflow, scope, and role. Update it instead.",
                )

        flow = ApprovalFlow(
            workflow_type=data.workflow_type,
            name=data.name,
            description=data.description,
            scope_type=data.scope_type,
            scope_id=data.scope_id,
            is_active=True,
            version=1,
            created_by_user_id=user.id,
        )
        flow.steps = [
            ApprovalFlowStep(
                step_order=idx,
                approver_type=step.approver_type,
                specific_employee_id=step.specific_employee_id,
                label=step.label or APPROVER_LABELS.get(step.approver_type),
            )
            for idx, step in enumerate(data.steps, start=1)
        ]
        await self.repo.create_flow(flow)

        if not data.template_only:
            await self.repo.create_assignment(
                ApprovalFlowAssignment(
                    workflow_type=data.workflow_type,
                    flow_id=flow.id,
                    scope_type=data.scope_type,
                    scope_id=data.scope_id,
                    requester_role=data.requester_role,
                    designation_id=data.designation_id,
                    is_active=True,
                    created_by_user_id=user.id,
                )
            )

        add_audit_event(
            self.session,
            actor=user,
            action="APPROVAL_FLOW_CREATED",
            entity_type="approval_flow",
            entity_id=str(flow.id),
            filters={
                "workflow_type": data.workflow_type,
                "scope_type": data.scope_type,
                "scope_id": data.scope_id,
                "template_only": data.template_only,
            },
        )
        await self.session.commit()
        refreshed = await self.repo.get_flow_by_id(flow.id)
        assert refreshed is not None
        units, depts = await self._scope_names([(refreshed.scope_type, refreshed.scope_id)])
        return self._serialize_flow(refreshed, units, depts)

    async def update_flow(self, user: User, flow_id: int, data: ApprovalFlowUpdate) -> ApprovalFlowRead:
        flow = await self.repo.get_flow_by_id(flow_id)
        if not flow:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval flow not found")
        await self._validate_scope_write_access(user, flow.scope_type, flow.scope_id)
        await self._validate_step_employees(data.steps)

        flow.name = data.name
        flow.description = data.description
        flow.is_active = data.is_active
        flow.version += 1
        flow.steps.clear()
        await self.session.flush()
        for idx, step in enumerate(data.steps, start=1):
            flow.steps.append(
                ApprovalFlowStep(
                    step_order=idx,
                    approver_type=step.approver_type,
                    specific_employee_id=step.specific_employee_id,
                    label=step.label or APPROVER_LABELS.get(step.approver_type),
                )
            )
        add_audit_event(
            self.session,
            actor=user,
            action="APPROVAL_FLOW_UPDATED",
            entity_type="approval_flow",
            entity_id=str(flow.id),
            filters={"workflow_type": flow.workflow_type, "version": flow.version},
        )
        await self.session.commit()
        refreshed = await self.repo.get_flow_by_id(flow.id)
        assert refreshed is not None
        units, depts = await self._scope_names([(refreshed.scope_type, refreshed.scope_id)])
        return self._serialize_flow(refreshed, units, depts)

    async def delete_flow(self, user: User, flow_id: int) -> None:
        flow = await self.repo.get_flow_by_id(flow_id)
        if not flow:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval flow not found")
        await self._validate_scope_write_access(user, flow.scope_type, flow.scope_id)
        add_audit_event(
            self.session,
            actor=user,
            action="APPROVAL_FLOW_DELETED",
            entity_type="approval_flow",
            entity_id=str(flow.id),
            filters={"workflow_type": flow.workflow_type, "scope_type": flow.scope_type, "scope_id": flow.scope_id},
        )
        await self.repo.delete_flow(flow)
        await self.session.commit()

    async def list_assignments(
        self,
        user: User,
        workflow_type: str | None = None,
    ) -> list[ApprovalFlowAssignmentRead]:
        scope = await get_permission_scope(user, "workflow.manage", self.session)
        assignments = await self.repo.list_assignments(workflow_type=workflow_type)
        if not scope.organization:
            if not (scope.unit_ids or scope.department_ids):
                return []
            dept_ids_in_units: set[int] = set()
            if scope.unit_ids:
                dept_rows = (
                    await self.session.execute(select(Department.id).where(Department.unit_id.in_(scope.unit_ids)))
                ).scalars().all()
                dept_ids_in_units = set(dept_rows)
            allowed_depts = scope.department_ids | dept_ids_in_units
            assignments = [
                a
                for a in assignments
                if (a.scope_type == "UNIT" and a.scope_id in scope.unit_ids)
                or (a.scope_type == "DEPARTMENT" and a.scope_id in allowed_depts)
            ]
        units, depts = await self._scope_names([(a.scope_type, a.scope_id) for a in assignments])
        return [self._serialize_assignment(a, units, depts) for a in assignments]

    async def assign_flow(
        self,
        user: User,
        data: ApprovalFlowAssignmentBulkCreate,
    ) -> list[ApprovalFlowAssignmentRead]:
        flow = await self.repo.get_flow_by_id(data.flow_id)
        if not flow or not flow.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval flow template not found")
        if flow.workflow_type != data.workflow_type:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected flow template belongs to a different workflow type.",
            )
        if data.designation_id is not None:
            desig = await self.session.get(Designation, data.designation_id)
            if not desig:
                raise HTTPException(status_code=404, detail="Designation not found")

        target_ids: list[int | None] = [None] if data.scope_type == "ORGANIZATION" else list(dict.fromkeys(data.scope_ids))
        created_ids: list[int] = []
        for scope_id in target_ids:
            await self._validate_scope_write_access(user, data.scope_type, scope_id)
            existing = await self.repo.find_active_assignment(
                data.workflow_type,
                data.scope_type,
                scope_id,
                data.requester_role,
                data.designation_id,
            )
            if existing:
                existing.flow_id = flow.id
                created_ids.append(existing.id)
            else:
                assignment = ApprovalFlowAssignment(
                    workflow_type=data.workflow_type,
                    flow_id=flow.id,
                    scope_type=data.scope_type,
                    scope_id=scope_id,
                    requester_role=data.requester_role,
                    designation_id=data.designation_id,
                    is_active=True,
                    created_by_user_id=user.id,
                )
                await self.repo.create_assignment(assignment)
                created_ids.append(assignment.id)

        add_audit_event(
            self.session,
            actor=user,
            action="APPROVAL_FLOW_ASSIGNED",
            entity_type="approval_flow_assignment",
            entity_id=",".join(str(i) for i in created_ids),
            filters={
                "workflow_type": data.workflow_type,
                "flow_id": flow.id,
                "scope_type": data.scope_type,
                "scope_ids": target_ids,
                "requester_role": data.requester_role,
                "designation_id": data.designation_id,
            },
        )
        await self.session.commit()
        results: list[ApprovalFlowAssignment] = []
        for aid in created_ids:
            loaded = await self.repo.get_assignment_by_id(aid)
            if loaded is not None:
                results.append(loaded)
        units, depts = await self._scope_names([(a.scope_type, a.scope_id) for a in results])
        return [self._serialize_assignment(a, units, depts) for a in results]

    async def delete_assignment(self, user: User, assignment_id: int) -> None:
        assignment = await self.repo.get_assignment_by_id(assignment_id)
        if not assignment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval assignment not found")
        await self._validate_scope_write_access(user, assignment.scope_type, assignment.scope_id)
        add_audit_event(
            self.session,
            actor=user,
            action="APPROVAL_FLOW_ASSIGNMENT_DELETED",
            entity_type="approval_flow_assignment",
            entity_id=str(assignment.id),
            filters={
                "workflow_type": assignment.workflow_type,
                "scope_type": assignment.scope_type,
                "scope_id": assignment.scope_id,
                "requester_role": assignment.requester_role,
            },
        )
        await self.repo.delete_assignment(assignment)
        await self.session.commit()

