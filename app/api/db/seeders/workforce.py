"""Streamlined, minimal role-based seed data for People HRMS.

This script populates ONLY essential test personas and actionable flow data:
- Super Admin account (dev credentials)
- 1 Organization (Bharat Dynamics & Tech Solutions Ltd.)
- 2 Units (Hyderabad & Bengaluru)
- 4 Departments (Engineering & HR in Hyderabad and Bengaluru)
- 4 Key Designations (CEO, DIR-HR, ENG-MGR, SR-SE, SE, HRBP, HR-EXEC)
- 2 Shifts (General 09:30-18:30, Morning 06:30-15:30)
- 4 Gazetted Holidays (Republic Day, Independence Day, Gandhi Jayanti, Diwali)
- Leave Period (2026) and 5 Leave Types (CL, EL, SL, COMP, LOP)
- 14 Role Personas (CEO, HR Director, 2 Unit HRBPs, 2 Dept Managers, 8 Employees - 2 per department)
- Pre-wired testing states:
    - PENDING Leave Application (Rahul -> Vikram) ready to approve/reject
    - PENDING Attendance Correction (Rahul -> Vikram) ready to approve/reject
    - PENDING Work Arrangement / WFH (Rahul -> Vikram) ready to approve/reject
    - PENDING Overtime Claim (Rahul -> Vikram) ready to approve/reject
    - Cross-department boundary test (Priya -> Rohit) hidden from Vikram
    - In-app Notifications for manager and employee
    - Clean 3-day attendance punches for roster/dashboard verification

Usage:
    uv run python db/seed_indian_data.py --clean
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

# Ensure parent directory (app/api) is in sys.path
_APP_API_DIR = str(Path(__file__).resolve().parent.parent)
if _APP_API_DIR not in sys.path:
    sys.path.insert(0, _APP_API_DIR)

from fastapi_users.password import PasswordHelper
from sqlalchemy import select

from core.business_roles import (
    DEPARTMENT_MANAGER,
    EMPLOYEE,
    HR_ADMIN,
    ORGANIZATION_OWNER,
    SCOPE_DEPARTMENT,
    SCOPE_ORGANIZATION,
    SCOPE_SELF,
    SCOPE_UNIT,
)
from db.models import (
    DepartmentApprover,
    Employee,
    LeaveAllocation,
    LeaveBalance,
    LeaveLedgerEntry,
    ShiftAssignment,
    User,
)

IST = ZoneInfo("Asia/Kolkata")
DEV_PASSWORD = "HrmsDev@2026!"


async def seed_workforce(session, master: dict) -> dict:
    dev_pass_hash = PasswordHelper().hash(DEV_PASSWORD)
    superadmin = master["superadmin"]
    lp = master["lp"]
    unit_map = master["unit_map"]
    dept_map = master["dept_map"]
    desig_map = master["desig_map"]
    shift_map = master["shift_map"]
    ltype_map = master["ltype_map"]
    # 9. Role Personas (Executive, Managers, and 2 Direct Reports Per Department)
    # Structure: (uname, fname, lname, mobile, role, b_role, scope, unit_code, dept_code, desig_code, rep_mgr_uname)
    personas = [
        # Executive Leadership
        (
            "rajesh.sharma",
            "Rajesh",
            "Sharma",
            "+919810101010",
            ORGANIZATION_OWNER,
            ORGANIZATION_OWNER,
            SCOPE_ORGANIZATION,
            "HYD-01",
            "ENG-HYD",
            "CEO",
            None,
        ),
        (
            "priya.nair",
            "Priya",
            "Nair",
            "+919820202020",
            HR_ADMIN,
            HR_ADMIN,
            SCOPE_ORGANIZATION,
            "HYD-01",
            "HR-HYD",
            "DIR-HR",
            "rajesh.sharma",
        ),
        # Hyderabad Unit HRBP & Dept Manager
        (
            "suresh.reddy",
            "Suresh",
            "Reddy",
            "+919840404040",
            HR_ADMIN,
            HR_ADMIN,
            SCOPE_UNIT,
            "HYD-01",
            "HR-HYD",
            "HRBP",
            "priya.nair",
        ),
        (
            "vikram.malhotra",
            "Vikram",
            "Malhotra",
            "+919850505050",
            DEPARTMENT_MANAGER,
            DEPARTMENT_MANAGER,
            SCOPE_DEPARTMENT,
            "HYD-01",
            "ENG-HYD",
            "ENG-MGR",
            "rajesh.sharma",
        ),
        # Bengaluru Unit HRBP & Dept Manager
        (
            "ananya.iyer",
            "Ananya",
            "Iyer",
            "+919830303030",
            HR_ADMIN,
            HR_ADMIN,
            SCOPE_UNIT,
            "BLR-01",
            "HR-BLR",
            "HRBP",
            "priya.nair",
        ),
        (
            "rohit.verma",
            "Rohit",
            "Verma",
            "+919860606060",
            DEPARTMENT_MANAGER,
            DEPARTMENT_MANAGER,
            SCOPE_DEPARTMENT,
            "BLR-01",
            "ENG-BLR",
            "ENG-MGR",
            "rajesh.sharma",
        ),
        # Department 1: ENG-HYD Team (2 Direct Reports under Vikram)
        (
            "rahul.sharma",
            "Rahul",
            "Sharma",
            "+919876543210",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "HYD-01",
            "ENG-HYD",
            "SR-SE",
            "vikram.malhotra",
        ),
        (
            "neha.gupta",
            "Neha",
            "Gupta",
            "+919876543211",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "HYD-01",
            "ENG-HYD",
            "SE",
            "vikram.malhotra",
        ),
        # Department 2: HR-HYD Team (2 Direct Reports under Suresh)
        (
            "kavya.nair",
            "Kavya",
            "Nair",
            "+919876543212",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "HYD-01",
            "HR-HYD",
            "HR-EXEC",
            "suresh.reddy",
        ),
        (
            "arun.kumar",
            "Arun",
            "Kumar",
            "+919876543213",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "HYD-01",
            "HR-HYD",
            "HR-EXEC",
            "suresh.reddy",
        ),
        # Department 3: ENG-BLR Team (2 Direct Reports under Rohit)
        (
            "priya.verma",
            "Priya",
            "Verma",
            "+919876543214",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "BLR-01",
            "ENG-BLR",
            "SR-SE",
            "rohit.verma",
        ),
        (
            "amit.patel",
            "Amit",
            "Patel",
            "+919876543215",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "BLR-01",
            "ENG-BLR",
            "SE",
            "rohit.verma",
        ),
        # Department 4: HR-BLR Team (2 Direct Reports under Ananya)
        (
            "pooja.deshmukh",
            "Pooja",
            "Deshmukh",
            "+919876543216",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "BLR-01",
            "HR-BLR",
            "HR-EXEC",
            "ananya.iyer",
        ),
        (
            "deepak.joshi",
            "Deepak",
            "Joshi",
            "+919876543217",
            EMPLOYEE,
            None,
            SCOPE_SELF,
            "BLR-01",
            "HR-BLR",
            "HR-EXEC",
            "ananya.iyer",
        ),
    ]

    emp_by_uname: dict[str, Employee] = {}
    created_employees: list[Employee] = []

    for idx, (uname, fn, ln, mob, role, brole, scope, ucode, dcode, descode, _) in enumerate(personas):
        email = f"{uname}@bharatdynamics.co.in"
        user = await session.scalar(select(User).where(User.username == uname))
        if user is None:
            user = User(
                username=uname,
                email=email,
                first_name=fn,
                last_name=ln,
                mobile_number=mob,
                hashed_password=dev_pass_hash,
                is_active=True,
                is_verified=True,
                is_superuser=False,
            )
            session.add(user)
            await session.flush()

        emp = await session.scalar(select(Employee).where(Employee.official_email == email))
        dept = dept_map[dcode]
        desig = desig_map[descode]
        unit = unit_map[ucode]

        if emp is None:
            code_str = f"BDTS-0{100 + idx}"
            emp = Employee(
                erp_id=f"ERP-{code_str}",
                user_id=user.id,
                employee_code=code_str,
                role=role,
                business_role=brole,
                access_scope=scope,
                access_scope_id=unit.id if scope == SCOPE_UNIT else (dept.id if scope == SCOPE_DEPARTMENT else None),
                first_name=fn,
                last_name=ln,
                official_email=email,
                personal_email=f"{uname}.personal@gmail.com",
                phone_number=mob,
                date_of_birth=date(1993, 5, 15),
                gender="MALE" if fn in ["Rajesh", "Suresh", "Vikram", "Rohit", "Rahul", "Arun", "Amit", "Deepak"] else "FEMALE",
                marital_status="MARRIED" if idx < 6 else "SINGLE",
                blood_group="O+",
                emergency_contact_name=f"{fn} Emergency Contact",
                emergency_contact_phone="+919800112233",
                emergency_contact_relation="Spouse" if idx < 6 else "Parent",
                current_address=f"Flat {101 + idx}, Tech View Apartments, {unit.city}, India",
                permanent_address=f"Flat {101 + idx}, Tech View Apartments, {unit.city}, India",
                pan_number=f"ABCDE{1000 + idx}F",
                aadhaar_number=f"98765432{1000 + idx}",
                bank_name="HDFC Bank",
                bank_account_number=f"5010023456{100 + idx}",
                bank_ifsc_code="HDFC0001234",
                department_id=dept.id,
                unit_id=unit.id,
                designation_id=desig.id,
                designation=desig.name,
                shift_id=shift_map["GEN"].id,
                date_of_joining=date(2023, 1, 1),
                employment_type="PERMANENT",
                status="ACTIVE",
                biometric_id=f"BIO-{code_str}",
                monthly_salary=Decimal("150000.00") if idx < 6 else Decimal("85000.00"),
                overtime_eligible=True,
            )
            session.add(emp)
            await session.flush()

        emp_by_uname[uname] = emp
        created_employees.append(emp)

    # Wire reporting managers
    for uname, *_, rep_mgr_uname in personas:
        if rep_mgr_uname and rep_mgr_uname in emp_by_uname:
            emp_by_uname[uname].reporting_manager_id = emp_by_uname[rep_mgr_uname].id
    await session.flush()

    # 10. Department Approvers & Shift Assignments
    dept_manager_map = {
        "ENG-HYD": emp_by_uname["vikram.malhotra"],
        "HR-HYD": emp_by_uname["suresh.reddy"],
        "ENG-BLR": emp_by_uname["rohit.verma"],
        "HR-BLR": emp_by_uname["ananya.iyer"],
    }
    for dcode, dept in dept_map.items():
        mgr = dept_manager_map.get(dcode)
        if mgr and mgr.user_id:
            for app_type in ["LEAVE", "SHIFT", "EXPENSE", "WORK_ARRANGEMENT"]:
                existing_app = await session.scalar(
                    select(DepartmentApprover).where(
                        (DepartmentApprover.department_id == dept.id)
                        & (DepartmentApprover.approver_type == app_type)
                    )
                )
                if existing_app is None:
                    session.add(
                        DepartmentApprover(department_id=dept.id, user_id=mgr.user_id, approver_type=app_type)
                    )

    for emp in created_employees:
        existing_sa = await session.scalar(select(ShiftAssignment).where(ShiftAssignment.employee_id == emp.id))
        if existing_sa is None:
            session.add(
                ShiftAssignment(
                    employee_id=emp.id,
                    shift_id=shift_map["GEN"].id,
                    effective_from=date(2026, 1, 1),
                    status="ACTIVE",
                    assigned_by=superadmin.id,
                )
            )
    await session.flush()

    # 11. Leave Allocations, Balances, and Opening Ledgers
    ledger_trans_id = 2000
    for emp in created_employees:
        for lcode in ["CL", "EL", "SL", "COMP"]:
            lt = ltype_map[lcode]
            alloc = await session.scalar(
                select(LeaveAllocation).where(
                    (LeaveAllocation.employee_id == emp.id)
                    & (LeaveAllocation.leave_type_id == lt.id)
                    & (LeaveAllocation.leave_period_id == lp.id)
                )
            )
            if alloc is None:
                session.add(
                    LeaveAllocation(
                        employee_id=emp.id,
                        leave_type_id=lt.id,
                        leave_period_id=lp.id,
                        new_leaves_allocated=float(lt.annual_allocation),
                        carry_forwarded_leaves=3.0 if lcode == "EL" else 0.0,
                        total_leaves_allocated=float(lt.annual_allocation) + (3.0 if lcode == "EL" else 0.0),
                        notes=f"Annual allocation for {lp.name}",
                    )
                )

            bal = await session.scalar(
                select(LeaveBalance).where(
                    (LeaveBalance.employee_id == emp.id)
                    & (LeaveBalance.leave_type_id == lt.id)
                    & (LeaveBalance.year == 2026)
                )
            )
            if bal is None:
                session.add(
                    LeaveBalance(
                        employee_id=emp.id,
                        leave_type_id=lt.id,
                        year=2026,
                        allocated=Decimal(str(float(lt.annual_allocation) + (3.0 if lcode == "EL" else 0.0))),
                        used=Decimal("0.0"),
                        pending=Decimal("0.0"),
                    )
                )

            ledger_trans_id += 1
            session.add(
                LeaveLedgerEntry(
                    employee_id=emp.id,
                    leave_type_id=lt.id,
                    transaction_type="ALLOCATION",
                    transaction_id=ledger_trans_id,
                    leaves=float(lt.annual_allocation),
                    from_date=date(2026, 1, 1),
                    to_date=date(2026, 12, 31),
                    is_carry_forward=False,
                    is_expired=False,
                )
            )
    await session.flush()


    return {
        "emp_by_uname": emp_by_uname,
        "created_employees": created_employees,
        "ledger_trans_id": ledger_trans_id,
    }
