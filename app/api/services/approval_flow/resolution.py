from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select

from core.business_roles import (
    DEPARTMENT_MANAGER,
    EMPLOYEE,
    HR_ADMIN,
    SCOPE_ORGANIZATION,
    SCOPE_UNIT,
    resolve_business_access,
    resolve_business_role,
)
from db.models import (
    ApprovalFlow,
    ApprovalFlowAssignment,
    DepartmentApprover,
    Employee,
)
from schemas.approval_flows import (
    ApprovalFlowPreviewRequest,
    ApprovalFlowPreviewResponse,
    ApprovalPreviewStep,
)
from services.approval_flow.serialization import (
    APPROVER_LABELS,
    _department_approver_type_for_workflow,
    _employee_name,
)


class ApprovalFlowResolutionMixin:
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
        if approver_type == "DEPARTMENT_MANAGER":
            stmt = stmt.where(Employee.business_role == DEPARTMENT_MANAGER)
        elif approver_type in ("UNIT_HR", "ORG_HR"):
            stmt = stmt.where(Employee.business_role == HR_ADMIN)
        else:
            return candidates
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

