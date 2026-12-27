"""Self-service for the logged-in account: password, devices, data export, deletion."""

from datetime import date, timedelta

from fastapi import Request, Response, status
from sqlalchemy import delete, inspect, or_, select
from sqlalchemy.orm import Session

from app.config import get_oidc_settings
from app.errors import AppError
from app.models.api_token import ApiToken
from app.models.invitation import Invitation
from app.models.money import Balance, Booking, FileImport, MoneyAccount, SortingRule
from app.models.oidc_state import OidcLoginState
from app.models.pension import PensionProfile, PensionProvision, PensionScenario, PensionStatement
from app.models.planning import Contract, PlanningSettings
from app.models.push import SentNotification
from app.models.sharing import SharedBooking, SharingKey
from app.models.user import AUTH_OIDC, NO_PASSWORD, ROLE_USER, OidcIdentity, User
from app.repositories.auth_repository import AuthRepository
from app.schemas.auth import SessionRead
from app.services import security_log
from app.services.auth_service import AccountError, AuthService, clear_session_cookie, require_password_login, utcnow
from app.services.client_address import client_ip
from app.services.devices import describe_user_agent
from app.services.login_rate_limiter import login_rate_limiter
from app.services.notification_service import export_rows as notification_export
from app.services.outlook_service import forget_accounts
from app.services.pension_service import forget_person
from app.services.sorting import resort_iban

EXPORT_FORMAT = "account-export/1"
# Without a password, a sensitive change needs a login at the provider this recent
REAUTH_WINDOW = timedelta(minutes=10)


def anonymous_name(user_id: int) -> str:
    """Name of a deleted account; "Person" reads the same in German and English."""
    return f"Person {user_id}"


class AccountService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = AuthRepository(db)

    # --- Password and devices -----------------------------------------------

    def confirm(self, user: User, password: str | None, request: Request, session_id: int) -> None:
        """Make sure it is really the account holder before a sensitive change.

        With a password: re-check it. Without one (OIDC only): the session must have logged in
        at the provider within the last few minutes, otherwise 403 reauth_required and the
        web app sends the person through the provider again.
        """
        if user.has_password:
            self.verify_password(user, password or "", request)
            return
        self.require_fresh_provider_login(user, session_id)

    def require_fresh_provider_login(self, user: User, session_id: int) -> None:
        """403 reauth_required unless this session logged in at the provider in the last few minutes."""
        session = self.repository.get_session_for_user(session_id, user.id)
        authenticated_at = (session.authenticated_at or session.created_at) if session is not None else None
        if (
            session is None
            or session.auth_method != AUTH_OIDC
            or authenticated_at is None
            or authenticated_at < utcnow() - REAUTH_WINDOW
        ):
            raise AppError(status.HTTP_403_FORBIDDEN, "reauth_required", "Log in at the provider again to confirm")

    def verify_password(self, user: User, password: str, request: Request) -> None:
        """Re-check the password before a sensitive change; limited like the login."""
        ip_address = client_ip(request)
        login_rate_limiter.check(user.username, ip_address)
        if not AuthService.verify_password(password, user.password_hash):
            security_log.record(self.db, "auth.confirm_failed", actor=user, target=user, request=request)
            security_log.count_failure(self.db, login_rate_limiter, user.username, request, target=user)
            # 403, not 401: the session is fine, only the confirmation failed
            raise AppError(status.HTTP_403_FORBIDDEN, "wrong_password", "The password is wrong")
        login_rate_limiter.record_success(user.username)

    def change_password(self, user: User, current: str | None, new: str, request: Request, session_id: int) -> None:
        """Change the password, or set a first one for an account that logs in through OIDC."""
        require_password_login()
        self.confirm(user, current, request, session_id)
        try:
            AuthService.check_password(new)
        except AccountError as exc:
            raise exc.to_http() from exc
        event = "account.password_changed" if user.has_password else "account.password_set"
        user.password_hash = AuthService.hash_password(new)
        security_log.record(self.db, event, actor=user, target=user, commit=False)
        self.db.commit()
        # Every other device has to log in again with the new password
        self.repository.delete_sessions(user.id, keep_session_id=session_id)

    def remove_password(self, user: User, session_id: int) -> None:
        """Log in with the provider only: the password stops working, other devices are logged out.

        Needs a fresh login at the provider, which also shows that the link works right now, so
        nobody locks themselves out. "Forgot password" by mail no longer applies to the account;
        an instance admin can still create a password-reset link.
        """
        if not user.has_password:
            raise AppError(status.HTTP_409_CONFLICT, "no_password", "This account has no password")
        if get_oidc_settings() is None or user.oidc_identity is None:
            raise AppError(
                status.HTTP_409_CONFLICT,
                "oidc_not_linked",
                "Link the account with the provider first; without a password it could not log in otherwise",
            )
        self.require_fresh_provider_login(user, session_id)
        user.password_hash = NO_PASSWORD
        security_log.record(self.db, "account.password_removed", actor=user, target=user, commit=False)
        self.db.commit()
        self.repository.delete_sessions(user.id, keep_session_id=session_id)

    def sessions(self, user: User, current_session_id: int) -> list[SessionRead]:
        return [
            SessionRead(
                id=session.id,
                created_at=session.created_at,
                last_seen_at=session.last_seen_at,
                device=describe_user_agent(session.user_agent),
                current=session.id == current_session_id,
                auth_method=session.auth_method,
            )
            for session in self.repository.list_sessions(user.id, utcnow())
        ]

    def revoke_session(self, user: User, session_id: int) -> None:
        session = self.repository.get_session_for_user(session_id, user.id)
        if session is None:
            raise AppError(status.HTTP_404_NOT_FOUND, "session_not_found", "Session not found")
        security_log.record(self.db, "account.sessions_revoked", actor=user, target=user, commit=False, count=1)
        self.repository.delete_session(session)

    def revoke_other_sessions(self, user: User, current_session_id: int) -> int:
        count = self.repository.delete_sessions(user.id, keep_session_id=current_session_id, commit=False)
        if count:
            security_log.record(self.db, "account.sessions_revoked", actor=user, target=user, commit=False, count=count)
        self.db.commit()
        return count

    # --- Deletion -----------------------------------------------------------

    def ensure_not_last_admin(self, user: User) -> None:
        if user.is_admin and user.is_active and self.repository.count_active_admins(exclude_user_id=user.id) == 0:
            raise AppError(
                status.HTTP_409_CONFLICT,
                "last_instance_admin",
                "The last active admin of this instance cannot be removed or demoted",
            )

    def delete_own(
        self, user: User, password: str | None, request: Request, response: Response, session_id: int
    ) -> None:
        self.confirm(user, password, request, session_id)
        self.delete(user, actor=user, by="self")
        clear_session_cookie(response)

    def delete(self, user: User, *, actor: User | None = None, by: str = "self") -> None:
        """Delete an account: login, sessions, keys, the person's own rules, username, display name, language and
        every bank account they own, shared ones too, with all bookings. Who wants to leave a shared one to the
        household hands it over first. The row stays as an anonymous account for the security log."""
        self.ensure_not_last_admin(user)
        # Before the username is removed: the entry keeps it (for SECURITY_LOG_DAYS)
        security_log.record(self.db, "account.deleted", actor=actor, target=user, commit=False, by=by)
        # Open links of this account stop working
        self.db.execute(
            delete(Invitation).where(
                or_(Invitation.target_user_id == user.id, Invitation.created_by_user_id == user.id),
                Invitation.used_at.is_(None),
            )
        )
        owned = self.db.scalars(select(MoneyAccount).where(MoneyAccount.owner_id == user.id)).all()
        ibans = [account.iban for account in owned]
        forget_accounts(self.db, [account.id for account in owned])
        # Bookings, files and balances go with them
        self.db.execute(delete(MoneyAccount).where(MoneyAccount.owner_id == user.id))
        self.db.execute(delete(SortingRule).where(SortingRule.owner_id == user.id))
        resort_iban(self.db, *ibans)
        self.db.execute(delete(PlanningSettings).where(PlanningSettings.user_id == user.id))
        forget_person(self.db, user.id)
        self.db.execute(delete(ApiToken).where(ApiToken.user_id == user.id))
        # What was shared stays in teilma; which bookings those were is forgotten here
        self.db.execute(delete(SharingKey).where(SharingKey.user_id == user.id))
        self.db.execute(delete(SharedBooking).where(SharedBooking.user_id == user.id))
        self.db.execute(delete(SentNotification).where(SentNotification.user_id == user.id))
        # The push subscriptions go with the sessions
        self.repository.delete_sessions(user.id, commit=False)
        # The provider's subject could otherwise still log in to the empty account
        self.db.execute(delete(OidcIdentity).where(OidcIdentity.user_id == user.id))
        self.db.execute(delete(OidcLoginState).where(OidcLoginState.user_id == user.id))
        user.username = f"~deleted-{user.id}"  # "~" is not allowed in usernames, so it never collides
        user.display_name = anonymous_name(user.id)
        user.password_hash = NO_PASSWORD
        user.email = None
        user.locale = None
        user.notify = None
        user.role = ROLE_USER
        user.is_active = False
        user.last_seen_at = None
        user.deleted_at = utcnow()
        self.db.commit()

    # --- Data export --------------------------------------------------------

    def export(self, user: User) -> dict:
        """Everything stored about the account ("my data"), with the bank accounts the person owns."""
        uid = user.id

        return {
            "format": EXPORT_FORMAT,
            "exported_at": utcnow().isoformat(),
            "account": {
                "id": user.id,
                "username": user.username,
                "display_name": user.display_name,
                "locale": user.locale,
                "role": user.role,
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "last_seen_at": user.last_seen_at.isoformat() if user.last_seen_at else None,
                "has_password": user.has_password,
            },
            "oidc": _oidc_export(user.oidc_identity),
            "sessions": [
                {
                    "created_at": session.created_at.isoformat(),
                    "last_seen_at": session.last_seen_at.isoformat() if session.last_seen_at else None,
                    "device": describe_user_agent(session.user_agent),
                    "auth_method": session.auth_method,
                }
                for session in self.repository.list_sessions(uid, utcnow())
            ],
            "keys": [
                {
                    "label": token.label,
                    "scopes": token.scopes,
                    "created_at": token.created_at.isoformat(),
                    "last_used_at": token.last_used_at.isoformat() if token.last_used_at else None,
                    "expires_at": token.expires_at.isoformat() if token.expires_at else None,
                    "revoked_at": token.revoked_at.isoformat() if token.revoked_at else None,
                }
                for token in self.db.scalars(select(ApiToken).where(ApiToken.user_id == uid).order_by(ApiToken.id))
            ],
            "sharing": _sharing_export(self.db, uid),
            "accounts": [
                _money_export(self.db, account)
                for account in self.db.scalars(
                    select(MoneyAccount).where(MoneyAccount.owner_id == uid).order_by(MoneyAccount.id)
                )
            ],
            "rules": [
                _row_export(rule)
                for rule in self.db.scalars(
                    select(SortingRule).where(SortingRule.owner_id == uid).order_by(SortingRule.id)
                )
            ],
            "planning": _row_export(planning) if (planning := self.db.get(PlanningSettings, uid)) else None,
            "pension": _pension_export(self.db, uid),
            "notifications": notification_export(self.db, user),
            "security_log": security_log.export_rows(self.db, user),
        }


# Every column but the ones that only matter here
_INTERNAL_COLUMNS = {
    *("id", "owner_id", "user_id", "account_id", "import_id", "booking_id"),
    *("checksum", "fingerprint", "payee_key", "request_key", "secret"),
}


def _money_export(db: Session, account: MoneyAccount) -> dict:
    def rows(model, *order) -> list:
        return list(db.scalars(select(model).where(model.account_id == account.id).order_by(*order)))

    return {
        **_row_export(account),
        "balances": [_row_export(balance) for balance in rows(Balance, Balance.day, Balance.id)],
        "files": [_row_export(file_import) for file_import in rows(FileImport, FileImport.id)],
        "bookings": [
            _row_export(booking) | ({"trade": _trade_export(booking)} if booking.trade else {})
            for booking in rows(Booking, Booking.booked_on, Booking.id)
        ],
        "contracts": [_row_export(contract) for contract in rows(Contract, Contract.id)],
    }


def _pension_export(db: Session, user_id: int) -> dict:
    def rows(model) -> list[dict]:
        return [
            _row_export(row) for row in db.scalars(select(model).where(model.user_id == user_id).order_by(model.id))
        ]

    profile = db.get(PensionProfile, user_id)
    return {
        "profile": _row_export(profile) if profile else None,
        "statements": rows(PensionStatement),
        "provisions": rows(PensionProvision),
        "scenarios": rows(PensionScenario),
    }


def _sharing_export(db: Session, user_id: int) -> dict:
    """The groups in teilma without their keys, and what was sent there."""
    keys = db.scalars(select(SharingKey).where(SharingKey.user_id == user_id).order_by(SharingKey.id))
    shared = db.scalars(select(SharedBooking).where(SharedBooking.user_id == user_id).order_by(SharedBooking.sent_on))
    return {"groups": [_row_export(key) for key in keys], "bookings": [_row_export(row) for row in shared]}


def _trade_export(booking: Booking) -> dict:
    return {"isin": booking.trade.isin, "name": booking.trade.name, "shares": booking.trade.shares}


def _row_export(row: object) -> dict:
    values = {
        attribute.key: getattr(row, attribute.key)
        for attribute in inspect(type(row)).column_attrs
        if attribute.key not in _INTERNAL_COLUMNS
    }
    return {key: value.isoformat() if isinstance(value, date) else value for key, value in values.items()}


def _oidc_export(link: OidcIdentity | None) -> dict | None:
    if link is None:
        return None
    return {
        "issuer": link.issuer,
        "subject": link.subject,
        "email": link.email,
        "preferred_username": link.preferred_username,
        "linked_at": link.created_at.isoformat(),
        "last_login_at": link.last_login_at.isoformat() if link.last_login_at else None,
    }
