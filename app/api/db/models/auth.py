from __future__ import annotations

from datetime import datetime

from fastapi_users.db import SQLAlchemyBaseUserTable
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base, now_ist


class User(SQLAlchemyBaseUserTable[int], Base):
    """HRMS portal user. Login via username or mobile_number + password."""

    __tablename__ = "users"
    __table_args__ = {"comment": "HRMS portal users"}

    id: Mapped[int] = mapped_column("user_id", Integer, primary_key=True, autoincrement=True, index=True)
    username: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    first_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # E.164 format, e.g. +919876543210. Used as a secondary login identifier.
    mobile_number: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True, index=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, server_default="false")
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, onupdate=now_ist)
    invitation_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    invitation_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invitation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invitation_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Multi-factor authentication (TOTP + single-use recovery codes).  The seed
    # is a secret: it is encrypted at rest (``core/secret_box.py``), never
    # returned after enrolment and never logged.  255 leaves room for the
    # version prefix, nonce and tag around a base32 seed.
    mfa_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # A replacement factor awaiting proof of possession.  Held separately from the
    # active seed so a half-finished reset cannot destroy (or, worse, disable) a
    # working authenticator: the swap happens only when the new secret is proven.
    mfa_pending_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mfa_pending_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, server_default="false")
    mfa_enrolled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # The TOTP time step of the last accepted code, making each code single-use
    # for the rest of its (and any drift window's) validity.
    mfa_last_used_step: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # JSON array of SHA-256 hashes of the recovery codes.
    mfa_recovery_code_hashes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_mfa_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    password_recovery_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    password_recovery_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def is_super_admin(self) -> bool:
        """Technical administrator flag; business roles are stored on Employee."""
        return bool(self.is_superuser)


class AuthSession(Base):
    """Server-side refresh session; raw refresh tokens are never stored.

    Lifecycle (see ``services/auth_service.py``): ACTIVE → ROTATED (a refresh
    replaced it) or REVOKED (logout, password change/reset, admin action) or
    EXPIRED (idle, absolute, or refresh TTL).  ``absolute_expires_at`` is fixed at
    creation and never slides, so a chain of rotations cannot live forever.
    """

    __tablename__ = "auth_sessions"
    __table_args__ = {"comment": "Rotating opaque refresh sessions (hash-only storage, hash-only lookup)"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    replaced_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("auth_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Session context, for the signed-in-device list and security audit.  Stored
    # as coarse values only (no fingerprinting).
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)

    user: Mapped[User] = relationship("User")
    replaced_by: Mapped[AuthSession | None] = relationship("AuthSession", remote_side=[id], uselist=False)

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None


class Notification(Base):
    """HRMS in-app notification."""

    __tablename__ = "notifications"
    __table_args__ = {"comment": "In-app notifications for HRMS users"}

    notification_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=True, index=True
    )
    target_role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reference_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    link: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, index=True)

    user: Mapped[User | None] = relationship("User", foreign_keys=[user_id])


class NotificationReceipt(Base):
    """Per-user read state for personal notifications and shared broadcasts."""

    __tablename__ = "notification_receipts"
    __table_args__ = (UniqueConstraint("notification_id", "user_id", name="uq_notification_receipt_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notification_id: Mapped[int] = mapped_column(
        ForeignKey("notifications.notification_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, nullable=False)


class AuditLog(Base):
    """Append-only security audit events for privileged analytics access."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    filters_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_ist, nullable=False, index=True)

    actor: Mapped[User | None] = relationship("User")


Index(
    "ix_auth_sessions_live_user_created",
    AuthSession.user_id,
    AuthSession.created_at.desc(),
    AuthSession.id.desc(),
    postgresql_where=AuthSession.revoked_at.is_(None),
)
Index("ix_notification_receipts_user_notif", NotificationReceipt.user_id, NotificationReceipt.notification_id)


