"""Tests de las listas fuente del universo y del helper ``stock()``."""

from __future__ import annotations

import math
import re
import unittest
from datetime import date

from meridiano import universe

GROUPS = (
    "STOCKS", "INDICES", "ETFS", "CRYPTO",
    "CURRENCIES", "COMMODITIES", "BONDS",
)
EXPECTED_TYPES = {
    "STOCKS": "stock",
    "INDICES": "index",
    "ETFS": "etf",
    "CRYPTO": "crypto",
    "CURRENCIES": "currency",
    "COMMODITIES": "commodity",
    "BONDS": "bond",
}
TICKER = re.compile(r"^[A-Z0-9][A-Z0-9.\-]*$")


def _all_assets():
    for name in GROUPS:
        yield from getattr(universe, name)


def _stock_kwargs(**overrides):
    data = {
        "ticker": "TEST",
        "name": "Test Corp",
        "exchange": "NASDAQ",
        "currency": "USD",
        "country": "España",
        "sector": "Tecnología",
        "industry": "Software",
        "price": 10.0,
        "change_pct": 0.01,
        "shares": 100.0,
        "revenue": 500.0,
        "gross_margin": 0.5,
        "op_margin": 0.2,
        "net_margin": 0.1,
        "roe": 0.2,
        "debt_equity": 0.3,
        "current_ratio": 1.5,
        "asset_turnover": 0.8,
        "fcf_conversion": 1.0,
        "payout": 0.2,
        "revenue_growth": 0.05,
        "eps_growth": 0.06,
        "forward_eps_growth": 0.07,
        "beta": 1.1,
        "target": 12.0,
        "volume": 1000.0,
        "employees": 10,
        "founded": 2000,
        "ceo": "Ada",
        "description": "Descripción",
        "moat": "Foso",
        "risks": "Riesgos",
        "peers": ["AAPL"],
    }
    data.update(overrides)
    return data


class StockHelperTests(unittest.TestCase):
    def test_defaults(self):
        item = universe.stock(**_stock_kwargs())
        self.assertEqual(item["avg_volume"], 1000.0 * 0.88)
        self.assertEqual(item["beta_input"], 1.1)
        self.assertEqual(item["cagr"], 0.10)
        self.assertEqual(item["vol"], 0.28)
        self.assertFalse(item["is_bank"])
        self.assertEqual(item["current_asset_pct"], 0.35)
        self.assertEqual(item["inventory_pct"], 0.18)
        self.assertEqual(item["interest_rate"], 0.045)
        self.assertEqual(item["cash_ratio"], 0.55)
        self.assertEqual(item["website"], "")
        self.assertEqual(item["type"], "stock")

    def test_overrides(self):
        item = universe.stock(
            **_stock_kwargs(
                cagr=0.04,
                vol=0.2,
                is_bank=True,
                current_asset_pct=0.1,
                inventory_pct=0.0,
                interest_rate=0.03,
                cash_ratio=0.4,
                website="banco.example",
            )
        )
        self.assertEqual(item["cagr"], 0.04)
        self.assertEqual(item["vol"], 0.2)
        self.assertTrue(item["is_bank"])
        self.assertEqual(item["current_asset_pct"], 0.1)
        self.assertEqual(item["inventory_pct"], 0.0)
        self.assertEqual(item["interest_rate"], 0.03)
        self.assertEqual(item["cash_ratio"], 0.4)
        self.assertEqual(item["website"], "banco.example")
        self.assertEqual(item["type"], "stock")

    def test_helper_matches_the_schema_used_by_stocks(self):
        self.assertEqual(
            set(universe.stock(**_stock_kwargs())),
            set(universe.STOCKS[0]),
        )


class AssetListTests(unittest.TestCase):
    def test_tickers_are_unique_and_well_formed(self):
        tickers = [item["ticker"] for item in _all_assets()]
        self.assertEqual(len(tickers), len(set(tickers)))
        for ticker in tickers:
            self.assertRegex(ticker, TICKER)

    def test_common_fields(self):
        for name in GROUPS:
            for item in getattr(universe, name):
                ticker = item["ticker"]
                self.assertEqual(item["type"], EXPECTED_TYPES[name], ticker)
                for key in ("name", "exchange", "currency", "country", "description"):
                    self.assertIsInstance(item[key], str, f"{ticker}: {key}")
                    self.assertTrue(item[key].strip(), f"{ticker}: {key}")
                self.assertIsInstance(item["price"], (int, float), ticker)
                self.assertGreater(item["price"], 0, ticker)
                for key in ("cagr", "vol"):
                    self.assertIsInstance(item[key], (int, float), f"{ticker}: {key}")
                    self.assertTrue(math.isfinite(item[key]), f"{ticker}: {key}")

    def test_change_field_depends_on_asset_class(self):
        for name in GROUPS:
            expected = "change_pp" if name == "BONDS" else "change_pct"
            other = "change_pct" if name == "BONDS" else "change_pp"
            for item in getattr(universe, name):
                self.assertIn(expected, item, item["ticker"])
                self.assertNotIn(other, item, item["ticker"])
                self.assertIsInstance(item[expected], (int, float), item["ticker"])
                self.assertTrue(math.isfinite(item[expected]), item["ticker"])


class StockListTests(unittest.TestCase):
    def test_positive_magnitudes_and_founding_year(self):
        for item in universe.STOCKS:
            ticker = item["ticker"]
            for key in ("shares", "revenue", "target", "volume", "employees"):
                self.assertGreater(item[key], 0, f"{ticker}: {key}")
            self.assertGreater(item["founded"], 1700, ticker)
            self.assertLessEqual(item["founded"], date.today().year, ticker)
            self.assertIsInstance(item["peers"], list, ticker)
            self.assertTrue(item["peers"], ticker)
            self.assertTrue(
                all(isinstance(peer, str) and peer for peer in item["peers"]),
                ticker,
            )

    def test_current_ratio_margins_and_payout(self):
        for item in universe.STOCKS:
            ticker = item["ticker"]
            ratio = item["current_ratio"]
            self.assertTrue(ratio is None or ratio > 0, ticker)
            self.assertGreaterEqual(item["gross_margin"], 0.0, ticker)
            self.assertLessEqual(item["gross_margin"], 1.0, ticker)
            self.assertGreaterEqual(item["payout"], 0.0, ticker)
            self.assertLessEqual(item["payout"], 1.0, ticker)

    def test_average_volume_is_88_percent_of_volume(self):
        for item in universe.STOCKS:
            self.assertAlmostEqual(
                item["avg_volume"], item["volume"] * 0.88, places=6,
                msg=item["ticker"],
            )

    def test_banks_do_not_have_current_ratio(self):
        banks = [item for item in universe.STOCKS if item["is_bank"]]
        self.assertTrue(banks)
        for bank in banks:
            self.assertIsNone(bank["current_ratio"], bank["ticker"])


class OtherAssetListTests(unittest.TestCase):
    def test_indices_list_components(self):
        for item in universe.INDICES:
            self.assertIsInstance(item["components"], list, item["ticker"])
            self.assertTrue(item["components"], item["ticker"])
            self.assertTrue(
                all(isinstance(t, str) and t for t in item["components"]),
                item["ticker"],
            )

    def test_etfs_fields(self):
        for item in universe.ETFS:
            ticker = item["ticker"]
            self.assertIsInstance(item["holdings"], list, ticker)
            self.assertTrue(
                all(isinstance(t, str) for t in item["holdings"]), ticker
            )
            self.assertIsInstance(item["inception"], int, ticker)
            self.assertTrue(str(item["benchmark"]).strip(), ticker)
            self.assertTrue(str(item["risk"]).strip(), ticker)
            self.assertGreater(item["ter"], 0, ticker)
            self.assertGreater(item["aum"], 0, ticker)

    def test_crypto_fields(self):
        for item in universe.CRYPTO:
            ticker = item["ticker"]
            self.assertGreater(item["market_cap"], 0, ticker)
            self.assertTrue(str(item["supply"]).strip(), ticker)
            self.assertTrue(str(item["category"]).strip(), ticker)

    def test_currencies_have_base_and_quote(self):
        for item in universe.CURRENCIES:
            ticker = item["ticker"]
            self.assertTrue(str(item["base"]).strip(), ticker)
            self.assertTrue(str(item["quote"]).strip(), ticker)
            self.assertNotEqual(item["base"], item["quote"], ticker)

    def test_commodities_have_unit_and_category(self):
        for item in universe.COMMODITIES:
            ticker = item["ticker"]
            self.assertTrue(str(item["unit"]).strip(), ticker)
            self.assertTrue(str(item["category"]).strip(), ticker)

    def test_bonds_have_duration_maturity_issuer_and_rating(self):
        for item in universe.BONDS:
            ticker = item["ticker"]
            self.assertIsInstance(item["duration"], (int, float), ticker)
            self.assertGreater(item["duration"], 0, ticker)
            for key in ("maturity", "issuer", "rating"):
                self.assertTrue(str(item[key]).strip(), f"{ticker}: {key}")


if __name__ == "__main__":
    unittest.main()
