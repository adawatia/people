from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.auth import current_active_user, user_has_permission
from core.business_roles import SCOPE_ORGANIZATION, resolve_business_access
from core.database import get_async_session
from db.models import Employee, User
from schemas import OrganizationRead
from schemas.org import OrganizationBrandingUpdate, OrganizationUpdate
from services.org_service import OrgService

router = APIRouter(prefix="/org/organization", tags=["organization"])


async def _require_branding_admin(
    user: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),
) -> User:
    """Allow Organization-scoped HR Admins (`system.configure`) and Super Admins."""
    if user.is_superuser:
        return user
    if user.must_change_password:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Password change required.")
    employee = await session.scalar(select(Employee).where(Employee.user_id == user.id).limit(1))
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to update company branding.",
        )
    if not await user_has_permission(user, "system.configure", session):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to update company branding.",
        )
    if resolve_business_access(employee).scope_type != SCOPE_ORGANIZATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Organization-level HR Admins or Super Admins can update the company logo.",
        )
    return user


async def _require_technical_admin(
    user: User = Depends(current_active_user),
) -> User:
    """Allow only Super Admin (Technical Administrator) accounts."""
    if not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Technical Administrators can update organization details.",
        )
    if user.must_change_password:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Password change required.")
    return user


@router.get("", response_model=OrganizationRead)
async def get_organization(
    _: User = Depends(current_active_user),
    session: AsyncSession = Depends(get_async_session),
) -> OrganizationRead:
    service = OrgService(session)
    return await service.get_organization()


@router.patch("", response_model=OrganizationRead)
async def update_organization_profile(
    data: OrganizationUpdate,
    actor: User = Depends(_require_technical_admin),
    session: AsyncSession = Depends(get_async_session),
) -> OrganizationRead:
    return await OrgService(session).update_organization_profile(actor, data)


@router.patch("/branding", response_model=OrganizationRead)
async def update_organization_branding(
    data: OrganizationBrandingUpdate,
    actor: User = Depends(_require_branding_admin),
    session: AsyncSession = Depends(get_async_session),
) -> OrganizationRead:
    return await OrgService(session).update_organization_branding(actor, data)
