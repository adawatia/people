from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi_users.exceptions import InvalidPasswordException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import UserManager, get_user_manager
from core.auth_throttle import AuthThrottle, get_auth_throttle
from core.database import get_async_session
from core.request_context import client_ip, request_id
from core.settings import get_settings
from core.tokens import hash_refresh_token, token_fingerprint
from db.models import User
from routers.auth.helpers import PASSWORD_RECOVERY_GENERIC, account_key, normalize_business_identity
from routers.auth_sessions import guard_throttle, record_throttle_failure
from schemas.auth import (
    MessageResponse,
    PasswordRecoveryResetRequest,
    PasswordRecoveryStartRequest,
    PasswordRecoveryStartResponse,
    PasswordRecoveryVerifyRequest,
)
from services.auth_service import (
    TOTP_ALREADY_USED,
    AuthService,
)

router = APIRouter(prefix="/auth")

@router.post(
    "/password-recovery/start",
    response_model=PasswordRecoveryStartResponse,
    summary="Start password recovery with an authenticator",
)
async def start_password_recovery(
    payload: PasswordRecoveryStartRequest,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    throttle: AuthThrottle = Depends(get_auth_throttle),
):
    """Start a password-recovery flow without revealing account existence."""
    try:
        identity = normalize_business_identity(payload.identity)
    except ValueError:
        identity = payload.identity.strip()
    account = account_key(identity or "anonymous")
    await guard_throttle(throttle, request=request, account=account, scope="password_recovery")
    user = await session.scalar(select(User).where((User.username == identity) | (User.mobile_number == identity)))
    recoverable = bool(user and user.is_active and user.mfa_enabled and get_settings().mfa_enabled)
    service = AuthService(session)
    token = service.create_password_recovery_challenge(user.id if recoverable else 0, recoverable=recoverable)
    await throttle.record_success(ip=client_ip(request), account=account, scope="password_recovery")
    return PasswordRecoveryStartResponse(
        message=PASSWORD_RECOVERY_GENERIC,
        recovery_token=token,
        expires_in=get_settings().password_recovery_ttl_seconds,
    )


@router.post(
    "/password-recovery/verify",
    response_model=PasswordRecoveryStartResponse,
    summary="Verify an authenticator for password recovery",
)
async def verify_password_recovery(
    payload: PasswordRecoveryVerifyRequest,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    throttle: AuthThrottle = Depends(get_auth_throttle),
):
    service = AuthService(session)
    try:
        user_id, _nonce = service.resolve_password_recovery(payload.recovery_token)
    except HTTPException:
        await record_throttle_failure(throttle, request=request, account="recovery:invalid", scope="password_recovery")
        raise
    account = AuthThrottle.account_key(f"user:{user_id}")
    await guard_throttle(throttle, request=request, account=account, scope="password_recovery")
    user = await session.get(User, user_id)
    if user is None or not user.is_active or not user.mfa_enabled or not get_settings().mfa_enabled:
        await record_throttle_failure(throttle, request=request, account=account, scope="password_recovery")
        raise HTTPException(status_code=401, detail="Recovery session is not valid")
    result = await service.verify_mfa(user, payload.code, ip_address=client_ip(request), request_id=request_id(request))
    if not result.ok:
        await record_throttle_failure(throttle, request=request, account=account, scope="password_recovery")
        raise HTTPException(
            status_code=401,
            detail=(
                TOTP_ALREADY_USED
                if result.replayed
                else "That authenticator code is not valid. Check that your device time is set automatically."
            ),
        )
    reset_token = await service.issue_password_recovery_reset(user)
    await throttle.record_success(ip=client_ip(request), account=account, scope="password_recovery")
    return PasswordRecoveryStartResponse(
        message="Authenticator verified. Choose a new password.",
        recovery_token=reset_token,
        expires_in=get_settings().password_recovery_ttl_seconds,
    )


@router.post(
    "/password-recovery/reset",
    response_model=MessageResponse,
    summary="Set a new password after authenticator recovery",
)
async def reset_password_with_recovery(
    payload: PasswordRecoveryResetRequest,
    request: Request,
    manager: UserManager = Depends(get_user_manager),
    session: AsyncSession = Depends(get_async_session),
    throttle: AuthThrottle = Depends(get_auth_throttle),
):
    account = AuthThrottle.account_key(f"reset:{token_fingerprint(payload.reset_token)}")
    await guard_throttle(throttle, request=request, account=account, scope="password_recovery")
    user = await session.scalar(
        select(User).where(
            User.password_recovery_token_hash == hash_refresh_token(payload.reset_token),
            User.password_recovery_expires_at > datetime.now(UTC),
        )
    )
    if user is None or not user.is_active:
        await record_throttle_failure(throttle, request=request, account=account, scope="password_recovery")
        raise HTTPException(status_code=401, detail="Recovery session expired")
    try:
        await manager.validate_password(payload.new_password, user)
    except InvalidPasswordException as exc:
        await record_throttle_failure(throttle, request=request, account=account, scope="password_recovery")
        # fastapi-users intentionally stores the reason on the exception rather
        # than in its string representation.  Returning ``str(exc)`` here
        # produced an empty FastAPI detail body, which made the BFF display its
        # generic service-error fallback for an expected password-policy error.
        raise HTTPException(status_code=400, detail=exc.reason) from exc
    await AuthService(session).reset_password_with_token(
        payload.reset_token,
        manager.password_helper.hash(payload.new_password),
    )
    await throttle.record_success(ip=client_ip(request), account=account, scope="password_recovery")
    return MessageResponse(message="Password reset. All sessions were ended; sign in with your new password.")


