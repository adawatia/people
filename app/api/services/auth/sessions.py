from __future__ import annotations

import logging
from datetime import datetime
from typing import NoReturn

from fastapi import HTTPException, status

from core.audit import add_audit_event
from core.session_policy import SessionPolicy, is_privileged, policy_for
from core.tokens import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    token_fingerprint,
)
from db.models import User, now_ist

logger = logging.getLogger("hrms.auth")


from services.auth.types import (
    REFRESH_REUSE,
    SESSION_ENDED,
    AuditAction,
    IssuedSession,
    SessionSummary,
)


class AuthSessionMixin:
    @staticmethod
    def policy_for_user(user: User) -> SessionPolicy:
        return policy_for(privileged=is_privileged(user))

    # ── audit helpers ─────────────────────────────────────────────────────────

    def _audit(
        self,
        *,
        actor: User | None,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        filters: dict[str, object] | None = None,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> None:
        add_audit_event(
            self.session,
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            filters=filters,
            request_id=request_id,
            ip_address=ip_address,
        )

    async def record_login(
        self,
        *,
        user: User | None,
        identity: str,
        success: bool,
        privileged: bool,
        reason: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> None:
        """Audit a login attempt (success or failure) and commit it standalone.

        Failures have no authenticated actor, so the account is recorded as a
        truncated hash of the submitted identity: enough to correlate an attack,
        not enough to enumerate accounts from the log.
        """
        if success and user is not None:
            action = AuditAction.SUPER_ADMIN_LOGIN_SUCCESS if privileged else AuditAction.LOGIN_SUCCESS
        else:
            action = AuditAction.SUPER_ADMIN_LOGIN_FAILED if privileged else AuditAction.LOGIN_FAILED
        self._audit(
            actor=user,
            action=action,
            entity_type="auth_login",
            entity_id=str(user.id) if user is not None else None,
            filters={
                "identity": token_fingerprint(identity.strip().lower()),
                "privileged": privileged,
                "reason": reason or ("ok" if success else "invalid_credentials"),
                "user_agent": (user_agent or "")[:200],
            },
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()

    # ── session lifecycle ─────────────────────────────────────────────────────

    async def issue_session(
        self,
        user: User,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
        mfa_verified: bool = False,
        audit_action: str = AuditAction.SESSION_CREATED,
    ) -> IssuedSession:
        """Create a refresh session and return the access/refresh pair."""
        policy = self.policy_for_user(user)
        now = now_ist()
        raw_refresh = generate_refresh_token()
        created = await self.repo.create(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=policy.refresh_expiry(now),
            absolute_expires_at=policy.absolute_expiry(now),
            mfa_verified_at=now if mfa_verified else None,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self._audit(
            actor=user,
            action=audit_action,
            entity_type="auth_session",
            entity_id=str(created.id),
            filters={
                "privileged": is_privileged(user),
                "mfa_verified": mfa_verified,
                "absolute_expires_at": created.absolute_expires_at,
            },
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()
        return IssuedSession(
            access_token=self._access_token(user, session_id=created.id, policy=policy, now=now),
            refresh_token=raw_refresh,
            access_expires_in=policy.access_token_ttl_seconds,
            session_id=created.id,
            refresh_expires_at=created.expires_at,
            absolute_expires_at=created.absolute_expires_at,
        )

    def _access_token(self, user: User, *, session_id: int, policy: SessionPolicy, now: datetime) -> str:
        return create_access_token(
            subject=user.id,
            secret=self.settings.jwt_secret,
            ttl_seconds=policy.access_token_ttl_seconds,
            now=now,
            session_id=session_id,
        )

    async def refresh(
        self,
        raw_token: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
    ) -> IssuedSession:
        """Rotate a refresh token, enforcing idle and absolute lifetimes."""
        now = now_ist()
        fingerprint = token_fingerprint(raw_token)
        auth_session = await self.repo.get_by_token_hash(hash_refresh_token(raw_token))

        if auth_session is None:
            await self._refresh_denied(
                action=AuditAction.REFRESH_FAILED,
                reason="unknown_token",
                fingerprint=fingerprint,
                ip_address=ip_address,
                request_id=request_id,
            )

        if auth_session.revoked_at is not None:
            if auth_session.replaced_by_id is not None:
                # A rotated token came back: treat as possible theft and end the
                # whole chain (the standard OAuth refresh-token reuse response).
                revoked = await self.repo.revoke_all_for_user(
                    user_id=auth_session.user_id, now=now, reason="reuse_detected"
                )
                self._audit(
                    actor=None,
                    action=AuditAction.REFRESH_REUSE_DETECTED,
                    entity_type="auth_session",
                    entity_id=str(auth_session.id),
                    filters={
                        "user_id": auth_session.user_id,
                        "fingerprint": fingerprint,
                        "revoked_sessions": revoked,
                    },
                    ip_address=ip_address,
                    request_id=request_id,
                )
                await self.session.commit()
                logger.warning(
                    "refresh token reuse detected",
                    extra={"event": "auth_refresh_reuse", "user_id": auth_session.user_id, "revoked": revoked},
                )
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=REFRESH_REUSE)

            # Revoked without a replacement: logout, password change or an admin
            # action.  Not a compromise signal, so do not cascade.
            await self._refresh_denied(
                action=AuditAction.REFRESH_FAILED,
                reason=f"revoked:{auth_session.revoked_reason or 'unknown'}",
                fingerprint=fingerprint,
                ip_address=ip_address,
                request_id=request_id,
                session_id=auth_session.id,
                user_id=auth_session.user_id,
            )

        if auth_session.expires_at <= now or auth_session.absolute_expires_at <= now:
            await self._refresh_denied(
                action=AuditAction.REFRESH_FAILED,
                reason="expired",
                fingerprint=fingerprint,
                ip_address=ip_address,
                request_id=request_id,
                session_id=auth_session.id,
                user_id=auth_session.user_id,
            )

        user = await self.session.get(User, auth_session.user_id)
        if user is None or not user.is_active:
            await self.repo.revoke_all_for_user(user_id=auth_session.user_id, now=now, reason="account_inactive")
            await self.session.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=SESSION_ENDED)

        policy = self.policy_for_user(user)
        last_seen = auth_session.last_used_at or auth_session.created_at
        if policy.idle_deadline(last_seen) <= now:
            await self.repo.revoke(session_id=auth_session.id, now=now, reason="idle_timeout")
            self._audit(
                actor=user,
                action=AuditAction.SESSION_REVOKED,
                entity_type="auth_session",
                entity_id=str(auth_session.id),
                filters={"reason": "idle_timeout", "idle_seconds": policy.idle_timeout_seconds},
                ip_address=ip_address,
                request_id=request_id,
            )
            await self.session.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired after inactivity")

        raw_replacement = generate_refresh_token()
        replacement = await self.repo.create(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_replacement),
            # A rotation inherits the chain's absolute deadline: refreshing must
            # never extend a session beyond its absolute lifetime.
            expires_at=min(policy.refresh_expiry(now), auth_session.absolute_expires_at),
            absolute_expires_at=auth_session.absolute_expires_at,
            mfa_verified_at=auth_session.mfa_verified_at,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        # Plain ids, captured while the mapped objects are still loaded: the
        # rollback below expires everything attached to this session.
        user_id = user.id
        claimed_session_id = auth_session.id
        rotated = await self.repo.rotate(session_id=claimed_session_id, replacement_id=replacement.id, now=now)
        if not rotated:
            # Another request consumed the same token first.  Roll back our
            # replacement and report replay: only one descendant may exist.
            await self.session.rollback()
            revoked = await self.repo.revoke_all_for_user(user_id=user_id, now=now, reason="reuse_detected")
            self._audit(
                actor=await self.session.get(User, user_id),
                action=AuditAction.REFRESH_REUSE_DETECTED,
                entity_type="auth_session",
                entity_id=str(claimed_session_id),
                filters={
                    "fingerprint": fingerprint,
                    "concurrent": True,
                    "revoked_sessions": revoked,
                },
                ip_address=ip_address,
                request_id=request_id,
            )
            await self.session.commit()
            logger.warning(
                "concurrent refresh detected; replay protection revoked the chain",
                extra={"event": "auth_refresh_reuse", "user_id": user_id, "revoked": revoked},
            )
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=REFRESH_REUSE)

        self._audit(
            actor=user,
            action=AuditAction.SESSION_REFRESHED,
            entity_type="auth_session",
            entity_id=str(replacement.id),
            filters={"previous_session_id": auth_session.id, "privileged": is_privileged(user)},
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()
        return IssuedSession(
            access_token=self._access_token(user, session_id=replacement.id, policy=policy, now=now),
            refresh_token=raw_replacement,
            access_expires_in=policy.access_token_ttl_seconds,
            session_id=replacement.id,
            refresh_expires_at=replacement.expires_at,
            absolute_expires_at=replacement.absolute_expires_at,
        )

    async def _refresh_denied(
        self,
        *,
        action: str,
        reason: str,
        fingerprint: str,
        ip_address: str | None,
        request_id: str | None,
        session_id: int | None = None,
        user_id: int | None = None,
    ) -> NoReturn:
        """Audit and reject a refresh attempt.  Always raises."""
        self._audit(
            actor=None,
            action=action,
            entity_type="auth_session",
            entity_id=str(session_id) if session_id is not None else None,
            filters={"reason": reason, "fingerprint": fingerprint, "user_id": user_id},
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=SESSION_ENDED)

    async def revoke_by_token(
        self,
        raw_token: str,
        *,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> bool:
        """Log out one session.  Idempotent: unknown tokens are not an error."""
        now = now_ist()
        auth_session = await self.repo.get_by_token_hash(hash_refresh_token(raw_token))
        if auth_session is None:
            return False
        revoked = await self.repo.revoke(session_id=auth_session.id, now=now, reason="logout")
        if revoked:
            user = await self.session.get(User, auth_session.user_id)
            self._audit(
                actor=user,
                action=AuditAction.LOGOUT,
                entity_type="auth_session",
                entity_id=str(auth_session.id),
                filters={"reason": "logout"},
                ip_address=ip_address,
                request_id=request_id,
            )
        await self.session.commit()
        return revoked

    async def revoke_session(self, user: User, session_id: int, *, reason: str = "user_revoked") -> bool:
        """Revoke one of the caller's own sessions (device management)."""
        auth_session = await self.repo.get_by_id(session_id)
        if auth_session is None or auth_session.user_id != user.id:
            return False
        revoked = await self.repo.revoke(session_id=session_id, now=now_ist(), reason=reason)
        if revoked:
            self._audit(
                actor=user,
                action=AuditAction.SESSION_REVOKED,
                entity_type="auth_session",
                entity_id=str(session_id),
                filters={"reason": reason},
            )
        await self.session.commit()
        return revoked

    async def revoke_all(
        self,
        user: User,
        *,
        reason: str,
        action: str = AuditAction.ALL_SESSIONS_REVOKED,
        actor: User | None = None,
        ip_address: str | None = None,
        request_id: str | None = None,
    ) -> int:
        """Revoke every live session of a user (logout-everywhere, password events)."""
        revoked = await self.repo.revoke_all_for_user(user_id=user.id, now=now_ist(), reason=reason)
        self._audit(
            actor=actor or user,
            action=action,
            entity_type="user",
            entity_id=str(user.id),
            filters={"reason": reason, "revoked_sessions": revoked},
            ip_address=ip_address,
            request_id=request_id,
        )
        await self.session.commit()
        return revoked

    async def list_sessions(self, user: User, *, current_session_id: int | None = None) -> list[SessionSummary]:
        """Live sessions for the signed-in-device list, newest first."""
        rows = await self.repo.list_for_user(user_id=user.id)
        now = now_ist()
        return [
            SessionSummary(
                id=row.id,
                created_at=row.created_at,
                last_used_at=row.last_used_at,
                expires_at=row.expires_at,
                absolute_expires_at=row.absolute_expires_at,
                ip_address=row.ip_address,
                user_agent=row.user_agent,
                is_current=row.id == current_session_id,
            )
            for row in rows
            if row.expires_at > now and row.absolute_expires_at > now
        ]

    # ── MFA ───────────────────────────────────────────────────────────────────

