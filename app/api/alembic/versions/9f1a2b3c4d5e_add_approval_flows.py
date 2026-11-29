"""Add configurable multi-step approval flows.

Revision ID: 9f1a2b3c4d5e
Revises: 3d4e5f607182
Create Date: 2026-11-28 23:10:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "9f1a2b3c4d5e"
down_revision: str | None = "3d4e5f607182"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "approval_flows",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workflow_type", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=400), nullable=True),
        sa.Column("scope_type", sa.String(length=20), nullable=False),
        sa.Column("scope_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_approval_flows_lookup",
        "approval_flows",
        ["workflow_type", "scope_type", "scope_id", "is_active"],
        unique=False,
    )
    op.create_index(
        "uq_approval_flows_active_scope",
        "approval_flows",
        ["workflow_type", "scope_type", sa.text("COALESCE(scope_id, 0)")],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )

    op.create_table(
        "approval_flow_steps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("flow_id", sa.Integer(), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("approver_type", sa.String(length=30), nullable=False),
        sa.Column("specific_employee_id", sa.Integer(), nullable=True),
        sa.Column("label", sa.String(length=120), nullable=True),
        sa.ForeignKeyConstraint(["flow_id"], ["approval_flows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["specific_employee_id"], ["employees.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("flow_id", "step_order", name="uq_approval_flow_steps_order"),
    )
    op.create_index("ix_approval_flow_steps_flow_id", "approval_flow_steps", ["flow_id"], unique=False)

    op.create_table(
        "approval_instances",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("flow_id", sa.Integer(), nullable=True),
        sa.Column("flow_name", sa.String(length=120), nullable=False),
        sa.Column("current_step_order", sa.Integer(), nullable=True),
        sa.Column("total_steps", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["flow_id"], ["approval_flows.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity_type", "entity_id", name="uq_approval_instances_entity"),
    )
    op.create_index("ix_approval_instances_status", "approval_instances", ["entity_type", "status"], unique=False)

    op.create_table(
        "approval_step_executions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("instance_id", sa.Integer(), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("approver_type", sa.String(length=30), nullable=False),
        sa.Column("specific_employee_id", sa.Integer(), nullable=True),
        sa.Column("resolved_approver_employee_id", sa.Integer(), nullable=True),
        sa.Column("label", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("acted_by_employee_id", sa.Integer(), nullable=True),
        sa.Column("acted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("remarks", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(["acted_by_employee_id"], ["employees.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["instance_id"], ["approval_instances.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_approver_employee_id"], ["employees.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["specific_employee_id"], ["employees.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instance_id", "step_order", name="uq_approval_step_executions_order"),
    )
    op.create_index("ix_approval_step_executions_instance_id", "approval_step_executions", ["instance_id"], unique=False)
    op.create_index(
        "ix_approval_step_executions_pending_emp",
        "approval_step_executions",
        ["status", "resolved_approver_employee_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_approval_step_executions_pending_emp", table_name="approval_step_executions")
    op.drop_index("ix_approval_step_executions_instance_id", table_name="approval_step_executions")
    op.drop_table("approval_step_executions")
    op.drop_index("ix_approval_instances_status", table_name="approval_instances")
    op.drop_table("approval_instances")
    op.drop_index("ix_approval_flow_steps_flow_id", table_name="approval_flow_steps")
    op.drop_table("approval_flow_steps")
    op.drop_index("uq_approval_flows_active_scope", table_name="approval_flows")
    op.drop_index("ix_approval_flows_lookup", table_name="approval_flows")
    op.drop_table("approval_flows")
