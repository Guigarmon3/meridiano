"""Tests de los endpoints HTTP de Meridiano."""

from __future__ import annotations

import os
import unittest

# Los tests de la API deben ser deterministas y no depender del snapshot real
# que haya en disco ni de la red.
os.environ["MERIDIAN_DATA_MODE"] = "demo"

from fastapi.testclient import TestClient

from app import app


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["demo"])
        self.assertEqual(payload["assets"], 120)
        self.assertFalse(payload["realtime"]["enabled"])
        self.assertEqual(payload["realtime"]["mode"], "polling")

    def test_bootstrap(self):
        response = self.client.get("/api/bootstrap")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["meta"]["universeSize"], 120)
        self.assertIn("market", payload)
        self.assertIn("screens", payload)

    def test_sources_declares_realtime_limits(self):
        response = self.client.get("/api/sources")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertFalse(payload["realtime"]["enabled"])
        self.assertEqual(payload["realtime"]["mode"], "polling")
        self.assertEqual(payload["realtime"]["refreshSeconds"], 15)
        self.assertEqual(payload["realtime"]["listRefreshSeconds"], 30)
        self.assertIn("retraso", payload["realtime"]["quoteDelay"])
        self.assertIn("15-30", payload["realtime"]["quoteDelay"])
        crypto = payload["cryptoRealtime"]
        self.assertEqual(crypto["provider"], "Binance")
        self.assertEqual(crypto["transport"], "websocket")
        self.assertIn("BTC", crypto["assets"])
        self.assertFalse(crypto["requiresAccount"])

    def test_asset_and_404(self):
        response = self.client.get("/api/assets/AAPL")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ticker"], "AAPL")
        self.assertEqual(self.client.get("/api/assets/aapl").status_code, 200)
        self.assertEqual(self.client.get("/api/assets/NOEXISTE").status_code, 404)

    def test_screener_filters_and_sorting(self):
        response = self.client.get("/api/screener", params={"pe_max": 20, "sort": "pe", "order": "asc"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertGreater(payload["count"], 0)
        values = [item["pe"] for item in payload["results"] if item["pe"] is not None]
        self.assertEqual(values, sorted(values))
        self.assertTrue(all(value <= 20 for value in values))

    def test_screener_alias_filters(self):
        payload = self.client.get("/api/screener", params={"debt_equity_max": 0.5}).json()
        self.assertGreater(payload["count"], 0)
        self.assertTrue(all(item["debtEquity"] <= 0.5 for item in payload["results"]))

    def test_screener_text_and_sector(self):
        payload = self.client.get("/api/screener", params={"q": "apple"}).json()
        self.assertEqual([item["ticker"] for item in payload["results"]], ["AAPL"])
        sector = self.client.get("/api/screener", params={"sector": "Tecnología"}).json()
        self.assertTrue(all(item["sector"] == "Tecnología" for item in sector["results"]))

    def test_screener_pro_alias_filters(self):
        payload = self.client.get("/api/screener", params={"analyst_upside_min": 0.05}).json()
        self.assertGreater(payload["count"], 0)
        self.assertTrue(all(item["analystUpside"] >= 0.05 for item in payload["results"]))
        beta = self.client.get("/api/screener", params={"beta_max": 1.0}).json()
        self.assertGreater(beta["count"], 0)
        self.assertTrue(all(item["beta"] <= 1.0 for item in beta["results"]))

    def test_options_are_disabled_in_demo(self):
        response = self.client.get("/api/assets/AAPL/options")
        self.assertEqual(response.status_code, 409)
        self.assertIn("datos reales", response.json()["detail"])

    def test_quotes_are_disabled_in_demo(self):
        response = self.client.get("/api/quotes", params={"tickers": "AAPL,MSFT"})
        self.assertEqual(response.status_code, 409)
        self.assertIn("datos reales", response.json()["detail"])

    def test_glossary(self):
        response = self.client.get("/api/glossary")
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()["count"], 80)
        entry = self.client.get("/api/glossary/per")
        self.assertEqual(entry.status_code, 200)
        self.assertEqual(entry.json()["slug"], "per")
        self.assertEqual(self.client.get("/api/glossary/no-existe").status_code, 404)

    def test_news_calendar_guides_and_pro_map(self):
        self.assertGreaterEqual(len(self.client.get("/api/news").json()), 8)
        self.assertGreaterEqual(len(self.client.get("/api/calendar").json()), 10)
        self.assertEqual(len(self.client.get("/api/guides").json()), 6)
        self.assertEqual(self.client.get("/api/guides/analizar-accion").status_code, 200)
        self.assertEqual(self.client.get("/api/guides/no-existe").status_code, 404)
        pro = self.client.get("/api/pro-map").json()
        self.assertIn("map", pro)
        self.assertIn("principles", pro)

    def test_search(self):
        payload = self.client.get("/api/search", params={"q": "apple"}).json()
        self.assertEqual(payload["results"][0]["ticker"], "AAPL")
        empty = self.client.get("/api/search", params={"q": ""}).json()
        self.assertEqual(empty["results"], [])
        glossary = self.client.get("/api/search", params={"q": "per"}).json()
        self.assertTrue(any(item["type"] == "glossary" for item in glossary["results"]))

    def test_static_frontend_is_served(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Meridiano", response.text)
        self.assertIn("styles.css", response.text)


if __name__ == "__main__":
    unittest.main()
