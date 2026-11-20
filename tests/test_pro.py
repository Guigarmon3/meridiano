"""Tests de la capa Pro sin red.

Se prueban las funciones puras de normalización y la conversión de resultados
y dividendos en eventos de calendario. No se importa yfinance.
"""

from __future__ import annotations

import math
import unittest
from datetime import date, timedelta

from meridiano import pro
from meridiano.live import _pro_calendar_events, _pro_summary_fields


class AnalystTests(unittest.TestCase):
    def test_normalise_analyst_builds_consensus_and_upside(self):
        raw = {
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
                {"date": "2026-11-10", "Firm": "Casa de análisis", "FromGrade": "Hold", "ToGrade": "Buy",
                 "Action": "up", "currentPriceTarget": 125.0, "priorPriceTarget": 110.0,
                 "priceTargetAction": "Raises"},
            ],
        }
        info = {"recommendationKey": "buy", "recommendationMean": 2.1, "numberOfAnalystOpinions": 18}
        result = pro.normalise_analyst(raw, info, 100.0)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result["targets"]["mean"], 120.0)
        self.assertAlmostEqual(result["targets"]["upside"], 0.2)
        self.assertEqual(result["targets"]["analysts"], 18)
        self.assertEqual(result["rating"]["label"], "Comprar")
        self.assertEqual(result["rating"]["distribution"][0]["strongBuy"], 5)
        self.assertEqual(result["epsEstimates"][0]["label"], "Trimestre actual")
        self.assertAlmostEqual(result["revenueEstimates"][0]["avg"], 1500.0)
        self.assertEqual(result["upgrades"][0]["firm"], "Casa de análisis")
        self.assertAlmostEqual(result["upgrades"][0]["target"], 125.0)

    def test_normalise_analyst_returns_none_without_data(self):
        self.assertIsNone(pro.normalise_analyst({}, {}, 100.0))


class DividendTests(unittest.TestCase):
    def _payments(self, years: int = 6) -> list[dict]:
        today = date.today()
        payments = []
        for year in range(years):
            for month in (2, 5, 8, 11):
                day = date(today.year - years + year, month, 10)
                payments.append({"date": day.isoformat(), "amount": 0.25 + 0.01 * year})
        return payments

    def test_normalise_dividends_computes_ttm_and_growth(self):
        payments = self._payments()
        raw = {
            "payments": payments,
            "calendar": {
                "Ex-Dividend Date": date.today() + timedelta(days=20),
                "Dividend Date": date.today() + timedelta(days=35),
            },
        }
        result = pro.normalise_dividends(raw, price=100.0, payout=0.4)
        self.assertTrue(result["hasDividend"])
        self.assertGreater(result["ttm"], 0)
        self.assertAlmostEqual(result["yield"], result["ttm"] / 100.0, places=4)
        self.assertEqual(result["frequency"], 4)
        self.assertEqual(result["frequencyLabel"], "Trimestral")
        self.assertGreater(result["growth5y"], 0)
        self.assertGreater(result["streak"], 0)
        self.assertIsNotNone(result["next"]["exDate"])

    def test_normalise_dividends_without_payments(self):
        result = pro.normalise_dividends({}, price=50.0)
        self.assertFalse(result["hasDividend"])
        self.assertEqual(result["ttm"], 0.0)
        self.assertEqual(result["history"], [])

    def test_past_ex_date_is_not_future_event(self):
        past = (date.today() - timedelta(days=5)).isoformat()
        result = pro.normalise_dividends(
            {"payments": [{"date": (date.today() - timedelta(days=40)).isoformat(), "amount": 0.3}],
             "calendar": {"Ex-Dividend Date": past}},
            price=10.0,
        )
        self.assertIsNone(result["next"]["exDate"])
        self.assertEqual(result["next"]["lastExDate"], past)


class OwnershipTests(unittest.TestCase):
    def test_normalise_ownership(self):
        raw = {
            "major": {"insidersPct": 0.02, "institutionsPct": 0.65, "institutionsFloatPct": 0.7, "institutionsCount": 1200},
            "institutions": [
                {"Holder": "Fondo A", "pctHeld": 0.1, "Shares": 1_000_000, "Value": 150_000_000, "pctChange": 0.02, "Date Reported": "2026-09-30"},
                {"Holder": "Fondo B", "pctHeld": 0.05, "Shares": 500_000, "Value": 75_000_000, "pctChange": -0.01, "Date Reported": "2026-09-30"},
            ],
            "insiders": [
                {"Insider": "Directora", "Position": "CEO", "Start Date": "2026-10-01", "Shares": 10_000, "Value": 1_500_000, "Transaction": "Compra"},
            ],
        }
        result = pro.normalise_ownership(raw)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result["institutionsPct"], 0.65)
        self.assertAlmostEqual(result["top10Pct"], 0.15)
        self.assertEqual(result["institutions"][0]["holder"], "Fondo A")
        self.assertEqual(result["insiders"][0]["insider"], "Directora")

    def test_normalise_ownership_empty(self):
        self.assertIsNone(pro.normalise_ownership({}))


class EarningsTests(unittest.TestCase):
    def test_normalise_earnings_separates_future_and_reported(self):
        today = date.today()
        raw = {
            "rows": [
                {"date": (today - timedelta(days=90)).isoformat(), "EPS Estimate": 1.1, "Reported EPS": 1.2, "Surprise(%)": 9.1},
                {"date": (today + timedelta(days=30)).isoformat(), "EPS Estimate": 1.3, "Reported EPS": None, "Surprise(%)": None},
                {"date": (today + timedelta(days=120)).isoformat(), "EPS Estimate": 1.5, "Reported EPS": None, "Surprise(%)": None},
            ]
        }
        result = pro.normalise_earnings(raw, today=today.isoformat())
        self.assertIsNotNone(result)
        self.assertEqual(result["next"]["date"], (today + timedelta(days=30)).isoformat())
        self.assertEqual(len(result["upcoming"]), 2)
        self.assertEqual(result["last"][0]["reportedEps"], 1.2)

    def test_normalise_earnings_without_rows(self):
        self.assertIsNone(pro.normalise_earnings({}))


class GreeksTests(unittest.TestCase):
    def test_black_scholes_delta_signs(self):
        call = pro.black_scholes_greeks(100.0, 100.0, 0.5, 0.04, 0.2, "call")
        put = pro.black_scholes_greeks(100.0, 100.0, 0.5, 0.04, 0.2, "put")
        self.assertGreater(call["delta"], 0)
        self.assertLess(call["delta"], 1)
        self.assertLess(put["delta"], 0)
        self.assertGreater(put["delta"], -1)
        self.assertGreater(call["gamma"], 0)
        self.assertGreater(call["vega"], 0)
        self.assertLess(call["theta"], 0)

    def test_black_scholes_rejects_invalid_inputs(self):
        self.assertEqual(pro.black_scholes_greeks(0, 100, 0.5, 0.04, 0.2, "call"), {})
        self.assertEqual(pro.black_scholes_greeks(100, 100, -1, 0.04, 0.2, "call"), {})
        self.assertEqual(pro.black_scholes_greeks(100, 100, 0.5, 0.04, 0, "call"), {})
        self.assertEqual(pro.black_scholes_greeks(100, 100, 0.5, 0.04, float("nan"), "call"), {})


class OptionsTests(unittest.TestCase):
    def _chain(self) -> dict:
        calls = []
        puts = []
        for strike in range(80, 121, 5):
            calls.append({
                "contractSymbol": f"C{strike}", "strike": strike, "lastPrice": max(0.1, 100 - strike + 5),
                "bid": 1.0, "ask": 1.4, "volume": 10, "openInterest": 100,
                "impliedVolatility": 0.25, "inTheMoney": strike <= 100, "lastTradeDate": "2026-11-12",
            })
            puts.append({
                "contractSymbol": f"P{strike}", "strike": strike, "lastPrice": max(0.1, strike - 100 + 4),
                "bid": 1.0, "ask": 1.4, "volume": 8, "openInterest": 90,
                "impliedVolatility": 0.28, "inTheMoney": strike >= 100, "lastTradeDate": "2026-11-12",
            })
        return {
            "expirations": ["2027-01-15", "2027-03-19"],
            "expiry": "2027-01-15",
            "calls": calls,
            "puts": puts,
        }

    def test_normalise_options_builds_summary_and_greeks(self):
        result = pro.normalise_options(self._chain(), spot=100.0)
        self.assertEqual(result["expiry"], "2027-01-15")
        self.assertEqual(len(result["expirations"]), 2)
        self.assertTrue(result["calls"])
        self.assertTrue(result["puts"])
        self.assertIn("delta", result["calls"][0])
        self.assertAlmostEqual(result["summary"]["putCallOi"], 0.9, places=4)
        self.assertIsNotNone(result["summary"]["maxPain"])
        self.assertIsNotNone(result["summary"]["atmIv"])

    def test_normalise_options_without_chain(self):
        with self.assertRaises(ValueError):
            pro.normalise_options({"expirations": []}, spot=100.0)


class CalendarTests(unittest.TestCase):
    SPEC = {"ticker": "AAPL", "name": "Apple", "country": "EE. UU."}

    def test_calendar_events_from_earnings_and_dividend(self):
        today = date.today()
        profile = {
            "earnings": {
                "upcoming": [{"date": (today + timedelta(days=10)).isoformat(), "epsEstimate": 2.91}],
                "last": [{"date": (today - timedelta(days=80)).isoformat(), "reportedEps": 2.1}],
            },
            "dividendProfile": {
                "ttm": 1.04,
                "lastPayment": {"date": "2026-08-10", "amount": 0.27},
                "next": {"exDate": (today + timedelta(days=20)).isoformat()},
            },
        }
        events = _pro_calendar_events(self.SPEC, profile)
        self.assertEqual(len(events), 2)
        kinds = {event["kind"] for event in events}
        self.assertEqual(kinds, {"earnings", "dividend"})
        earnings = next(event for event in events if event["kind"] == "earnings")
        self.assertIn("AAPL", earnings["event"])
        self.assertEqual(earnings["forecast"], "2,91 USD")
        self.assertEqual(earnings["forecastLabel"], "BPA estimado")
        self.assertEqual(earnings["currency"], "USD")
        self.assertEqual(earnings["ticker"], "AAPL")

    def test_calendar_normalises_country_label(self):
        today = date.today()
        profile = {
            "earnings": {"upcoming": [{"date": (today + timedelta(days=10)).isoformat(), "epsEstimate": 1.5}]},
            "dividendProfile": {},
        }
        events = _pro_calendar_events({**self.SPEC, "country": "Estados Unidos"}, profile)
        self.assertEqual(events[0]["country"], "EE. UU.")
        self.assertEqual(events[0]["code"], "US")

    def test_summary_fields(self):
        fields = _pro_summary_fields({
            "analyst": {"targets": {"mean": 220.0, "upside": 0.1, "analysts": 30}, "rating": {"label": "Comprar", "count": 30}},
            "dividendProfile": {"growth5y": 0.06, "streak": 12, "ttm": 1.04, "frequencyLabel": "Trimestral", "next": {"exDate": "2026-11-20"}},
            "ownership": {"institutionsPct": 0.65, "insidersPct": 0.02},
            "earnings": {"next": {"date": "2027-01-28"}},
        })
        self.assertAlmostEqual(fields["analystTarget"], 220.0)
        self.assertEqual(fields["analystRating"], "Comprar")
        self.assertEqual(fields["dividendStreak"], 12)
        self.assertEqual(fields["nextEarnings"], "2027-01-28")
        self.assertAlmostEqual(fields["institutionsPct"], 0.65)


if __name__ == "__main__":
    unittest.main()
