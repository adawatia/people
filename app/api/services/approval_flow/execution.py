from __future__ import annotations

from fastapi import HTTPException, status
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
from core.employee_access import get_current_employee, get_permission_scope
from db.models import (
    ApprovalInstance,
    ApprovalStepExecution,
    DepartmentApprover,
    Employee,
    LeaveApplication,
    OvertimeRecord,
    User,
    WorkArrangementRequest,
    now_ist,
)
from routers.notifications import create_notification
from schemas.approval_flows import (
    ApprovalInstanceSummary,
    PendingApprovalCounts,
)
from services.approval_flow.serialization import (
    APPROVER_LABELS,
    _department_approver_type_for_workflow,
    _employee_name,
)


class ApprovalFlowExecutionMixin:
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
            notify_employees: list[Employee] = []
            if next_step.resolved_approver_employee_id:
                target_emp = await self.employee_repo.get_by_id(next_step.resolved_approver_employee_id)
                if target_emp is not None:
                    notify_employees.append(target_emp)
            else:
                notify_employees = await self._find_role_candidates(
                    next_step.approver_type,
                    requester.unit_id,
                    requester.department_id,
                    entity_type,
                    exclude_employee_id=requester.id,
                )
            for target_emp in notify_employees:
                if target_emp.user_id and target_emp.user_id != acting_user_id:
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
            if not scope.allows(requester):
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
