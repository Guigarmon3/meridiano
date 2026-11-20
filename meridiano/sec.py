"""Hechos SEC: filings oficiales de EDGAR, sin proveedores de pago.

La SEC publica un mapa de tickers y los envíos recientes de cada compañía.
Este módulo los descarga con un User-Agent identificable, los normaliza y
los deja listos para la ficha. No es asesoramiento ni una interpretación
del contenido del filing: solo enlaza el documento original.

Uso responsable: la SEC limita las peticiones y exige identificarse. El
proveedor cachea el mapa de tickers y espacia las consultas.
"""

from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable

SEC_SOURCE = "SEC EDGAR"
SEC_SOURCE_URL = "https://www.sec.gov/edgar/search/"
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
DEFAULT_USER_AGENT = (
    "MeridianoResearch/1.0 (https://guigarmon3.online/investing/; "
    "contact: guigarmon3@gmail.com)"
)

# Formularios que un inversor no profesional puede leer sin perderse.
FORM_LABELS: dict[str, str] = {
    "10-K": "Informe anual",
    "10-K/A": "Informe anual (enmienda)",
    "10-Q": "Informe trimestral",
    "10-Q/A": "Informe trimestral (enmienda)",
    "8-K": "Hecho relevante",
    "8-K/A": "Hecho relevante (enmienda)",
    "20-F": "Informe anual extranjero",
    "40-F": "Informe anual canadiense",
    "6-K": "Comunicación extranjera",
    "DEF 14A": "Junta de accionistas",
    "4": "Operación de directivo",
    "3": "Alta de directivo",
    "5": "Resumen anual de directivo",
    "SC 13D": "Participación relevante",
    "SC 13G": "Participación pasiva",
}

# Los formularios 3/4/5 son muy frecuentes y ahogarían los informes
# periódicos. Se muestran, pero con un límite propio.
INSIDER_FORMS = {"3", "4", "5"}
MAX_FILINGS = 12
MAX_INSIDER = 4


def _iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def _cik_padded(cik: int | str) -> str:
    digits = "".join(ch for ch in str(cik) if ch.isdigit())
    return digits.zfill(10)


def _filing_url(cik: int | str, accession: str, document: str) -> str:
    cik_digits = str(int("".join(ch for ch in str(cik) if ch.isdigit()) or 0))
    accession_clean = "".join(ch for ch in str(accession or "") if ch.isalnum())
    if not accession_clean or not document:
        return SEC_SOURCE_URL
    return (
        f"https://www.sec.gov/Archives/edgar/data/{cik_digits}/"
        f"{accession_clean}/{document}"
    )


def parse_submissions(payload: dict, *, limit: int = MAX_FILINGS) -> dict | None:
    """Normaliza la respuesta de submissions de la SEC.

    Es una función pura: no hace red y tolera campos ausentes. Devuelve
    ``None`` si no hay envíos utilizables.
    """
    if not isinstance(payload, dict):
        return None
    recent = (payload.get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    reports = recent.get("reportDate") or []
    accessions = recent.get("accessionNumber") or []
    documents = recent.get("primaryDocument") or []
    descriptions = recent.get("primaryDocDescription") or []
    if not forms or not dates:
        return None

    cik = payload.get("cik") or ""
    filings: list[dict] = []
    insider_count = 0
    for index, form in enumerate(forms):
        form = _clean(form).upper()
        if not form:
            continue
        if form in INSIDER_FORMS:
            if insider_count >= MAX_INSIDER:
                continue
            insider_count += 1
        date = _clean(dates[index] if index < len(dates) else "")
        if not date:
            continue
        accession = _clean(accessions[index] if index < len(accessions) else "")
        document = _clean(documents[index] if index < len(documents) else "")
        # Sin número de expediente ni documento no hay enlace oficial que
        # ofrecer: es mejor omitir el envío que mandar a una página genérica.
        if not accession or not document:
            continue
        description = _clean(descriptions[index] if index < len(descriptions) else "")
        filings.append({
            "form": form,
            "category": FORM_LABELS.get(form, "Otro formulario"),
            "date": date,
            "reportDate": _clean(reports[index] if index < len(reports) else ""),
            "description": description,
            "accession": accession,
            "url": _filing_url(cik, accession, document),
        })
        if len(filings) >= limit:
            break

    if not filings:
        return None
    return {
        "cik": _cik_padded(cik),
        "name": _clean(payload.get("name")),
        "sic": _clean(payload.get("sic")),
        "sicDescription": _clean(payload.get("sicDescription")),
        "fiscalYearEnd": _clean(payload.get("fiscalYearEnd")),
        "stateOfIncorporation": _clean(payload.get("stateOfIncorporation")),
        "filings": filings,
        "source": SEC_SOURCE,
        "sourceUrl": SEC_SOURCE_URL,
        "asOf": _iso_now(),
        "note": (
            "Enlaces a documentos oficiales de la SEC. Meridiano no interpreta "
            "el contenido ni lo convierte en una recomendación. Comprueba siempre "
            "el documento original."
        ),
    }


class SecProvider:
    """Cliente mínimo de EDGAR con caché de tickers y espaciado de peticiones."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = 20.0,
        pause: float = 0.12,
        opener: Callable[..., Any] | None = None,
    ):
        self.user_agent = user_agent
        self.timeout = timeout
        self.pause = pause
        self._opener = opener or urllib.request.urlopen
        self._tickers: dict[str, int] | None = None
        self._last_request = 0.0

    def _get_json(self, url: str) -> dict:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self.pause:
            time.sleep(self.pause - elapsed)
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "application/json",
                "Accept-Encoding": "gzip, deflate",
            },
        )
        with self._opener(request, timeout=self.timeout) as response:
            raw = response.read()
            if response.headers.get("Content-Encoding") == "gzip":
                import gzip

                raw = gzip.decompress(raw)
            self._last_request = time.monotonic()
            return json.loads(raw.decode("utf-8"))

    def ticker_map(self) -> dict[str, int]:
        if self._tickers is not None:
            return self._tickers
        payload = self._get_json(SEC_TICKERS_URL)
        mapping: dict[str, int] = {}
        for item in payload.values() if isinstance(payload, dict) else []:
            if not isinstance(item, dict):
                continue
            ticker = _clean(item.get("ticker")).upper()
            cik = item.get("cik_str")
            if ticker and cik:
                try:
                    mapping[ticker] = int(cik)
                except (TypeError, ValueError):
                    continue
        self._tickers = mapping
        return mapping

    def fetch_filings(self, ticker: str) -> dict | None:
        key = _clean(ticker).upper()
        cik = self.ticker_map().get(key)
        if not cik:
            return None
        payload = self._get_json(SEC_SUBMISSIONS_URL.format(cik=_cik_padded(cik)))
        return parse_submissions(payload)


def fetch_filings(ticker: str, *, provider: SecProvider | None = None) -> dict | None:
    """Atajo para obtener los hechos SEC de un ticker, o ``None`` si no aplica."""
    try:
        return (provider or SecProvider()).fetch_filings(ticker)
    except Exception:  # noqa: BLE001
        return None
