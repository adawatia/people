"""Add approval flow matrix assignments and decouple reusable flow templates.

Revision ID: a0b1c2d3e4f5
Revises: 9f1a2b3c4d5e
Create Date: 2026-11-28 23:32:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "a0b1c2d3e4f5"
down_revision: str | None = "9f1a2b3c4d5e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("uq_approval_flows_active_scope", table_name="approval_flows")

    op.create_table(
        "approval_flow_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("workflow_type", sa.String(length=40), nullable=False),
        sa.Column("flow_id", sa.Integer(), nullable=False),
        sa.Column("scope_type", sa.String(length=20), nullable=False),
        sa.Column("scope_id", sa.Integer(), nullable=True),
        sa.Column("requester_role", sa.String(length=30), nullable=False),
        sa.Column("designation_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.user_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["designation_id"], ["designations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["flow_id"], ["approval_flows.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_approval_flow_assignments_flow_id",
        "approval_flow_assignments",
        ["flow_id"],
        unique=False,
    )
    op.create_index(
        "ix_approval_flow_assignments_lookup",
        "approval_flow_assignments",
        ["workflow_type", "scope_type", "scope_id", "requester_role", "is_active"],
        unique=False,
    )
    op.create_index(
        "uq_approval_flow_assignments_matrix",
        "approval_flow_assignments",
        [
            "workflow_type",
            "scope_type",
            sa.text("COALESCE(scope_id, 0)"),
            "requester_role",
            sa.text("COALESCE(designation_id, 0)"),
        ],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )

    # Backfill existing flows into approval_flow_assignments
    op.execute(
        """
        INSERT INTO approval_flow_assignments (
            workflow_type, flow_id, scope_type, scope_id, requester_role,
            designation_id, is_active, created_by_user_id, created_at, updated_at
        )
        SELECT
            workflow_type, id, scope_type, scope_id, 'ANY',
            NULL, is_active, created_by_user_id, created_at, updated_at
        FROM approval_flows
        WHERE is_active IS TRUE
        """
    )


def downgrade() -> None:
    op.drop_index("uq_approval_flow_assignments_matrix", table_name="approval_flow_assignments")
    op.drop_index("ix_approval_flow_assignments_lookup", table_name="approval_flow_assignments")
    op.drop_index("ix_approval_flow_assignments_flow_id", table_name="approval_flow_assignments")
    op.drop_table("approval_flow_assignments")
    op.create_index(
        "uq_approval_flows_active_scope",
        "approval_flows",
        ["workflow_type", "scope_type", sa.text("COALESCE(scope_id, 0)")],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )
