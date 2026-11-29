from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from core.settings import Settings, get_settings
from repositories.auth_session_repo import AuthSessionRepository
from services.auth.mfa import AuthMfaMixin
from services.auth.sessions import AuthSessionMixin


class AuthService(AuthSessionMixin, AuthMfaMixin):
    def __init__(self, session: AsyncSession, *, settings: Settings | None = None) -> None:
        self.session = session
        self.settings = settings or get_settings()
        self.repo = AuthSessionRepository(session)
