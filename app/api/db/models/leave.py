from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base, now_ist

if TYPE_CHECKING:
    from db.models.employee import Employee


class LeavePeriod(Base):
    __tablename__ = "leave_periods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)


class LeaveType(Base):
    __tablename__ = "leave_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    is_paid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    annual_allocation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_consecutive_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    carry_forward: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    include_holidays: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class LeaveAllocation(Base):
    __tablename__ = "leave_allocations"
    __table_args__ = (
        UniqueConstraint("employee_id", "leave_type_id", "leave_period_id", name="uq_leave_allocation_period"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type_id: Mapped[int] = mapped_column(ForeignKey("leave_types.id"), nullable=False)
    leave_period_id: Mapped[int] = mapped_column(ForeignKey("leave_periods.id"), nullable=False)
    new_leaves_allocated: Mapped[float] = mapped_column(Numeric(5, 1), default=0.0, nullable=False)
    carry_forwarded_leaves: Mapped[float] = mapped_column(Numeric(5, 1), default=0.0, nullable=False)
    total_leaves_allocated: Mapped[float] = mapped_column(Numeric(5, 1), default=0.0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)

    employee: Mapped[Employee] = relationship()
    leave_type: Mapped[LeaveType] = relationship()
    leave_period: Mapped[LeavePeriod] = relationship()


class LeaveLedgerEntry(Base):
    """Frappe HR double-entry ledger record for immutable leave transaction tracking."""

    __tablename__ = "leave_ledger_entries"
    __table_args__ = (UniqueConstraint("transaction_type", "transaction_id", name="uq_leave_ledger_transaction"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type_id: Mapped[int] = mapped_column(ForeignKey("leave_types.id"), nullable=False, index=True)
    transaction_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )  # "ALLOCATION" | "APPLICATION" | "REVERSAL" | "EXPIRY"
    transaction_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    leaves: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)  # Positive for credit, negative for debit
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_carry_forward: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_expired: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)

    employee: Mapped[Employee] = relationship()
    leave_type: Mapped[LeaveType] = relationship()


class LeaveBalance(Base):
    __tablename__ = "leave_balances"
    __table_args__ = (UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_leave_balance_year"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type_id: Mapped[int] = mapped_column(ForeignKey("leave_types.id"), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated: Mapped[Decimal] = mapped_column(Numeric(5, 1), default=0, nullable=False)
    used: Mapped[Decimal] = mapped_column(Numeric(5, 1), default=0, nullable=False)
    pending: Mapped[Decimal] = mapped_column(Numeric(5, 1), default=0, nullable=False)

    leave_type: Mapped[LeaveType] = relationship()


class LeaveApplication(Base):
    __tablename__ = "leave_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_type_id: Mapped[int] = mapped_column(ForeignKey("leave_types.id"), nullable=False)
    leave_period_id: Mapped[int | None] = mapped_column(
        ForeignKey("leave_periods.id", ondelete="SET NULL"), nullable=True
    )
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    half_day: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    half_day_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    days_count: Mapped[float] = mapped_column(Numeric(4, 1), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)
    actioned_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    actioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    cancellation_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_actioned_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    cancellation_actioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    erp_event_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    erp_sync_status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False, index=True)
    erp_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    employee: Mapped[Employee] = relationship()
    leave_type: Mapped[LeaveType] = relationship()
    leave_period: Mapped[LeavePeriod | None] = relationship()


class WorkArrangementRequest(Base):
    """WFH, On-Duty, Field Work arrangement requests."""

    __tablename__ = "work_arrangement_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    arrangement_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )  # "WORK_FROM_HOME", "OUT_DUTY", "FIELD_WORK", "OFFICE"
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    destination_location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    actioned_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    actioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)

    employee: Mapped[Employee] = relationship()

    @property
    def employee_name(self) -> str | None:
        if self.employee is None:
            return None
        return f"{self.employee.first_name} {self.employee.last_name or ''}".strip()

    @property
    def employee_code(self) -> str | None:
        return self.employee.employee_code if self.employee is not None else None

    @property
    def employee_photo_url(self) -> str | None:
        return self.employee.photo_url if self.employee is not None else None


Index("ix_leave_applications_status_applied", LeaveApplication.status, LeaveApplication.applied_at)
Index(
    "ix_leave_applications_emp_status_dates",
    LeaveApplication.employee_id,
    LeaveApplication.status,
    LeaveApplication.from_date,
    LeaveApplication.to_date,
)
Index(
    "ix_work_arrangements_status_emp_created",
    WorkArrangementRequest.status,
    WorkArrangementRequest.employee_id,
    WorkArrangementRequest.created_at,
)


# -----------------------------------------------------------------------------
# Attendance
# -----------------------------------------------------------------------------


