"""Add composite and filter indexes for hot query paths."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "g8b9c0d1e2f3"
down_revision: str | tuple[str, ...] | None = ("f7a8b9c0d1e2", "b1c2d3e4f5a6")
branch_labels = None
depends_on = None


INDEXES: tuple[tuple[str, str, list[str]], ...] = (
    ("ix_employees_status_unit", "employees", ["status", "unit_id"]),
    ("ix_employees_status_dept", "employees", ["status", "department_id"]),
    ("ix_attendance_records_date_status", "attendance_records", ["attendance_date", "status"]),
    ("ix_attendance_records_emp_date", "attendance_records", ["employee_id", "attendance_date"]),
    ("ix_attendance_corrections_status_req", "attendance_correction_requests", ["status", "requested_at"]),
    ("ix_attendance_corrections_record_id", "attendance_correction_requests", ["attendance_record_id"]),
    ("ix_leave_applications_status_applied", "leave_applications", ["status", "applied_at"]),
    (
        "ix_leave_applications_emp_status_dates",
        "leave_applications",
        ["employee_id", "status", "from_date", "to_date"],
    ),
    ("ix_overtime_records_status_emp", "overtime_records", ["status", "employee_id"]),
    ("ix_overtime_records_record_id", "overtime_records", ["attendance_record_id"]),
    (
        "ix_work_arrangements_status_emp_created",
        "work_arrangement_requests",
        ["status", "employee_id", "created_at"],
    ),
    ("ix_notification_receipts_user_notif", "notification_receipts", ["user_id", "notification_id"]),
)


def upgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    existing_by_table: dict[str, set[str]] = {}
    for index_name, table_name, columns in INDEXES:
        if table_name not in existing_by_table:
            existing_by_table[table_name] = {idx["name"] for idx in inspector.get_indexes(table_name)}
        if index_name not in existing_by_table[table_name]:
            op.create_index(index_name, table_name, columns, unique=False)


def downgrade() -> None:
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    existing_by_table: dict[str, set[str]] = {}
    for index_name, table_name, _columns in reversed(INDEXES):
        if table_name not in existing_by_table:
            existing_by_table[table_name] = {idx["name"] for idx in inspector.get_indexes(table_name)}
        if index_name in existing_by_table[table_name]:
            op.drop_index(index_name, table_name=table_name)
