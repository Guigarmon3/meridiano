"""Tests de la capa live sin red.

``FakeProvider`` implementa la misma interfaz que ``YahooProvider`` para poder
probar el parseo, los fundamentales, la construcción de fichas, el snapshot y
el ``LiveStore`` de forma determinista.
"""

from __future__ import annotations

import json
import math
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from meridiano import universe
from meridiano.live import (
    LiveDataError,
    LiveStore,
    SYMBOL_NOTES,
    YAHOO_SYMBOLS,
    _relevant_news,
    build_fundamentals,
    build_live_asset,
    build_quote_batch,
    parse_chart,
    parse_quote_payload,
    refresh_snapshot,
)


def _epoch(day: datetime) -> int:
    return int(day.timestamp())


class FakeProvider:
    """Proveedor determinista con la misma interfaz que ``YahooProvider``."""

    name = "Yahoo Finance"
    url = "https://finance.yahoo.com"

    def __init__(self, *, days: int = 320):
        self.days = days
        self.calls: list[tuple[str, str]] = []

    def _series(self, symbol: str) -> tuple[list[int], list[float]]:
        base = 40 + (sum(ord(char) for char in symbol) % 260)
        start = datetime(2024, 1, 2, tzinfo=timezone.utc)
        timestamps: list[int] = []
        closes: list[float] = []
        for index in range(self.days):
            day = start + timedelta(days=index)
            price = base * (
                1
                + 0.0004 * index
                + 0.06 * math.sin(index / 11)
                + 0.01 * math.cos(index / 3)
            )
            timestamps.append(_epoch(day))
            closes.append(round(price, 4))
        return timestamps, closes

    def fetch_chart(self, symbol: str, range_: str = "5y", interval: str = "1d") -> dict:
        self.calls.append(("chart", symbol))
        timestamps, closes = self._series(symbol)
        volumes = [1_000_000 + index * 1_000 for index in range(len(closes))]
        opens = [round(value * 0.998, 4) for value in closes]
        highs = [round(value * 1.004, 4) for value in closes]
        lows = [round(value * 0.994, 4) for value in closes]
        price = closes[-1]
        return {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "currency": "USD",
                            "symbol": symbol,
                            "exchangeName": "NMS",
                            "fullExchangeName": "NasdaqGS",
                            "regularMarketPrice": price,
                            "previousClose": closes[-2],
                            "regularMarketTime": timestamps[-1] + 3_600,
                            "regularMarketVolume": volumes[-1],
                            "regularMarketDayHigh": highs[-1],
                            "regularMarketDayLow": lows[-1],
                            "regularMarketOpen": opens[-1],
                        },
                        "timestamp": timestamps,
                        "indicators": {
                            "quote": [
                                {
                                    "open": opens,
                                    "high": highs,
                                    "low": lows,
                                    "close": closes,
                                    "volume": volumes,
                                }
                            ]
                        },
                    }
                ],
                "error": None,
            }
        }

    def fetch_info(self, symbol: str) -> dict:
        self.calls.append(("info", symbol))
        return {
            "longName": f"Empresa {symbol}",
            "shortName": symbol,
            "quoteType": "EQUITY",
            "currency": "USD",
            "country": "United States",
            "sector": "Technology",
            "industry": "Consumer Electronics",
            "fullExchangeName": "NasdaqGS",
            "marketCap": 10_000_000_000,
            "sharesOutstanding": 100_000_000,
            "totalRevenue": 1_000_000_000,
            "grossProfits": 500_000_000,
            "netIncomeToCommon": 200_000_000,
            "ebitda": 350_000_000,
            "totalAssets": 2_000_000_000,
            "totalDebt": 300_000_000,
            "totalCash": 100_000_000,
            "freeCashflow": 150_000_000,
            "trailingEps": 2.0,
            "forwardEps": 2.2,
            "bookValue": 8.0,
            "trailingPE": 50.0,
            "priceToBook": 12.5,
            "dividendRate": 0.8,
            "payoutRatio": 0.4,
            "revenueGrowth": 0.08,
            "earningsGrowth": 0.1,
            "returnOnEquity": 0.25,
            "returnOnAssets": 0.1,
            "debtToEquity": 37.5,
            "currentRatio": 1.8,
            "quickRatio": 1.2,
            "grossMargins": 0.5,
            "operatingMargins": 0.25,
            "profitMargins": 0.2,
            "targetMeanPrice": 110.0,
            "recommendationKey": "buy",
            "recommendationMean": 2.1,
            "numberOfAnalystOpinions": 18,
            "beta": 1.1,
            "fullTimeEmployees": 10_000,
            "longBusinessSummary": "Empresa de prueba para los tests de Meridiano.",
            "website": "https://example.com",
        }

    def fetch_statements(self, symbol: str) -> dict:
        self.calls.append(("statements", symbol))
        return {
            "income": {
                "dates": ["2025-09-30", "2024-09-30"],
                "rows": {
                    "Total Revenue": [1_000_000_000, 900_000_000],
                    "Gross Profit": [500_000_000, 450_000_000],
                    "Operating Income": [250_000_000, 220_000_000],
                    "Pretax Income": [240_000_000, 210_000_000],
                    "Net Income Common Stockholders": [200_000_000, 180_000_000],
                    "EBITDA": [350_000_000, 320_000_000],
                    "Diluted Average Shares": [100_000_000, 100_000_000],
                    "Diluted EPS": [2.0, 1.8],
                    "Interest Expense": [20_000_000, 18_000_000],
                },
            },
            "balance": {
                "dates": ["2025-09-30", "2024-09-30"],
                "rows": {
                    "Total Assets": [2_000_000_000, 1_900_000_000],
                    "Stockholders Equity": [800_000_000, 750_000_000],
                    "Total Debt": [300_000_000, 280_000_000],
                    "Cash Cash Equivalents And Short Term Investments": [100_000_000, 90_000_000],
                    "Current Assets": [600_000_000, 550_000_000],
                    "Current Liabilities": [330_000_000, 300_000_000],
                    "Inventory": [100_000_000, 90_000_000],
                },
            },
            "cash": {
                "dates": ["2025-09-30", "2024-09-30"],
                "rows": {
                    "Free Cash Flow": [150_000_000, 130_000_000],
                    "Cash Dividends Paid": [-40_000_000, -35_000_000],
                },
            },
        }

    def fetch_news(self, symbol: str, count: int = 6) -> list[dict]:
        self.calls.append(("news", symbol))
        return [
            {
                "id": "fake-news",
                "title": f"Titular de prueba para {symbol}",
                "summary": "Resumen de prueba con contexto suficiente.",
                "category": "Empresa",
                "date": "2026-11-12",
                "read_time": 2,
                "sentiment": "neutral",
                "tickers": [symbol],
                "why": "Un titular no es una tesis de inversión.",
                "watch": "Contrasta la noticia con la fuente original.",
                "body": ["Resumen de prueba con contexto suficiente."],
                "url": "https://example.com/noticia",
                "source": "Reuters",
                "isLive": True,
                "language": "en",
            }
        ][:count]

    def fetch_analyst(self, symbol: str) -> dict:
        self.calls.append(("analyst", symbol))
        return {
            "targets": {"current": 100.0, "mean": 120.0, "median": 118.0, "high": 150.0, "low": 80.0},
            "recommendations": [
                {"period": "0m", "strongBuy": 5, "buy": 8, "hold": 4, "sell": 1, "strongSell": 0},
            ],
            "earningsEstimate": [
                {"period": "0q", "avg": 2.5, "low": 2.2, "high": 2.8, "growth": 0.1, "currency": "USD"},
            ],
            "revenueEstimate": [
                {"period": "0y", "avg": 1_500_000_000, "low": 1_400_000_000, "high": 1_600_000_000, "growth": 0.08},
            ],
            "growthEstimates": [{"period": "0y", "stockTrend": 0.11, "indexTrend": 0.07}],
            "upgrades": [
                {"date": "2026-11-10", "Firm": "Casa de análisis", "FromGrade": "Hold",
                 "ToGrade": "Buy", "Action": "up", "currentPriceTarget": 125.0,
                 "priorPriceTarget": 110.0, "priceTargetAction": "Raises"},
            ],
        }

    def fetch_dividends(self, symbol: str) -> dict:
        self.calls.append(("dividends", symbol))
        payments = []
        for year in range(2021, 2027):
            for month in (2, 5, 8, 11):
                payments.append({"date": f"{year}-{month:02d}-10", "amount": 0.25})
        return {
            "payments": payments,
            "calendar": {
                "Ex-Dividend Date": (datetime.now(timezone.utc) + timedelta(days=20)).date().isoformat(),
                "Dividend Date": (datetime.now(timezone.utc) + timedelta(days=35)).date().isoformat(),
            },
        }

    def fetch_ownership(self, symbol: str) -> dict:
        self.calls.append(("ownership", symbol))
        return {
            "major": {"insidersPct": 0.02, "institutionsPct": 0.65, "institutionsFloatPct": 0.7, "institutionsCount": 1200},
            "institutions": [
                {"Holder": "Fondo A", "pctHeld": 0.1, "Shares": 1_000_000, "Value": 150_000_000,
                 "pctChange": 0.02, "Date Reported": "2026-09-30"},
            ],
            "insiders": [
                {"Insider": "Directora", "Position": "CEO", "Start Date": "2026-10-01",
                 "Shares": 10_000, "Value": 1_500_000, "Transaction": "Compra"},
            ],
        }

    def fetch_earnings(self, symbol: str) -> dict:
        self.calls.append(("earnings", symbol))
        today = datetime.now(timezone.utc).date()
        return {
            "rows": [
                {"date": (today - timedelta(days=90)).isoformat(), "EPS Estimate": 1.1,
                 "Reported EPS": 1.2, "Surprise(%)": 9.1},
                {"date": (today + timedelta(days=30)).isoformat(), "EPS Estimate": 1.3,
                 "Reported EPS": None, "Surprise(%)": None},
            ]
        }

    def fetch_options(self, symbol: str, expiry: str | None = None) -> dict:
        self.calls.append(("options", symbol))
        calls = []
        puts = []
        for strike in range(80, 121, 5):
            calls.append({
                "contractSymbol": f"C{strike}", "strike": strike, "lastPrice": 5.0,
                "bid": 1.0, "ask": 1.4, "volume": 10, "openInterest": 100,
                "impliedVolatility": 0.25, "inTheMoney": strike <= 100,
                "lastTradeDate": "2026-11-12",
            })
            puts.append({
                "contractSymbol": f"P{strike}", "strike": strike, "lastPrice": 4.0,
                "bid": 1.0, "ask": 1.4, "volume": 8, "openInterest": 90,
                "impliedVolatility": 0.28, "inTheMoney": strike >= 100,
                "lastTradeDate": "2026-11-12",
            })
        return {
            "expirations": ["2027-01-15", "2027-03-19"],
            "expiry": "2027-01-15",
            "calls": calls,
            "puts": puts,
        }

    def fetch_general_news(self, count: int = 8) -> list[dict]:
        self.calls.append(("general-news", ""))
        return [
            {
                "uuid": "general-1",
                "title": "Titular general de prueba",
                "publisher": "Reuters",
                "providerPublishTime": 1_763_000_000,
                "link": "https://example.com/general",
                "relatedTickers": ["SPY"],
            }
        ][:count]

    def search(self, query: str, count: int = 8) -> list[dict]:
        self.calls.append(("search", query))
        return [{"symbol": "AAPL", "shortname": "Apple Inc.", "quoteType": "EQUITY"}][:count]


SPEC = {"ticker": "TEST", "type": "stock", "currency": "USD", "exchange": "NasdaqGS"}


class SymbolMapTests(unittest.TestCase):
    def test_every_universe_ticker_has_a_yahoo_symbol_and_valid_notes(self):
        groups = (
            universe.STOCKS, universe.INDICES, universe.ETFS,
            universe.CRYPTO, universe.CURRENCIES, universe.COMMODITIES,
            universe.BONDS,
        )
        tickers = [item["ticker"] for group in groups for item in group]
        self.assertEqual(len(tickers), 120)
        self.assertEqual([ticker for ticker in tickers if ticker not in YAHOO_SYMBOLS], [])
        self.assertEqual([ticker for ticker in SYMBOL_NOTES if ticker not in YAHOO_SYMBOLS], [])


class ParseChartTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeProvider()

    def test_previous_close_comes_from_series_when_metadata_is_implausible(self):
        payload = self.provider.fetch_chart("TEST")
        result = payload["chart"]["result"][0]
        price = result["meta"]["regularMarketPrice"]
        result["meta"]["previousClose"] = price * 0.01

        parsed = parse_chart(payload, SPEC)

        self.assertAlmostEqual(parsed["quote"]["previousClose"], parsed["history"][-2]["c"])
        self.assertAlmostEqual(
            parsed["quote"]["changePct"],
            (parsed["quote"]["price"] - parsed["history"][-2]["c"]) / parsed["history"][-2]["c"],
        )

    def test_plausible_previous_close_is_used(self):
        payload = self.provider.fetch_chart("TEST")
        result = payload["chart"]["result"][0]
        price = result["meta"]["regularMarketPrice"]
        result["meta"]["previousClose"] = round(price * 0.98, 6)

        parsed = parse_chart(payload, SPEC)

        self.assertAlmostEqual(parsed["quote"]["previousClose"], round(price * 0.98, 6))
        self.assertAlmostEqual(parsed["quote"]["change"], price - round(price * 0.98, 6))

    def test_intraday_quote_appends_today_without_duplicating(self):
        day1 = datetime(2026, 11, 10, tzinfo=timezone.utc)
        day2 = datetime(2026, 11, 11, tzinfo=timezone.utc)
        day3 = datetime(2026, 11, 12, tzinfo=timezone.utc)
        payload = {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "currency": "USD",
                            "regularMarketPrice": 100.0,
                            "previousClose": 95.0,
                            "regularMarketTime": _epoch(day3) + 3_600,
                        },
                        "timestamp": [_epoch(day1), _epoch(day2)],
                        "indicators": {
                            "quote": [
                                {
                                    "close": [90.0, 95.0],
                                    "volume": [1_000, 1_200],
                                    "open": [89.0, 94.0],
                                    "high": [91.0, 96.0],
                                    "low": [88.0, 93.0],
                                }
                            ]
                        },
                    }
                ]
            }
        }

        parsed = parse_chart(payload, SPEC)

        self.assertEqual(len(parsed["history"]), 3)
        self.assertEqual(parsed["history"][-1]["c"], 100.0)
        self.assertEqual(parsed["quote"]["previousClose"], 95.0)
        self.assertAlmostEqual(parsed["quote"]["change"], 5.0)

    def test_empty_chart_raises(self):
        with self.assertRaises(LiveDataError):
            parse_chart({"chart": {"result": []}}, SPEC)


class QuoteTests(unittest.TestCase):
    def _payload(self, *, price=100.0, previous=95.0, period=None):
        meta = {
            "currency": "USD",
            "symbol": "TEST",
            "regularMarketPrice": price,
            "chartPreviousClose": previous,
            "regularMarketTime": _epoch(datetime(2026, 11, 13, 15, tzinfo=timezone.utc)),
            "regularMarketVolume": 123_456,
            "regularMarketDayHigh": price * 1.01,
            "regularMarketDayLow": price * 0.99,
            "regularMarketOpen": price * 0.995,
        }
        if period:
            meta["currentTradingPeriod"] = {"regular": period}
        return {
            "chart": {
                "result": [
                    {
                        "meta": meta,
                        "timestamp": [_epoch(datetime(2026, 11, 13, 14, tzinfo=timezone.utc))],
                        "indicators": {"quote": [{"close": [price]}]},
                    }
                ]
            }
        }

    def test_quote_uses_previous_close_and_marks_open_session(self):
        now = int(time.time())
        payload = self._payload(
            price=100.0,
            previous=95.0,
            period={"start": now - 3_600, "end": now + 3_600},
        )

        quote = parse_quote_payload(payload, "TEST", "TEST", "stock")

        self.assertEqual(quote["price"], 100.0)
        self.assertEqual(quote["previousClose"], 95.0)
        self.assertAlmostEqual(quote["change"], 5.0)
        self.assertAlmostEqual(quote["changePct"], 5.0 / 95.0)
        self.assertEqual(quote["marketState"], "open")
        self.assertEqual(quote["currency"], "USD")
        self.assertEqual(quote["source"], "Yahoo Finance")

    def test_quote_marks_closed_and_pre_market(self):
        now = int(time.time())
        closed = self._payload(period={"start": now - 7_200, "end": now - 3_600})
        pre = self._payload(period={"start": now + 3_600, "end": now + 7_200})

        self.assertEqual(parse_quote_payload(closed, "TEST")["marketState"], "closed")
        self.assertEqual(parse_quote_payload(pre, "TEST")["marketState"], "pre")

    def test_crypto_is_always_open_and_bonds_are_yields(self):
        payload = self._payload(price=4.25, previous=4.20)

        crypto = parse_quote_payload(payload, "BTC", "BTC-USD", "crypto")
        bond = parse_quote_payload(payload, "US10Y", "^TNX", "bond")

        self.assertEqual(crypto["marketState"], "open")
        self.assertTrue(bond["isYield"])
        self.assertAlmostEqual(bond["changePp"], 0.05)

    def test_missing_previous_close_does_not_invent_a_change(self):
        payload = self._payload(price=100.0, previous=None)
        del payload["chart"]["result"][0]["meta"]["chartPreviousClose"]

        quote = parse_quote_payload(payload, "TEST")

        self.assertEqual(quote["previousClose"], 100.0)
        self.assertEqual(quote["change"], 0.0)

    def test_batch_quotes_several_tickers_without_network(self):
        batch = build_quote_batch(
            ["AAPL", "MSFT", "AAPL", "<mal>"],
            provider_factory=FakeProvider,
            max_workers=2,
        )

        self.assertEqual(set(batch["quotes"]), {"AAPL", "MSFT"})
        self.assertEqual(batch["count"], 2)
        self.assertEqual(batch["errors"], {})
        self.assertEqual(batch["dataMode"], "live")
        self.assertIn("retraso", batch["delay"])
        self.assertIn("15-30", batch["delay"])
        self.assertEqual(batch["refreshSeconds"], 15)
        self.assertEqual(batch["listRefreshSeconds"], 30)
        self.assertRegex(batch["fetchedAt"], r"T\d{2}:\d{2}:\d{2}")

    def test_batch_reports_errors_per_ticker(self):
        class BrokenProvider:
            def fetch_chart(self, symbol, range_="5y", interval="1d"):
                raise LiveDataError(f"sin datos para {symbol}")

        batch = build_quote_batch(["AAPL"], provider_factory=BrokenProvider)

        self.assertEqual(batch["quotes"], {})
        self.assertIn("AAPL", batch["errors"])


class FundamentalsTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeProvider()

    def test_monetary_values_are_in_millions(self):
        info = self.provider.fetch_info("TEST")
        statements = self.provider.fetch_statements("TEST")
        fundamentals, financials = build_fundamentals(SPEC, info, statements, {"price": 100.0})

        self.assertAlmostEqual(fundamentals["revenue"], 1_000.0)
        self.assertAlmostEqual(fundamentals["net_income"], 200.0)
        self.assertAlmostEqual(fundamentals["market_cap"], 10_000.0)
        self.assertAlmostEqual(fundamentals["total_equity"], 800.0)
        self.assertAlmostEqual(fundamentals["total_debt"], 300.0)
        self.assertAlmostEqual(fundamentals["fcf"], 150.0)

        self.assertAlmostEqual(fundamentals["pe"], 50.0)
        self.assertAlmostEqual(fundamentals["pb"], 12.5)
        self.assertAlmostEqual(fundamentals["debt_equity"], 0.375)
        self.assertAlmostEqual(fundamentals["roe"], 0.25)
        self.assertAlmostEqual(fundamentals["eps"], 2.0)

        self.assertEqual(len(financials), 2)
        self.assertEqual(financials[0]["year"], 2025)
        self.assertAlmostEqual(financials[0]["revenue"], 1_000.0)
        self.assertAlmostEqual(financials[0]["netIncome"], 200.0)
        self.assertAlmostEqual(financials[0]["eps"], 2.0)
        self.assertAlmostEqual(financials[1]["revenue"], 900.0)

    def test_bank_does_not_report_gross_margin_or_ebitda(self):
        info = self.provider.fetch_info("TEST")
        statements = self.provider.fetch_statements("TEST")
        bank_spec = {**SPEC, "is_bank": True}
        fundamentals, _ = build_fundamentals(bank_spec, info, statements, {"price": 100.0})

        self.assertIsNone(fundamentals["ebitda"])
        self.assertIsNone(fundamentals["fcf"])
        self.assertEqual(fundamentals["gross_margin"], 1.0)


class NewsRelevanceTests(unittest.TestCase):
    def test_unrelated_tickers_are_filtered_out(self):
        items = [
            {"title": "Nvidia market cap plunges", "summary": "AI chips."},
            {"title": "Apple stock hits record high", "summary": "iPhone demand."},
            {"title": "Tony Robbins on investing", "summary": "Rules."},
        ]

        filtered = _relevant_news(items, {"ticker": "AAPL", "name": "Apple Inc."}, "AAPL", 4)

        self.assertEqual([item["title"] for item in filtered], ["Apple stock hits record high"])

    def test_title_match_ranks_above_summary_match(self):
        items = [
            {"title": "Market update", "summary": "Apple presented new products."},
            {"title": "Apple earnings beat", "summary": "iPhone sales."},
        ]

        filtered = _relevant_news(items, {"ticker": "AAPL", "name": "Apple Inc."}, "AAPL", 4)

        self.assertEqual(filtered[0]["title"], "Apple earnings beat")
        self.assertEqual(len(filtered), 2)


class LiveAssetTests(unittest.TestCase):
    def test_build_live_asset_attaches_provenance_and_real_news(self):
        detail = build_live_asset("AAPL", FakeProvider(), include_statements=True, include_news=True)

        self.assertIsNotNone(detail)
        self.assertEqual(detail["ticker"], "AAPL")
        self.assertEqual(detail["dataMode"], "live")
        self.assertEqual(detail["source"], "Yahoo Finance")
        self.assertEqual(detail["provenance"]["provider"], "Yahoo Finance")
        self.assertFalse(detail["provenance"]["official"])
        self.assertTrue(detail["provenance"]["delay"])
        self.assertEqual(detail["quote"]["source"], "Yahoo Finance")
        self.assertTrue(detail["financials"])
        self.assertTrue(detail["news"])
        self.assertTrue(detail["news"][0]["isLive"])
        self.assertEqual(detail["news"][0]["source"], "Reuters")
        self.assertEqual(detail["news"][0]["url"], "https://example.com/noticia")


class FakeSecProvider:
    """Proveedor EDGAR falso: un formulario por compañía, sin red."""

    def ticker_map(self) -> dict:
        return {}

    def fetch_filings(self, ticker: str) -> dict:
        return {
            "cik": "0000000001",
            "name": ticker,
            "sicDescription": "Test",
            "filings": [{
                "form": "10-K",
                "category": "Informe anual",
                "date": "2026-01-15",
                "reportDate": "2025-12-31",
                "description": "10-K",
                "accession": "0000000001-26-000001",
                "url": "https://www.sec.gov/Archives/edgar/data/1/000000000126000001/test.htm",
            }],
            "source": "SEC EDGAR",
            "sourceUrl": "https://www.sec.gov/edgar/search/",
            "asOf": "2026-01-16T00:00:00+00:00",
            "note": "Enlaces oficiales de prueba.",
        }


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.tmp.name)
        cls.provider = FakeProvider()
        cls.manifest = refresh_snapshot(
            cls.directory,
            provider=cls.provider,
            include_statements=True,
            include_news=True,
            include_sec=True,
            sec_provider=FakeSecProvider(),
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_manifest_declares_full_live_coverage(self):
        self.assertEqual(self.manifest["count"], 120)
        self.assertEqual(self.manifest["dataMode"], "live")
        self.assertEqual(self.manifest["coverage"], {"requested": 120, "live": 120, "fallback": 0})
        self.assertEqual(self.manifest["provider"], "Yahoo Finance")

    def test_snapshot_files_are_written(self):
        self.assertTrue((self.directory / "bootstrap.json").exists())
        self.assertTrue((self.directory / "news.json").exists())
        assets = list((self.directory / "assets").glob("*.json"))
        self.assertEqual(len(assets), 120)

    def test_snapshot_includes_pro_sections_and_calendar(self):
        bootstrap = json.loads((self.directory / "bootstrap.json").read_text(encoding="utf-8"))
        calendar = json.loads((self.directory / "calendar.json").read_text(encoding="utf-8"))
        detail = json.loads((self.directory / "assets" / "AAPL.json").read_text(encoding="utf-8"))
        self.assertTrue(detail.get("analyst"))
        self.assertTrue(detail.get("dividendProfile"))
        self.assertTrue(detail.get("ownership"))
        self.assertTrue(detail.get("earnings"))
        self.assertEqual(detail["analyst"]["rating"]["label"], "Comprar")
        self.assertGreater(detail["dividendProfile"]["streak"], 0)
        self.assertTrue(bootstrap.get("calendarEvents"))
        kinds = {event["kind"] for event in bootstrap["calendarEvents"]}
        self.assertEqual(kinds, {"earnings", "dividend"})
        self.assertTrue(any(event.get("kind") == "earnings" for event in calendar))
        self.assertEqual(self.manifest["pro"]["enabled"], True)
        self.assertGreater(self.manifest["pro"]["sections"], 0)

    def test_snapshot_attaches_sec_filings_to_stocks(self):
        detail = json.loads((self.directory / "assets" / "AAPL.json").read_text(encoding="utf-8"))
        self.assertEqual(detail["sec"]["source"], "SEC EDGAR")
        self.assertEqual(detail["sec"]["filings"][0]["form"], "10-K")
        self.assertEqual(self.manifest["sec"]["enabled"], True)
        self.assertEqual(self.manifest["sec"]["companies"], 50)
        self.assertEqual(self.manifest["sec"]["filings"], self.manifest["sec"]["companies"])
        non_stock = json.loads((self.directory / "assets" / "SPY.json").read_text(encoding="utf-8"))
        self.assertNotIn("sec", non_stock)

    def test_store_calendar_returns_editorial_and_corporate_events(self):
        store = LiveStore(self.directory, mode="auto")
        events = store.calendar()
        self.assertTrue(any(event.get("kind") == "earnings" for event in events))
        self.assertTrue(any(event.get("kind") not in {"earnings", "dividend"} for event in events))

    def test_store_reads_snapshot_and_serves_live_assets(self):
        store = LiveStore(self.directory, mode="auto")

        self.assertTrue(store.live_available)
        self.assertEqual(store.status()["dataMode"], "live")
        self.assertFalse(store.status()["demo"])
        self.assertEqual(store.status()["assets"], 120)
        self.assertEqual(store.sources()["provider"], "Yahoo Finance")
        self.assertEqual(store.sources()["coverage"]["live"], 120)
        self.assertEqual(store.asset("AAPL")["dataMode"], "live")
        self.assertEqual(store.asset("AAPL")["provenance"]["provider"], "Yahoo Finance")
        self.assertGreater(store.screener({"pe_max": 100})["count"], 0)
        self.assertTrue(store.search("apple")["results"])

    def test_demo_mode_ignores_live_snapshot(self):
        store = LiveStore(self.directory, mode="demo")

        self.assertFalse(store.live_available)
        self.assertEqual(store.bootstrap()["meta"]["dataMode"], "demo")
        self.assertEqual(store.sources()["dataMode"], "demo")

    def test_missing_snapshot_degrades_to_demo(self):
        store = LiveStore(self.directory / "no-existe", mode="auto")

        self.assertFalse(store.live_available)
        self.assertEqual(store.bootstrap()["meta"]["dataMode"], "demo")
        self.assertIn("fallbackReason", store.bootstrap()["meta"])


if __name__ == "__main__":
    unittest.main()
