from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi_users.exceptions import InvalidPasswordException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.audit import add_audit_event
from core.auth import UserManager, current_sensitive_user, get_user_manager, require_permission
from core.auth_throttle import AuthThrottle, get_auth_throttle
from core.database import get_async_session
from core.employee_access import require_employee_access
from core.erp_auth import require_erp_scope
from core.request_context import client_ip, request_id
from db.models import Employee, User
from routers.auth_sessions import guard_throttle, record_throttle_failure
from services.auth_service import (
    AuditAction,
    AuthService,
)

PASSWORD_RECOVERY_GENERIC = "If the account is eligible, continue with your authenticator code."


from routers.auth.helpers import PasswordChangeRequest, TemporaryPasswordRequest, UsernameChangeRequest, _reset_password

router = APIRouter(prefix="/auth")
erp_router = APIRouter(prefix="/integrations/erp", tags=["erp-employees"])

@router.post("/change-password", tags=["auth-account"], summary="Change own password")
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    user: User = Depends(current_sensitive_user),
    manager: UserManager = Depends(get_user_manager),
    session: AsyncSession = Depends(get_async_session),
    throttle: AuthThrottle = Depends(get_auth_throttle),
):
    """Rotate the password and end every session, including this one.
    Deliberate policy: a password change invalidates all outstanding refresh
    tokens, so a stolen session cannot survive the remediation.  The user signs in
    again with the new password — for privileged accounts that is also the
    required behaviour.
    """
    account = AuthThrottle.account_key(f"user:{user.id}")
    await guard_throttle(throttle, request=request, account=account, scope="step_up")
    verified, _ = manager.password_helper.verify_and_update(payload.current_password, user.hashed_password)
    if not verified:
        await record_throttle_failure(throttle, request=request, account=account, scope="step_up")
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    try:
        await manager.validate_password(payload.new_password, user)
    except InvalidPasswordException as exc:
        raise HTTPException(status_code=400, detail=exc.reason) from exc
    user.hashed_password = manager.password_helper.hash(payload.new_password)
    user.must_change_password = False
    service = AuthService(session)
    await service.revoke_all(
        user,
        reason="password_changed",
        action=AuditAction.PASSWORD_CHANGED,
        ip_address=client_ip(request),
        request_id=request_id(request),
    )
    await throttle.record_success(ip=client_ip(request), account=account, scope="step_up")
    return {
        "message": "Password changed. All sessions were ended — sign in again with your new password.",
        "reauthentication_required": True,
    }


@router.patch("/super-admin/username", tags=["auth-super-admin"], summary="Change Super Admin username")
async def change_super_admin_username(
    payload: UsernameChangeRequest,
    request: Request,
    user: User = Depends(current_sensitive_user),
    manager: UserManager = Depends(get_user_manager),
    session: AsyncSession = Depends(get_async_session),
    throttle: AuthThrottle = Depends(get_auth_throttle),
):
    """Step-up protected: the current password is re-verified before the change."""
    if not user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Technical administrator access required")
    account = AuthThrottle.account_key(f"user:{user.id}")
    await guard_throttle(throttle, request=request, account=account, scope="step_up")
    verified, _ = manager.password_helper.verify_and_update(payload.current_password, user.hashed_password)
    if not verified:
        await record_throttle_failure(throttle, request=request, account=account, scope="step_up")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    username = payload.username.strip()
    existing = await session.scalar(select(User).where(User.username == username, User.id != user.id))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That username is already in use")
    user.username = username
    add_audit_event(
        session,
        actor=user,
        action="AUTH_USERNAME_CHANGED",
        entity_type="user",
        entity_id=str(user.id),
        filters={"username": username},
        ip_address=client_ip(request),
        request_id=request_id(request),
    )
    await session.commit()
    await throttle.record_success(ip=client_ip(request), account=account, scope="step_up")
    return {"message": "Username updated successfully", "username": username}


@router.post("/hr/employees/{employee_id}/password-reset", tags=["auth-hr"], summary="Set employee temporary password")
async def hr_password_reset(
    employee_id: int,
    payload: TemporaryPasswordRequest,
    request: Request,
    manager: UserManager = Depends(get_user_manager),
    current_user: User = Depends(require_permission("user.update")),
    session: AsyncSession = Depends(get_async_session),
):
    """HR user administration: permission + row scope, not a role check."""
    employee = await session.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    await require_employee_access(current_user, employee, "user.update", session)
    return await _reset_password(
        employee, payload, manager, session, request=request, source="hr", actor=current_user
    )


@erp_router.post(
    "/employees/by-erp-id/{erp_id}/password-reset",
    summary="Set temporary password by ERP employee identity",
    description="Resets the linked account for the employee identified by ERP erp_id, revokes existing sessions, and requires a password change.",
    dependencies=[Depends(require_erp_scope("identity:write"))],
)
async def erp_password_reset(
    erp_id: str,
    payload: TemporaryPasswordRequest,
    request: Request,
    manager: UserManager = Depends(get_user_manager),
    session: AsyncSession = Depends(get_async_session),
):
    employee = await session.scalar(select(Employee).where(Employee.erp_id == erp_id))
    if employee is None:
        from core.erp_sync import UnresolvedErpReferenceError
        raise UnresolvedErpReferenceError("employee", erp_id)
    return await _reset_password(employee, payload, manager, session, request=request, source="erp")

