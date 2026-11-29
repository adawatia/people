from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

# Generic, enumeration-safe messages.  The specific reason lives in the audit
# event, never in the response body.
INVALID_CREDENTIALS = "Invalid login credentials"
SESSION_ENDED = "Your session has ended. Please sign in again."
REFRESH_REUSE = "Refresh token reuse detected"
# Distinguished from "invalid" so a spent code reads as a timing problem the user
# can act on, rather than looking like a typo they cannot fix.
TOTP_ALREADY_USED = "That code has already been used. Wait for the next code and try again."


class AuditAction:
    """Security event names written to ``audit_logs``."""

    LOGIN_SUCCESS = "AUTH_LOGIN_SUCCESS"
    LOGIN_FAILED = "AUTH_LOGIN_FAILED"
    SUPER_ADMIN_LOGIN_SUCCESS = "SUPER_ADMIN_LOGIN_SUCCESS"
    SUPER_ADMIN_LOGIN_FAILED = "SUPER_ADMIN_LOGIN_FAILED"
    LOGOUT = "AUTH_LOGOUT"
    SESSION_CREATED = "AUTH_SESSION_CREATED"
    SESSION_REFRESHED = "AUTH_SESSION_REFRESHED"
    SESSION_REVOKED = "AUTH_SESSION_REVOKED"
    ALL_SESSIONS_REVOKED = "AUTH_ALL_SESSIONS_REVOKED"
    REFRESH_REUSE_DETECTED = "AUTH_REFRESH_REUSE_DETECTED"
    REFRESH_FAILED = "AUTH_REFRESH_FAILED"
    PASSWORD_CHANGED = "AUTH_PASSWORD_CHANGED"
    PASSWORD_RESET = "AUTH_PASSWORD_RESET"
    MFA_CHALLENGE = "AUTH_MFA_CHALLENGE"
    MFA_ENROLLED = "AUTH_MFA_ENROLLED"
    MFA_DISABLED = "AUTH_MFA_DISABLED"
    MFA_SUCCESS = "AUTH_MFA_SUCCESS"
    MFA_FAILED = "AUTH_MFA_FAILED"
    MFA_RECOVERY_REGENERATED = "AUTH_MFA_RECOVERY_REGENERATED"
    MFA_ADMIN_RESET = "AUTH_MFA_ADMIN_RESET"
    ACCOUNT_STATUS_CHANGED = "AUTH_ACCOUNT_STATUS_CHANGED"


@dataclass(frozen=True)
class IssuedSession:
    """The credential bundle returned to a trusted client (the BFF)."""

    access_token: str
    refresh_token: str
    access_expires_in: int
    session_id: int
    refresh_expires_at: datetime
    absolute_expires_at: datetime


@dataclass(frozen=True)
class SessionSummary:
    """Non-secret view of a session, for the signed-in-device list."""

    id: int
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime
    absolute_expires_at: datetime
    ip_address: str | None
    user_agent: str | None
    is_current: bool


@dataclass(frozen=True)
class MfaChallenge:
    """Second-factor challenge issued after a correct password."""

    token: str
    expires_in: int
    enrollment_required: bool


@dataclass(frozen=True)
class MfaVerification:
    """Outcome of a second-factor check.

    ``replayed`` is kept separate from a plain failure so the caller can tell a
    user to wait for the next code rather than to re-check one that was correct
    when it was issued.
    """

    ok: bool
    method: str | None = None
    replayed: bool = False


@dataclass(frozen=True)
class MfaEnrollment:
    """One-time view of a new authenticator secret (never returned again)."""

    secret: str
    otpauth_uri: str
    recovery_codes: list[str]


