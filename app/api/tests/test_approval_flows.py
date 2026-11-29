from __future__ import annotations

import asyncio
import selectors
import sys
import uuid
from datetime import date, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from core.database import async_session_maker
from db.models import (
    AttendanceRecord,
    Department,
    DepartmentApprover,
    Designation,
    Employee,
    LeaveAllocation,
    LeaveBalance,
    LeavePeriod,
    LeaveType,
    Organization,
    OvertimeRecord,
    Unit,
    User,
)
from schemas.approval_flows import (
    ApprovalFlowAssignmentBulkCreate,
    ApprovalFlowCreate,
    ApprovalFlowPreviewRequest,
    ApprovalFlowStepIn,
    ApprovalFlowUpdate,
)
from schemas.leaves import LeaveApplicationCreate
from schemas.overtime import OvertimeApprovalCreate
from schemas.work_arrangements import WorkArrangementCreate
from services.approval_flow_service import ApprovalFlowService
from services.leave_service import LeaveService
from services.overtime_service import OvertimeService
from services.work_arrangement_service import WorkArrangementService


def run_async(coro):
    if sys.platform == "win32":
        return asyncio.run(
            coro,
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    return asyncio.run(coro)


async def _seed_flow_org(session, suffix: str):
    org = await session.scalar(select(Organization).order_by(Organization.id.asc()))
    if org is None:
        org = Organization(name=f"Flow Org {suffix}", short_name=f"FO_{suffix}")
        session.add(org)
        await session.flush()

    unit = Unit(organization_id=org.id, name=f"Flow Unit {suffix}", code=f"FU_{suffix}")
    session.add(unit)
    await session.flush()

    dept = Department(unit_id=unit.id, name=f"Flow Dept {suffix}", code=f"FD_{suffix}")
    session.add(dept)
    await session.flush()

    desig = Designation(name=f"Flow Desig {suffix}", code=f"FDes_{suffix}")
    session.add(desig)
    await session.flush()

    async def make_emp(tag: str, *, business_role: str | None = None, access_scope: str = "SELF", scope_id: int | None = None, manager_id: int | None = None):
        user = User(
            username=f"{tag}_{suffix}",
            email=f"{tag}_{suffix}@example.com",
            hashed_password="fake",
            first_name=tag.title(),
            last_name="User",
        )
        session.add(user)
        await session.flush()
        emp = Employee(
            first_name=tag.title(),
            last_name="Emp",
            employee_code=f"EMP_{tag}_{suffix}",
            official_email=f"{tag}_{suffix}@example.com",
            unit_id=unit.id,
            department_id=dept.id,
            designation_id=desig.id,
            user_id=user.id,
            reporting_manager_id=manager_id,
            business_role=business_role,
            access_scope=access_scope,
            access_scope_id=scope_id,
            role=business_role or "EMPLOYEE",
            status="ACTIVE",
        )
        session.add(emp)
        await session.flush()
        return user, emp

    hr_user, hr_emp = await make_emp("hr", business_role="HR_ADMIN", access_scope="UNIT", scope_id=unit.id)
    org_hr_user, org_hr_emp = await make_emp("orghr", business_role="HR_ADMIN", access_scope="ORGANIZATION")
    dm_user, dm_emp = await make_emp("dm", business_role="DEPARTMENT_MANAGER", access_scope="DEPARTMENT", scope_id=dept.id)
    rm_user, rm_emp = await make_emp("rm")  # plain employee acting as reporting manager
    emp_user, emp = await make_emp("req", manager_id=rm_emp.id)
    lonely_user, lonely_emp = await make_emp("lonely")  # no reporting manager

    period = LeavePeriod(
        name=f"Period {suffix}",
        from_date=date(2026, 1, 1),
        to_date=date(2026, 12, 31),
        is_active=True,
    )
    session.add(period)
    await session.flush()

    leave_type = LeaveType(
        name=f"Casual {suffix}",
        code=f"CL_{suffix}",
        is_paid=True,
        annual_allocation=12,
        include_holidays=True,
    )
    session.add(leave_type)
    await session.flush()

    for target in (emp, lonely_emp):
        session.add(
            LeaveAllocation(
                employee_id=target.id,
                leave_type_id=leave_type.id,
                leave_period_id=period.id,
                new_leaves_allocated=12,
                carry_forwarded_leaves=0,
                total_leaves_allocated=12,
            )
        )
        session.add(
            LeaveBalance(
                employee_id=target.id,
                leave_type_id=leave_type.id,
                year=2026,
                allocated=12,
                used=0,
                pending=0,
            )
        )
    await session.commit()
    return {
        "org": org,
        "unit": unit,
        "dept": dept,
        "hr_user": hr_user,
        "hr_emp": hr_emp,
        "org_hr_user": org_hr_user,
        "org_hr_emp": org_hr_emp,
        "dm_user": dm_user,
        "dm_emp": dm_emp,
        "rm_user": rm_user,
        "rm_emp": rm_emp,
        "emp_user": emp_user,
        "emp": emp,
        "lonely_user": lonely_user,
        "lonely_emp": lonely_emp,
        "leave_type": leave_type,
    }


def test_multi_step_leave_flow_execution_and_snapshot_isolation():
    async def scenario():
        suffix = uuid.uuid4().hex[:6]
        async with async_session_maker() as session:
            env = await _seed_flow_org(session, suffix)
            flow_svc = ApprovalFlowService(session)
            leave_svc = LeaveService(session)

            # Create 3-step flow: Reporting Manager -> Department Manager -> Unit HR
            flow = await flow_svc.create_flow(
                env["org_hr_user"],
                ApprovalFlowCreate(
                    workflow_type="LEAVE",
                    name="3-Step Leave Chain",
                    scope_type="UNIT",
                    scope_id=env["unit"].id,
                    steps=[
                        ApprovalFlowStepIn(approver_type="REPORTING_MANAGER", label="Lead Review"),
                        ApprovalFlowStepIn(approver_type="DEPARTMENT_MANAGER", label="Dept Sign-off"),
                        ApprovalFlowStepIn(approver_type="UNIT_HR", label="HR Final"),
                    ],
                ),
            )
            assert len(flow.steps) == 3

            # Preview for employee with reporting manager
            preview = await flow_svc.preview_flow(
                ApprovalFlowPreviewRequest(workflow_type="LEAVE", employee_id=env["emp"].id)
            )
            assert [s.status for s in preview.steps] == ["WILL_RUN", "WILL_RUN", "WILL_RUN"]
            assert preview.steps[0].resolved_employee_id == env["rm_emp"].id

            # Submit leave
            leave_date = date(2026, 4, 15)
            app = await leave_svc.apply_leave(
                LeaveApplicationCreate(
                    employee_id=env["emp"].id,
                    leave_type_id=env["leave_type"].id,
                    from_date=leave_date,
                    to_date=leave_date,
                    reason="Family event",
                )
            )
            assert app.status == "PENDING"
            assert app.approval_summary is not None
            assert app.approval_summary.current_step_order == 1
            assert app.approval_summary.total_steps == 3

            # Out-of-turn approver (Unit HR) cannot approve Step 1
            with pytest.raises(HTTPException) as exc:
                await leave_svc.approve_leave(app.id, env["hr_user"].id)
            assert exc.value.status_code == 403

            # Edit flow mid-flight to Direct-to-HR; existing request must stay on 3-step snapshot
            await flow_svc.update_flow(
                env["org_hr_user"],
                flow.id,
                ApprovalFlowUpdate(
                    name="Direct HR",
                    steps=[ApprovalFlowStepIn(approver_type="UNIT_HR", label="Direct HR")],
                ),
            )

            # Step 1: Reporting Manager approves -> advances to Step 2, still PENDING
            after_s1 = await leave_svc.approve_leave(app.id, env["rm_user"].id)
            assert after_s1.status == "PENDING"
            assert after_s1.approval_summary is not None
            assert after_s1.approval_summary.current_step_order == 2
            bal = await session.scalar(
                select(LeaveBalance).where(
                    LeaveBalance.employee_id == env["emp"].id,
                    LeaveBalance.leave_type_id == env["leave_type"].id,
                )
            )
            assert float(bal.pending) == 1.0
            assert float(bal.used) == 0.0

            # Step 2: Department Manager approves -> advances to Step 3, still PENDING
            after_s2 = await leave_svc.approve_leave(app.id, env["dm_user"].id)
            assert after_s2.status == "PENDING"
            assert after_s2.approval_summary is not None
            assert after_s2.approval_summary.current_step_order == 3

            # Step 3: Unit HR approves -> terminal APPROVED, balance & attendance updated
            after_s3 = await leave_svc.approve_leave(app.id, env["hr_user"].id)
            assert after_s3.status == "APPROVED"
            assert after_s3.approval_summary is not None
            assert after_s3.approval_summary.status == "APPROVED"
            await session.refresh(bal)
            assert float(bal.pending) == 0.0
            assert float(bal.used) == 1.0

    run_async(scenario())


def test_auto_skip_missing_manager_and_rejection_at_step_2():
    async def scenario():
        suffix = uuid.uuid4().hex[:6]
        async with async_session_maker() as session:
            env = await _seed_flow_org(session, suffix)
            flow_svc = ApprovalFlowService(session)
            leave_svc = LeaveService(session)

            await flow_svc.create_flow(
                env["org_hr_user"],
                ApprovalFlowCreate(
                    workflow_type="LEAVE",
                    name="Manager then HR",
                    scope_type="DEPARTMENT",
                    scope_id=env["dept"].id,
                    steps=[
                        ApprovalFlowStepIn(approver_type="REPORTING_MANAGER", label="Manager"),
                        ApprovalFlowStepIn(approver_type="UNIT_HR", label="Unit HR"),
                    ],
                ),
            )

            # Lonely employee has no reporting_manager_id -> Step 1 auto-skipped, starts at Step 2
            app = await leave_svc.apply_leave(
                LeaveApplicationCreate(
                    employee_id=env["lonely_emp"].id,
                    leave_type_id=env["leave_type"].id,
                    from_date=date(2026, 5, 10),
                    to_date=date(2026, 5, 10),
                    reason="Personal",
                )
            )
            assert app.approval_summary is not None
            assert app.approval_summary.current_step_order == 2
            assert app.approval_summary.steps[0].status == "SKIPPED"
            assert app.approval_summary.steps[1].status == "PENDING"

            # Reject at Step 2 -> releases pending balance
            rejected = await leave_svc.reject_leave(app.id, env["hr_user"].id, "Insufficient staffing")
            assert rejected.status == "REJECTED"
            assert rejected.approval_summary is not None
            assert rejected.approval_summary.status == "REJECTED"
            bal = await session.scalar(
                select(LeaveBalance).where(
                    LeaveBalance.employee_id == env["lonely_emp"].id,
                    LeaveBalance.leave_type_id == env["leave_type"].id,
                )
            )
            assert float(bal.pending) == 0.0

    run_async(scenario())


def test_direct_to_hr_wfh_and_manager_only_overtime_flows():
    async def scenario():
        suffix = uuid.uuid4().hex[:6]
        async with async_session_maker() as session:
            env = await _seed_flow_org(session, suffix)
            flow_svc = ApprovalFlowService(session)
            wfh_svc = WorkArrangementService(session)
            ot_svc = OvertimeService(session)

            # Direct to Org HR for WFH
            await flow_svc.create_flow(
                env["org_hr_user"],
                ApprovalFlowCreate(
                    workflow_type="WORK_ARRANGEMENT",
                    name="Direct Org HR WFH",
                    scope_type="UNIT",
                    scope_id=env["unit"].id,
                    steps=[ApprovalFlowStepIn(approver_type="ORG_HR", label="Org HR")],
                ),
            )
            wfh = await wfh_svc.create_request(
                WorkArrangementCreate(
                    employee_id=env["emp"].id,
                    arrangement_type="WORK_FROM_HOME",
                    from_date=date(2026, 6, 1) + timedelta(days=1),
                    to_date=date(2026, 6, 1) + timedelta(days=1),
                    reason="Remote delivery work",
                )
            )
            # Unit HR (not ORG scope) is blocked
            with pytest.raises(HTTPException) as exc:
                await wfh_svc.approve_request(wfh.id, env["hr_user"].id)
            assert exc.value.status_code == 403

            approved_wfh = await wfh_svc.approve_request(wfh.id, env["org_hr_user"].id)
            assert approved_wfh.status == "APPROVED"

            # Manager-only Overtime flow
            await flow_svc.create_flow(
                env["org_hr_user"],
                ApprovalFlowCreate(
                    workflow_type="OVERTIME",
                    name="Manager Only OT",
                    scope_type="UNIT",
                    scope_id=env["unit"].id,
                    steps=[ApprovalFlowStepIn(approver_type="REPORTING_MANAGER", label="Manager Only")],
                ),
            )
            att = AttendanceRecord(
                employee_id=env["emp"].id,
                attendance_date=date(2026, 6, 3),
                status="PRESENT",
                worked_minutes=540,
                overtime_minutes=60,
            )
            session.add(att)
            await session.flush()
            ot = OvertimeRecord(
                employee_id=env["emp"].id,
                attendance_record_id=att.id,
                calculated_minutes=60,
                approved_minutes=0,
                status="PENDING",
                source="ERP",
            )
            session.add(ot)
            await session.commit()

            approved_ot = await ot_svc.approve_overtime(
                ot.id,
                OvertimeApprovalCreate(approved_minutes=60, remarks="Verified"),
                actioned_by_user_id=env["rm_user"].id,
            )
            assert approved_ot.status == "APPROVED"
            assert approved_ot.approved_minutes == 60

    run_async(scenario())


def test_matrix_bulk_assignment_role_precedence_erp_inheritance_and_skip_level():
    async def scenario():
        suffix = uuid.uuid4().hex[:6]
        async with async_session_maker() as session:
            env = await _seed_flow_org(session, suffix)
            flow_svc = ApprovalFlowService(session)

            # Second department in the same unit to test multi-department bulk assignment
            dept2 = Department(unit_id=env["unit"].id, name=f"Flow Dept2 {suffix}", code=f"FD2_{suffix}")
            session.add(dept2)
            await session.flush()

            # Create skip-level manager and wire rm -> skip_mgr
            skip_user = User(
                username=f"skip_{suffix}",
                email=f"skip_{suffix}@example.com",
                hashed_password="fake",
                first_name="Skip",
                last_name="Boss",
            )
            session.add(skip_user)
            await session.flush()
            skip_emp = Employee(
                first_name="Skip",
                last_name="Boss",
                employee_code=f"EMP_SKIP_{suffix}",
                official_email=f"skip_{suffix}@example.com",
                unit_id=env["unit"].id,
                department_id=env["dept"].id,
                user_id=skip_user.id,
                role="EMPLOYEE",
                status="ACTIVE",
            )
            session.add(skip_emp)
            await session.flush()
            env["rm_emp"].reporting_manager_id = skip_emp.id

            # Wire explicit DepartmentApprover on dept2 to verify DEPARTMENT_MANAGER resolution from table
            dept2_approver_user = User(
                username=f"d2app_{suffix}",
                email=f"d2app_{suffix}@example.com",
                hashed_password="fake",
                first_name="Dept2",
                last_name="Approver",
            )
            session.add(dept2_approver_user)
            await session.flush()
            dept2_approver_emp = Employee(
                first_name="Dept2",
                last_name="Approver",
                employee_code=f"EMP_D2A_{suffix}",
                official_email=f"d2app_{suffix}@example.com",
                unit_id=env["unit"].id,
                department_id=dept2.id,
                user_id=dept2_approver_user.id,
                role="EMPLOYEE",
                status="ACTIVE",
            )
            session.add(dept2_approver_emp)
            await session.flush()
            session.add(
                DepartmentApprover(
                    department_id=dept2.id,
                    user_id=dept2_approver_user.id,
                    approver_type="LEAVE",
                )
            )
            await session.commit()

            # 1. Create a reusable template without binding it globally yet
            std_template = await flow_svc.create_flow(
                env["org_hr_user"],
                ApprovalFlowCreate(
                    workflow_type="LEAVE",
                    name="Standard Employee Chain",
                    scope_type="UNIT",
                    scope_id=env["unit"].id,
                    template_only=True,
                    steps=[
                        ApprovalFlowStepIn(approver_type="REPORTING_MANAGER", label="L1 Manager"),
                        ApprovalFlowStepIn(approver_type="SKIP_LEVEL_MANAGER", label="L2 Skip Boss"),
                        ApprovalFlowStepIn(approver_type="DEPARTMENT_MANAGER", label="Dept Head"),
                    ],
                ),
            )
            assert std_template.assignments_count == 0

            # 2. Bulk assign the reusable template across dept & dept2 for EMPLOYEE role
            created_rules = await flow_svc.assign_flow(
                env["org_hr_user"],
                ApprovalFlowAssignmentBulkCreate(
                    workflow_type="LEAVE",
                    flow_id=std_template.id,
                    scope_type="DEPARTMENT",
                    scope_ids=[env["dept"].id, dept2.id],
                    requester_role="EMPLOYEE",
                ),
            )
            assert len(created_rules) == 2

            # 3. Create a separate role-differentiated flow for DEPARTMENT_MANAGER in the same dept
            mgr_template = await flow_svc.create_flow(
                env["org_hr_user"],
                ApprovalFlowCreate(
                    workflow_type="LEAVE",
                    name="Manager Direct to HR",
                    scope_type="DEPARTMENT",
                    scope_id=env["dept"].id,
                    requester_role="DEPARTMENT_MANAGER",
                    steps=[ApprovalFlowStepIn(approver_type="UNIT_HR", label="HR Direct")],
                ),
            )
            assert mgr_template.assignments_count == 1

            # 4. Preview for existing employee -> matches EMPLOYEE rule, resolves SKIP_LEVEL_MANAGER
            emp_preview = await flow_svc.preview_flow(
                ApprovalFlowPreviewRequest(workflow_type="LEAVE", employee_id=env["emp"].id)
            )
            assert emp_preview.flow_id == std_template.id
            assert emp_preview.matched_rule_summary is not None
            assert emp_preview.steps[0].resolved_employee_id == env["rm_emp"].id
            assert emp_preview.steps[1].approver_type == "SKIP_LEVEL_MANAGER"
            assert emp_preview.steps[1].resolved_employee_id == skip_emp.id
            assert emp_preview.steps[2].resolved_employee_id == env["dm_emp"].id

            # 5. Preview for DEPARTMENT_MANAGER in the same dept -> matches Manager Direct to HR
            dm_preview = await flow_svc.preview_flow(
                ApprovalFlowPreviewRequest(workflow_type="LEAVE", employee_id=env["dm_emp"].id)
            )
            assert dm_preview.flow_id == mgr_template.id
            assert [s.approver_type for s in dm_preview.steps] == ["UNIT_HR"]

            # 6. Simulate ERP creating a new employee directly in dept2 without any per-employee setup
            erp_user = User(
                username=f"erphired_{suffix}",
                email=f"erphired_{suffix}@example.com",
                hashed_password="fake",
                first_name="Erp",
                last_name="Hire",
            )
            session.add(erp_user)
            await session.flush()
            erp_emp = Employee(
                first_name="Erp",
                last_name="Hire",
                employee_code=f"EMP_ERP_{suffix}",
                official_email=f"erphired_{suffix}@example.com",
                unit_id=env["unit"].id,
                department_id=dept2.id,
                user_id=erp_user.id,
                reporting_manager_id=env["rm_emp"].id,
                business_role="EMPLOYEE",
                role="EMPLOYEE",
                status="ACTIVE",
            )
            session.add(erp_emp)
            await session.commit()

            # Newly synced ERP employee automatically inherits Standard Chain and resolves DepartmentApprover on dept2
            erp_preview = await flow_svc.preview_flow(
                ApprovalFlowPreviewRequest(workflow_type="LEAVE", employee_id=erp_emp.id)
            )
            assert erp_preview.flow_id == std_template.id
            assert erp_preview.steps[1].resolved_employee_id == skip_emp.id
            assert erp_preview.steps[2].resolved_employee_id == dept2_approver_emp.id

            # 7. Delete one assignment rule and verify listing shrinks
            all_assignments = await flow_svc.list_assignments(env["org_hr_user"], workflow_type="LEAVE")
            rule_ids_before = {a.id for a in all_assignments}
            target_delete_id = created_rules[0].id
            assert target_delete_id in rule_ids_before
            await flow_svc.delete_assignment(env["org_hr_user"], target_delete_id)
            all_assignments_after = await flow_svc.list_assignments(env["org_hr_user"], workflow_type="LEAVE")
            assert target_delete_id not in {a.id for a in all_assignments_after}

    run_async(scenario())

