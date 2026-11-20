"""Cuentas locales y alertas: API, validación y aislamiento entre usuarios.

Usa el universo demo y una base SQLite temporal; no toca la red ni la base
de datos real del servidor.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

os.environ["MERIDIAN_DATA_MODE"] = "demo"
os.environ["MERIDIAN_DB"] = str(Path(tempfile.mkdtemp(prefix="meridiano-app-")) / "app.db")

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402
from meridiano.accounts import AccountStore  # noqa: E402


def _price(ticker: str) -> float:
    for group in app_module.STORE.bootstrap()["market"].values():
        for asset in group or []:
            if asset.get("ticker") == ticker:
                return float(asset["price"])
    raise AssertionError(f"Ticker {ticker} no encontrado en el universo demo")


class AccountApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = Path(tempfile.mkdtemp(prefix="meridiano-accounts-"))
        self.store = AccountStore(self.directory / "test.db")
        self.previous = app_module.ACCOUNTS
        app_module.ACCOUNTS = self.store
        self.client = TestClient(app_module.app)

    def tearDown(self) -> None:
        app_module.ACCOUNTS = self.previous
        self.client.close()

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def register(self, email: str = "ana@example.com", password: str = "secreto123"):
        return self.client.post(
            "/api/auth/register", json={"email": email, "password": password}
        )

    def login(self, email: str = "ana@example.com", password: str = "secreto123"):
        return self.client.post(
            "/api/auth/login", json={"email": email, "password": password}
        )

    def create_alert(self, ticker: str, direction: str, target: float, note: str = ""):
        return self.client.post(
            "/api/alerts",
            json={"ticker": ticker, "direction": direction, "target": target, "note": note},
        )

    # ------------------------------------------------------------------
    # Cuentas
    # ------------------------------------------------------------------
    def test_register_login_me_and_logout(self) -> None:
        response = self.register("  Ana@Example.com ")
        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["user"]["email"], "ana@example.com")
        self.assertNotIn("password", payload)
        self.assertNotIn("hash", payload)

        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["email"], "ana@example.com")

        logout = self.client.post("/api/auth/logout")
        self.assertEqual(logout.status_code, 200)
        self.assertIsNone(self.client.get("/api/auth/me").json()["user"])

        login = self.login()
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["user"]["email"], "ana@example.com")

    def test_duplicate_email_is_rejected(self) -> None:
        self.assertEqual(self.register().status_code, 201)
        duplicate = self.register()
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn("existe", duplicate.json()["detail"].lower())

    def test_invalid_email_and_short_password(self) -> None:
        bad_email = self.register("no-es-un-correo")
        self.assertEqual(bad_email.status_code, 400)
        short = self.register("otra@example.com", "corta")
        self.assertEqual(short.status_code, 400)

    def test_wrong_password_does_not_reveal_account(self) -> None:
        self.register()
        response = self.login(password="incorrecta")
        self.assertEqual(response.status_code, 401)
        self.assertIn("incorrectos", response.json()["detail"])

    def test_session_cookie_is_http_only_and_same_site(self) -> None:
        response = self.register()
        cookie = response.headers.get("set-cookie", "").lower()
        self.assertIn("meridiano_session=", cookie)
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=lax", cookie)
        self.assertNotIn("prueba", cookie)

    def test_password_is_hashed_in_database(self) -> None:
        self.register()
        with closing(sqlite3.connect(self.store.path)) as connection:
            row = connection.execute("SELECT password_hash FROM users").fetchone()
        self.assertIsNotNone(row)
        self.assertTrue(row[0].startswith("pbkdf2_sha256$"))
        self.assertNotIn("secreto123", row[0])

    # ------------------------------------------------------------------
    # Alertas
    # ------------------------------------------------------------------
    def test_alerts_require_a_session(self) -> None:
        self.assertEqual(self.client.get("/api/alerts").status_code, 401)
        self.assertEqual(self.create_alert("AAPL", "above", 1).status_code, 401)

    def test_create_list_evaluate_reset_and_delete(self) -> None:
        self.register()
        price = _price("AAPL")

        active = self.create_alert("aapl", "above", round(price + 50, 2), "aviso")
        self.assertEqual(active.status_code, 201)
        self.assertEqual(active.json()["alert"]["ticker"], "AAPL")
        self.assertTrue(active.json()["alert"]["active"])

        still_active = self.client.get("/api/alerts").json()
        self.assertEqual(still_active["triggered"], 0)
        self.assertEqual(len(still_active["alerts"]), 1)

        crossed = self.create_alert("AAPL", "above", round(price - 1, 2))
        self.assertEqual(crossed.status_code, 201)
        checked = self.client.get("/api/alerts").json()
        self.assertEqual(checked["triggered"], 1)
        triggered = next(item for item in checked["alerts"] if item["id"] == crossed.json()["alert"]["id"])
        self.assertFalse(triggered["active"])
        self.assertIsNotNone(triggered["triggeredAt"])
        self.assertAlmostEqual(triggered["triggeredPrice"], price)

        reset = self.client.post(f"/api/alerts/{triggered['id']}/reset")
        self.assertEqual(reset.status_code, 200)
        self.assertTrue(reset.json()["alert"]["active"])

        deleted = self.client.delete(f"/api/alerts/{triggered['id']}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(len(self.client.get("/api/alerts").json()["alerts"]), 1)

    def test_below_direction(self) -> None:
        self.register()
        price = _price("AAPL")
        response = self.create_alert("AAPL", "below", round(price + 1, 2))
        self.assertEqual(response.status_code, 201)
        checked = self.client.get("/api/alerts").json()
        self.assertEqual(checked["triggered"], 1)
        self.assertFalse(checked["alerts"][0]["active"])

    def test_unknown_ticker_is_rejected(self) -> None:
        self.register()
        response = self.create_alert("NOEXISTE", "above", 10)
        self.assertEqual(response.status_code, 400)

    def test_alert_limit(self) -> None:
        self.register()
        price = _price("AAPL")
        for index in range(20):
            response = self.create_alert("AAPL", "above", price + 100 + index)
            self.assertEqual(response.status_code, 201, response.text)
        extra = self.create_alert("AAPL", "above", price + 200)
        self.assertEqual(extra.status_code, 409)

    def test_alerts_are_isolated_between_users(self) -> None:
        self.register("ana@example.com")
        created = self.create_alert("AAPL", "above", _price("AAPL") + 10).json()["alert"]
        self.client.post("/api/auth/logout")

        self.register("luis@example.com")
        self.assertEqual(self.client.delete(f"/api/alerts/{created['id']}").status_code, 404)
        self.assertEqual(self.client.post(f"/api/alerts/{created['id']}/reset").status_code, 404)
        self.assertEqual(self.client.get("/api/alerts").json()["alerts"], [])


if __name__ == "__main__":
    unittest.main()
