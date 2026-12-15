import hashlib
import hmac
import json
import logging
import secrets
import smtplib
import ssl
import sqlite3
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Callable

from backend.app.core import config
from backend.app.services.database import connect, initialize_database


LOGGER = logging.getLogger(__name__)
VerificationSender = Callable[[str, str], None]


class AuthError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def timestamp(value: datetime | None = None) -> str:
    return (value or utc_now()).isoformat(timespec="seconds")


def _password_hash(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000).hex()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthService:
    def __init__(
        self,
        database_path: Path = config.DATABASE_PATH,
        verification_sender: VerificationSender | None = None,
        session_ttl_hours: int = config.SESSION_TTL_HOURS,
        verification_ttl_minutes: int = config.VERIFICATION_TTL_MINUTES,
        verification_resend_seconds: int = config.VERIFICATION_RESEND_SECONDS,
        verification_max_attempts: int = config.VERIFICATION_MAX_ATTEMPTS,
        secret: str = config.APP_SECRET,
        app_env: str = config.APP_ENV,
    ):
        self.database_path = database_path
        self.verification_sender = verification_sender
        self.session_ttl_hours = session_ttl_hours
        self.verification_ttl_minutes = verification_ttl_minutes
        self.verification_resend_seconds = verification_resend_seconds
        self.verification_max_attempts = verification_max_attempts
        self.secret = secret.encode("utf-8")
        self.app_env = app_env

    def initialize(self) -> None:
        if self.app_env == "production" and self.secret == b"development-only-secret-change-before-deployment":
            raise RuntimeError("Set APP_SECRET before running in production.")
        initialize_database(self.database_path)

    def _verification_hash(self, email: str, code: str) -> str:
        message = f"{email}:{code}".encode("utf-8")
        return hmac.new(self.secret, message, hashlib.sha256).hexdigest()

    def _send_verification(self, email: str, code: str) -> None:
        if self.verification_sender is not None:
            self.verification_sender(email, code)
            return

        if config.RESEND_API_KEY:
            if not config.SMTP_SENDER:
                raise RuntimeError("Configure SMTP_SENDER as a verified Resend sender.")
            payload = json.dumps(
                {
                    "from": config.SMTP_SENDER,
                    "to": [email],
                    "subject": "Your CropYield Predictor verification code",
                    "text": (
                        f"Your CropYield Predictor verification code is {code}. "
                        f"It expires in {self.verification_ttl_minutes} minutes."
                    ),
                }
            ).encode("utf-8")
            request = urllib.request.Request(
                "https://api.resend.com/emails",
                data=payload,
                headers={
                    "Authorization": f"Bearer {config.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=15) as response:
                if not 200 <= response.status < 300:
                    raise RuntimeError(
                        f"Resend email API returned HTTP {response.status}."
                    )
            return

        if config.SMTP_HOST and config.SMTP_SENDER:
            message = EmailMessage()
            message["Subject"] = "Your CropYield Predictor verification code"
            message["From"] = config.SMTP_SENDER
            message["To"] = email
            message.set_content(
                f"Your CropYield Predictor verification code is {code}. "
                f"It expires in {self.verification_ttl_minutes} minutes."
            )
            if config.SMTP_USE_SSL:
                with smtplib.SMTP_SSL(
                    config.SMTP_HOST,
                    config.SMTP_PORT,
                    context=ssl.create_default_context(),
                    timeout=15,
                ) as smtp:
                    if config.SMTP_USERNAME:
                        smtp.login(config.SMTP_USERNAME, config.SMTP_PASSWORD or "")
                    smtp.send_message(message)
            else:
                with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as smtp:
                    smtp.starttls(context=ssl.create_default_context())
                    if config.SMTP_USERNAME:
                        smtp.login(config.SMTP_USERNAME, config.SMTP_PASSWORD or "")
                    smtp.send_message(message)
            return

        if self.app_env == "production":
            raise RuntimeError(
                "Configure an email API or SMTP settings to send "
                "verification email in production."
            )
        LOGGER.warning("Local verification code for %s: %s", email, code)

    def _new_verification_code(self, email: str) -> tuple[str, str, str, str]:
        code = f"{secrets.randbelow(1_000_000):06d}"
        now = utc_now()
        return (
            code,
            self._verification_hash(email, code),
            timestamp(now + timedelta(minutes=self.verification_ttl_minutes)),
            timestamp(now),
        )

    def _create_session(self, connection: sqlite3.Connection, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        now = utc_now()
        connection.execute(
            "INSERT INTO sessions(token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (
                _token_hash(token),
                user_id,
                timestamp(now + timedelta(hours=self.session_ttl_hours)),
                timestamp(now),
            ),
        )
        return token

    @staticmethod
    def _public_user(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "full_name": row["full_name"],
            "email": row["email"],
            "verified": bool(row["verified_at"]),
            "plan": row["plan"],
            "created_at": row["created_at"],
        }

    def signup(self, full_name: str, email: str, password: str) -> dict[str, str]:
        normalized_email = email.strip().lower()
        normalized_name = " ".join(full_name.split())
        if not normalized_name:
            raise AuthError("invalid_name", "Enter your full name.")
        salt = secrets.token_bytes(16)
        password_digest = _password_hash(password, salt)
        code, code_hash, expires_at, sent_at = self._new_verification_code(normalized_email)
        try:
            with connect(self.database_path) as connection:
                connection.execute("BEGIN IMMEDIATE")
                cursor = connection.execute(
                    """INSERT INTO users(
                        full_name, email, password_hash, password_salt,
                        verification_code_hash, verification_expires_at,
                        verification_sent_at, verification_attempts, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                    (
                        normalized_name,
                        normalized_email,
                        password_digest,
                        salt.hex(),
                        code_hash,
                        expires_at,
                        sent_at,
                        timestamp(),
                    ),
                )
                connection.commit()
                user_id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise AuthError("email_registered", "An account with this email already exists.", 409) from exc

        try:
            self._send_verification(normalized_email, code)
        except Exception as exc:
            LOGGER.exception("Verification delivery failed for %s", normalized_email)
            raise AuthError("verification_delivery_failed", "We could not send a verification code. Try again shortly.", 503) from exc
        return {"email": normalized_email, "message": "Enter the verification code to finish creating your account."}

    def resend_verification(self, email: str) -> dict[str, str]:
        normalized_email = email.strip().lower()
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = connection.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (normalized_email,)
            ).fetchone()
            if user is None or user["verified_at"]:
                connection.rollback()
                raise AuthError("verification_unavailable", "Verification is unavailable for this account.", 404)
            sent_at = datetime.fromisoformat(user["verification_sent_at"])
            if (utc_now() - sent_at).total_seconds() < self.verification_resend_seconds:
                connection.rollback()
                raise AuthError("resend_too_soon", "Wait before requesting another code.", 429)
            code, code_hash, expires_at, sent_at_value = self._new_verification_code(normalized_email)
            connection.execute(
                """UPDATE users SET verification_code_hash = ?, verification_expires_at = ?,
                   verification_sent_at = ?, verification_attempts = 0 WHERE id = ?""",
                (code_hash, expires_at, sent_at_value, user["id"]),
            )
            connection.commit()

        try:
            self._send_verification(normalized_email, code)
        except Exception as exc:
            LOGGER.exception("Verification delivery failed for %s", normalized_email)
            raise AuthError("verification_delivery_failed", "We could not send a verification code. Try again shortly.", 503) from exc
        return {"email": normalized_email, "message": "A new verification code has been sent."}

    def request_password_reset(self, email: str) -> dict[str, str]:
        normalized_email = email.strip().lower()
        with connect(self.database_path) as connection:
            user = connection.execute(
                "SELECT id, verified_at, password_reset_sent_at FROM users WHERE email = ? COLLATE NOCASE",
                (normalized_email,),
            ).fetchone()
            if user is None or not user["verified_at"]:
                return {"message": "If a verified account exists, a reset code has been sent."}
            sent_at = user["password_reset_sent_at"]
            if sent_at:
                last_sent = datetime.fromisoformat(sent_at)
                if (utc_now() - last_sent).total_seconds() < self.verification_resend_seconds:
                    return {"message": "If a verified account exists, a reset code has been sent."}
            code, code_hash, expires_at, sent_at_value = self._new_verification_code(normalized_email)
            connection.execute(
                """UPDATE users SET password_reset_code_hash = ?, password_reset_expires_at = ?,
                   password_reset_sent_at = ?, password_reset_attempts = 0 WHERE id = ?""",
                (code_hash, expires_at, sent_at_value, user["id"]),
            )
        try:
            self._send_verification(normalized_email, code)
        except Exception:
            LOGGER.exception("Password reset code delivery failed")
        return {"message": "If a verified account exists, a reset code has been sent."}

    def reset_password(self, email: str, code: str, new_password: str) -> dict[str, str]:
        normalized_email = email.strip().lower()
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = connection.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (normalized_email,)
            ).fetchone()
            if user is None or not user["verified_at"]:
                connection.rollback()
                raise AuthError("invalid_reset_code", "The reset code is invalid or expired.", 400)
            if user["password_reset_attempts"] >= self.verification_max_attempts:
                connection.rollback()
                raise AuthError("reset_locked", "Request a new code before trying again.", 429)
            expected = user["password_reset_code_hash"] or ""
            actual = self._verification_hash(normalized_email, code)
            expires_at = user["password_reset_expires_at"]
            expired = not expires_at or datetime.fromisoformat(expires_at) <= utc_now()
            if expired or not hmac.compare_digest(expected, actual):
                connection.execute(
                    "UPDATE users SET password_reset_attempts = password_reset_attempts + 1 WHERE id = ?",
                    (user["id"],),
                )
                connection.commit()
                raise AuthError("invalid_reset_code", "The reset code is invalid or expired.", 400)
            salt = secrets.token_bytes(16)
            connection.execute(
                """UPDATE users SET password_hash = ?, password_salt = ?,
                   password_reset_code_hash = NULL, password_reset_expires_at = NULL,
                   password_reset_attempts = 0 WHERE id = ?""",
                (_password_hash(new_password, salt), salt.hex(), user["id"]),
            )
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
            connection.commit()
        return {"message": "Password updated. Sign in with your new password."}

    def verify_email(self, email: str, code: str) -> tuple[dict[str, Any], str]:
        normalized_email = email.strip().lower()
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = connection.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (normalized_email,)
            ).fetchone()
            if user is None:
                connection.rollback()
                raise AuthError("invalid_verification", "The code is invalid or expired.", 400)
            if user["verified_at"]:
                connection.rollback()
                raise AuthError("already_verified", "This account is already verified.", 409)
            if user["verification_attempts"] >= self.verification_max_attempts:
                connection.rollback()
                raise AuthError("verification_locked", "Request a new code before trying again.", 429)
            expected = user["verification_code_hash"] or ""
            actual = self._verification_hash(normalized_email, code)
            expired = datetime.fromisoformat(user["verification_expires_at"]) <= utc_now()
            if expired or not hmac.compare_digest(expected, actual):
                connection.execute(
                    "UPDATE users SET verification_attempts = verification_attempts + 1 WHERE id = ?",
                    (user["id"],),
                )
                connection.commit()
                raise AuthError("invalid_verification", "The code is invalid or expired.", 400)

            verified_at = timestamp()
            connection.execute(
                """UPDATE users SET verified_at = ?, verification_code_hash = NULL,
                   verification_expires_at = NULL, verification_attempts = 0 WHERE id = ?""",
                (verified_at, user["id"]),
            )
            token = self._create_session(connection, user["id"])
            updated = connection.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
            connection.commit()
        return self._public_user(updated), token

    def login(self, email: str, password: str) -> tuple[dict[str, Any], str]:
        normalized_email = email.strip().lower()
        with connect(self.database_path) as connection:
            user = connection.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (normalized_email,)
            ).fetchone()
            if user is None:
                raise AuthError("invalid_credentials", "Email or password is incorrect.", 401)
            actual = _password_hash(password, bytes.fromhex(user["password_salt"]))
            if not hmac.compare_digest(user["password_hash"], actual):
                raise AuthError("invalid_credentials", "Email or password is incorrect.", 401)
            if not user["verified_at"]:
                raise AuthError("email_not_verified", "Verify your email before signing in.", 403)
            connection.execute("BEGIN IMMEDIATE")
            token = self._create_session(connection, user["id"])
            connection.commit()
        return self._public_user(user), token

    def get_current_user(self, token: str | None) -> dict[str, Any]:
        if not token:
            raise AuthError("authentication_required", "Sign in to continue.", 401)
        now = timestamp()
        with connect(self.database_path) as connection:
            row = connection.execute(
                """SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id
                   WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.verified_at IS NOT NULL""",
                (_token_hash(token), now),
            ).fetchone()
        if row is None:
            raise AuthError("authentication_required", "Your session expired. Sign in again.", 401)
        return self._public_user(row)

    def logout(self, token: str | None) -> None:
        if not token:
            return
        with connect(self.database_path) as connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))

    def quota(self, user_id: int) -> dict[str, Any]:
        with connect(self.database_path) as connection:
            row = connection.execute(
                """SELECT users.plan, COUNT(predictions.id) AS used FROM users
                   LEFT JOIN predictions ON predictions.user_id = users.id WHERE users.id = ?
                   GROUP BY users.id""",
                (user_id,),
            ).fetchone()
        if row is None:
            raise AuthError("authentication_required", "Sign in to continue.", 401)
        used = int(row["used"])
        return {
            "plan": row["plan"],
            "used": used,
            "limit": None,
            "remaining": None,
        }

    def predict_and_record(
        self,
        user_id: int,
        runtime: Any,
        region: str,
        overrides: dict[str, Any],
    ) -> dict[str, Any]:
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = connection.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
            if user is None:
                connection.rollback()
                raise AuthError("authentication_required", "Sign in to continue.", 401)

            resolved_inputs = runtime.resolve_inputs(region, overrides)
            result = runtime.predict(region, overrides)
            connection.execute(
                """INSERT INTO predictions(user_id, region, inputs_json, output_json, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    user_id,
                    region,
                    json.dumps(resolved_inputs, allow_nan=False),
                    json.dumps(result, allow_nan=False),
                    timestamp(),
                ),
            )
            connection.commit()
        return result

    def history(self, user_id: int, limit: int = 100, offset: int = 0) -> dict[str, Any]:
        with connect(self.database_path) as connection:
            rows = connection.execute(
                """SELECT id, region, inputs_json, output_json, created_at FROM predictions
                   WHERE user_id = ? ORDER BY id DESC LIMIT ? OFFSET ?""",
                (user_id, limit, offset),
            ).fetchall()
            total = connection.execute(
                "SELECT COUNT(*) FROM predictions WHERE user_id = ?", (user_id,)
            ).fetchone()[0]
        return {
            "items": [
                {
                    "id": row["id"],
                    "region": row["region"],
                    "inputs": json.loads(row["inputs_json"]),
                    "result": json.loads(row["output_json"]),
                    "created_at": row["created_at"],
                }
                for row in rows
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def subscription(self, user_id: int) -> dict[str, Any]:
        with connect(self.database_path) as connection:
            user = connection.execute(
                "SELECT plan, subscription_started_at, subscription_payment_method, subscription_mode FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if user is None:
            raise AuthError("authentication_required", "Sign in to continue.", 401)
        active = user["plan"] == "pro"
        return {
            "plan": user["plan"],
            "status": "active" if active else "inactive",
            "billing_mode": user["subscription_mode"],
            "payment_method": user["subscription_payment_method"],
            "started_at": user["subscription_started_at"],
            "price_reference": {"amount": 19, "currency": "USD", "interval": "month"},
            "payment_collected": False,
        }

    def activate_demo_plan(self, user_id: int, payment_method: str) -> dict[str, Any]:
        if payment_method not in {"card_demo", "mobile_wallet_demo"}:
            raise AuthError("invalid_payment_method", "Choose a supported demo payment option.", 422)
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """UPDATE users SET plan = 'pro', subscription_started_at = ?,
                   subscription_payment_method = ?, subscription_mode = 'demo'
                   WHERE id = ?""",
                (timestamp(), payment_method, user_id),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                raise AuthError("authentication_required", "Sign in to continue.", 401)
            connection.commit()
        return self.subscription(user_id)
