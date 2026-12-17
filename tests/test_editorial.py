"""Tests de los contenidos editoriales de Meridiano.

Cubren las invariantes de las listas fuente de ``editorial``: noticias,
calendario, guías, pantallas del screener, mapa Pro y principios.
"""

from __future__ import annotations

import re
import unittest
from datetime import date, timedelta

from meridiano import editorial, universe

SCREEN_FILTER = re.compile(r"^[a-z_]+_(min|max)$")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _known_tickers() -> set[str]:
    return {
        item["ticker"]
        for name in (
            "STOCKS", "INDICES", "ETFS", "CRYPTO",
            "CURRENCIES", "COMMODITIES", "BONDS",
        )
        for item in getattr(universe, name)
    }


class NewsTests(unittest.TestCase):
    def test_ids_and_titles_are_unique(self):
        ids = [item["id"] for item in editorial.NEWS]
        titles = [item["title"] for item in editorial.NEWS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(titles), len(set(titles)))

    def test_dates_are_iso_recent_and_descending(self):
        dates = [date.fromisoformat(item["date"]) for item in editorial.NEWS]
        self.assertEqual(dates, sorted(dates, reverse=True))
        for news_date in dates:
            age = editorial.TODAY - news_date
            self.assertGreaterEqual(age, timedelta(0))
            self.assertLessEqual(age, timedelta(days=14))

    def test_text_fields_and_body_paragraphs(self):
        for item in editorial.NEWS:
            for key in (
                "id", "title", "summary", "category", "sentiment", "why", "watch",
            ):
                self.assertIsInstance(item[key], str, item["id"])
                self.assertTrue(item[key].strip(), f"{item['id']}: {key}")
            self.assertGreater(item["read_time"], 0, item["id"])
            self.assertEqual(len(item["body"]), 4, item["id"])
            for paragraph in item["body"]:
                self.assertIsInstance(paragraph, str, item["id"])
                self.assertTrue(paragraph.strip(), item["id"])

    def test_tickers_are_unique_per_item(self):
        for item in editorial.NEWS:
            tickers = item["tickers"]
            self.assertTrue(tickers, item["id"])
            self.assertEqual(len(tickers), len(set(tickers)), item["id"])
            self.assertTrue(
                all(isinstance(ticker, str) and ticker.strip() for ticker in tickers),
                item["id"],
            )


class CalendarTests(unittest.TestCase):
    def test_sorted_by_date_and_time(self):
        keys = [(item["date"], item["time"]) for item in editorial.CALENDAR]
        self.assertEqual(keys, sorted(keys))

    def test_dates_fall_in_the_editorial_window(self):
        earliest = editorial.TODAY - timedelta(days=2)
        latest = editorial.TODAY + timedelta(days=7)
        for item in editorial.CALENDAR:
            event_date = date.fromisoformat(item["date"])
            self.assertGreaterEqual(event_date, earliest, item["event"])
            self.assertLessEqual(event_date, latest, item["event"])

    def test_times_use_hh_mm(self):
        for item in editorial.CALENDAR:
            self.assertRegex(item["time"], TIME, item["event"])

    def test_required_fields_importance_and_actual(self):
        for item in editorial.CALENDAR:
            for key in (
                "country", "code", "event", "forecast", "previous", "unit", "explain",
            ):
                self.assertIsInstance(item[key], str, item["event"])
                self.assertTrue(item[key].strip(), f"{item['event']}: {key}")
            self.assertIn(item["importance"], (1, 2, 3), item["event"])
            if item["actual"] is not None:
                self.assertIsInstance(item["actual"], str, item["event"])
                self.assertTrue(item["actual"].strip(), item["event"])

    def test_affects_lists_known_tickers(self):
        known = _known_tickers()
        for item in editorial.CALENDAR:
            self.assertIsInstance(item["affects"], list, item["event"])
            self.assertTrue(item["affects"], item["event"])
            self.assertTrue(set(item["affects"]) <= known, item["event"])


class GuideTests(unittest.TestCase):
    def test_slugs_are_unique(self):
        slugs = [guide["slug"] for guide in editorial.GUIDES]
        self.assertEqual(len(slugs), len(set(slugs)))

    def test_guide_fields_and_sections(self):
        for guide in editorial.GUIDES:
            for key in ("slug", "title", "subtitle", "category", "intro"):
                self.assertIsInstance(guide[key], str, guide["slug"])
                self.assertTrue(guide[key].strip(), f"{guide['slug']}: {key}")
            self.assertGreater(guide["read_time"], 0, guide["slug"])
            self.assertTrue(guide["sections"], guide["slug"])
            for section in guide["sections"]:
                self.assertEqual(set(section), {"heading", "body"}, guide["slug"])
                self.assertTrue(section["heading"].strip(), guide["slug"])
                self.assertTrue(section["body"].strip(), guide["slug"])


class ScreenTests(unittest.TestCase):
    def test_ids_are_unique_and_fields_present(self):
        ids = [screen["id"] for screen in editorial.SCREENS]
        self.assertEqual(len(ids), len(set(ids)))
        for screen in editorial.SCREENS:
            for key in ("name", "description", "why"):
                self.assertIsInstance(screen[key], str, screen["id"])
                self.assertTrue(screen[key].strip(), f"{screen['id']}: {key}")

    def test_filters_use_min_max_suffix_and_numbers(self):
        for screen in editorial.SCREENS:
            self.assertTrue(screen["filters"], screen["id"])
            for key, value in screen["filters"].items():
                self.assertRegex(key, SCREEN_FILTER, screen["id"])
                self.assertIsInstance(value, (int, float), f"{screen['id']}: {key}")
                self.assertNotIsInstance(value, bool, f"{screen['id']}: {key}")


class ProMapTests(unittest.TestCase):
    def test_areas_are_unique_and_fields_present(self):
        areas = [item["area"] for item in editorial.PRO_MAP]
        self.assertEqual(len(areas), len(set(areas)))
        for item in editorial.PRO_MAP:
            self.assertEqual(
                set(item), {"area", "investing", "meridiano", "limit"}
            )
            for key in ("area", "investing", "meridiano", "limit"):
                self.assertIsInstance(item[key], str, item["area"])
                self.assertTrue(item[key].strip(), f"{item['area']}: {key}")

    def test_principles_have_text(self):
        self.assertTrue(editorial.PRINCIPLES)
        for item in editorial.PRINCIPLES:
            self.assertEqual(set(item), {"number", "title", "body"})
            for key in ("number", "title", "body"):
                self.assertIsInstance(item[key], str, item.get("number"))
                self.assertTrue(item[key].strip(), f"{item['number']}: {key}")


if __name__ == "__main__":
    unittest.main()
