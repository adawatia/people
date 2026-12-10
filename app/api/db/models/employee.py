# -----------------------------------------------------------------------------
# Employees
# -----------------------------------------------------------------------------
from __future__ import annotations

from datetime import date, datetime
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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base, now_ist

if TYPE_CHECKING:
    from db.models.auth import User
    from db.models.org import Department, Designation, Unit
    from db.models.shift_holiday import Shift


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    erp_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, unique=True, index=True
    )
    employee_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    # Compatibility mirror of the elevated role ("EMPLOYEE" = none). Still the
    # field ERP integrations write; business_role is the authorization source
    # of truth once set (see core/business_roles.py).
    role: Mapped[str] = mapped_column(String(30), default="EMPLOYEE", nullable=False, index=True)
    # Optional elevated business role: DEPARTMENT_MANAGER | HR_ADMIN |
    # ORGANIZATION_OWNER. NULL = plain employee with base self-service access.
    business_role: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    # Where the business role applies: SELF | DEPARTMENT | UNIT | ORGANIZATION.
    access_scope: Mapped[str] = mapped_column(String(20), default="SELF", server_default="SELF", nullable=False)
    # Scope identifier: unit_id for UNIT scope, department_id for DEPARTMENT
    # scope, NULL for SELF and ORGANIZATION. NULL for a scoped role resolves to
    # the employee's own unit/department.
    access_scope_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Basic Profile
    first_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    official_email: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    personal_email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    marital_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    blood_group: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # Emergency Contact
    emergency_contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    emergency_contact_relation: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Address
    current_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    permanent_address: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Identity & Statutory
    pan_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    aadhaar_number: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Bank Details
    bank_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    bank_account_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    bank_ifsc_code: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Organization & Hierarchy
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id"), nullable=True, index=True)
    designation_id: Mapped[int | None] = mapped_column(
        ForeignKey("designations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    designation: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )  # cached title for backwards compatibility
    reporting_manager_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"), nullable=True)

    # Employment Details
    date_of_joining: Mapped[date | None] = mapped_column(Date, nullable=True)
    employment_type: Mapped[str] = mapped_column(String(30), default="PERMANENT", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    biometric_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    monthly_salary: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    overtime_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Separation Details
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, onupdate=now_ist)

    user: Mapped[User | None] = relationship("User")
    department: Mapped[Department | None] = relationship(back_populates="employees")
    unit: Mapped[Unit | None] = relationship()
    designation_rel: Mapped[Designation | None] = relationship(back_populates="employees")
    shift: Mapped[Shift | None] = relationship()
    reporting_manager: Mapped[Employee | None] = relationship(
        "Employee", remote_side=[id], back_populates="direct_reports"
    )
    direct_reports: Mapped[list[Employee]] = relationship("Employee", back_populates="reporting_manager")
    work_history: Mapped[list[EmployeeWorkHistory]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )


class EmployeeWorkHistory(Base):
    """Records internal movements: transfer between units/departments, promotions, designation changes."""

    __tablename__ = "employee_work_histories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id", ondelete="SET NULL"), nullable=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    designation_id: Mapped[int | None] = mapped_column(
        ForeignKey("designations.id", ondelete="SET NULL"), nullable=True
    )
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    remarks: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)

    employee: Mapped[Employee] = relationship(back_populates="work_history")
    unit: Mapped[Unit | None] = relationship()
    department: Mapped[Department | None] = relationship()
    designation: Mapped[Designation | None] = relationship()


Index("ix_employees_status_unit", Employee.status, Employee.unit_id)
Index("ix_employees_status_dept", Employee.status, Employee.department_id)


# -----------------------------------------------------------------------------
# Shifts, Holidays, Weekly Offs
# -----------------------------------------------------------------------------


