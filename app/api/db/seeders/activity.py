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
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

# Ensure parent directory (app/api) is in sys.path
_APP_API_DIR = str(Path(__file__).resolve().parent.parent)
if _APP_API_DIR not in sys.path:
    sys.path.insert(0, _APP_API_DIR)

from sqlalchemy import select

from db.models import (
    AttendanceCorrectionRequest,
    AttendanceDiscrepancy,
    AttendancePunch,
    AttendanceRecord,
    AuditLog,
    ErpOutboxEvent,
    LeaveApplication,
    LeaveBalance,
    LeaveLedgerEntry,
    Notification,
    NotificationReceipt,
    OvertimeRecord,
    WorkArrangementRequest,
)

IST = ZoneInfo("Asia/Kolkata")
DEV_PASSWORD = "HrmsDev@2026!"


async def seed_activity(session, master: dict, workforce: dict) -> None:
    superadmin = master["superadmin"]
    lp = master["lp"]
    shift_map = master["shift_map"]
    ltype_map = master["ltype_map"]
    emp_by_uname = workforce["emp_by_uname"]
    created_employees = workforce["created_employees"]
    ledger_trans_id = workforce["ledger_trans_id"]
    # 12. Pre-Wired Actionable Flows for Manual Testing
    rahul = emp_by_uname["rahul.sharma"]
    neha = emp_by_uname["neha.gupta"]
    priya_v = emp_by_uname["priya.verma"]
    vikram = emp_by_uname["vikram.malhotra"]
    rohit = emp_by_uname["rohit.verma"]

    # A. Leave Applications
    # 1. Rahul: 1 PENDING Casual Leave -> Ready for Vikram to Approve or Reject
    session.add(
        LeaveApplication(
            employee_id=rahul.id,
            leave_type_id=ltype_map["CL"].id,
            leave_period_id=lp.id,
            from_date=date(2026, 12, 1),
            to_date=date(2026, 12, 2),
            half_day=False,
            days_count=2.0,
            reason="Attending family function in Jaipur",
            status="PENDING",
            applied_at=datetime(2026, 11, 20, 10, 0, tzinfo=IST),
        )
    )
    # Update pending balance
    cl_bal = await session.scalar(
        select(LeaveBalance).where(
            (LeaveBalance.employee_id == rahul.id) & (LeaveBalance.leave_type_id == ltype_map["CL"].id)
        )
    )
    if cl_bal:
        cl_bal.pending = Decimal("2.0")

    # 2. Rahul: 1 APPROVED Privilege Leave (with ledger entry and ERP outbox event)
    la_approved = LeaveApplication(
        employee_id=rahul.id,
        leave_type_id=ltype_map["EL"].id,
        leave_period_id=lp.id,
        from_date=date(2026, 10, 12),
        to_date=date(2026, 10, 14),
        half_day=False,
        days_count=3.0,
        reason="Personal vacation travel",
        status="APPROVED",
        applied_at=datetime(2026, 10, 1, 11, 0, tzinfo=IST),
        actioned_by=vikram.user_id,
        actioned_at=datetime(2026, 10, 2, 15, 30, tzinfo=IST),
        erp_sync_status="SYNCED",
    )
    session.add(la_approved)
    await session.flush()

    el_bal = await session.scalar(
        select(LeaveBalance).where(
            (LeaveBalance.employee_id == rahul.id) & (LeaveBalance.leave_type_id == ltype_map["EL"].id)
        )
    )
    if el_bal:
        el_bal.used = Decimal("3.0")

    ledger_trans_id += 1
    session.add(
        LeaveLedgerEntry(
            employee_id=rahul.id,
            leave_type_id=ltype_map["EL"].id,
            transaction_type="APPLICATION",
            transaction_id=ledger_trans_id,
            leaves=-3.0,
            from_date=date(2026, 10, 12),
            to_date=date(2026, 10, 14),
        )
    )
    session.add(
        ErpOutboxEvent(
            event_id=f"LEAVE-{la_approved.id}-APPROVED",
            entity_type="LEAVE",
            entity_id=la_approved.id,
            event_type="LEAVE_APPROVED",
            payload={"application_id": la_approved.id, "employee_code": rahul.employee_code, "status": "APPROVED"},
            acknowledged_at=datetime(2026, 10, 2, 16, 0, tzinfo=IST),
            acknowledged_by="ERP_CONNECTOR",
        )
    )

    # 3. Neha: 1 PENDING Sick Leave -> Second pending item for Vikram
    session.add(
        LeaveApplication(
            employee_id=neha.id,
            leave_type_id=ltype_map["SL"].id,
            leave_period_id=lp.id,
            from_date=date(2026, 12, 4),
            to_date=date(2026, 12, 4),
            half_day=False,
            days_count=1.0,
            reason="Dental checkup and root canal consultation",
            status="PENDING",
            applied_at=datetime(2026, 11, 21, 9, 30, tzinfo=IST),
        )
    )

    # 4. Priya (Bengaluru): 1 PENDING Leave -> Visible to Rohit, HIDDEN from Vikram (Department scope check)
    session.add(
        LeaveApplication(
            employee_id=priya_v.id,
            leave_type_id=ltype_map["CL"].id,
            leave_period_id=lp.id,
            from_date=date(2026, 12, 10),
            to_date=date(2026, 12, 11),
            half_day=False,
            days_count=2.0,
            reason="Attending developer summit",
            status="PENDING",
            applied_at=datetime(2026, 11, 22, 11, 0, tzinfo=IST),
        )
    )

    # B. Attendance Records & Biometric Punches (Past 3 days for Rahul)
    att_dates = [date(2026, 11, 18), date(2026, 11, 19), date(2026, 11, 20)]

    # Day 1: Present with In/Out punches
    rec_day1 = AttendanceRecord(
        employee_id=rahul.id,
        attendance_date=att_dates[0],
        shift_id=shift_map["GEN"].id,
        status="PRESENT",
        punch_in=time(9, 25),
        punch_out=time(18, 35),
        worked_minutes=550,
        late_minutes=0,
        early_exit_minutes=0,
        source="BIOMETRIC",
    )
    session.add(rec_day1)
    await session.flush()
    session.add(
        AttendancePunch(
            employee_id=rahul.id,
            punch_time=datetime(2026, 11, 18, 9, 25, tzinfo=IST),
            punch_type="IN",
            source="BIOMETRIC",
            device_id="BIO-HYD-GATE1",
            attendance_record_id=rec_day1.id,
            is_processed=True,
        )
    )
    session.add(
        AttendancePunch(
            employee_id=rahul.id,
            punch_time=datetime(2026, 11, 18, 18, 35, tzinfo=IST),
            punch_type="OUT",
            source="BIOMETRIC",
            device_id="BIO-HYD-GATE2",
            attendance_record_id=rec_day1.id,
            is_processed=True,
        )
    )

    # Day 2: WFH
    rec_day2 = AttendanceRecord(
        employee_id=rahul.id,
        attendance_date=att_dates[1],
        shift_id=shift_map["GEN"].id,
        status="WORK_FROM_HOME",
        punch_in=time(9, 30),
        punch_out=time(18, 30),
        worked_minutes=480,
        source="HRMS",
    )
    session.add(rec_day2)

    # Day 3: Missed punch discrepancy + PENDING AttendanceCorrectionRequest
    rec_day3 = AttendanceRecord(
        employee_id=rahul.id,
        attendance_date=att_dates[2],
        shift_id=shift_map["GEN"].id,
        status="HALF_DAY",
        punch_in=time(9, 28),
        punch_out=None,
        worked_minutes=240,
        source="BIOMETRIC",
    )
    session.add(rec_day3)
    await session.flush()

    session.add(
        AttendanceDiscrepancy(
            attendance_record_id=rec_day3.id,
            discrepancy_type="MISSED_OUT_PUNCH",
            status="OPEN",
        )
    )
    session.add(
        AttendanceCorrectionRequest(
            attendance_record_id=rec_day3.id,
            requested_punch_in=time(9, 28),
            requested_punch_out=time(18, 35),
            reason="Biometric reader at Gate 2 was unresponsive when exiting yesterday",
            status="PENDING",
            requested_at=datetime(2026, 11, 21, 9, 0, tzinfo=IST),
        )
    )

    # C. Work Arrangement Request (WFH)
    session.add(
        WorkArrangementRequest(
            employee_id=rahul.id,
            arrangement_type="WORK_FROM_HOME",
            from_date=date(2026, 12, 3),
            to_date=date(2026, 12, 3),
            reason="Broadband fiber optic maintenance technician visit at home",
            destination_location="Residence - Hyderabad",
            contact_phone=rahul.phone_number,
            status="PENDING",
        )
    )

    # D. Overtime Claim (PENDING for Vikram to approve)
    session.add(
        OvertimeRecord(
            employee_id=rahul.id,
            attendance_record_id=rec_day1.id,
            calculated_minutes=60,
            approved_minutes=0,
            status="PENDING",
            source="HRMS",
        )
    )

    # E. In-App Notifications
    notif_mgr = Notification(
        title="Action Required: Pending Approvals",
        message="Rahul Sharma has submitted a Casual Leave request (2 days) and an Attendance Regularization request.",
        notification_type="APPROVAL",
        user_id=vikram.user_id,
        is_read=False,
    )
    session.add(notif_mgr)
    await session.flush()
    if vikram.user_id:
        session.add(NotificationReceipt(notification_id=notif_mgr.notification_id, user_id=vikram.user_id))

    notif_emp = Notification(
        title="Leave Request Approved",
        message="Your Privilege Leave application for Oct 12-14 was approved by Vikram Malhotra.",
        notification_type="LEAVE",
        user_id=rahul.user_id,
        is_read=False,
    )
    session.add(notif_emp)
    await session.flush()
    if rahul.user_id:
        session.add(NotificationReceipt(notification_id=notif_emp.notification_id, user_id=rahul.user_id))

    notif_broadcast = Notification(
        title="Organization Notice: Holiday Calendar 2026",
        message="The list of 2026 gazetted holidays has been published on the employee portal.",
        notification_type="ANNOUNCEMENT",
        user_id=None,
        is_read=False,
    )
    session.add(notif_broadcast)
    await session.flush()
    for u in [rahul.user_id, vikram.user_id, rohit.user_id]:
        if u:
            session.add(NotificationReceipt(notification_id=notif_broadcast.notification_id, user_id=u))

    # F. Baseline Security Audit Log
    session.add(
        AuditLog(
            actor_user_id=superadmin.id,
            action="INITIALIZE_SEED_DATA",
            entity_type="System",
            entity_id="1",
            request_id="REQ-BOOTSTRAP",
            ip_address="127.0.0.1",
        )
    )

    await session.commit()
