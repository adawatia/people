from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base, now_ist

if TYPE_CHECKING:
    from db.models.employee import Employee
    from db.models.org import Designation


class ApprovalFlow(Base):
    """Configurable approval workflow template (reusable across assignments)."""

    __tablename__ = "approval_flows"
    __table_args__ = (
        Index("ix_approval_flows_lookup", "workflow_type", "scope_type", "scope_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_type: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(400), nullable=True)
    scope_type: Mapped[str] = mapped_column(String(20), default="ORGANIZATION", nullable=False)
    scope_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_ist, onupdate=now_ist, nullable=False
    )

    steps: Mapped[list[ApprovalFlowStep]] = relationship(
        back_populates="flow",
        cascade="all, delete-orphan",
        order_by="ApprovalFlowStep.step_order",
    )
    assignments: Mapped[list[ApprovalFlowAssignment]] = relationship(
        back_populates="flow",
        cascade="all, delete-orphan",
    )


class ApprovalFlowAssignment(Base):
    """Matrix rule binding (workflow, unit/department, role, designation) -> ApprovalFlow."""

    __tablename__ = "approval_flow_assignments"
    __table_args__ = (
        Index("ix_approval_flow_assignments_lookup", "workflow_type", "scope_type", "scope_id", "requester_role", "is_active"),
        Index(
            "uq_approval_flow_assignments_matrix",
            "workflow_type",
            "scope_type",
            text("COALESCE(scope_id, 0)"),
            "requester_role",
            text("COALESCE(designation_id, 0)"),
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_type: Mapped[str] = mapped_column(String(40), nullable=False)
    flow_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("approval_flows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scope_type: Mapped[str] = mapped_column(String(20), default="ORGANIZATION", nullable=False)
    scope_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requester_role: Mapped[str] = mapped_column(String(30), default="ANY", nullable=False)
    designation_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("designations.id", ondelete="CASCADE"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_ist, onupdate=now_ist, nullable=False
    )

    flow: Mapped[ApprovalFlow] = relationship(back_populates="assignments")
    designation: Mapped[Designation | None] = relationship()


class ApprovalFlowStep(Base):
    """Ordered approver step belonging to an ApprovalFlow."""

    __tablename__ = "approval_flow_steps"
    __table_args__ = (
        UniqueConstraint("flow_id", "step_order", name="uq_approval_flow_steps_order"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    flow_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("approval_flows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    approver_type: Mapped[str] = mapped_column(String(30), nullable=False)
    specific_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)

    flow: Mapped[ApprovalFlow] = relationship(back_populates="steps")
    specific_employee: Mapped[Employee | None] = relationship(foreign_keys=[specific_employee_id])


class ApprovalInstance(Base):
    """Snapshotted approval chain attached to a submitted request."""

    __tablename__ = "approval_instances"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", name="uq_approval_instances_entity"),
        Index("ix_approval_instances_status", "entity_type", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    flow_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("approval_flows.id", ondelete="SET NULL"), nullable=True
    )
    flow_name: Mapped[str] = mapped_column(String(120), nullable=False)
    current_step_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_steps: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    steps: Mapped[list[ApprovalStepExecution]] = relationship(
        back_populates="instance",
        cascade="all, delete-orphan",
        order_by="ApprovalStepExecution.step_order",
    )


class ApprovalStepExecution(Base):
    """Per-step execution state within an ApprovalInstance."""

    __tablename__ = "approval_step_executions"
    __table_args__ = (
        UniqueConstraint("instance_id", "step_order", name="uq_approval_step_executions_order"),
        Index("ix_approval_step_executions_pending_emp", "status", "resolved_approver_employee_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("approval_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    approver_type: Mapped[str] = mapped_column(String(30), nullable=False)
    specific_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    resolved_approver_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="WAITING", nullable=False)
    acted_by_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    acted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(String(500), nullable=True)

    instance: Mapped[ApprovalInstance] = relationship(back_populates="steps")
    resolved_approver: Mapped[Employee | None] = relationship(foreign_keys=[resolved_approver_employee_id])
    acted_by_employee: Mapped[Employee | None] = relationship(foreign_keys=[acted_by_employee_id])
