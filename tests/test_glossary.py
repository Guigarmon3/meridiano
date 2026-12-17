"""Tests del glosario de Meridiano: helper ``entry()``, fichas y categorías."""

from __future__ import annotations

import re
import unittest

from meridiano import glossary

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ENTRY_KEYS = {
    "slug", "term", "category", "short", "definition",
    "formula", "interpretation", "caveat", "example",
}


class EntryHelperTests(unittest.TestCase):
    def test_minimal_entry_fills_optional_fields_with_empty_strings(self):
        item = glossary.entry("slug", "Término", "Macro", "corto", "definición")
        self.assertEqual(
            item,
            {
                "slug": "slug",
                "term": "Término",
                "category": "Macro",
                "short": "corto",
                "definition": "definición",
                "formula": "",
                "interpretation": "",
                "caveat": "",
                "example": "",
            },
        )

    def test_entry_keeps_optional_text(self):
        item = glossary.entry(
            "tipo", "Tipo", "Macro", "corto", "definición",
            formula="x = y",
            interpretation="interpretación",
            caveat="cuidado",
            example="ejemplo",
        )
        self.assertEqual(item["formula"], "x = y")
        self.assertEqual(item["interpretation"], "interpretación")
        self.assertEqual(item["caveat"], "cuidado")
        self.assertEqual(item["example"], "ejemplo")


class GlossaryDataTests(unittest.TestCase):
    def test_entries_have_the_expected_shape(self):
        for item in glossary.GLOSSARY:
            self.assertEqual(set(item), ENTRY_KEYS, item.get("slug"))
            for key in ENTRY_KEYS:
                self.assertIsInstance(item[key], str, f"{item.get('slug')}: {key}")

    def test_slugs_are_unique_and_kebab_case(self):
        slugs = [item["slug"] for item in glossary.GLOSSARY]
        self.assertEqual(len(slugs), len(set(slugs)))
        for slug in slugs:
            self.assertRegex(slug, SLUG)

    def test_terms_are_unique(self):
        terms = [item["term"] for item in glossary.GLOSSARY]
        self.assertEqual(len(terms), len(set(terms)))

    def test_required_fields_are_filled_and_formula_is_optional(self):
        required = (
            "slug", "term", "category", "short", "definition",
            "interpretation", "caveat", "example",
        )
        for item in glossary.GLOSSARY:
            for key in required:
                self.assertTrue(item[key].strip(), f"{item['slug']}: {key}")
        with_formula = [item for item in glossary.GLOSSARY if item["formula"].strip()]
        self.assertTrue(with_formula)
        self.assertLess(len(with_formula), len(glossary.GLOSSARY))

    def test_categories_match_entries_and_have_several_terms(self):
        self.assertEqual(len(glossary.CATEGORIES), len(set(glossary.CATEGORIES)))
        used = {item["category"] for item in glossary.GLOSSARY}
        self.assertEqual(set(glossary.CATEGORIES), used)
        for category in glossary.CATEGORIES:
            count = sum(1 for item in glossary.GLOSSARY if item["category"] == category)
            self.assertGreaterEqual(count, 4, category)

    def test_index_by_slug_matches_the_list(self):
        self.assertEqual(
            list(glossary.GLOSSARY_BY_SLUG),
            [item["slug"] for item in glossary.GLOSSARY],
        )
        for item in glossary.GLOSSARY:
            self.assertIs(glossary.GLOSSARY_BY_SLUG[item["slug"]], item)


if __name__ == "__main__":
    unittest.main()
