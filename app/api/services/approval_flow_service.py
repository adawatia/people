from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.audit import add_audit_event
from core.business_roles import (
    DEPARTMENT_MANAGER,
    EMPLOYEE,
    HR_ADMIN,
    SCOPE_ORGANIZATION,
    SCOPE_UNIT,
    resolve_business_access,
    resolve_business_role,
)
from core.employee_access import get_current_employee, get_permission_scope
from db.models import (
    ApprovalFlow,
    ApprovalFlowAssignment,
    ApprovalFlowStep,
    ApprovalInstance,
    ApprovalStepExecution,
    Department,
    DepartmentApprover,
    Designation,
    Employee,
    LeaveApplication,
    OvertimeRecord,
    Unit,
    User,
    WorkArrangementRequest,
    now_ist,
)
from repositories.approval_flow_repo import ApprovalFlowRepository
from repositories.employee_repo import EmployeeRepository
from routers.notifications import create_notification
from schemas.approval_flows import (
    ApprovalFlowAssignmentBulkCreate,
    ApprovalFlowAssignmentRead,
    ApprovalFlowCreate,
    ApprovalFlowPreviewRequest,
    ApprovalFlowPreviewResponse,
    ApprovalFlowRead,
    ApprovalFlowStepRead,
    ApprovalFlowUpdate,
    ApprovalInstanceSummary,
    ApprovalPreviewStep,
    ApprovalStepExecutionRead,
    PendingApprovalCounts,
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


class ApprovalFlowService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ApprovalFlowRepository(session)
        self.employee_repo = EmployeeRepository(session)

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

    async def _validate_scope_write_access(
        self,
        user: User,
        scope_type: str,
        scope_id: int | None,
    ) -> None:
        scope = await get_permission_scope(user, "workflow.manage", self.session)
        if scope.organization:
            if scope_type == "UNIT" and scope_id:
                unit = await self.session.get(Unit, scope_id)
                if not unit:
                    raise HTTPException(status_code=404, detail="Unit not found")
            elif scope_type == "DEPARTMENT" and scope_id:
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
                if f.scope_type == "ORGANIZATION"
                or (f.scope_type == "UNIT" and f.scope_id in scope.unit_ids)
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
                if a.scope_type == "ORGANIZATION"
                or (a.scope_type == "UNIT" and a.scope_id in scope.unit_ids)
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

    async def resolve_assignment_for_employee(
        self,
        workflow_type: str,
        unit_id: int | None,
        department_id: int | None,
        requester_role: str = "ANY",
        designation_id: int | None = None,
    ) -> tuple[ApprovalFlow | None, ApprovalFlowAssignment | None]:
        assignments = await self.repo.list_active_assignments_for_workflow(
            workflow_type,
            unit_id=unit_id,
            department_id=department_id,
        )
        candidates: list[tuple[int, ApprovalFlowAssignment]] = []
        for assignment in assignments:
            if assignment.scope_type == "DEPARTMENT" and assignment.scope_id != department_id:
                continue
            if assignment.scope_type == "UNIT" and assignment.scope_id != unit_id:
                continue
            if assignment.requester_role != "ANY" and assignment.requester_role != requester_role:
                continue
            if assignment.designation_id is not None and assignment.designation_id != designation_id:
                continue

            scope_score = {"DEPARTMENT": 300, "UNIT": 200, "ORGANIZATION": 100}.get(assignment.scope_type, 0)
            role_score = 20 if assignment.requester_role != "ANY" else 0
            desig_score = 10 if assignment.designation_id is not None else 0
            candidates.append((scope_score + role_score + desig_score, assignment))

        if candidates:
            candidates.sort(key=lambda pair: (pair[0], pair[1].id), reverse=True)
            winning_assignment = candidates[0][1]
            winning_flow = await self.repo.get_flow_by_id(winning_assignment.flow_id)
            if winning_flow and winning_flow.is_active:
                return winning_flow, winning_assignment
        return None, None

    async def _find_role_candidates(
        self,
        approver_type: str,
        workflow_type: str,
        unit_id: int | None,
        department_id: int | None,
        exclude_employee_id: int | None,
    ) -> list[Employee]:
        candidates: list[Employee] = []
        seen_ids: set[int] = set()

        if approver_type == "DEPARTMENT_MANAGER" and department_id is not None:
            dept_app_type = _department_approver_type_for_workflow(workflow_type)
            if dept_app_type:
                stmt_da = (
                    select(Employee)
                    .join(DepartmentApprover, DepartmentApprover.user_id == Employee.user_id)
                    .where(
                        DepartmentApprover.department_id == department_id,
                        DepartmentApprover.approver_type == dept_app_type,
                        Employee.status == "ACTIVE",
                    )
                )
                if exclude_employee_id is not None:
                    stmt_da = stmt_da.where(Employee.id != exclude_employee_id)
                for emp in (await self.session.execute(stmt_da)).scalars().all():
                    if emp.id not in seen_ids:
                        candidates.append(emp)
                        seen_ids.add(emp.id)

        stmt = select(Employee).where(Employee.status == "ACTIVE")
        if exclude_employee_id is not None:
            stmt = stmt.where(Employee.id != exclude_employee_id)
        rows = (await self.session.execute(stmt)).scalars().all()
        for candidate in rows:
            if candidate.id in seen_ids:
                continue
            access = resolve_business_access(candidate)
            role, scope_type, scope_id = access.business_role, access.scope_type, access.scope_id
            if approver_type == "DEPARTMENT_MANAGER":
                if role == DEPARTMENT_MANAGER and department_id is not None and (scope_id or candidate.department_id) == department_id:
                    candidates.append(candidate)
                    seen_ids.add(candidate.id)
            elif approver_type == "UNIT_HR":
                if role == HR_ADMIN and (
                    scope_type == SCOPE_ORGANIZATION
                    or (scope_type == SCOPE_UNIT and unit_id is not None and (scope_id or candidate.unit_id) == unit_id)
                ):
                    candidates.append(candidate)
                    seen_ids.add(candidate.id)
            elif approver_type == "ORG_HR":
                if role == HR_ADMIN and scope_type == SCOPE_ORGANIZATION:
                    candidates.append(candidate)
                    seen_ids.add(candidate.id)
        return candidates

    async def _resolve_step_candidate(
        self,
        approver_type: str,
        workflow_type: str,
        specific_employee_id: int | None,
        requester: Employee | None,
        unit_id: int | None,
        department_id: int | None,
    ) -> tuple[bool, Employee | None, str | None]:
        requester_id = requester.id if requester else None
        if approver_type == "REPORTING_MANAGER":
            if requester is None or requester.reporting_manager_id is None:
                return False, None, "No reporting manager assigned"
            if requester.reporting_manager_id == requester_id:
                return False, None, "Self-approval skipped"
            mgr = await self.employee_repo.get_by_id(requester.reporting_manager_id)
            if mgr is None or mgr.status != "ACTIVE":
                return False, None, "Reporting manager is inactive"
            return True, mgr, None

        if approver_type == "SKIP_LEVEL_MANAGER":
            if requester is None or requester.reporting_manager_id is None:
                return False, None, "No reporting manager for skip-level resolution"
            mgr = await self.employee_repo.get_by_id(requester.reporting_manager_id)
            if mgr is None or mgr.reporting_manager_id is None:
                return False, None, "No skip-level manager assigned"
            if mgr.reporting_manager_id == requester_id:
                return False, None, "Self-approval skipped"
            skip_mgr = await self.employee_repo.get_by_id(mgr.reporting_manager_id)
            if skip_mgr is None or skip_mgr.status != "ACTIVE":
                return False, None, "Skip-level manager is inactive"
            return True, skip_mgr, None

        if approver_type == "SPECIFIC_EMPLOYEE":
            if not specific_employee_id or specific_employee_id == requester_id:
                return False, None, "Self-approval skipped"
            emp = await self.employee_repo.get_by_id(specific_employee_id)
            if emp is None or emp.status != "ACTIVE":
                return False, None, "Assigned approver is inactive"
            return True, emp, None

        candidates = await self._find_role_candidates(
            approver_type, workflow_type, unit_id, department_id, requester_id
        )
        if not candidates:
            return False, None, f"No eligible {APPROVER_LABELS.get(approver_type, approver_type)}"
        return True, candidates[0], None

    async def preview_flow(self, data: ApprovalFlowPreviewRequest) -> ApprovalFlowPreviewResponse:
        requester: Employee | None = None
        unit_id = data.unit_id
        department_id = data.department_id
        requester_role: str = data.requester_role
        designation_id = data.designation_id
        if data.employee_id is not None:
            requester = await self.employee_repo.get_by_id(data.employee_id)
            if requester is None:
                raise HTTPException(status_code=404, detail="Employee not found")
            unit_id = requester.unit_id
            department_id = requester.department_id
            requester_role = resolve_business_role(requester) or EMPLOYEE
            designation_id = requester.designation_id

        flow, assignment = await self.resolve_assignment_for_employee(
            data.workflow_type,
            unit_id,
            department_id,
            requester_role=requester_role,
            designation_id=designation_id,
        )
        if flow is None:
            return ApprovalFlowPreviewResponse(
                flow_id=None,
                flow_name="Built-in scoped approval",
                scope_type="BUILTIN_DEFAULT",
                matched_rule_summary="No custom assignment matched — uses built-in scoped manager/HR approval",
                steps=[
                    ApprovalPreviewStep(
                        step_order=1,
                        approver_type="DEPARTMENT_MANAGER",
                        label="Department Manager or HR",
                        status="WILL_RUN",
                        reason="Default single-step scoped approval",
                    )
                ],
            )

        matched_summary = None
        if assignment is not None:
            units, depts = await self._scope_names([(assignment.scope_type, assignment.scope_id)])
            scope_label = (
                units.get(assignment.scope_id or 0)
                if assignment.scope_type == "UNIT"
                else depts.get(assignment.scope_id or 0)
                if assignment.scope_type == "DEPARTMENT"
                else "Organization"
            )
            matched_summary = f"{scope_label or assignment.scope_type} · Role: {assignment.requester_role}"

        preview_steps: list[ApprovalPreviewStep] = []
        any_running = False
        for step in sorted(flow.steps, key=lambda s: s.step_order):
            eligible, resolved_emp, skip_reason = await self._resolve_step_candidate(
                step.approver_type,
                data.workflow_type,
                step.specific_employee_id,
                requester,
                unit_id,
                department_id,
            )
            if eligible:
                any_running = True
            preview_steps.append(
                ApprovalPreviewStep(
                    step_order=step.step_order,
                    approver_type=step.approver_type,  # type: ignore[arg-type]
                    label=step.label,
                    resolved_employee_id=resolved_emp.id if resolved_emp else None,
                    resolved_employee_name=_employee_name(resolved_emp),
                    resolved_employee_code=resolved_emp.employee_code if resolved_emp else None,
                    status="WILL_RUN" if eligible else "AUTO_SKIP",
                    reason=skip_reason,
                )
            )
        if not any_running:
            _, fallback_emp, _ = await self._resolve_step_candidate(
                "UNIT_HR", data.workflow_type, None, requester, unit_id, department_id
            )
            preview_steps.append(
                ApprovalPreviewStep(
                    step_order=len(preview_steps) + 1,
                    approver_type="UNIT_HR",
                    label="HR Escalation Fallback",
                    resolved_employee_id=fallback_emp.id if fallback_emp else None,
                    resolved_employee_name=_employee_name(fallback_emp),
                    resolved_employee_code=fallback_emp.employee_code if fallback_emp else None,
                    status="FALLBACK_HR",
                    reason="All configured steps were skipped; escalated to HR.",
                )
            )

        return ApprovalFlowPreviewResponse(
            flow_id=flow.id,
            flow_name=flow.name,
            scope_type=assignment.scope_type if assignment else flow.scope_type,  # type: ignore[arg-type]
            matched_rule_summary=matched_summary,
            steps=preview_steps,
        )

    async def create_instance_if_configured(
        self,
        entity_type: str,
        entity_id: int,
        requester: Employee,
    ) -> ApprovalInstance | None:
        requester_role = resolve_business_role(requester) or EMPLOYEE
        flow, _ = await self.resolve_assignment_for_employee(
            entity_type,
            requester.unit_id,
            requester.department_id,
            requester_role=requester_role,
            designation_id=requester.designation_id,
        )
        if flow is None:
            return None

        existing = await self.repo.get_instance(entity_type, entity_id)
        if existing is not None:
            await self.session.delete(existing)
            await self.session.flush()

        executions: list[ApprovalStepExecution] = []
        first_active_order: int | None = None
        for step in sorted(flow.steps, key=lambda s: s.step_order):
            eligible, resolved_emp, skip_reason = await self._resolve_step_candidate(
                step.approver_type,
                entity_type,
                step.specific_employee_id,
                requester,
                requester.unit_id,
                requester.department_id,
            )
            resolved_id = (
                resolved_emp.id
                if eligible
                and resolved_emp
                and step.approver_type in ("REPORTING_MANAGER", "SKIP_LEVEL_MANAGER", "SPECIFIC_EMPLOYEE")
                else None
            )
            if not eligible:
                step_status = "SKIPPED"
            elif first_active_order is None:
                step_status = "PENDING"
                first_active_order = step.step_order
            else:
                step_status = "WAITING"

            executions.append(
                ApprovalStepExecution(
                    step_order=step.step_order,
                    approver_type=step.approver_type,
                    specific_employee_id=step.specific_employee_id,
                    resolved_approver_employee_id=resolved_id,
                    label=step.label or APPROVER_LABELS.get(step.approver_type),
                    status=step_status,
                    remarks=skip_reason if not eligible else None,
                )
            )

        if first_active_order is None:
            fallback_order = len(executions) + 1
            first_active_order = fallback_order
            executions.append(
                ApprovalStepExecution(
                    step_order=fallback_order,
                    approver_type="UNIT_HR",
                    label="HR Escalation Fallback",
                    status="PENDING",
                )
            )

        instance = ApprovalInstance(
            entity_type=entity_type,
            entity_id=entity_id,
            flow_id=flow.id,
            flow_name=flow.name,
            current_step_order=first_active_order,
            total_steps=len(executions),
            status="PENDING",
            steps=executions,
        )
        await self.repo.create_instance(instance)
        return instance

    async def ensure_instance_if_configured(
        self,
        entity_type: str,
        entity_id: int,
        requester: Employee,
    ) -> ApprovalInstance | None:
        existing = await self.repo.get_instance(entity_type, entity_id)
        if existing is not None:
            return existing
        return await self.create_instance_if_configured(entity_type, entity_id, requester)

    async def _is_employee_eligible_for_step(
        self,
        step: ApprovalStepExecution,
        acting_employee: Employee,
        requester: Employee,
        workflow_type: str | None = None,
    ) -> bool:
        if acting_employee.id == requester.id:
            return False
        if step.approver_type in ("REPORTING_MANAGER", "SKIP_LEVEL_MANAGER", "SPECIFIC_EMPLOYEE"):
            return step.resolved_approver_employee_id == acting_employee.id

        access = resolve_business_access(acting_employee)
        role, scope_type, scope_id = access.business_role, access.scope_type, access.scope_id
        if step.approver_type == "DEPARTMENT_MANAGER":
            if (
                role == DEPARTMENT_MANAGER
                and requester.department_id is not None
                and (scope_id or acting_employee.department_id) == requester.department_id
            ):
                return True
            if requester.department_id is not None and acting_employee.user_id is not None and workflow_type:
                dept_app_type = _department_approver_type_for_workflow(workflow_type)
                if dept_app_type:
                    has_da = await self.session.scalar(
                        select(DepartmentApprover.id).where(
                            DepartmentApprover.department_id == requester.department_id,
                            DepartmentApprover.user_id == acting_employee.user_id,
                            DepartmentApprover.approver_type == dept_app_type,
                        )
                    )
                    if has_da is not None:
                        return True
            return False
        if step.approver_type == "UNIT_HR":
            return role == HR_ADMIN and (
                scope_type == SCOPE_ORGANIZATION
                or (
                    scope_type == SCOPE_UNIT
                    and requester.unit_id is not None
                    and (scope_id or acting_employee.unit_id) == requester.unit_id
                )
            )
        if step.approver_type == "ORG_HR":
            return role == HR_ADMIN and scope_type == SCOPE_ORGANIZATION
        return False

    async def is_user_eligible_for_pending_step(
        self,
        entity_type: str,
        entity_id: int,
        user: User,
        requester: Employee,
    ) -> bool | None:
        instance = await self.repo.get_instance(entity_type, entity_id)
        if instance is None or instance.status != "PENDING":
            return None
        current_step = next((s for s in instance.steps if s.status == "PENDING"), None)
        if current_step is None:
            return None
        acting_emp = await get_current_employee(user, self.session)
        return await self._is_employee_eligible_for_step(
            current_step, acting_emp, requester, workflow_type=entity_type
        )

    async def act_on_instance(
        self,
        entity_type: str,
        entity_id: int,
        acting_user_id: int,
        requester: Employee,
        approve: bool,
        remarks: str | None = None,
    ) -> tuple[bool, ApprovalInstance | None]:
        instance = await self.repo.get_instance_for_update(entity_type, entity_id)
        if instance is None:
            return True, None
        if instance.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Approval flow is no longer pending")

        current_step = next((s for s in sorted(instance.steps, key=lambda x: x.step_order) if s.status == "PENDING"), None)
        if current_step is None:
            return True, instance

        acting_emp = await self.session.scalar(select(Employee).where(Employee.user_id == acting_user_id))
        if acting_emp is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Workforce employee profile required")

        if not await self._is_employee_eligible_for_step(
            current_step, acting_emp, requester, workflow_type=entity_type
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This request is awaiting step {current_step.step_order} ({current_step.label or current_step.approver_type}).",
            )

        now = now_ist()
        current_step.acted_by_employee_id = acting_emp.id
        current_step.acted_at = now
        current_step.remarks = remarks

        if not approve:
            current_step.status = "REJECTED"
            for step in instance.steps:
                if step.status == "WAITING":
                    step.status = "SKIPPED"
            instance.status = "REJECTED"
            instance.current_step_order = None
            instance.completed_at = now
            return True, instance

        current_step.status = "APPROVED"
        next_step = next(
            (s for s in sorted(instance.steps, key=lambda x: x.step_order) if s.status == "WAITING"),
            None,
        )
        if next_step is not None:
            next_step.status = "PENDING"
            instance.current_step_order = next_step.step_order
            if next_step.resolved_approver_employee_id:
                target_emp = await self.employee_repo.get_by_id(next_step.resolved_approver_employee_id)
                if target_emp and target_emp.user_id:
                    await create_notification(
                        self.session,
                        user_id=target_emp.user_id,
                        title="Approval step ready for your review",
                        message=f"{_employee_name(requester)} has a request awaiting step {next_step.step_order} ({next_step.label or next_step.approver_type}).",
                        notification_type=f"{entity_type.lower()}_step_pending",
                        reference_id=entity_id,
                        link="/approvals",
                    )
            return False, instance

        instance.status = "APPROVED"
        instance.current_step_order = None
        instance.completed_at = now
        return True, instance

    async def cancel_instance(self, entity_type: str, entity_id: int) -> None:
        instance = await self.repo.get_instance_for_update(entity_type, entity_id)
        if instance is None or instance.status != "PENDING":
            return
        instance.status = "CANCELLED"
        instance.current_step_order = None
        instance.completed_at = now_ist()
        for step in instance.steps:
            if step.status in ("PENDING", "WAITING"):
                step.status = "SKIPPED"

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

    async def get_instance_for_viewer(
        self,
        entity_type: str,
        entity_id: int,
        user: User,
    ) -> ApprovalInstanceSummary:
        caller = await get_current_employee(user, self.session)
        requester: Employee | None = None
        if entity_type in ("LEAVE", "LEAVE_CANCELLATION"):
            row = await self.session.get(LeaveApplication, entity_id)
            requester = await self.employee_repo.get_by_id(row.employee_id) if row else None
        elif entity_type == "WORK_ARRANGEMENT":
            row = await self.session.get(WorkArrangementRequest, entity_id)
            requester = await self.employee_repo.get_by_id(row.employee_id) if row else None
        elif entity_type == "OVERTIME":
            row = await self.session.get(OvertimeRecord, entity_id)
            requester = await self.employee_repo.get_by_id(row.employee_id) if row else None

        if requester is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")

        instance = await self.repo.get_instance(entity_type, entity_id)
        if instance is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No custom approval trail for this request")

        is_self = requester.id == caller.id
        is_step_actor = any(
            caller.id in (step.resolved_approver_employee_id, step.acted_by_employee_id)
            for step in instance.steps
        )
        can_act_now = await self.is_user_eligible_for_pending_step(entity_type, entity_id, user, requester)
        if not (is_self or is_step_actor or can_act_now):
            scope = await get_permission_scope(user, "workflow.manage", self.session)
            if not scope.organization and requester.unit_id not in scope.unit_ids:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this approval trail")
        return await self.serialize_instance(instance, caller, requester)

    async def get_my_pending_counts(self, user: User) -> PendingApprovalCounts:
        caller = await get_current_employee(user, self.session)
        leave_ids = set(await self.repo.get_pending_entity_ids_for_employee("LEAVE", caller.id))
        leave_ids.update(await self.repo.get_pending_entity_ids_for_employee("LEAVE_CANCELLATION", caller.id))
        work_ids = set(await self.repo.get_pending_entity_ids_for_employee("WORK_ARRANGEMENT", caller.id))
        ot_ids = set(await self.repo.get_pending_entity_ids_for_employee("OVERTIME", caller.id))
        return PendingApprovalCounts(
            total=len(leave_ids) + len(work_ids) + len(ot_ids),
            leave=len(leave_ids),
            work_arrangement=len(work_ids),
            overtime=len(ot_ids),
        )
