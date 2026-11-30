"""Add full address columns to units table."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = "h9c0d1e2f3a4"
down_revision: str | None = "g8b9c0d1e2f3"
branch_labels = None
depends_on = None

UNIT_ADDRESS_COLUMNS: tuple[tuple[str, sa.types.TypeEngine], ...] = (
    ("address_line1", sa.String(length=255)),
    ("address_line2", sa.String(length=255)),
    ("state", sa.String(length=100)),
    ("country", sa.String(length=100)),
    ("postal_code", sa.String(length=20)),
)


def upgrade() -> None:
    connection = op.get_bind()
    existing = {column["name"] for column in sa.inspect(connection).get_columns("units")}
    for name, col_type in UNIT_ADDRESS_COLUMNS:
        if name not in existing:
            op.add_column("units", sa.Column(name, col_type, nullable=True))


def downgrade() -> None:
    connection = op.get_bind()
    existing = {column["name"] for column in sa.inspect(connection).get_columns("units")}
    for name, _col_type in reversed(UNIT_ADDRESS_COLUMNS):
        if name in existing:
            op.drop_column("units", name)
