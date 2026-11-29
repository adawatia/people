from __future__ import annotations

from sqlalchemy import Engine, inspect

PRESERVED_TABLES = frozenset({"alembic_version", "users"})


def clean_application_tables(engine: Engine, schema: str = "public") -> None:
    """Truncate all application tables while preserving Alembic and Super Admin."""
    with engine.connect() as conn:
        all_tables = sorted(t for t in inspect(conn).get_table_names(schema=schema) if t not in PRESERVED_TABLES)
    if not all_tables:
        return

    quote = engine.dialect.identifier_preparer.quote
    quote_schema = engine.dialect.identifier_preparer.quote_schema
    q_tables = ", ".join(f"{quote_schema(schema)}.{quote(t)}" for t in all_tables)

    with engine.begin() as conn:
        conn.exec_driver_sql(f"TRUNCATE TABLE {q_tables} RESTART IDENTITY CASCADE")
        users_table = f"{quote_schema(schema)}.{quote('users')}"
        conn.exec_driver_sql(f"DELETE FROM {users_table} WHERE is_superuser IS NOT TRUE")
    print(f"Cleaned {len(all_tables)} application tables and preserved Super Admin accounts.")


