"""Scoped, replay-protected authentication for ERP integration clients.

Nonce replay protection is provided by ``core.erp_nonce_store``.  In production
that module uses a shared Redis client (SET NX EX) so a signed request can be
accepted exactly once across every API worker.  In development or when no Redis
is configured it falls back to a process-local memory store.

Production failure mode: if Redis is unavailable the nonce store raises
``NonceStoreError``, which is mapped to 503 here so a transient Redis outage
does not silently allow replays."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import time
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.audit import record_audit_event
from core.database import get_async_session
from core.erp_nonce_store import NonceStoreError, get_global_nonce_store
from core.request_context import client_ip as request_client_ip
from core.settings import get_settings

logger = logging.getLogger("hrms.security")
_CLIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,100}$")


@dataclass(frozen=True)
class ErpPrincipal:
    client_id: str
    scopes: frozenset[str]


def _clients() -> dict[str, dict]:
    raw = get_settings().erp_api_clients.strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("ERP_API_CLIENTS must be valid JSON") from exc
    if not isinstance(value, dict):
        raise TypeError("ERP_API_CLIENTS must be a JSON object keyed by client id")
    return value


def _deny(
    request: Request,
    reason: str,
    *,
    detail: str = "Could not validate ERP credentials",
    client_id: str | None = None,
    status_code: int = status.HTTP_403_FORBIDDEN,
) -> HTTPException:
    route = request.scope.get("route")
    logger.warning(
        "erp_auth_denied",
        extra={
            "event": "erp_auth_denied",
            "reason": reason,
            "method": request.method,
            "route_template": getattr(route, "path", "unmatched"),
            "client_id": client_id,
            "client_ip": request_client_ip(request),
        },
    )
    return HTTPException(status_code=status_code, detail=detail)


def _nonce_consume_failure_status(reason: str) -> int:
    """Map a nonce-store failure to an HTTP status for the ERP auth layer.

    * A clean replay (nonce already used) → 409 so the caller can distinguish
      it from a bad signature.
    * A store outage or misconfiguration in production → 503 so operators see
      that the request was not authenticated rather than silently accepted.
    """
    if reason == "replay":
        return status.HTTP_409_CONFLICT
    return status.HTTP_503_SERVICE_UNAVAILABLE


async def authenticate_erp_client(
    request: Request,
    client_id: str | None = Header(None, alias="X-ERP-Client-ID"),
    timestamp: str | None = Header(None, alias="X-ERP-Timestamp", description="Unix timestamp in seconds"),
    nonce: str | None = Header(None, alias="X-ERP-Nonce", min_length=16, max_length=128),
    signature: str | None = Header(None, alias="X-ERP-Signature", description="Lowercase hex HMAC-SHA256"),
    session: AsyncSession = Depends(get_async_session),
) -> ErpPrincipal:
    settings = get_settings()
    if not all((client_id, timestamp, nonce, signature)):
        raise _deny(request, "missing_credentials")
    if not 16 <= len(nonce) <= 128:
        raise _deny(request, "invalid_nonce")
    try:
        sent_at = int(timestamp)
    except ValueError as exc:
        raise _deny(request, "invalid_timestamp") from exc
    now = int(time.time())
    if abs(now - sent_at) > settings.erp_signature_max_age_seconds:
        raise _deny(request, "timestamp_outside_window", detail="ERP request timestamp is outside the accepted window")

    config = _clients().get(client_id)
    if not isinstance(config, dict):
        raise _deny(request, "unknown_client")
    if not _CLIENT_ID_PATTERN.fullmatch(client_id):
        raise _deny(request, "invalid_client_id")
    safe_client_id = client_id
    secret = str(config.get("secret", ""))
    scopes = config.get("scopes", [])
    if len(secret) < 32 or not isinstance(scopes, list):
        raise _deny(request, "invalid_client_configuration", client_id=safe_client_id)

    body_hash = hashlib.sha256(await request.body()).hexdigest()
    # URL.path is decoded by ASGI; clients sign the encoded path actually sent.
    raw_path = request.scope.get("raw_path")
    try:
        path = raw_path.decode("ascii") if raw_path is not None else request.url.path
    except UnicodeDecodeError as exc:
        raise _deny(request, "invalid_request_target", client_id=safe_client_id) from exc
    target = path + (f"?{request.url.query}" if request.url.query else "")
    canonical = f"{request.method.upper()}\n{target}\n{timestamp}\n{nonce}\n{body_hash}"
    expected = hmac.new(secret.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    if not re.fullmatch(r"[0-9a-fA-F]{64}", signature) or not hmac.compare_digest(signature.lower(), expected):
        raise _deny(request, "invalid_signature", client_id=safe_client_id)
    store = get_global_nonce_store()
    try:
        # Future-dated requests remain valid longer than one clock-skew window.
        # Retain the nonce through the inclusive last accepted timestamp second.
        nonce_ttl = sent_at + settings.erp_signature_max_age_seconds - now + 1
        consumed = await store.consume(client_id, nonce, nonce_ttl)
    except NonceStoreError as exc:
        # Production store cannot operate: do not accept the request and do not
        # pretend it is a clean replay.
        logger.error(
            "erp_auth_denied",
            extra={
                "event": "erp_auth_denied",
                "reason": "nonce_store_unavailable",
                "method": request.method,
                "route_template": getattr(request.scope.get("route"), "path", "unmatched"),
                "client_id": safe_client_id,
                "client_ip": request_client_ip(request),
                "error_class": type(exc).__name__,
            },
        )
        raise HTTPException(
            status_code=_nonce_consume_failure_status("store_unavailable"),
            detail="ERP nonce store unavailable",
        ) from exc

    if not consumed:
        raise _deny(
            request,
            "nonce_replay",
            detail="ERP request nonce was already used",
            client_id=safe_client_id,
            status_code=status.HTTP_409_CONFLICT,
        )

    principal = ErpPrincipal(client_id=client_id, scopes=frozenset(str(scope) for scope in scopes))
    await record_audit_event(
        session,
        actor=None,
        action="ERP_REQUEST_AUTHENTICATED",
        entity_type="erp_client",
        entity_id=client_id,
        filters={
            "method": request.method,
            "route_template": getattr(request.scope.get("route"), "path", "unmatched"),
            "scopes": sorted(principal.scopes),
        },
        request_id=getattr(request.state, "request_id", None),
        ip_address=request_client_ip(request),
    )
    return principal


def require_erp_scope(scope: str):
    async def dependency(
        principal: ErpPrincipal = Depends(authenticate_erp_client), request: Request = None
    ) -> ErpPrincipal:
        if "*" not in principal.scopes and scope not in principal.scopes:
            route = request.scope.get("route") if request is not None else None
            logger.warning(
                "erp_auth_denied",
                extra={
                    "event": "erp_auth_denied",
                    "reason": "insufficient_scope",
                    "method": request.method if request is not None else None,
                    "route_template": getattr(route, "path", "unmatched"),
                    "client_id": principal.client_id,
                    "client_ip": request_client_ip(request),
                },
            )
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ERP client lacks the required scope")
        return principal

    return dependency
