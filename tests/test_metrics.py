"""Tests de las fórmulas y utilidades de Meridiano."""

from __future__ import annotations

import math
import unittest
from datetime import date

from meridiano import metrics


class FormattingTests(unittest.TestCase):
    def test_number_uses_spanish_separators(self):
        self.assertEqual(metrics.fmt_num(1234567.891, 2), "1.234.567,89")
        self.assertEqual(metrics.fmt_num(None), "—")

    def test_percent_and_multiple(self):
        self.assertEqual(metrics.fmt_pct(0.1234, 1), "12,3 %")
        self.assertEqual(metrics.fmt_pct(0.05, 1, signed=True), "+5,0 %")
        self.assertEqual(metrics.fmt_x(12.345, 2), "12,35×")

    def test_money(self):
        self.assertEqual(metrics.fmt_money(1234.5, "USD"), "1.234,50 $")
        self.assertEqual(metrics.fmt_compact_money(2_500_000, "EUR"), "2,50 T€")

    def test_safe_division_by_zero(self):
        self.assertIsNone(metrics.safe_div(10, 0))
        self.assertIsNone(metrics.safe_div(None, 2))
        self.assertEqual(metrics.safe_div(9, 3), 3)


class StatisticsTests(unittest.TestCase):
    def test_median(self):
        self.assertEqual(metrics.median([3, 1, 2]), 2)
        self.assertEqual(metrics.median([1, 2, 3, 4]), 2.5)
        self.assertIsNone(metrics.median([None, None]))

    def test_percentile_rank(self):
        values = [1, 2, 3, 4, 5]
        self.assertEqual(metrics.percentile_rank(5, values), 90)
        self.assertEqual(metrics.percentile_rank(1, values), 10)
        self.assertEqual(metrics.percentile_rank(5, values, higher_is_better=False), 10)
        self.assertGreater(metrics.percentile_rank(4, values), metrics.percentile_rank(2, values))
        self.assertIsNone(metrics.percentile_rank(None, values))
        self.assertIsNone(metrics.percentile_rank(3, [1, 2]))

    def test_weighted_average_ignores_missing(self):
        self.assertAlmostEqual(metrics.weighted_average([(10, 1), (None, 3), (20, 1)]), 15.0)
        self.assertIsNone(metrics.weighted_average([(None, 1)]))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.end = date(2026, 11, 12)
        self.history = metrics.make_history("TEST", 100.0, 0.08, 0.22, end=self.end, points=400)

    def test_history_is_deterministic_and_ends_at_price(self):
        again = metrics.make_history("TEST", 100.0, 0.08, 0.22, end=self.end, points=400)
        self.assertEqual(self.history, again)
        self.assertEqual(self.history[-1]["c"], 100.0)
        self.assertEqual(len(self.history), 400)

    def test_return_volatility_and_drawdown_are_finite(self):
        self.assertIsNotNone(metrics.total_return(self.history, 120))
        self.assertGreater(metrics.annualized_volatility(self.history), 0)
        drawdown = metrics.max_drawdown(self.history)
        self.assertLessEqual(drawdown, 0)
        self.assertGreaterEqual(drawdown, -1)

    def test_sharpe_sortino_and_var(self):
        sharpe = metrics.sharpe_ratio(self.history)
        sortino = metrics.sortino_ratio(self.history)
        var = metrics.value_at_risk_95(self.history)
        self.assertTrue(math.isfinite(sharpe))
        self.assertTrue(math.isfinite(sortino))
        self.assertLess(var, 0)

    def test_rsi_and_moving_average(self):
        self.assertGreaterEqual(metrics.rsi(self.history), 0)
        self.assertLessEqual(metrics.rsi(self.history), 100)
        self.assertIsNotNone(metrics.moving_average(self.history, 50))

    def test_beta_of_benchmark_against_itself_is_one(self):
        beta, correlation = metrics.beta_correlation(self.history, self.history)
        self.assertAlmostEqual(beta, 1.0, places=6)
        self.assertAlmostEqual(correlation, 1.0, places=6)


class ValuationTests(unittest.TestCase):
    def test_dcf_and_dividend_model(self):
        dcf = metrics.dcf_per_share(fcf_per_share=4.0, growth=0.05, discount=0.09, terminal=0.02)
        self.assertIsNotNone(dcf)
        self.assertGreater(dcf, 0)
        ddm = metrics.dividend_model(1.2, growth=0.03)
        self.assertIsNotNone(ddm)
        self.assertGreater(ddm, 0)

    def test_fair_value_range_is_ordered(self):
        result = metrics.fair_value(
            price=100.0,
            eps=4.0,
            fcf_per_share=4.5,
            dividend_per_share=1.0,
            growth=0.07,
            sector_pe=18.0,
        )
        self.assertLessEqual(result["low"], result["base"])
        self.assertLessEqual(result["base"], result["high"])
        self.assertTrue(result["methods"])

    def test_health_score_bounds_and_direction(self):
        strong = metrics.health_score({
            "roic": 0.25, "net_margin": 0.25, "debt_equity": 0.1,
            "interest_coverage": 20, "current_ratio": 2.5,
            "revenue_growth": 0.15, "eps_growth": 0.15, "beta": 0.9,
        })
        weak = metrics.health_score({
            "roic": 0.01, "net_margin": 0.01, "debt_equity": 2.5,
            "interest_coverage": 1.1, "current_ratio": 0.6,
            "revenue_growth": -0.1, "eps_growth": -0.2, "beta": 1.8,
        })
        self.assertGreaterEqual(strong["total"], 0)
        self.assertLessEqual(strong["total"], 100)
        self.assertGreater(strong["total"], weak["total"])
        self.assertTrue(strong["pillars"])


if __name__ == "__main__":
    unittest.main()
