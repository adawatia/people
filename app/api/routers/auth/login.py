from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import UserManager, get_user_manager
from core.auth_throttle import AuthThrottle, get_auth_throttle
from core.database import get_async_session
from schemas.auth import (
    LoginResponse,
)

PASSWORD_RECOVERY_GENERIC = "If the account is eligible, continue with your authenticator code."


from routers.auth.helpers import _login

router = APIRouter(prefix="/auth")

@router.post(
    "/employee/login",
    tags=["auth-employee"],
    response_model=LoginResponse,
    summary="Business login (all workforce roles)",
    description=(
        "OAuth2 form fields: ``username`` is the employee's Indian mobile number "
        "or username; ``password`` is the current password. Every "
        "workforce user — employee, manager, unit HR, organization HR, "
        "organization owner — signs in here; permissions and scope are resolved "
        "afterwards via /users/me."
    ),
)
async def employee_login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    manager: Annotated[UserManager, Depends(get_user_manager)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    throttle: Annotated[AuthThrottle, Depends(get_auth_throttle)],
) -> LoginResponse:
    return await _login(form, manager, session, request, throttle, super_admin=False)


@router.post(
    "/super-admin/login",
    tags=["auth-super-admin"],
    response_model=LoginResponse,
    summary="Super Admin login",
    description=(
        "Technical account sign-in. ``username`` only (email and mobile numbers are "
        "rejected). Returns an MFA challenge when MFA_REQUIRED_FOR_SUPER_ADMIN is "
        "enabled; session policy is stricter than for business users."
    ),
)
async def super_admin_login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    manager: Annotated[UserManager, Depends(get_user_manager)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    throttle: Annotated[AuthThrottle, Depends(get_auth_throttle)],
) -> LoginResponse:
    return await _login(form, manager, session, request, throttle, super_admin=True)


