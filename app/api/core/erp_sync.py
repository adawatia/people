from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Department, Designation, Employee, Shift, Unit


class UnresolvedErpReferenceError(HTTPException):
    """A retryable reference to ERP-owned data that has not arrived yet."""

    def __init__(self, kind: str, erp_id: str) -> None:
        self.code = f"UNKNOWN_{kind.upper()}_ERP_ID"
        super().__init__(status_code=422, detail=f"Unknown {kind}_erp_id: {erp_id}")


_REFERENCE_MODELS = {
    "unit": Unit,
    "department": Department,
    "designation": Designation,
    "shift": Shift,
    "employee": Employee,
}


async def resolve_erp_ids(session: AsyncSession, kind: str, erp_ids: set[str] | list[str]) -> dict[str, int]:
    """Resolve a set of ERP identities with one indexed IN query."""
    keys = set(erp_ids)
    if not keys:
        return {}
    model = _REFERENCE_MODELS[kind]
    rows = await session.execute(select(model.erp_id, model.id).where(model.erp_id.in_(keys)))
    return {erp_id: local_id for erp_id, local_id in rows if erp_id is not None}


async def _resolve_one(session: AsyncSession, kind: str, erp_id: str | None) -> int | None:
    if erp_id is None:
        return None
    resolved = await resolve_erp_ids(session, kind, {erp_id})
    if erp_id not in resolved:
        raise UnresolvedErpReferenceError(kind, erp_id)
    return resolved[erp_id]


async def resolve_unit_id(session: AsyncSession, erp_id: str | None) -> int | None:
    return await _resolve_one(session, "unit", erp_id)


async def resolve_department_id(session: AsyncSession, erp_id: str | None) -> int | None:
    return await _resolve_one(session, "department", erp_id)


async def resolve_designation_id(session: AsyncSession, erp_id: str | None) -> int | None:
    return await _resolve_one(session, "designation", erp_id)


async def resolve_shift_id(session: AsyncSession, erp_id: str | None) -> int | None:
    return await _resolve_one(session, "shift", erp_id)


async def resolve_employee_id(session: AsyncSession, erp_id: str | None) -> int | None:
    return await _resolve_one(session, "employee", erp_id)


class ErpReferenceMap:
    """Batch-prefetched local IDs keyed by ERP identity."""

    def __init__(self, **maps: dict[str, int]) -> None:
        self._maps = maps

    @classmethod
    async def create(cls, session: AsyncSession, **references: set[str] | list[str]) -> ErpReferenceMap:
        maps = {kind: await resolve_erp_ids(session, kind, keys) for kind, keys in references.items()}
        return cls(**maps)

    def get(self, kind: str, erp_id: str | None, *, required: bool = False) -> int | None:
        if erp_id is None:
            return None
        value = self._maps.get(kind, {}).get(erp_id)
        if value is None and required:
            raise UnresolvedErpReferenceError(kind, erp_id)
        return value

    def resolve_units(self, erp_id: str | None, *, required: bool = False) -> int | None:
        return self.get("unit", erp_id, required=required)

    def resolve_departments(self, erp_id: str | None, *, required: bool = False) -> int | None:
        return self.get("department", erp_id, required=required)

    def resolve_designations(self, erp_id: str | None, *, required: bool = False) -> int | None:
        return self.get("designation", erp_id, required=required)

    def resolve_shifts(self, erp_id: str | None, *, required: bool = False) -> int | None:
        return self.get("shift", erp_id, required=required)

    def resolve_employees(self, erp_id: str | None, *, required: bool = False) -> int | None:
        return self.get("employee", erp_id, required=required)


def error_text(detail: object) -> str:
    """Flatten a raised error's detail into one string for a bulk failure row."""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, dict):
        reason = detail.get("reason") or detail.get("message") or detail.get("code")
        if reason:
            return str(reason)
    if isinstance(detail, list):
        messages = [str(item.get("msg", item)) if isinstance(item, dict) else str(item) for item in detail]
        if messages:
            return "; ".join(messages)
    return str(detail)


async def acquire_erp_upsert_lock(session: AsyncSession, entity: str, erp_id: str) -> None:
    """Serialize concurrent upserts for one ERP identity within the transaction."""
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
        {"lock_key": f"people-erp:{entity}:{erp_id}"},
    )


async def acquire_erp_upsert_locks(session: AsyncSession, entity: str, keys: list[str]) -> None:
    """Serialize concurrent upserts for many identities in one round trip.

    Bulk ingestion must not issue one lock query per row. The keys are sorted
    before locking so two overlapping chunks take the same advisory locks in the
    same order and cannot deadlock.
    """
    lock_keys = sorted({f"people-erp:{entity}:{key}" for key in keys})
    if not lock_keys:
        return
    await session.execute(
        text(
            "SELECT pg_advisory_xact_lock(hashtextextended(lock_key, 0)) "
            "FROM unnest(CAST(:lock_keys AS text[])) AS lock_key"
        ),
        {"lock_keys": lock_keys},
    )
