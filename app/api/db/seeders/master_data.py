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
from datetime import date, time
from pathlib import Path
from zoneinfo import ZoneInfo

# Ensure parent directory (app/api) is in sys.path
_APP_API_DIR = str(Path(__file__).resolve().parent.parent)
if _APP_API_DIR not in sys.path:
    sys.path.insert(0, _APP_API_DIR)

from fastapi_users.password import PasswordHelper
from sqlalchemy import select

from db.models import (
    Department,
    Designation,
    Holiday,
    HolidayList,
    LeavePeriod,
    LeaveType,
    Organization,
    Shift,
    Unit,
    User,
)

IST = ZoneInfo("Asia/Kolkata")
DEV_PASSWORD = "HrmsDev@2026!"


async def seed_master_data(session, settings) -> dict:
    password_helper = PasswordHelper()
    # 1. Super Admin Account
    admin_uname = settings.super_admin_username
    superadmin = await session.scalar(select(User).where(User.username == admin_uname))
    if superadmin is None:
        superadmin = User(
            email=settings.super_admin_email,
            username=admin_uname,
            first_name=settings.super_admin_first_name or "Super",
            last_name=settings.super_admin_last_name or "Admin",
            hashed_password=password_helper.hash(settings.super_admin_password),
            mobile_number="+919800000001",
            is_active=True,
            is_verified=True,
            is_superuser=True,
        )
        session.add(superadmin)
        await session.flush()

    # 2. Organization
    org = await session.scalar(select(Organization).order_by(Organization.id.asc()))
    if org is None:
        org = Organization(
            erp_id="ORG-BDTS-001",
            singleton_key=1,
            name="Bharat Dynamics & Tech Solutions Ltd.",
            short_name="BDTS",
            industry="Information Technology & Enterprise Services",
            address_line1="Tower 4, Cyber Gateway, HITEC City",
            city="Hyderabad",
            state="Telangana",
            country="India",
            postal_code="500081",
            phone="+914023456789",
            email="contact@bharatdynamics.co.in",
            website="https://www.bharatdynamics.co.in",
            tax_id="36AAACB1234D1Z5",
        )
        session.add(org)
        await session.flush()

    # 3. Units (Hyderabad & Bengaluru Tech Hubs)
    units_spec = [
        ("UNIT-HYD-01", "Hyderabad Tech Campus", "HYD-01", "Hyderabad"),
        ("UNIT-BLR-01", "Bengaluru Innovation Hub", "BLR-01", "Bengaluru"),
    ]
    unit_map: dict[str, Unit] = {}
    for erp_id, name, code, city in units_spec:
        u = await session.scalar(select(Unit).where(Unit.code == code))
        if u is None:
            u = Unit(erp_id=erp_id, organization_id=org.id, name=name, code=code, city=city, is_active=True)
            session.add(u)
            await session.flush()
        unit_map[code] = u

    # 4. Departments (2 in Hyd, 2 in Blr)
    dept_specs = [
        ("ENG-HYD", "Engineering & Architecture", "HYD-01"),
        ("HR-HYD", "Human Resources Hyderabad", "HYD-01"),
        ("ENG-BLR", "Platform Engineering", "BLR-01"),
        ("HR-BLR", "Human Resources Bengaluru", "BLR-01"),
    ]
    dept_map: dict[str, Department] = {}
    for code, name, ucode in dept_specs:
        d = await session.scalar(select(Department).where(Department.code == code))
        if d is None:
            d = Department(erp_id=f"DEPT-{code}", unit_id=unit_map[ucode].id, name=name, code=code, is_active=True)
            session.add(d)
            await session.flush()
        dept_map[code] = d

    # 5. Designations
    desig_specs = [
        ("CEO", "Chief Executive Officer"),
        ("DIR-HR", "Director of Human Resources"),
        ("ENG-MGR", "Engineering Manager"),
        ("HRBP", "HR Business Partner"),
        ("SR-SE", "Senior Software Engineer"),
        ("SE", "Software Engineer"),
        ("HR-EXEC", "HR Operations Executive"),
    ]
    desig_map: dict[str, Designation] = {}
    for code, name in desig_specs:
        desig = await session.scalar(select(Designation).where(Designation.code == code))
        if desig is None:
            desig = Designation(erp_id=f"DESIG-{code}", name=name, code=code, is_active=True)
            session.add(desig)
            await session.flush()
        desig_map[code] = desig

    # 6. Shifts (General & Morning)
    shift_specs = [
        ("SHIFT-GEN", "General Day Shift (09:30 - 18:30)", "GEN", time(9, 30), time(18, 30)),
        ("SHIFT-MORN", "Early Morning Shift (06:30 - 15:30)", "MORN", time(6, 30), time(15, 30)),
    ]
    shift_map: dict[str, Shift] = {}
    for erp_id, name, code, st, et in shift_specs:
        s = await session.scalar(select(Shift).where(Shift.code == code))
        if s is None:
            s = Shift(
                erp_id=erp_id,
                unit_id=unit_map["HYD-01"].id,
                name=name,
                code=code,
                start_time=st,
                end_time=et,
                grace_minutes=15,
                break_minutes=60,
                is_active=True,
                enable_auto_attendance=True,
            )
            session.add(s)
            await session.flush()
        shift_map[code] = s

    # 7. Holidays (Key Indian Gazetted 2026)
    hlist = await session.scalar(select(HolidayList).where(HolidayList.name == "Indian Gazetted Holidays 2026"))
    if hlist is None:
        hlist = HolidayList(
            name="Indian Gazetted Holidays 2026",
            from_date=date(2026, 1, 1),
            to_date=date(2026, 12, 31),
            weekly_off_day="Sunday",
            is_default=True,
        )
        session.add(hlist)
        await session.flush()

    for hid, hname, hdate in [
        ("HOL-01", "Republic Day", date(2026, 1, 26)),
        ("HOL-02", "Independence Day", date(2026, 8, 15)),
        ("HOL-03", "Mahatma Gandhi Jayanti", date(2026, 10, 2)),
        ("HOL-04", "Diwali", date(2026, 11, 8)),
    ]:
        h = await session.scalar(select(Holiday).where(Holiday.erp_holiday_id == hid))
        if h is None:
            session.add(
                Holiday(
                    erp_holiday_id=hid,
                    holiday_list_id=hlist.id,
                    name=hname,
                    holiday_date=hdate,
                    is_organization_wide=True,
                )
            )
    await session.flush()

    # 8. Leave Period & Types
    lp = await session.scalar(select(LeavePeriod).where(LeavePeriod.name == "Calendar Year 2026"))
    if lp is None:
        lp = LeavePeriod(
            name="Calendar Year 2026", from_date=date(2026, 1, 1), to_date=date(2026, 12, 31), is_active=True
        )
        session.add(lp)
        await session.flush()

    ltype_specs = [
        ("Casual Leave", "CL", 12, 3, False),
        ("Privilege Leave", "EL", 18, 15, True),
        ("Sick Leave", "SL", 10, 5, False),
        ("Compensatory Off", "COMP", 6, 2, False),
        ("Loss of Pay", "LOP", 0, None, False),
    ]
    ltype_map: dict[str, LeaveType] = {}
    for name, code, alloc, max_c, cf in ltype_specs:
        lt = await session.scalar(select(LeaveType).where(LeaveType.code == code))
        if lt is None:
            lt = LeaveType(
                name=name,
                code=code,
                is_paid=(code != "LOP"),
                annual_allocation=alloc,
                max_consecutive_days=max_c,
                requires_approval=True,
                carry_forward=cf,
                is_active=True,
            )
            session.add(lt)
            await session.flush()
        ltype_map[code] = lt


    return {
        "superadmin": superadmin,
        "org": org,
        "unit_map": unit_map,
        "dept_map": dept_map,
        "desig_map": desig_map,
        "shift_map": shift_map,
        "lp": lp,
        "ltype_map": ltype_map,
        "units_count": len(units_spec),
        "depts_count": len(dept_specs),
        "desigs_count": len(desig_specs),
        "ltypes_count": len(ltype_specs),
    }
