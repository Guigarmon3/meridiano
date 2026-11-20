"""Tests de los hechos SEC. Sin red: usan payloads y un opener falsos."""

from __future__ import annotations

import json
import unittest

from meridiano import sec


def submissions_payload() -> dict:
    return {
        "cik": "320193",
        "name": "Apple Inc.",
        "sic": "3571",
        "sicDescription": "Electronic Computers",
        "fiscalYearEnd": "0927",
        "stateOfIncorporation": "CA",
        "filings": {
            "recent": {
                "form": ["10-K", "4", "8-K", "4", "4", "4", "4", "10-Q", "DEF 14A"],
                "filingDate": [
                    "2026-11-01", "2026-10-30", "2026-10-20", "2026-10-19",
                    "2026-10-18", "2026-10-17", "2026-10-16", "2026-08-01",
                    "2026-01-10",
                ],
                "reportDate": ["2026-09-27", "", "2026-10-20", "", "", "", "", "2026-06-27", ""],
                "accessionNumber": [
                    "0000320193-26-000001", "0000320193-26-000002", "0000320193-26-000003",
                    "0000320193-26-000004", "0000320193-26-000005", "0000320193-26-000006",
                    "0000320193-26-000007", "0000320193-26-000008", "0000320193-26-000009",
                ],
                "primaryDocument": [
                    "aapl-20260927.htm", "xslF345X05/doc4.xml", "aapl-8k.htm",
                    "doc4a.xml", "doc4b.xml", "doc4c.xml", "doc4d.xml",
                    "aapl-10q.htm", "aapl-def14a.htm",
                ],
                "primaryDocDescription": [
                    "10-K", "FORM 4", "8-K", "FORM 4", "FORM 4", "FORM 4", "FORM 4",
                    "10-Q", "DEF 14A",
                ],
            }
        },
    }


class ParseSubmissionsTests(unittest.TestCase):
    def test_normaliza_campos_y_limita_directivos(self):
        result = sec.parse_submissions(submissions_payload())
        self.assertIsNotNone(result)
        self.assertEqual(result["cik"], "0000320193")
        self.assertEqual(result["name"], "Apple Inc.")
        self.assertEqual(result["sicDescription"], "Electronic Computers")
        self.assertEqual(result["source"], "SEC EDGAR")
        forms = [filing["form"] for filing in result["filings"]]
        self.assertEqual(forms.count("4"), sec.MAX_INSIDER)
        self.assertIn("10-K", forms)
        self.assertIn("10-Q", forms)
        self.assertIn("8-K", forms)
        self.assertIn("DEF 14A", forms)

    def test_construye_url_del_documento_original(self):
        result = sec.parse_submissions(submissions_payload())
        filing = result["filings"][0]
        self.assertEqual(filing["category"], "Informe anual")
        self.assertEqual(
            filing["url"],
            "https://www.sec.gov/Archives/edgar/data/320193/"
            "000032019326000001/aapl-20260927.htm",
        )

    def test_payload_vacio_o_sin_envios_devuelve_none(self):
        self.assertIsNone(sec.parse_submissions({}))
        self.assertIsNone(sec.parse_submissions({"filings": {"recent": {}}}))
        self.assertIsNone(sec.parse_submissions(None))

    def test_tolera_listas_mas_cortas(self):
        payload = submissions_payload()
        payload["filings"]["recent"]["primaryDocument"] = ["solo-uno.htm"]
        result = sec.parse_submissions(payload)
        self.assertIsNotNone(result)
        self.assertEqual(len(result["filings"]), 1)
        self.assertTrue(result["filings"][0]["url"].endswith("solo-uno.htm"))


class FakeResponse:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")
        self.headers = {}

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class SecProviderTests(unittest.TestCase):
    def test_resuelve_ticker_y_descarga_submissions(self):
        calls: list[str] = []

        def opener(request, timeout=0):
            calls.append(request.full_url)
            if request.full_url == sec.SEC_TICKERS_URL:
                return FakeResponse({"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}})
            return FakeResponse(submissions_payload())

        provider = sec.SecProvider(opener=opener, pause=0)
        result = provider.fetch_filings("aapl")
        self.assertIsNotNone(result)
        self.assertEqual(result["cik"], "0000320193")
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1].endswith("/CIK0000320193.json"))

    def test_ticker_desconocido_no_hace_segunda_peticion(self):
        calls: list[str] = []

        def opener(request, timeout=0):
            calls.append(request.full_url)
            return FakeResponse({"0": {"cik_str": 1, "ticker": "OTRO", "title": "Otro"}})

        provider = sec.SecProvider(opener=opener, pause=0)
        self.assertIsNone(provider.fetch_filings("AAPL"))
        self.assertEqual(len(calls), 1)

    def test_un_fallo_de_red_no_rompe_la_ficha(self):
        def opener(request, timeout=0):
            raise OSError("sin red")

        self.assertIsNone(sec.fetch_filings("AAPL", provider=sec.SecProvider(opener=opener, pause=0)))


if __name__ == "__main__":
    unittest.main()
