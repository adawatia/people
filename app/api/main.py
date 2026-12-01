import asyncio
import os
import sys
import time
import uuid
import warnings
from contextlib import asynccontextmanager

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


# Suppress known non-blocking deprecation warnings from third-party dependencies
warnings.filterwarnings("ignore", category=DeprecationWarning, message=r".*iscoroutinefunction.*")
warnings.filterwarnings("ignore", category=DeprecationWarning, message=r".*on_event is deprecated.*")
from datetime import UTC, datetime

from fastapi import APIRouter, FastAPI, HTTPException, Request

from core.auth import (
    limiter,
    setup_rate_limits,
)
from core.database import auth_engine, check_database_connection, get_engine
from core.erp_nonce_store import NonceStore, set_global_nonce_store
from core.logging import normalize_request_id, request_id_context, setup_logging
from core.request_context import client_ip as request_client_ip
from core.settings import get_settings
from routers import auth_mfa, auth_sessions

APP_START_TIME = time.monotonic()

settings = get_settings()
settings.validate_runtime_secrets()
logger = setup_logging(settings)
# Non-fatal hardening reminders (per-worker throttling, MFA disabled, ...) so an
# operator learns about a weakened posture from the logs rather than an incident.
for _warning in settings.security_warnings():
    logger.warning("security configuration", extra={"event": "security_config_warning", "reason": _warning})


@asynccontextmanager
async def lifespan(_: FastAPI):
    from db.seed import create_db_and_tables, ensure_seed_data
    from utils.notifications_cleanup import notification_cleanup_loop

    logger.info("Starting HRMS API")
    # Schema changes are applied by Alembic in the release process.  ``create_all``
    # remains a development convenience only; it cannot safely evolve a live DB.
    # Use the single ``is_development`` definition so ``ENVIRONMENT=local`` behaves
    # like every other development profile (it already bypasses the production
    # secret checks and exposes the API docs).
    is_development = settings.is_development
    if is_development:
        await create_db_and_tables()
    # A production release must run Alembic first. Seeding is opt-in there so
    # an API worker cannot unexpectedly create a privileged account.
    if is_development or settings.bootstrap_seed_data:
        await ensure_seed_data()

    # ERP nonce store shared Redis client.
    # In production AUTH_THROTTLE_BACKEND=redis means the auth throttle and the
    # ERP nonce store both rely on Redis.  The nonce store does not open its own
    # connection per request; instead the lifespan creates one shared client and
    # wires it in.  When Redis is unavailable in production the store raises on
    # first use (fail closed) rather than silently accepting replays.
    nonce_store: NonceStore | None = None
    if settings.auth_throttle_backend == "redis" and settings.redis_url:
        import redis.asyncio as redis_mod

        redis_client = redis_mod.Redis.from_url(
            settings.redis_url, encoding="utf-8", decode_responses=True
        )
        nonce_store = NonceStore(redis=redis_client)
        nonce_store.configure_production(redis_client)
        logger.info("ERP nonce store wired to shared Redis client")
    else:
        nonce_store = NonceStore()
    # Publish the store the request path uses; otherwise ``get_global_nonce_store``
    # hands out a separate in-memory instance and Redis replay protection is
    # never actually consulted.
    set_global_nonce_store(nonce_store)

    # Start the background task for cleaning up notifications
    cleanup_task = asyncio.create_task(notification_cleanup_loop())

    yield

    logger.info("Shutting down HRMS API")
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass
    if nonce_store is not None:
        await nonce_store.close()
    await auth_engine.dispose()
    # The sync health-check pool is lazy; avoid creating it merely to close it.
    if get_engine.cache_info().currsize:
        get_engine().dispose()
        get_engine.cache_clear()


from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="HRMS API",
    version="0.1.0",
    description="People HRMS API. ERP is the source of truth for employee and organization master data.",
    docs_url="/docs" if settings.internal_docs_enabled else None,
    redoc_url="/redoc" if settings.internal_docs_enabled else None,
    openapi_url="/openapi.json" if settings.internal_docs_enabled else None,
    lifespan=lifespan,
    openapi_tags=[
        {"name": "auth-employee", "description": "Regular employee login using Indian mobile number and password."},
        {"name": "auth-super-admin", "description": "Technical Super Admin login using username and password only."},
        {"name": "auth-account", "description": "Authenticated account password and username management."},
        {
            "name": "auth-session",
            "description": "Short-lived access tokens, rotating refresh sessions and signed-in devices.",
        },
        {"name": "auth-hr", "description": "HR Admin temporary password operations for employee accounts."},
        {
            "name": "account",
            "description": "The authenticated account profile and permissions. Employee provisioning is ERP-only.",
        },
        {
            "name": "employees",
            "description": "Read and manage employee operational records. Creation and identity provisioning are ERP-only.",
        },
        {"name": "dashboard", "description": "Operational and technical administration dashboard metrics."},
        {"name": "notifications", "description": "In-app notifications."},
    ],
)

# The parent lifespan owns the database pools, nonce store, and background tasks.
erp_app = FastAPI(
    title="ERP Sync API",
    version="1.0.0",
    description="Client ERP synchronization API. Sign the full /erp/v1 request path, including its query string.",
    openapi_tags=[
        {"name": "erp-employees", "description": "ERP-only employee and linked-user provisioning and synchronization."},
        {"name": "erp-organization", "description": "ERP-only updates for the single organization record."},
        {"name": "erp-units", "description": "ERP-only unit upserts and retirement."},
        {"name": "erp-departments", "description": "ERP-only department upserts and retirement."},
        {
            "name": "erp-designations",
            "description": "ERP-only designation upserts and retirement.",
        },
        {
            "name": "erp-attendance",
            "description": "ERP-only attendance punches, records, corrections, and reconciliation.",
        },
        {"name": "erp-shifts", "description": "ERP-only shifts and employee shift assignments."},
        {"name": "erp-holidays", "description": "ERP-only organization-wide holiday synchronization."},
        {"name": "erp-overtime", "description": "ERP-only overtime record synchronization."},
        {"name": "erp-leaves", "description": "ERP leave status change feed and acknowledgements."},
        {"name": "erp-operations", "description": "ERP synchronization status and reconciliation."},
    ],
)

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8081,http://127.0.0.1:8081,http://localhost:3000,http://127.0.0.1:3000,http://localhost:19006,http://127.0.0.1:19006",
    ).split(",")
    if origin.strip()
]
# Middleware is configured explicitly on both independent applications.
# SlowAPI skips mounts on the parent and checks the resolved ERP route on the child.
for application in (app, erp_app):
    application.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_origin_regex=(
            r"^https?://(localhost|127\.0\.0\.1|10\.0\.2\.2|192\.168\.\d+\.\d+)(:\d+)?$"
            if settings.is_development
            else None
        ),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    setup_rate_limits(application)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    # Preserve a safe gateway id, otherwise mint one. The context variable makes
    # it available to service and security logs emitted during this request.
    correlation_id = normalize_request_id(request.headers.get("x-request-id")) or uuid.uuid4().hex
    context_token = request_id_context.set(correlation_id)
    request.state.request_id = correlation_id
    common = {
        "method": request.method,
        "client_ip": request_client_ip(request),
        "request_id": correlation_id,
    }
    logger.info("request_started", extra={"event": "request_started", **common})

    try:
        try:
            response = await call_next(request)
        except Exception:
            route = request.scope.get("route")
            logger.exception(
                "request_failed",
                extra={
                    "event": "request_failed",
                    **common,
                    "route_template": getattr(route, "path", "unmatched"),
                    "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                },
            )
            raise

        response.headers["X-Request-ID"] = correlation_id
        route = request.scope.get("route")
        if response.status_code >= 500:
            log_method = logger.error
        elif response.status_code >= 400:
            log_method = logger.warning
        else:
            log_method = logger.info
        log_method(
            "request_completed",
            extra={
                "event": "request_completed",
                **common,
                "route_template": getattr(route, "path", "unmatched"),
                "status_code": response.status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000, 2),
            },
        )
        return response
    finally:
        request_id_context.reset(context_token)


from routers import (
    approval_flows,
    attendance,
    audit,
    auth_login,
    dashboard,
    designations,
    employees,
    holidays,
    leaves,
    notifications,
    org,
    overtime,
    reports,
    shifts,
    users,
    work_arrangements,
)
from routers.erp import (
    attendance_router as erp_attendance_router,
)
from routers.erp import (
    employees_router as erp_employees_router,
)
from routers.erp import (
    holidays_router as erp_holidays_router,
)
from routers.erp import (
    leaves_router as erp_leaves_router,
)
from routers.erp import (
    master_data_router as erp_master_data_router,
)
from routers.erp import (
    operations_router as erp_operations_router,
)
from routers.erp import (
    overtime_router as erp_overtime_router,
)
from routers.erp import (
    shifts_router as erp_shifts_router,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(audit.router)
api_router.include_router(users.router)
api_router.include_router(notifications.router)
api_router.include_router(auth_login.router)
api_router.include_router(auth_mfa.router)
api_router.include_router(auth_sessions.router)
api_router.include_router(dashboard.router)
api_router.include_router(org.router)
api_router.include_router(designations.router)
api_router.include_router(employees.router)
api_router.include_router(shifts.router)
api_router.include_router(holidays.router)
api_router.include_router(attendance.router)
api_router.include_router(leaves.router)
api_router.include_router(overtime.router)
api_router.include_router(work_arrangements.router)
api_router.include_router(approval_flows.router)
api_router.include_router(reports.router)

app.include_router(api_router)

# Only ERP routers belong to the mounted application.
erp_router = APIRouter(prefix="/v1")
erp_router.include_router(auth_login.erp_router)
erp_router.include_router(erp_attendance_router)
erp_router.include_router(erp_shifts_router)
erp_router.include_router(erp_leaves_router)
erp_router.include_router(erp_holidays_router)
erp_router.include_router(erp_overtime_router)
erp_router.include_router(erp_employees_router)
erp_router.include_router(erp_master_data_router)
erp_router.include_router(erp_operations_router)
erp_app.include_router(erp_router)
app.mount("/erp", erp_app)


_internal_openapi = app.openapi
_erp_openapi = erp_app.openapi


def custom_openapi() -> dict:
    if app.openapi_schema:
        return app.openapi_schema
    schema = _internal_openapi()
    schemes = schema.setdefault("components", {}).setdefault("securitySchemes", {})
    schemes["SuperAdminOAuth2"] = {
        "type": "oauth2",
        "flows": {"password": {"scopes": {}, "tokenUrl": "/api/v1/auth/super-admin/login"}},
        "description": "Super Admin username/password flow. Use the returned access token as Bearer authentication.",
    }
    for path_item in schema.get("paths", {}).values():
        for operation in path_item.values():
            if not isinstance(operation, dict):
                continue
            security = operation.get("security", [])
            if any("OAuth2PasswordBearer" in item for item in security):
                operation["security"] = [{"OAuth2PasswordBearer": []}, {"SuperAdminOAuth2": []}]
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi


def erp_openapi() -> dict:
    if erp_app.openapi_schema:
        return erp_app.openapi_schema
    schema = _erp_openapi()
    schemes = schema.setdefault("components", {}).setdefault("securitySchemes", {})
    schemes["ErpHmac"] = {
        "type": "apiKey",
        "in": "header",
        "name": "X-ERP-Signature",
        "description": (
            "HMAC-SHA256 over METHOD, path with query, X-ERP-Timestamp, X-ERP-Nonce, and the SHA-256 body hash, "
            "joined by newlines. X-ERP-Client-ID, X-ERP-Timestamp, X-ERP-Nonce, and X-ERP-Signature are all required. "
        ),
    }
    if settings.is_development:
        schemes["ErpDevApiKey"] = {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key",
            "description": (
                "Development-only static API key matching ERP_API_KEY in .env "
                "(accepted only when ENVIRONMENT is development, dev, test, or local)."
            ),
        }
    for path_item in schema.get("paths", {}).values():
        for method, operation in path_item.items():
            if method not in {"get", "put", "post", "delete", "patch", "options", "head", "trace"}:
                continue
            operation["security"] = [{"ErpHmac": []}]
            if settings.is_development:
                operation["security"].append({"ErpDevApiKey": []})
            else:
                operation["parameters"] = [
                    parameter for parameter in operation.get("parameters", [])
                    if parameter.get("name", "").lower() != "x-api-key"
                ]
    erp_app.openapi_schema = schema
    return schema


erp_app.openapi = erp_openapi



@app.get("/")
def root() -> dict[str, str]:
    return {"message": "HRMS API"}


@app.get("/health")
@limiter.limit("10/minute")
def health(request: Request) -> dict[str, object]:
    started = time.perf_counter()
    db_status = "unknown"
    db_detail = "not checked"
    try:
        check_database_connection()
        db_status = "connected"
        db_detail = "database reachable"
    except Exception as exc:  # pragma: no cover - defensive runtime guard
        db_status = "disconnected"
        logger.error("health database check failed", exc_info=exc)
        db_detail = "database unavailable"

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    uptime_seconds = round(time.monotonic() - APP_START_TIME, 3)

    status_code = "ok" if db_status == "connected" else "degraded"
    return {
        "status": status_code,
        "service": "hrms-api",
        "timestamp": datetime.now(UTC).isoformat(),
        "uptime_seconds": uptime_seconds,
        "response_time_ms": elapsed_ms,
        "database": {
            "status": db_status,
            "detail": db_detail,
        },
    }


@app.get("/db-health")
def db_health() -> dict[str, str]:
    try:
        check_database_connection()
    except Exception as exc:
        logger.error("database health check failed", exc_info=exc)
        raise HTTPException(status_code=503, detail="database unavailable") from exc

    return {"database": "connected"}


def main() -> None:
    """Local entrypoint: `python main.py`. Mirrors `fastapi dev` defaults.

    Reload is scoped so runtime artefacts (logs, caches, venv) never trigger
    the watcher — the root cause of the previous infinite-reload loop.
    """

    import uvicorn

    app_settings = get_settings()
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level=str(app_settings.log_level or "info").lower(),
        reload_dirs=["."],
        reload_excludes=["logs/*", "*.log*", "__pycache__/*", ".venv/*", ".pytest_cache/*"],
    )


if __name__ == "__main__":
    main()
