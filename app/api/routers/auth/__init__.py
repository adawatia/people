from fastapi import APIRouter

from routers.auth.account import erp_router
from routers.auth.account import router as account_router
from routers.auth.helpers import (
    PASSWORD_RECOVERY_GENERIC,
    PasswordChangeRequest,
    TemporaryPasswordRequest,
    UsernameChangeRequest,
    account_key,
    normalize_business_identity,
)
from routers.auth.login import router as login_router
from routers.auth.recovery import router as recovery_router

router = APIRouter()
router.include_router(login_router)
router.include_router(recovery_router)
router.include_router(account_router)

__all__ = [
    "PASSWORD_RECOVERY_GENERIC",
    "PasswordChangeRequest",
    "TemporaryPasswordRequest",
    "UsernameChangeRequest",
    "account_key",
    "erp_router",
    "normalize_business_identity",
    "router",
]
