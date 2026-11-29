from __future__ import annotations

from datetime import date, datetime, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Time,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base, now_ist

if TYPE_CHECKING:
    from db.models.employee import Employee
    from db.models.org import Unit


class Shift(Base):
    __tablename__ = "shifts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    erp_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    break_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    is_cross_midnight: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Shift margins & auto-attendance thresholds (Frappe HR matching)
    begin_check_in_before_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    allow_check_out_after_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    late_entry_grace_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    early_exit_grace_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    half_day_threshold_hours: Mapped[float] = mapped_column(Numeric(4, 2), default=4.0, nullable=False)
    absent_threshold_hours: Mapped[float] = mapped_column(Numeric(4, 2), default=2.0, nullable=False)
    enable_auto_attendance: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    unit: Mapped[Unit | None] = relationship(back_populates="shifts")


class ShiftAssignment(Base):
    __tablename__ = "shift_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False, index=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False)
    assigned_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)

    employee: Mapped[Employee] = relationship()
    shift: Mapped[Shift] = relationship()


class HolidayList(Base):
    __tablename__ = "holiday_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    weekly_off_day: Mapped[str] = mapped_column(String(20), default="Sunday", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)

    unit: Mapped[Unit | None] = relationship()
    holidays: Mapped[list[Holiday]] = relationship(back_populates="holiday_list", cascade="all, delete-orphan")


class Holiday(Base):
    __tablename__ = "holidays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    erp_holiday_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    holiday_list_id: Mapped[int | None] = mapped_column(
        ForeignKey("holiday_lists.id", ondelete="CASCADE"), nullable=True, index=True
    )
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_weekly_off: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_organization_wide: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    holiday_list: Mapped[HolidayList | None] = relationship(back_populates="holidays")


# -----------------------------------------------------------------------------
# Leaves
# -----------------------------------------------------------------------------


