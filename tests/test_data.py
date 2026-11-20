"""Tests del universo de datos, fichas, screener y contenidos editoriales."""

from __future__ import annotations

import unittest

from meridiano import data, editorial, glossary, universe


class UniverseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.universe = data.build_universe()

    def test_asset_counts_match_sources(self):
        expected = (
            len(universe.STOCKS) + len(universe.INDICES) + len(universe.ETFS)
            + len(universe.CRYPTO) + len(universe.CURRENCIES)
            + len(universe.COMMODITIES) + len(universe.BONDS)
        )
        self.assertEqual(len(self.universe["summaries"]), expected)
        self.assertEqual(len(self.universe["details"]), expected)
        self.assertEqual(expected, 120)

    def test_tickers_are_unique(self):
        tickers = [item["ticker"] for item in self.universe["summaries"]]
        self.assertEqual(len(tickers), len(set(tickers)))

    def test_every_detail_has_core_fields(self):
        required = {
            "ticker", "name", "type", "price", "changePct", "currency",
            "history", "spark", "quote", "description",
        }
        for ticker, detail in self.universe["details"].items():
            self.assertTrue(required.issubset(detail.keys()), ticker)
            self.assertGreater(len(detail["history"]), 100, ticker)
            self.assertEqual(detail["history"][-1]["c"], detail["price"], ticker)

    def test_stock_details_include_health_and_fair_value(self):
        stock = data.get_asset("AAPL")
        self.assertIsNotNone(stock)
        self.assertEqual(stock["type"], "stock")
        self.assertGreaterEqual(stock["health"]["total"], 0)
        self.assertLessEqual(stock["health"]["total"], 100)
        fair = stock["fairValueDetail"]
        self.assertLessEqual(fair["low"], fair["base"])
        self.assertLessEqual(fair["base"], fair["high"])
        self.assertTrue(fair["methods"])
        self.assertIsNotNone(stock["peers"])

    def test_get_asset_is_case_insensitive_and_missing_returns_none(self):
        self.assertEqual(data.get_asset("aapl")["ticker"], "AAPL")
        self.assertIsNone(data.get_asset("NOEXISTE"))

    def test_bootstrap_contract(self):
        bootstrap = data.get_bootstrap()
        self.assertTrue(bootstrap["meta"]["demo"])
        self.assertEqual(bootstrap["meta"]["universeSize"], 120)
        self.assertIn("disclaimer", bootstrap["meta"])
        self.assertEqual(
            len(bootstrap["market"]["stocks"]), len(universe.STOCKS)
        )
        self.assertEqual(len(bootstrap["screens"]), len(editorial.SCREENS))
        self.assertTrue(bootstrap["news"])


class ScreenerTests(unittest.TestCase):
    def test_sort_places_missing_values_last(self):
        result = data.get_screener({}, sort="dividendYield", order="desc")
        values = [item["dividendYield"] for item in result["results"]]
        first_none = next((i for i, value in enumerate(values) if value is None), len(values))
        self.assertTrue(all(value is None for value in values[first_none:]))
        self.assertTrue(all(value is not None for value in values[:first_none]))

    def test_snake_case_alias_filters(self):
        result = data.get_screener({"debt_equity_max": 0.6})
        self.assertGreater(result["count"], 0)
        for item in result["results"]:
            self.assertIsNotNone(item["debtEquity"])
            self.assertLessEqual(item["debtEquity"], 0.6)

    def test_min_and_max_filters(self):
        result = data.get_screener({"pe_min": 10, "pe_max": 25})
        for item in result["results"]:
            self.assertGreaterEqual(item["pe"], 10)
            self.assertLessEqual(item["pe"], 25)

    def test_query_and_sector_filters(self):
        by_name = data.get_screener({}, query="apple")
        self.assertEqual([item["ticker"] for item in by_name["results"]], ["AAPL"])
        by_sector = data.get_screener({}, sector="Tecnología")
        self.assertTrue(by_sector["results"])
        self.assertTrue(all(item["sector"] == "Tecnología" for item in by_sector["results"]))

    def test_all_editorial_screens_have_results(self):
        screens = data.build_universe()["screens"]
        self.assertEqual(len(screens), 5)
        for screen in screens:
            self.assertTrue(screen["results"], screen["id"])
            self.assertLessEqual(len(screen["results"]), 4)


class EditorialTests(unittest.TestCase):
    def test_glossary_is_complete(self):
        payload = data.get_glossary()
        self.assertGreaterEqual(payload["count"], 80)
        slugs = [entry["slug"] for entry in payload["entries"]]
        self.assertEqual(len(slugs), len(set(slugs)))
        required = {"term", "short", "definition", "formula", "interpretation", "example", "caveat"}
        for entry in payload["entries"]:
            self.assertTrue(required.issubset(entry.keys()), entry["slug"])

    def test_guides_news_and_calendar(self):
        self.assertEqual(len(data.get_guides()), 6)
        self.assertGreaterEqual(len(data.get_news()), 8)
        self.assertGreaterEqual(len(data.get_calendar()), 10)
        self.assertIsNotNone(data.get_guide("analizar-accion"))
        self.assertIsNone(data.get_guide("no-existe"))

    def test_pro_map_lists_every_area(self):
        pro = data.get_pro_map()
        self.assertGreaterEqual(len(pro["map"]), 10)
        self.assertTrue(pro["principles"])
        for area in pro["map"]:
            self.assertIn("area", area)
            self.assertIn("meridiano", area)
            self.assertIn("limit", area)


if __name__ == "__main__":
    unittest.main()
