from __future__ import annotations

from datetime import date, datetime, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base, now_ist

if TYPE_CHECKING:
    from db.models.employee import Employee
    from db.models.shift_holiday import Shift


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_employee_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="ATTENDANCE_PENDING", nullable=False)
    punch_in: Mapped[time | None] = mapped_column(Time, nullable=True)
    punch_out: Mapped[time | None] = mapped_column(Time, nullable=True)
    worked_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    overtime_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    late_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    early_exit_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source: Mapped[str] = mapped_column(String(30), default="HRMS", nullable=False)
    erp_record_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    sync_status: Mapped[str] = mapped_column(String(30), default="LOCAL", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    employee: Mapped[Employee] = relationship()
    shift: Mapped[Shift | None] = relationship()


class AttendancePunch(Base):
    """Raw check-in punch log from biometric devices, mobile apps, or web."""

    __tablename__ = "attendance_punches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    punch_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    punch_type: Mapped[str] = mapped_column(String(10), nullable=False)  # 'IN' or 'OUT'
    source: Mapped[str] = mapped_column(String(50), default="BIOMETRIC", nullable=False)
    erp_event_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    device_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Resolved shift window at punch time
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id", ondelete="SET NULL"), nullable=True)
    shift_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    shift_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Processing state
    attendance_record_id: Mapped[int | None] = mapped_column(
        ForeignKey("attendance_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Geolocation if applicable
    latitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)

    employee: Mapped[Employee] = relationship()
    shift: Mapped[Shift | None] = relationship()


class AttendanceDiscrepancy(Base):
    __tablename__ = "attendance_discrepancies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attendance_record_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_records.id", ondelete="CASCADE"), nullable=False
    )
    discrepancy_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)


class AttendanceCorrectionRequest(Base):
    __tablename__ = "attendance_correction_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attendance_record_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_records.id", ondelete="CASCADE"), nullable=False
    )
    requested_punch_in: Mapped[time | None] = mapped_column(Time, nullable=True)
    requested_punch_out: Mapped[time | None] = mapped_column(Time, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)
    actioned_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    actioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    erp_correction_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    sync_status: Mapped[str] = mapped_column(String(30), default="PENDING_ERP_RECONCILIATION", nullable=False)

    attendance_record: Mapped[AttendanceRecord] = relationship()


# -----------------------------------------------------------------------------
# Overtime
# -----------------------------------------------------------------------------


class OvertimeRecord(Base):
    __tablename__ = "overtime_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    attendance_record_id: Mapped[int] = mapped_column(ForeignKey("attendance_records.id"), nullable=False)
    calculated_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    actioned_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    actioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    erp_event_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    overtime_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    overtime_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(30), default="ERP", nullable=False)

    employee: Mapped[Employee] = relationship()
    attendance_record: Mapped[AttendanceRecord] = relationship()


class OvertimeApproval(Base):
    __tablename__ = "overtime_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    overtime_record_id: Mapped[int] = mapped_column(
        ForeignKey("overtime_records.id", ondelete="CASCADE"), nullable=False
    )
    approved_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    actioned_by: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    actioned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


# Date-first lookups power organization dashboards, while the existing unique
# employee/date index remains optimal for one employee's calendar.
Index("ix_attendance_records_date_employee", AttendanceRecord.attendance_date, AttendanceRecord.employee_id)
Index("ix_attendance_records_date_status", AttendanceRecord.attendance_date, AttendanceRecord.status)
Index("ix_attendance_records_emp_date", AttendanceRecord.employee_id, AttendanceRecord.attendance_date)
Index(
    "ix_attendance_corrections_status_req",
    AttendanceCorrectionRequest.status,
    AttendanceCorrectionRequest.requested_at,
)
Index("ix_attendance_corrections_record_id", AttendanceCorrectionRequest.attendance_record_id)
Index("ix_overtime_records_status_emp", OvertimeRecord.status, OvertimeRecord.employee_id)
Index("ix_overtime_records_record_id", OvertimeRecord.attendance_record_id)
Index(
    "ix_attendance_punches_employee_time_type",
    AttendancePunch.employee_id,
    AttendancePunch.punch_time,
    AttendancePunch.punch_type,
)


