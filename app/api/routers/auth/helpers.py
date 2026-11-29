from __future__ import annotations

import re

from fastapi import HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users.exceptions import InvalidPasswordException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import UserManager
from core.auth_throttle import AuthThrottle
from core.mobile import normalize_indian_mobile
from core.request_context import client_ip, request_id, user_agent
from db.models import Employee, User
from routers.auth_sessions import guard_throttle, record_throttle_failure
from schemas.auth import (
    LoginResponse,
)
from services.auth_service import (
    INVALID_CREDENTIALS,
    AuditAction,
    AuthService,
    IssuedSession,
    MfaChallenge,
)

PASSWORD_RECOVERY_GENERIC = "If the account is eligible, continue with your authenticator code."



class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=1)
    model_config = {
        "json_schema_extra": {
            "example": {"current_password": "CurrentPassword@123", "new_password": "NewStrongPassword@456"}
        }
    }


class TemporaryPasswordRequest(BaseModel):
    temporary_password: str = Field(min_length=1)
    model_config = {"json_schema_extra": {"example": {"temporary_password": "TemporaryPassword@123"}}}


class UsernameChangeRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z][A-Za-z0-9_.-]*$")
    # Changing the identifier of a break-glass account is a credential change, so
    # it is a step-up operation: the current password must be supplied again.
    current_password: str = Field(min_length=1)
    model_config = {
        "json_schema_extra": {"example": {"username": "platform.admin", "current_password": "CurrentPassword@123"}}
    }


def normalize_business_identity(identity: str) -> str:
    """Resolve a business login identifier.
    The login field accepts only an Indian mobile number or username. Email is
    deliberately not a login identifier; it remains account metadata and a
    future recovery-channel option.
    """
    candidate = (identity or "").strip()
    if not candidate or "@" in candidate:
        return candidate
    # A candidate containing letters is a username, not a phone number.
    if re.search(r"[a-zA-Z]", candidate):
        return candidate
    digits = re.sub(r"\D", "", candidate)
    if len(digits) >= 10:
        return normalize_indian_mobile(candidate) or candidate
    return candidate


def account_key(identity: str) -> str:
    """Throttle key for an account, normalised the same way on every path."""
    try:
        normalized = normalize_business_identity(identity)
    except ValueError:
        normalized = identity
    return AuthThrottle.account_key(normalized.lower())


def _session_payload(issued: IssuedSession, *, must_change_password: bool) -> LoginResponse:
    return LoginResponse(
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        expires_in=issued.access_expires_in,
        session_id=issued.session_id,
        refresh_expires_at=issued.refresh_expires_at,
        absolute_expires_at=issued.absolute_expires_at,
        must_change_password=must_change_password,
    )


def _mfa_payload(challenge: MfaChallenge) -> LoginResponse:
    return LoginResponse(
        mfa_required=True,
        mfa_enrollment_required=challenge.enrollment_required,
        mfa_token=challenge.token,
        mfa_expires_in=challenge.expires_in,
    )


async def _authenticate_human(
    *,
    form: OAuth2PasswordRequestForm,
    manager: UserManager,
    session: AsyncSession,
    request: Request,
    throttle: AuthThrottle,
    super_admin: bool,
) -> tuple[User, Employee | None]:
    """Verify credentials for either human domain, throttled and audited."""
    policy_scope = "login"
    identity = (form.username or "").strip()
    key = account_key(identity or "anonymous")
    if not identity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Technical username is required." if super_admin else "Mobile number or username is required.",
        )
    if not (form.password or ""):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password is required.")
    if not super_admin:
        try:
            identity = normalize_business_identity(identity)
        except ValueError as exc:
            # A malformed *number* is a UX error, not an account-probing oracle,
            # but it is still counted so a script cannot ignore throttling.
            await record_throttle_failure(throttle, request=request, account=key, scope=policy_scope)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if "@" in identity:
            await record_throttle_failure(throttle, request=request, account=key, scope=policy_scope)
            raise HTTPException(status_code=400, detail="Use your mobile number or username to sign in")
    elif identity.startswith("+") or identity.isdigit() or "@" in identity:
        await record_throttle_failure(throttle, request=request, account=key, scope=policy_scope)
        raise HTTPException(status_code=400, detail="This sign-in uses a username")
    user = await manager.authenticate(type("Credentials", (), {"username": identity, "password": form.password})())
    if user is None or not user.is_active:
        await record_throttle_failure(throttle, request=request, account=key, scope=policy_scope)
        await AuthService(session).record_login(
            user=None,
            identity=identity,
            success=False,
            privileged=super_admin,
            reason="invalid_credentials",
            ip_address=client_ip(request),
            user_agent=user_agent(request),
            request_id=request_id(request),
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_CREDENTIALS)
    if super_admin and not user.is_superuser:
        # Same generic message: a valid employee credential must not learn that a
        # privileged endpoint exists, let alone that this account is not it.
        await record_throttle_failure(throttle, request=request, account=key, scope=policy_scope)
        await AuthService(session).record_login(
            user=user,
            identity=identity,
            success=False,
            privileged=True,
            reason="not_privileged",
            ip_address=client_ip(request),
            user_agent=user_agent(request),
            request_id=request_id(request),
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_CREDENTIALS)
    employee = None
    if not super_admin:
        employee = await session.scalar(select(Employee).where(Employee.user_id == user.id))
        if employee is None:
            # Reached only with a *correct* password, so this cannot enumerate
            # accounts for an attacker; it tells a real user to use the technical
            # sign-in instead of leaving them stuck.
            await AuthService(session).record_login(
                user=user,
                identity=identity,
                success=False,
                privileged=False,
                reason="no_employee_profile",
                ip_address=client_ip(request),
                user_agent=user_agent(request),
                request_id=request_id(request),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is a technical account. Use the technical sign-in.",
            )
    return user, employee


async def _login(
    form: OAuth2PasswordRequestForm,
    manager: UserManager,
    session: AsyncSession,
    request: Request,
    throttle: AuthThrottle,
    *,
    super_admin: bool,
) -> LoginResponse:
    account = account_key(form.username or "anonymous")
    await guard_throttle(throttle, request=request, account=account, scope="login")
    service = AuthService(session)
    user, _employee = await _authenticate_human(
        form=form,
        manager=manager,
        session=session,
        request=request,
        throttle=throttle,
        super_admin=super_admin,
    )
    await throttle.record_success(ip=client_ip(request), account=account, scope="login")
    if service.mfa_required(user):
        challenge = await service.begin_mfa_challenge(
            user,
            ip_address=client_ip(request),
            user_agent=user_agent(request),
            request_id=request_id(request),
        )
        await service.record_login(
            user=user,
            identity=form.username,
            success=True,
            privileged=super_admin,
            reason="mfa_challenge_issued",
            ip_address=client_ip(request),
            user_agent=user_agent(request),
            request_id=request_id(request),
        )
        return _mfa_payload(challenge)
    issued = await service.issue_session(
        user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        request_id=request_id(request),
    )
    await service.record_login(
        user=user,
        identity=form.username,
        success=True,
        privileged=super_admin,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        request_id=request_id(request),
    )
    return _session_payload(issued, must_change_password=user.must_change_password)


async def _reset_password(
    employee: Employee,
    payload: TemporaryPasswordRequest,
    manager: UserManager,
    session: AsyncSession,
    *,
    request: Request | None,
    source: str,
    actor: User | None = None,
):
    if employee.user_id is None:
        raise HTTPException(status_code=404, detail="Employee has no login account")
    user = await session.get(User, employee.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Login account not found")
    try:
        await manager.validate_password(payload.temporary_password, user)
    except InvalidPasswordException as exc:
        raise HTTPException(status_code=400, detail=exc.reason) from exc
    user.hashed_password = manager.password_helper.hash(payload.temporary_password)
    user.must_change_password = True
    service = AuthService(session)
    await service.revoke_all(
        user,
        reason=f"password_reset:{source}",
        action=AuditAction.PASSWORD_RESET,
        actor=actor,
        ip_address=client_ip(request),
        request_id=request_id(request),
    )
    return {
        "message": "Temporary password set. Existing sessions were revoked and the employee must change it after login.",
        "sessions_revoked": True,
    }


