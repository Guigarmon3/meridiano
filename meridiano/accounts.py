"""Cuentas locales y alertas de precio.

Todo se guarda en un fichero SQLite del propio servidor. No hay servicios de
pago, correos, rastreadores ni recuperación de contraseña: es una cuenta
opcional para conservar alertas entre visitas, no un sistema de identidad.

La contraseña se guarda con PBKDF2-SHA256 y sal aleatoria. Las sesiones usan
una cookie HttpOnly cuyo token se almacena hasheado en la base de datos.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

PBKDF2_ITERATIONS = 210_000
SESSION_DAYS = 30
MAX_ALERTS = 20
MAX_NOTE = 120
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TICKER_RE = re.compile(r"^[A-Z0-9.^=\-]{1,15}$")
DIRECTIONS = {"above", "below"}


class AccountError(ValueError):
    """Error de validación con un código HTTP asociado."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _iso(moment: datetime) -> str:
    return moment.isoformat()


def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _user_payload(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "email": row["email"], "createdAt": row["created_at"]}


def _alert_payload(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "ticker": row["ticker"],
        "direction": row["direction"],
        "target": row["target"],
        "note": row["note"],
        "createdAt": row["created_at"],
        "triggeredAt": row["triggered_at"],
        "triggeredPrice": row["triggered_price"],
        "active": row["triggered_at"] is None,
    }


class AccountStore:
    """Persistencia mínima de usuarios, sesiones y alertas."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init()

    # ------------------------------------------------------------------
    # Conexión y esquema
    # ------------------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    @contextmanager
    def _db(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _init(self) -> None:
        with self._db() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    ticker TEXT NOT NULL,
                    direction TEXT NOT NULL CHECK (direction IN ('above', 'below')),
                    target REAL NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    triggered_at TEXT,
                    triggered_price REAL
                );
                CREATE INDEX IF NOT EXISTS idx_alerts_user ON alerts(user_id);
                """
            )

    # ------------------------------------------------------------------
    # Cuentas y sesiones
    # ------------------------------------------------------------------
    def register(self, email: str, password: str) -> tuple[dict, str]:
        normalized = self._validate_credentials(email, password)
        password_hash = _hash_password(password)
        now = _utc_now()
        try:
            with self._lock, self._db() as connection:
                cursor = connection.execute(
                    "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                    (normalized, password_hash, _iso(now)),
                )
                user_id = int(cursor.lastrowid)
                user = {"id": user_id, "email": normalized, "createdAt": _iso(now)}
                token = self._create_session(connection, user_id, now)
                return user, token
        except sqlite3.IntegrityError as error:
            raise AccountError("Ya existe una cuenta con ese correo.", 409) from error

    def login(self, email: str, password: str) -> tuple[dict, str]:
        normalized = email.strip().lower()
        with self._db() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE email = ?", (normalized,)
            ).fetchone()
        if row is None or not _verify_password(password, row["password_hash"]):
            raise AccountError("Correo o contraseña incorrectos.", 401)
        now = _utc_now()
        with self._lock, self._db() as connection:
            token = self._create_session(connection, row["id"], now)
        return _user_payload(row), token

    def _create_session(self, connection: sqlite3.Connection, user_id: int, now: datetime) -> str:
        token = secrets.token_urlsafe(32)
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (
                _token_hash(token),
                user_id,
                _iso(now),
                _iso(now + timedelta(days=SESSION_DAYS)),
            ),
        )
        return token

    def user_for_token(self, token: str | None) -> dict | None:
        if not token:
            return None
        now = _iso(_utc_now())
        with self._db() as connection:
            row = connection.execute(
                """
                SELECT users.*, sessions.expires_at AS session_expires
                FROM sessions JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ?
                """,
                (_token_hash(token),),
            ).fetchone()
            if row is None:
                return None
            if row["session_expires"] <= now:
                with self._lock:
                    connection.execute(
                        "DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),)
                    )
                return None
            return _user_payload(row)

    def logout(self, token: str | None) -> None:
        if not token:
            return
        with self._lock, self._db() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),)
            )

    @staticmethod
    def _validate_credentials(email: str, password: str) -> str:
        normalized = (email or "").strip().lower()
        if not EMAIL_RE.match(normalized) or len(normalized) > 254:
            raise AccountError("Escribe un correo válido, por ejemplo nombre@dominio.com.")
        if len(password or "") < 8:
            raise AccountError("La contraseña debe tener al menos 8 caracteres.")
        if len(password) > 128:
            raise AccountError("La contraseña es demasiado larga (máximo 128 caracteres).")
        return normalized

    # ------------------------------------------------------------------
    # Alertas
    # ------------------------------------------------------------------
    def list_alerts(self, user_id: int) -> list[dict]:
        with self._db() as connection:
            rows = connection.execute(
                """
                SELECT * FROM alerts WHERE user_id = ?
                ORDER BY (triggered_at IS NOT NULL), created_at DESC, id DESC
                """,
                (user_id,),
            ).fetchall()
        return [_alert_payload(row) for row in rows]

    def count_alerts(self, user_id: int) -> int:
        with self._db() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total FROM alerts WHERE user_id = ?", (user_id,)
            ).fetchone()
        return int(row["total"])

    def create_alert(
        self, user_id: int, ticker: str, direction: str, target: float, note: str = ""
    ) -> dict:
        symbol = (ticker or "").strip().upper()
        if not TICKER_RE.match(symbol):
            raise AccountError("El ticker no es válido.")
        if direction not in DIRECTIONS:
            raise AccountError("La condición debe ser «por encima» o «por debajo».")
        try:
            value = float(target)
        except (TypeError, ValueError) as error:
            raise AccountError("El precio objetivo debe ser un número.") from error
        if value <= 0 or value != value or value in (float("inf"), float("-inf")):
            raise AccountError("El precio objetivo debe ser mayor que cero.")
        clean_note = (note or "").strip()[:MAX_NOTE]
        if self.count_alerts(user_id) >= MAX_ALERTS:
            raise AccountError(f"Máximo {MAX_ALERTS} alertas por cuenta.", 409)
        now = _iso(_utc_now())
        with self._lock, self._db() as connection:
            cursor = connection.execute(
                """
                INSERT INTO alerts (user_id, ticker, direction, target, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, symbol, direction, value, clean_note, now),
            )
            row = connection.execute(
                "SELECT * FROM alerts WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _alert_payload(row)

    def delete_alert(self, user_id: int, alert_id: int) -> bool:
        with self._lock, self._db() as connection:
            cursor = connection.execute(
                "DELETE FROM alerts WHERE id = ? AND user_id = ?", (alert_id, user_id)
            )
            return cursor.rowcount > 0

    def reset_alert(self, user_id: int, alert_id: int) -> dict | None:
        with self._lock, self._db() as connection:
            cursor = connection.execute(
                """
                UPDATE alerts SET triggered_at = NULL, triggered_price = NULL
                WHERE id = ? AND user_id = ?
                """,
                (alert_id, user_id),
            )
            if cursor.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM alerts WHERE id = ? AND user_id = ?", (alert_id, user_id)
            ).fetchone()
        return _alert_payload(row) if row else None

    def evaluate_alerts(self, user_id: int, prices: dict[str, float]) -> dict:
        """Activa las alertas cuyo objetivo se ha cruzado con el último precio.

        Devuelve todas las alertas y cuántas se han activado en esta pasada.
        Solo compara tickers con precio disponible; no sale a la red.
        """
        now = _iso(_utc_now())
        triggered = 0
        with self._lock, self._db() as connection:
            rows = connection.execute(
                "SELECT * FROM alerts WHERE user_id = ? AND triggered_at IS NULL",
                (user_id,),
            ).fetchall()
            for row in rows:
                price = prices.get(row["ticker"])
                if price is None:
                    continue
                hit = (
                    row["direction"] == "above" and price >= row["target"]
                ) or (
                    row["direction"] == "below" and price <= row["target"]
                )
                if not hit:
                    continue
                connection.execute(
                    """
                    UPDATE alerts SET triggered_at = ?, triggered_price = ?
                    WHERE id = ? AND triggered_at IS NULL
                    """,
                    (now, float(price), row["id"]),
                )
                triggered += 1
            alerts = connection.execute(
                """
                SELECT * FROM alerts WHERE user_id = ?
                ORDER BY (triggered_at IS NOT NULL), created_at DESC, id DESC
                """,
                (user_id,),
            ).fetchall()
        return {
            "alerts": [_alert_payload(row) for row in alerts],
            "triggered": triggered,
            "checkedAt": now,
            "limit": MAX_ALERTS,
        }

    def evaluate_all(self, prices: dict[str, float]) -> int:
        with self._db() as connection:
            user_ids = [
                int(row["user_id"])
                for row in connection.execute(
                    "SELECT DISTINCT user_id FROM alerts WHERE triggered_at IS NULL"
                ).fetchall()
            ]
        total = 0
        for user_id in user_ids:
            total += int(self.evaluate_alerts(user_id, prices)["triggered"])
        return total
