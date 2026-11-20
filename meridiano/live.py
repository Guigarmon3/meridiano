"""Capa de datos de mercado reales de Meridiano.

Fuente principal: Yahoo Finance (endpoint público de gráficos y ``yfinance``
para fundamentales y estados financieros). Es una fuente gratuita, no oficial
y con retraso: la aplicación muestra siempre proveedor, hora y limitaciones.

El módulo está diseñado para poder probarse sin red. ``build_live_universe``
acepta cualquier ``provider`` con la misma interfaz que ``YahooProvider``.
"""

from __future__ import annotations

import json
import math
import os
import re
import statistics
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from . import data as demo_data
from . import editorial, pro as pro_data, sec as sec_data, universe
from .metrics import (
    annualized_return,
    annualized_volatility,
    fmt_compact_money,
    fmt_num,
    fmt_pct,
    fmt_x,
    health_score,
    make_history,
    max_drawdown,
    moving_average,
    risk_profile,
    rsi,
    safe_div,
    sharpe_ratio,
    sortino_ratio,
    total_return,
    value_at_risk_95,
)

SOURCE_NAME = "Yahoo Finance"
SOURCE_URL = "https://finance.yahoo.com"
SOURCE_DELAY = (
    "Cotizaciones con retraso (habitualmente 15-20 minutos; Yahoo Finance no "
    "garantiza tiempo real). La interfaz vuelve a consultar las cotizaciones "
    "visibles cada 15-30 segundos, pero eso no elimina el retraso de la fuente. "
    "Fundamentales y estados financieros según el último reporte disponible."
)
SOURCE_DISCLAIMER = (
    "Datos de mercado obtenidos de Yahoo Finance, una fuente gratuita y no "
    "oficial. Meridiano no está afiliado a Yahoo ni a Investing.com. La "
    "información puede contener errores, retrasos o huecos y no es "
    "asesoramiento financiero. Verifica siempre en la fuente original antes "
    "de tomar una decisión."
)
SOURCE_LICENSE = (
    "Uso educativo y personal. Yahoo Finance no es una fuente licenciada para "
    "redistribución comercial ni para operar en mercados."
)

# Refresco de cotizaciones bajo demanda. El servidor guarda cada símbolo unos
# segundos para que varias pestañas o varios activos de la misma página no
# repitan la misma petición a Yahoo. No es un feed en tiempo real: acciones,
# ETFs e índices siguen sujetos al retraso de la fuente.
QUOTE_REFRESH_SECONDS = 15
QUOTE_REFRESH_LIST_SECONDS = 30
QUOTE_CACHE_SECONDS = 10
QUOTE_MAX_TICKERS = 30
QUOTE_DELAY = (
    "Actualización automática cada 15-30 s: 15 s con hasta 3 valores, 30 s en "
    "listas. Yahoo Finance puede servir acciones, ETFs e índices con 15-20 "
    "minutos de retraso; cripto y divisas suelen estar más al día. No es un "
    "feed licenciado ni sirve para operar."
)

# Mapa de tickers internos a símbolos de Yahoo. Los símbolos que no son
# exactamente el ticker interno se documentan en SYMBOL_NOTES.
YAHOO_SYMBOLS: dict[str, str] = {
    # Acciones
    "AAPL": "AAPL", "MSFT": "MSFT", "NVDA": "NVDA", "GOOGL": "GOOGL",
    "AMZN": "AMZN", "META": "META", "TSLA": "TSLA", "JPM": "JPM",
    "XOM": "XOM", "JNJ": "JNJ", "V": "V", "COST": "COST", "AMD": "AMD",
    "NFLX": "NFLX", "LLY": "LLY", "ASML": "ASML", "SAP": "SAP",
    "ITX.MC": "ITX.MC", "IBE.MC": "IBE.MC", "SAN.MC": "SAN.MC",
    "BBVA.MC": "BBVA.MC", "REP.MC": "REP.MC", "TEF.MC": "TEF.MC",
    "AIR.PA": "AIR.PA", "NESN.SW": "NESN.SW", "BRK-B": "BRK-B",
    "AVGO": "AVGO", "ORCL": "ORCL", "CRM": "CRM", "ADBE": "ADBE",
    "CSCO": "CSCO", "QCOM": "QCOM", "INTC": "INTC", "IBM": "IBM",
    "BAC": "BAC", "GS": "GS", "UNH": "UNH", "PFE": "PFE", "KO": "KO",
    "WMT": "WMT", "HD": "HD", "DIS": "DIS", "MC.PA": "MC.PA",
    "OR.PA": "OR.PA", "SIE.DE": "SIE.DE", "ALV.DE": "ALV.DE",
    "ENEL.MI": "ENEL.MI", "ENI.MI": "ENI.MI", "ULVR.L": "ULVR.L",
    "AZN.L": "AZN.L",
    # Índices
    "SPX": "^GSPC", "NDX": "^NDX", "DJI": "^DJI", "SX5E": "^STOXX50E",
    "DAX": "^GDAXI", "FTSE": "^FTSE", "N225": "^N225", "MSCIW": "URTH",
    "IBEX": "^IBEX", "FCHI": "^FCHI", "HSI": "^HSI", "RUT": "^RUT",
    # ETFs
    "VWCE": "VWCE.DE", "SPY": "SPY", "QQQ": "QQQ", "IWDA": "IWDA.AS",
    "EUNA": "EUNA.DE", "4GLD": "4GLD.DE", "EEM": "EEM", "VNQ": "VNQ",
    "VTI": "VTI", "VEA": "VEA", "VWO": "VWO", "AGG": "AGG", "TLT": "TLT",
    "GLD": "GLD", "XLE": "XLE", "SMH": "SMH", "IWM": "IWM",
    "EQQQ": "EQQQ.DE", "IS3N": "IS3N.DE",
    # Cripto
    "BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "XRP": "XRP-USD",
    "ADA": "ADA-USD", "DOGE": "DOGE-USD", "AVAX": "AVAX-USD",
    "LINK": "LINK-USD",
    # Divisas
    "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "USDJPY=X",
    "USDCHF": "USDCHF=X", "EURGBP": "EURGBP=X", "DXY": "DX-Y.NYB",
    "AUDUSD": "AUDUSD=X", "USDCAD": "USDCAD=X", "NZDUSD": "NZDUSD=X",
    "USDMXN": "USDMXN=X", "EURJPY": "EURJPY=X",
    # Materias primas
    "GOLD": "GC=F", "SILVER": "SI=F", "WTI": "CL=F", "BRENT": "BZ=F",
    "NGAS": "NG=F", "COPPER": "HG=F", "PLATINUM": "PL=F", "CORN": "ZC=F",
    "WHEAT": "ZW=F", "COCOA": "CC=F", "COFFEE": "KC=F",
    # Renta fija
    "US10Y": "^TNX", "US2Y": "2YY=F", "US30Y": "^TYX", "US5Y": "^FVX",
    "DE10Y": "MDE10.AS", "ES10Y": "MES10.AS", "IT10Y": "MIT10.AS",
    "FR10Y": "MFR10.AS", "TBILL3M": "^IRX",
}

SYMBOL_NOTES: dict[str, str] = {
    "MSCIW": "URTH (iShares MSCI World ETF) se usa como proxy cotizado del índice MSCI World.",
    "US2Y": "2YY=F es el futuro del rendimiento a 2 años; puede diferir del bono spot.",
    "US5Y": "^FVX es el rendimiento del Treasury a 5 años (CBOE).",
    "US10Y": "^TNX es el rendimiento del Treasury a 10 años (CBOE).",
    "US30Y": "^TYX es el rendimiento del Treasury a 30 años (CBOE).",
    "TBILL3M": "^IRX es el rendimiento del T-Bill a 13 semanas (CBOE).",
    "DE10Y": "MDE10.AS es el rendimiento del Bund a 10 años de Euronext MTS.",
    "ES10Y": "MES10.AS es el rendimiento del bono español a 10 años de Euronext MTS.",
    "IT10Y": "MIT10.AS es el rendimiento del BTP italiano a 10 años de Euronext MTS.",
    "FR10Y": "MFR10.AS es el rendimiento de la OAT francesa a 10 años de Euronext MTS.",
    "PLATINUM": "PL=F es el futuro del platino en NYMEX; el contrato se rola y puede diferir del spot.",
    "CORN": "ZC=F es el futuro del maíz en CBOT; el contrato se rola y puede diferir del spot.",
    "WHEAT": "ZW=F es el futuro del trigo en CBOT; el contrato se rola y puede diferir del spot.",
    "COCOA": "CC=F es el futuro del cacao en ICE; el contrato se rola y puede diferir del spot.",
    "COFFEE": "KC=F es el futuro del café arábica en ICE, en centavos por libra; el contrato se rola.",
    "4GLD": "4GLD.DE cotiza en Xetra; el precio puede incluir prima o descuento sobre el oro físico.",
    "VWCE": "VWCE.DE cotiza en Xetra en EUR.",
    "IWDA": "IWDA.AS cotiza en Euronext Amsterdam en EUR.",
    "EUNA": "EUNA.DE cotiza en Xetra en EUR.",
    "EQQQ": "EQQQ.DE cotiza en Xetra en EUR.",
    "IS3N": "IS3N.DE cotiza en Xetra en EUR.",
}

# Alias editoriales para comprobar si un titular habla realmente del activo.
# Yahoo devuelve a veces noticias generales etiquetadas con muchos tickers;
# sin este filtro, una ficha de Apple puede acabar mostrando titulares de Nvidia.
NEWS_ALIASES: dict[str, list[str]] = {
    "AAPL": ["apple"],
    "MSFT": ["microsoft"],
    "NVDA": ["nvidia"],
    "GOOGL": ["google", "alphabet"],
    "AMZN": ["amazon"],
    "META": ["meta", "facebook", "instagram", "whatsapp"],
    "TSLA": ["tesla", "musk"],
    "JPM": ["jpmorgan", "jamie dimon"],
    "XOM": ["exxon", "mobil"],
    "JNJ": ["johnson & johnson", "johnson and johnson"],
    "V": ["visa"],
    "COST": ["costco"],
    "AMD": ["amd"],
    "NFLX": ["netflix"],
    "LLY": ["eli lilly", "lilly"],
    "ASML": ["asml"],
    "SAP": ["sap"],
    "ITX.MC": ["inditex", "zara"],
    "IBE.MC": ["iberdrola"],
    "SAN.MC": ["santander"],
    "BBVA.MC": ["bbva"],
    "REP.MC": ["repsol"],
    "TEF.MC": ["telefonica", "telefónica"],
    "AIR.PA": ["airbus"],
    "NESN.SW": ["nestle", "nestlé"],
    "BRK-B": ["berkshire", "buffett"],
    "AVGO": ["broadcom"],
    "ORCL": ["oracle"],
    "CRM": ["salesforce"],
    "ADBE": ["adobe"],
    "CSCO": ["cisco"],
    "QCOM": ["qualcomm"],
    "INTC": ["intel"],
    "IBM": ["ibm"],
    "BAC": ["bank of america"],
    "GS": ["goldman sachs", "goldman"],
    "UNH": ["unitedhealth", "united health"],
    "PFE": ["pfizer"],
    "KO": ["coca-cola", "coca cola"],
    "WMT": ["walmart"],
    "HD": ["home depot"],
    "DIS": ["disney"],
    "MC.PA": ["lvmh", "louis vuitton"],
    "OR.PA": ["l'oreal", "loreal"],
    "SIE.DE": ["siemens"],
    "ALV.DE": ["allianz"],
    "ENEL.MI": ["enel"],
    "ENI.MI": ["eni"],
    "ULVR.L": ["unilever"],
    "AZN.L": ["astrazeneca"],
    "SPX": ["s&p 500", "s&p500"],
    "NDX": ["nasdaq 100"],
    "DJI": ["dow jones"],
    "SX5E": ["euro stoxx"],
    "DAX": ["dax"],
    "FTSE": ["ftse"],
    "N225": ["nikkei"],
    "MSCIW": ["msci world"],
    "IBEX": ["ibex"],
    "FCHI": ["cac 40", "cac"],
    "HSI": ["hang seng"],
    "RUT": ["russell 2000", "russell"],
    "BTC": ["bitcoin"],
    "ETH": ["ethereum"],
    "SOL": ["solana"],
    "XRP": ["xrp", "ripple"],
    "ADA": ["cardano"],
    "EURUSD": ["euro", "eur/usd"],
    "GBPUSD": ["libra", "gbp/usd"],
    "USDJPY": ["yen", "usd/jpy"],
    "GOLD": ["gold", "oro"],
    "SILVER": ["silver", "plata"],
    "WTI": ["wti", "crude", "petroleo", "petróleo"],
    "BRENT": ["brent"],
    "NGAS": ["natural gas", "gas natural"],
    "COPPER": ["copper", "cobre"],
}


class LiveDataError(RuntimeError):
    """No se pudo construir una respuesta con datos de mercado."""


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_now() -> str:
    return _utc_now().isoformat(timespec="minutes")


def _iso_from_epoch(value: Any) -> str | None:
    try:
        stamp = float(value)
    except (TypeError, ValueError):
        return None
    if stamp <= 0:
        return None
    return datetime.fromtimestamp(stamp, tz=timezone.utc).isoformat(timespec="minutes")


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _positive(value: Any) -> float | None:
    number = _finite(value)
    return number if number is not None and number > 0 else None


def _first(*values: Any) -> Any:
    for value in values:
        if value is not None:
            return value
    return None


def _mean(values: Iterable[float | None]) -> float | None:
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return sum(clean) / len(clean) if clean else None


def _strip_html(value: Any) -> str:
    text = str(value or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _slug(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return text[:80] or "noticia"


def _news_id(*parts: Any) -> str:
    import hashlib

    raw = "|".join(str(part or "") for part in parts)
    return "live-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:14]


def _all_specs() -> list[dict]:
    return [
        *universe.STOCKS,
        *universe.INDICES,
        *universe.ETFS,
        *universe.CRYPTO,
        *universe.CURRENCIES,
        *universe.COMMODITIES,
        *universe.BONDS,
    ]


def _specs_by_ticker() -> dict[str, dict]:
    return {spec["ticker"]: spec for spec in _all_specs()}


# ---------------------------------------------------------------------------
# Proveedor Yahoo
# ---------------------------------------------------------------------------

class YahooProvider:
    """Proveedor HTTP de Yahoo Finance.

    ``fetch_chart`` usa el endpoint público de gráficos. ``fetch_info`` y
    ``fetch_statements`` usan ``yfinance``, que resuelve cookies y crumb.
    """

    name = SOURCE_NAME
    url = SOURCE_URL

    def __init__(self, *, timeout: float = 25.0, retries: int = 3, pause: float = 0.35):
        self.timeout = timeout
        self.retries = max(1, retries)
        self.pause = pause
        self._session = None

    def _http_session(self):
        if self._session is None:
            import requests

            session = requests.Session()
            session.headers.update({
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0 Safari/537.36"
                ),
                "Accept": "application/json,text/plain,*/*",
                "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            })
            self._session = session
        return self._session

    def _request_json(self, url: str, params: dict | None = None) -> dict:
        last_error: Exception | None = None
        for attempt in range(self.retries):
            try:
                response = self._http_session().get(url, params=params, timeout=self.timeout)
                if response.status_code in (429, 500, 502, 503, 504):
                    raise LiveDataError(f"Yahoo respondió {response.status_code}")
                response.raise_for_status()
                return response.json()
            except Exception as exc:  # noqa: BLE001 - se reintenta y se degrada
                last_error = exc
                if attempt + 1 < self.retries:
                    time.sleep(self.pause * (attempt + 1))
        raise LiveDataError(f"No se pudo consultar Yahoo: {last_error}")

    def fetch_chart(self, symbol: str, range_: str = "5y", interval: str = "1d") -> dict:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(symbol, safe="")
        payload = self._request_json(
            url,
            params={
                "range": range_,
                "interval": interval,
                "includePrePost": "false",
                "events": "div,splits",
            },
        )
        result = (payload.get("chart", {}).get("result") or [None])[0]
        if not result:
            error = payload.get("chart", {}).get("error") or {}
            raise LiveDataError(f"Yahoo no devolvió datos para {symbol}: {error.get('description', 'sin detalle')}")
        return payload

    def fetch_info(self, symbol: str) -> dict:
        try:
            import yfinance as yf

            return yf.Ticker(symbol).info or {}
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"Sin ficha fundamental para {symbol}: {exc}") from exc

    def fetch_statements(self, symbol: str) -> dict:
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            return {
                "income": _frame_to_block(getattr(ticker, "income_stmt", None)),
                "balance": _frame_to_block(getattr(ticker, "balance_sheet", None)),
                "cash": _frame_to_block(getattr(ticker, "cashflow", None)),
            }
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"Sin estados financieros para {symbol}: {exc}") from exc

    def fetch_analyst(self, symbol: str) -> dict:
        """Consenso, estimaciones y cambios de rating de Yahoo."""
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            targets = _safe_attr(ticker, "analyst_price_targets", {}) or {}
            if hasattr(targets, "to_dict"):
                targets = targets.to_dict()
            return {
                "targets": {str(key): _clean_value(value) for key, value in dict(targets).items()},
                "recommendations": _frame_records(
                    _safe_attr(ticker, "recommendations"), index_to="period"
                ),
                "earningsEstimate": _frame_records(
                    _safe_attr(ticker, "earnings_estimate"), index_to="period"
                ),
                "revenueEstimate": _frame_records(
                    _safe_attr(ticker, "revenue_estimate"), index_to="period"
                ),
                "growthEstimates": _frame_records(
                    _safe_attr(ticker, "growth_estimates"), index_to="period"
                ),
                "upgrades": _frame_records(
                    _safe_attr(ticker, "upgrades_downgrades"), index_to="date", limit=12
                ),
            }
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"Sin consenso de analistas para {symbol}: {exc}") from exc

    def fetch_dividends(self, symbol: str) -> dict:
        """Historial de dividendos y próximas fechas."""
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            payments: list[dict] = []
            try:
                series = _safe_attr(ticker, "dividends", None)
                if series is not None:
                    for index, value in series.items():
                        day = _clean_value(index)
                        amount = _finite(value)
                        if day and amount is not None and amount > 0:
                            payments.append({"date": str(day)[:10], "amount": amount})
            except Exception:  # noqa: BLE001
                payments = []
            calendar: dict[str, Any] = {}
            try:
                raw_calendar = ticker.calendar or {}
                calendar = {str(key): _clean_value(value) for key, value in dict(raw_calendar).items()}
            except Exception:  # noqa: BLE001
                calendar = {}
            return {"payments": payments[-80:], "calendar": calendar}
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"Sin dividendos para {symbol}: {exc}") from exc

    def fetch_ownership(self, symbol: str) -> dict:
        """Propiedad institucional e insider transactions."""
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            major = _major_holders(_safe_attr(ticker, "major_holders"))
            institutions = _frame_records(
                _safe_attr(ticker, "institutional_holders"), index_to=None, limit=12
            )
            insiders = _frame_records(
                _safe_attr(ticker, "insider_transactions"), index_to=None, limit=12
            )
            return {"major": major, "institutions": institutions, "insiders": insiders}
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"Sin datos de propiedad para {symbol}: {exc}") from exc

    def fetch_earnings(self, symbol: str) -> dict:
        """Fechas de resultados, estimación y sorpresa."""
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            return {"rows": _frame_records(_safe_attr(ticker, "earnings_dates"), index_to="date", limit=12)}
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"Sin calendario de resultados para {symbol}: {exc}") from exc

    def fetch_options(self, symbol: str, expiry: str | None = None) -> dict:
        """Cadena de opciones para un vencimiento."""
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            expirations = [str(item) for item in (_safe_attr(ticker, "options", []) or [])]
            if not expirations:
                raise LiveDataError(f"Yahoo no publica opciones para {symbol}.")
            if expiry in expirations:
                chosen = expiry
            else:
                threshold = (date.today() + timedelta(days=7)).isoformat()
                future = [item for item in expirations if item >= threshold]
                chosen = future[0] if future else expirations[0]
            chain = ticker.option_chain(chosen)
            return {
                "expirations": expirations,
                "expiry": chosen,
                "calls": _frame_records(_safe_attr(chain, "calls"), index_to=None),
                "puts": _frame_records(_safe_attr(chain, "puts"), index_to=None),
            }
        except LiveDataError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"Sin cadena de opciones para {symbol}: {exc}") from exc

    def fetch_general_news(self, count: int = 8) -> list[dict]:
        try:
            import yfinance as yf

            search = yf.Search("stock market", news_count=max(3, count))
            return [_normalise_search_news(item) for item in (search.news or [])]
        except Exception:  # noqa: BLE001 - las noticias no deben tumbar la app
            return []

    def fetch_news(self, symbol: str, count: int = 6) -> list[dict]:
        try:
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            items = ticker.news or []
            normalised = [_normalise_ticker_news(item, symbol) for item in items]
            normalised = [item for item in normalised if item.get("title")]
            if normalised:
                return normalised[:count]
        except Exception:  # noqa: BLE001
            pass
        try:
            import yfinance as yf

            search = yf.Search(symbol, news_count=max(3, count))
            return [_normalise_search_news(item, symbol) for item in (search.news or [])][:count]
        except Exception:  # noqa: BLE001
            return []

    def search(self, query: str, count: int = 8) -> list[dict]:
        url = "https://query1.finance.yahoo.com/v1/finance/search"
        payload = self._request_json(
            url,
            params={"q": query, "quotesCount": count, "newsCount": 0, "enableFuzzyQuery": "true"},
        )
        return payload.get("quotes") or []


def _frame_to_block(frame: Any) -> dict:
    """Convierte un DataFrame de yfinance en un bloque serializable."""
    if frame is None:
        return {"dates": [], "rows": {}}
    try:
        columns = list(frame.columns)
        dates = []
        for column in columns:
            try:
                dates.append(column.date().isoformat())
            except Exception:  # noqa: BLE001
                dates.append(str(column)[:10])
        rows: dict[str, list[float | None]] = {}
        for index, values in frame.iterrows():
            rows[str(index)] = [_finite(value) for value in values.tolist()]
        return {"dates": dates, "rows": rows}
    except Exception:  # noqa: BLE001
        return {"dates": [], "rows": {}}


def _clean_value(value: Any) -> Any:
    """Convierte tipos de pandas/numpy en algo serializable en JSON."""
    if value is None:
        return None
    if hasattr(value, "to_pydatetime"):
        try:
            value = value.to_pydatetime()
        except Exception:  # noqa: BLE001
            pass
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [_clean_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _clean_value(item) for key, item in value.items()}
    try:
        if hasattr(value, "item"):
            value = value.item()
    except Exception:  # noqa: BLE001
        pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _frame_records(frame: Any, *, index_to: str | None = "date", limit: int | None = None) -> list[dict]:
    """Convierte un DataFrame en registros con fechas y nulos limpios.

    ``index_to=None`` descarta el índice; ``index_to="date"`` lo renombra a
    ``date`` para las series cuyo índice es la fecha.
    """
    if frame is None:
        return []
    try:
        data = frame.reset_index()
        index_name = str(getattr(frame.index, "name", "") or "").lower()
        records: list[dict] = []
        for raw in data.to_dict("records"):
            clean: dict[str, Any] = {}
            for key, value in raw.items():
                name = str(key)
                low = name.lower()
                if low in {"index", "level_0"} or (index_name and low == index_name):
                    if index_to is None:
                        continue
                    name = index_to
                if name in clean:
                    continue
                clean[name] = _clean_value(value)
            records.append(clean)
            if limit is not None and len(records) >= limit:
                break
        return records
    except Exception:  # noqa: BLE001
        return []


def _safe_attr(target: Any, name: str, default: Any = None) -> Any:
    try:
        value = getattr(target, name)
    except Exception:  # noqa: BLE001
        return default
    return default if value is None else value


def _major_holders(frame: Any) -> dict:
    """Normaliza el DataFrame de propietarios principales de yfinance."""
    if frame is None:
        return {}
    try:
        data = frame.to_dict()
        values = data.get("Value")
        if isinstance(values, dict):
            return {str(key): _clean_value(value) for key, value in values.items()}
        # Formato alternativo: una fila por métrica.
        result: dict[str, Any] = {}
        for index, row in frame.iterrows():
            first = row.iloc[0] if hasattr(row, "iloc") else None
            result[str(index)] = _clean_value(first)
        return result
    except Exception:  # noqa: BLE001
        return {}



def _normalise_search_news(item: dict, ticker: str | None = None) -> dict:
    title = _strip_html(item.get("title"))
    publisher = _strip_html(item.get("publisher")) or "Yahoo Finance"
    published = item.get("providerPublishTime")
    published_iso = _iso_from_epoch(published)
    date = (published_iso or _iso_now())[:10]
    url = item.get("link") or ""
    related = item.get("relatedTickers") or ([ticker] if ticker else [])
    summary = title or "Titular de Yahoo Finance."
    return {
        "id": _news_id(item.get("uuid"), title, url),
        "title": title or "Titular de Yahoo Finance",
        "summary": summary,
        "category": "Mercado",
        "date": date,
        "read_time": 2,
        "sentiment": "neutral",
        "tickers": [value for value in related if value],
        "why": "Es un titular real publicado por un medio financiero. Sirve para contrastar el relato con los datos de la ficha.",
        "watch": "Abre la fuente original y comprueba la fecha, el autor y el contexto antes de sacar conclusiones.",
        "body": [summary],
        "url": url,
        "source": publisher,
        "isLive": True,
        "language": "en",
    }


def _normalise_ticker_news(item: dict, ticker: str) -> dict:
    content = item.get("content") or item
    title = _strip_html(content.get("title") or item.get("title"))
    summary = _strip_html(
        content.get("summary")
        or content.get("description")
        or item.get("summary")
        or item.get("title")
    )
    publisher = ""
    provider = content.get("provider") or {}
    if isinstance(provider, dict):
        publisher = _strip_html(provider.get("displayName") or provider.get("name"))
    publisher = publisher or _strip_html(item.get("publisher")) or "Yahoo Finance"
    published = (
        content.get("pubDate")
        or content.get("displayTime")
        or item.get("providerPublishTime")
    )
    if isinstance(published, (int, float)):
        published_iso = _iso_from_epoch(published)
    else:
        published_iso = str(published or _iso_now())
    date = published_iso[:10]
    url = ""
    canonical = content.get("canonicalUrl") or {}
    if isinstance(canonical, dict):
        url = canonical.get("url") or ""
    click = content.get("clickThroughUrl") or {}
    if not url and isinstance(click, dict):
        url = click.get("url") or ""
    url = url or item.get("link") or ""
    related = content.get("relatedTickers") or item.get("relatedTickers") or [ticker]
    return {
        "id": _news_id(content.get("id") or item.get("uuid"), title, url),
        "title": title or "Titular de Yahoo Finance",
        "summary": summary or title or "Titular de Yahoo Finance.",
        "category": "Empresa",
        "date": date,
        "read_time": max(1, min(8, round(len(summary.split()) / 180))) if summary else 2,
        "sentiment": "neutral",
        "tickers": [value for value in related if value],
        "why": "La noticia puede explicar un movimiento de precio, pero un titular no es una tesis de inversión.",
        "watch": "Contrasta la noticia con los números de la ficha y con la fuente original.",
        "body": [summary or title],
        "url": url,
        "source": publisher,
        "isLive": True,
        "language": "en",
    }


# ---------------------------------------------------------------------------
# Parseo de series y cotizaciones
# ---------------------------------------------------------------------------

def parse_chart(payload: dict, spec: dict) -> dict:
    result = (payload.get("chart", {}).get("result") or [None])[0]
    if not result:
        raise LiveDataError(f"Serie vacía para {spec.get('ticker')}")
    meta = result.get("meta") or {}
    timestamps = result.get("timestamp") or []
    quote = (result.get("indicators", {}).get("quote") or [{}])[0]
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []

    history: list[dict] = []
    volume_history: list[float] = []
    for index, stamp in enumerate(timestamps):
        close = _positive(closes[index]) if index < len(closes) else None
        if close is None:
            continue
        try:
            day = datetime.fromtimestamp(float(stamp), tz=timezone.utc).date().isoformat()
        except (TypeError, ValueError, OSError):
            continue
        history.append({"d": day, "c": round(close, 6)})
        volume = _finite(volumes[index]) if index < len(volumes) else None
        if volume is not None and volume > 0:
            volume_history.append(volume)

    if not history:
        raise LiveDataError(f"Sin cierres válidos para {spec.get('ticker')}")

    price = _positive(meta.get("regularMarketPrice")) or history[-1]["c"]
    quote_time = _iso_from_epoch(meta.get("regularMarketTime")) or _iso_now()
    quote_date = quote_time[:10]

    # Yahoo devuelve a veces un ``previousClose`` del inicio del rango pedido
    # (por ejemplo, el cierre de hace cinco años), no el de la sesión previa.
    # Calculamos el cierre anterior a partir de la propia serie y solo usamos
    # el metadato si es coherente con el precio actual.
    if quote_date > history[-1]["d"]:
        previous = history[-1]["c"]
    elif len(history) >= 2:
        previous = history[-2]["c"]
    else:
        previous = _positive(meta.get("previousClose")) or price
    meta_previous = _positive(meta.get("previousClose"))
    if meta_previous is not None and price and 0.5 <= meta_previous / price <= 2.0:
        previous = meta_previous
    change = price - previous
    change_pct = change / previous if previous else 0.0

    # Si el mercado está abierto y Yahoo ya tiene un precio intradía, añadimos
    # el punto de hoy para que el gráfico y la cotización no se contradigan.
    if quote_date > history[-1]["d"]:
        history.append({"d": quote_date, "c": round(price, 6)})
    elif quote_date == history[-1]["d"]:
        history[-1]["c"] = round(price, 6)

    last_volume = _finite(meta.get("regularMarketVolume"))
    if last_volume is None and volumes:
        last_volume = _finite(volumes[-1])
    avg_volume = _mean(volume_history[-30:]) or last_volume

    day_high = _positive(meta.get("regularMarketDayHigh"))
    day_low = _positive(meta.get("regularMarketDayLow"))
    if day_high is None and highs:
        day_high = _positive(highs[-1])
    if day_low is None and lows:
        day_low = _positive(lows[-1])
    open_price = _positive(meta.get("regularMarketOpen"))
    if open_price is None and opens:
        open_price = _positive(opens[-1])

    closes_52 = [point["c"] for point in history[-252:]]
    high52 = max(closes_52) if closes_52 else None
    low52 = min(closes_52) if closes_52 else None
    range52 = safe_div(price - low52, high52 - low52) if high52 is not None and low52 is not None and high52 != low52 else None

    currency = meta.get("currency") or spec.get("currency") or "USD"
    exchange = meta.get("fullExchangeName") or meta.get("exchangeName") or spec.get("exchange", "")
    return {
        "history": history,
        "quote": {
            "price": round(price, 6),
            "change": round(change, 6),
            "changePct": change_pct,
            "changePp": round(change, 6),
            "previousClose": round(previous, 6),
            "open": round(open_price, 6) if open_price is not None else None,
            "dayLow": round(day_low, 6) if day_low is not None else None,
            "dayHigh": round(day_high, 6) if day_high is not None else None,
            "volume": last_volume,
            "avgVolume": avg_volume,
            "high52": high52,
            "low52": low52,
            "range52": range52,
            "currency": currency,
            "exchange": exchange,
            "asOf": quote_time,
            "marketStatus": demo_data.market_status(),
            "isYield": spec.get("type") == "bond",
            "source": SOURCE_NAME,
            "delay": SOURCE_DELAY,
        },
        "meta": meta,
    }


# ---------------------------------------------------------------------------
# Cotizaciones ligeras para actualización automática
# ---------------------------------------------------------------------------

def _quote_market_state(meta: dict, asset_type: str | None = None) -> str:
    """Estado aproximado de la sesión a partir del calendario de Yahoo.

    Yahoo no manda un campo ``marketState`` fiable en el endpoint de gráficos,
    pero sí el periodo regular del día. La comparación se hace con epoch, así
    que funciona con cualquier zona horaria.
    """
    if asset_type == "crypto":
        return "open"
    period = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    start = _finite(period.get("start"))
    end = _finite(period.get("end"))
    now = time.time()
    if start is not None and end is not None and end > start:
        if now < start:
            return "pre"
        if now <= end:
            return "open"
        return "closed"
    return "unknown"


def parse_quote_payload(
    payload: dict,
    ticker: str,
    symbol: str | None = None,
    asset_type: str | None = None,
) -> dict:
    """Extrae una cotización ligera de un gráfico de un solo día.

    Con ``range=1d`` el campo ``chartPreviousClose`` es el cierre de la sesión
    anterior. No se reutiliza ``parse_chart`` porque aquí solo interesan los
    metadatos y no hace falta descargar ni ordenar cinco años de serie.
    """
    result = (payload.get("chart", {}).get("result") or [None])[0]
    if not result:
        raise LiveDataError(f"Serie vacía para {ticker}")
    meta = result.get("meta") or {}
    quote_block = (result.get("indicators", {}).get("quote") or [{}])[0]
    closes = quote_block.get("close") or []
    highs = quote_block.get("high") or []
    lows = quote_block.get("low") or []
    opens = quote_block.get("open") or []
    volumes = quote_block.get("volume") or []

    price = _positive(meta.get("regularMarketPrice"))
    if price is None:
        for value in reversed(closes):
            price = _positive(value)
            if price is not None:
                break
    if price is None:
        raise LiveDataError(f"Sin precio válido para {ticker}")

    previous = _positive(meta.get("chartPreviousClose"))
    if previous is not None and not (0.1 <= previous / price <= 10.0):
        previous = None
    if previous is None:
        candidate = _positive(meta.get("previousClose"))
        if candidate is not None and 0.1 <= candidate / price <= 10.0:
            previous = candidate
    if previous is None:
        # Sin cierre previo fiable es preferible una variación de cero a una
        # variación inventada.
        previous = price

    change = price - previous
    change_pct = change / previous if previous else 0.0
    quote_time = _iso_from_epoch(meta.get("regularMarketTime")) or _iso_now()

    def last_from(series: list, meta_key: str) -> float | None:
        value = _positive(meta.get(meta_key))
        if value is not None:
            return value
        for item in reversed(series):
            value = _positive(item)
            if value is not None:
                return value
        return None

    volume = _finite(meta.get("regularMarketVolume"))
    if volume is None:
        for item in reversed(volumes):
            volume = _finite(item)
            if volume is not None and volume > 0:
                break

    return {
        "ticker": ticker,
        "symbol": symbol or meta.get("symbol") or ticker,
        "price": round(price, 6),
        "change": round(change, 6),
        "changePct": change_pct,
        "changePp": round(change, 6),
        "previousClose": round(previous, 6),
        "open": last_from(opens, "regularMarketOpen"),
        "dayHigh": last_from(highs, "regularMarketDayHigh"),
        "dayLow": last_from(lows, "regularMarketDayLow"),
        "volume": volume,
        "currency": meta.get("currency") or "USD",
        "exchange": meta.get("fullExchangeName") or meta.get("exchangeName") or "",
        "asOf": quote_time,
        "marketState": _quote_market_state(meta, asset_type),
        "isYield": asset_type == "bond",
        "source": SOURCE_NAME,
        "delay": QUOTE_DELAY,
        "dataMode": "live",
    }


def build_quote_batch(
    tickers: Iterable[str],
    provider_factory: Callable[[], Any] | None = None,
    *,
    max_workers: int = 6,
) -> dict:
    """Cotizaciones ligeras para varios tickers, con hilos acotados.

    ``provider_factory`` permite inyectar un proveedor falso en los tests. Cada
    hilo reutiliza su propio proveedor y su propia sesión HTTP; así no se
    comparte un ``requests.Session`` entre hilos.
    """
    specs = _specs_by_ticker()
    keys: list[str] = []
    seen: set[str] = set()
    for raw in tickers:
        key = str(raw or "").upper().strip()
        if not key or key in seen or not re.fullmatch(r"[A-Z0-9.^=\-]{1,15}", key):
            continue
        seen.add(key)
        keys.append(key)
        if len(keys) >= QUOTE_MAX_TICKERS:
            break

    local = threading.local()

    def provider_for_thread():
        provider = getattr(local, "provider", None)
        if provider is None:
            factory = provider_factory or (
                lambda: YahooProvider(timeout=10.0, retries=2, pause=0.2)
            )
            provider = factory()
            local.provider = provider
        return provider

    def fetch_one(key: str) -> tuple[str, dict | None, str | None]:
        spec = specs.get(key) or {}
        symbol = YAHOO_SYMBOLS.get(key, key)
        provider = provider_for_thread()
        last_error: Exception | None = None
        for interval in ("1m", "5m"):
            try:
                payload = provider.fetch_chart(symbol, range_="1d", interval=interval)
                return key, parse_quote_payload(payload, key, symbol, spec.get("type")), None
            except Exception as exc:  # noqa: BLE001 - se prueban dos granularidades
                last_error = exc
        return key, None, str(last_error)[:180]

    quotes: dict[str, dict] = {}
    errors: dict[str, str] = {}
    if keys:
        workers = max(1, min(max_workers, len(keys)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(fetch_one, key) for key in keys]
            for future in as_completed(futures):
                key, quote, error = future.result()
                if quote is not None:
                    quotes[key] = quote
                elif error:
                    errors[key] = error

    return {
        "quotes": quotes,
        "errors": errors,
        # El fetch se marca con segundos: la píldora «hace X s» necesita algo
        # más fino que los minutos que bastan para el snapshot.
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": SOURCE_NAME,
        "sourceUrl": SOURCE_URL,
        "dataMode": "live",
        "delay": QUOTE_DELAY,
        "refreshSeconds": QUOTE_REFRESH_SECONDS,
        "listRefreshSeconds": QUOTE_REFRESH_LIST_SECONDS,
        "cacheSeconds": QUOTE_CACHE_SECONDS,
        "count": len(quotes),
    }


# ---------------------------------------------------------------------------
# Fundamentales
# ---------------------------------------------------------------------------

def _statement_rows(statements: dict, section: str) -> dict:
    block = (statements or {}).get(section) or {}
    return block.get("rows") or {}


def _statement_dates(statements: dict, section: str) -> list[str]:
    block = (statements or {}).get(section) or {}
    return list(block.get("dates") or [])


def _row_value(statements: dict, section: str, names: Iterable[str], index: int = 0) -> float | None:
    rows = _statement_rows(statements, section)
    for name in names:
        values = rows.get(name)
        if values and len(values) > index:
            value = _finite(values[index])
            if value is not None:
                return value
    return None


def _row_millions(statements: dict, section: str, names: Iterable[str], index: int = 0) -> float | None:
    value = _row_value(statements, section, names, index)
    return value / 1_000_000 if value is not None else None


def _info_number(info: dict, key: str) -> float | None:
    return _finite((info or {}).get(key))


def _info_scaled(info: dict, key: str, scale: float) -> float | None:
    value = _info_number(info, key)
    return value / scale if value is not None else None


def build_fundamentals(
    spec: dict,
    info: dict,
    statements: dict,
    quote: dict,
) -> tuple[dict, list[dict]]:
    """Construye el diccionario de fundamentales y las filas históricas.

    Las magnitudes monetarias se expresan en millones de la divisa del activo,
    igual que en el resto de Meridiano. Los ratios se calculan con los datos
    disponibles y se completan con los que publica Yahoo cuando falta algún
    componente.
    """
    info = info or {}
    statements = statements or {}
    price = _positive(quote.get("price")) or _positive(spec.get("price")) or 0.0
    is_bank = bool(spec.get("is_bank"))

    revenue = _first(
        _row_millions(statements, "income", ["Total Revenue", "Operating Revenue"]),
        _info_scaled(info, "totalRevenue", 1_000_000),
    )
    gross_profit = _first(
        _row_millions(statements, "income", ["Gross Profit"]),
        _info_scaled(info, "grossProfits", 1_000_000),
    )
    operating_income = _first(
        _row_millions(statements, "income", ["Operating Income", "EBIT"]),
    )
    pretax_income = _row_millions(statements, "income", ["Pretax Income"])
    net_income = _first(
        _row_millions(statements, "income", ["Net Income Common Stockholders", "Net Income"]),
        _info_scaled(info, "netIncomeToCommon", 1_000_000),
    )
    ebitda = _first(
        _row_millions(statements, "income", ["EBITDA", "Normalized EBITDA"]),
        _info_scaled(info, "ebitda", 1_000_000),
    )
    total_assets = _first(
        _row_millions(statements, "balance", ["Total Assets"]),
        _info_scaled(info, "totalAssets", 1_000_000),
    )
    total_equity = _first(
        _row_millions(statements, "balance", ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"]),
    )
    total_debt = _first(
        _row_millions(statements, "balance", ["Total Debt"]),
        _info_scaled(info, "totalDebt", 1_000_000),
    )
    cash = _first(
        _row_millions(statements, "balance", ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]),
        _info_scaled(info, "totalCash", 1_000_000),
    )
    current_assets = _row_millions(statements, "balance", ["Current Assets"])
    current_liabilities = _row_millions(statements, "balance", ["Current Liabilities"])
    inventory = _row_millions(statements, "balance", ["Inventory"])
    interest_expense = _row_millions(statements, "income", ["Interest Expense"])
    if interest_expense is not None:
        interest_expense = abs(interest_expense)
    fcf = _first(
        _row_millions(statements, "cash", ["Free Cash Flow"]),
        _info_scaled(info, "freeCashflow", 1_000_000),
    )
    dividends_paid = _first(
        _row_millions(statements, "cash", ["Cash Dividends Paid", "Common Stock Dividend Paid"]),
    )
    if dividends_paid is not None:
        dividends_paid = abs(dividends_paid)
    shares = _first(
        _row_millions(statements, "income", ["Diluted Average Shares"]),
        _row_millions(statements, "balance", ["Ordinary Shares Number", "Share Issued"]),
        _info_scaled(info, "sharesOutstanding", 1_000_000),
    )
    if shares is None or shares <= 0:
        shares = _positive(spec.get("shares")) or 0.0

    # Márgenes de Yahoo como último recurso.
    gross_margin_info = _info_number(info, "grossMargins")
    operating_margin_info = _info_number(info, "operatingMargins")
    net_margin_info = _info_number(info, "profitMargins")
    if gross_profit is None and revenue and gross_margin_info is not None:
        gross_profit = revenue * gross_margin_info
    if operating_income is None and revenue and operating_margin_info is not None:
        operating_income = revenue * operating_margin_info
    if net_income is None and revenue and net_margin_info is not None:
        net_income = revenue * net_margin_info

    if is_bank:
        # Para bancos, el beneficio operativo útil es el beneficio antes de
        # impuestos; no hay beneficio bruto ni EBITDA comparables.
        operating_income = pretax_income or net_income
        gross_profit = revenue
        ebitda = None
        fcf = None
        dividends_coverage = None
        current_assets = current_liabilities = inventory = interest_expense = None
    else:
        dividends_coverage = None

    if total_equity is None:
        pb_info = _positive(info.get("priceToBook"))
        market_cap_hint = _info_scaled(info, "marketCap", 1_000_000)
        if pb_info and market_cap_hint and 0.05 < pb_info < 1000:
            total_equity = market_cap_hint / pb_info
        else:
            book_value = _positive(info.get("bookValue"))
            if book_value and shares and book_value <= price * 100:
                total_equity = book_value * shares

    if total_assets is None and net_income is not None:
        roa_info = _positive(info.get("returnOnAssets"))
        if roa_info and net_income > 0:
            total_assets = net_income / roa_info

    market_cap = _info_scaled(info, "marketCap", 1_000_000)
    if not market_cap:
        market_cap = price * shares if price and shares else 0.0

    eps = _first(
        _row_value(statements, "income", ["Diluted EPS", "Basic EPS"]),
        _info_number(info, "trailingEps"),
        safe_div(net_income, shares),
    )
    forward_eps = _info_number(info, "forwardEps")
    bvps = safe_div(total_equity, shares) if shares else _info_number(info, "bookValue")
    dps = _info_number(info, "dividendRate")
    if dps is None and dividends_paid is not None and shares:
        dps = dividends_paid / shares

    dividend_yield = safe_div(dps, price) if dps and price else None
    if dividend_yield is None:
        yahoo_yield = _info_number(info, "dividendYield")
        if yahoo_yield is not None:
            dividend_yield = yahoo_yield / 100 if yahoo_yield > 1 else yahoo_yield
    if dividend_yield is not None and dividend_yield > 1.5:
        dividend_yield = None

    payout = _first(
        safe_div(dividends_paid, net_income) if dividends_paid is not None and net_income and net_income > 0 else None,
        _info_number(info, "payoutRatio"),
    )
    if payout is not None and payout < 0:
        payout = None

    revenue_growth = _first(
        _info_number(info, "revenueGrowth"),
        _growth_from_series(statements, "income", ["Total Revenue"]),
    )
    eps_growth = _first(
        _info_number(info, "earningsGrowth"),
        _growth_from_series(statements, "income", ["Diluted EPS", "Basic EPS"]),
    )
    forward_eps_growth = None
    if eps and forward_eps and eps > 0:
        forward_eps_growth = forward_eps / eps - 1

    gross_margin = safe_div(gross_profit, revenue) if revenue else gross_margin_info
    operating_margin = safe_div(operating_income, revenue) if revenue else operating_margin_info
    net_margin = safe_div(net_income, revenue) if revenue else net_margin_info
    if is_bank:
        gross_margin = 1.0
        operating_margin = safe_div(operating_income, revenue) if revenue else operating_margin_info

    roe = safe_div(net_income, total_equity) if total_equity else _info_number(info, "returnOnEquity")
    roa = safe_div(net_income, total_assets) if total_assets else _info_number(info, "returnOnAssets")
    equity_assets = safe_div(total_equity, total_assets) if total_equity and total_assets else None

    debt_equity = safe_div(total_debt, total_equity) if total_debt is not None and total_equity else None
    if debt_equity is None:
        yahoo_de = _info_number(info, "debtToEquity")
        if yahoo_de is not None:
            debt_equity = yahoo_de / 100

    current_ratio = safe_div(current_assets, current_liabilities) if current_assets is not None and current_liabilities else None
    if current_ratio is None:
        current_ratio = _info_number(info, "currentRatio")
    quick_ratio = safe_div((current_assets or 0) - (inventory or 0), current_liabilities) if current_assets is not None and current_liabilities else None
    if quick_ratio is None:
        quick_ratio = _info_number(info, "quickRatio")
    interest_coverage = safe_div(operating_income, interest_expense) if operating_income is not None and interest_expense else None
    if interest_coverage is None:
        interest_coverage = _info_number(info, "interestCoverage")

    nopat = operating_income * 0.79 if operating_income is not None else None
    invested_capital = None
    if total_equity is not None and total_debt is not None and cash is not None:
        invested_capital = total_equity + total_debt - cash
    roic = safe_div(nopat, invested_capital)

    ev = None
    if market_cap:
        ev = market_cap
        if total_debt is not None:
            ev += total_debt
        if cash is not None:
            ev -= cash
    ev_info = _info_scaled(info, "enterpriseValue", 1_000_000)
    if ev_info is not None:
        ev = ev_info

    pe = safe_div(market_cap, net_income) if market_cap and net_income and net_income > 0 else None
    if pe is None:
        pe = _positive(info.get("trailingPE")) or (safe_div(price, eps) if eps and eps > 0 else None)
    forward_pe = safe_div(market_cap, forward_eps * shares) if market_cap and forward_eps and shares else None
    if forward_pe is None:
        forward_pe = _positive(info.get("forwardPE"))
    peg = _positive(info.get("pegRatio"))
    if peg is None and pe and eps_growth and eps_growth > 0:
        peg = pe / (eps_growth * 100)
    pb = safe_div(market_cap, total_equity) if market_cap and total_equity and total_equity > 0 else None
    if pb is None:
        pb_info = _positive(info.get("priceToBook"))
        if pb_info and 0.05 < pb_info < 1000:
            pb = pb_info
    ps = safe_div(market_cap, revenue) if market_cap and revenue else _positive(info.get("priceToSalesTrailing12Months"))
    ev_ebitda = safe_div(ev, ebitda) if ev is not None and ebitda and ebitda > 0 else _positive(info.get("enterpriseToEbitda"))
    ev_sales = safe_div(ev, revenue) if ev is not None and revenue else _positive(info.get("enterpriseToRevenue"))
    fcf_yield = safe_div(fcf, market_cap) if fcf is not None and market_cap else None
    earnings_yield = safe_div(net_income, market_cap) if net_income is not None and market_cap else (safe_div(eps, price) if eps and price else None)
    net_debt_ebitda = None
    if not is_bank and ebitda and ebitda > 0 and total_debt is not None and cash is not None:
        net_debt_ebitda = (total_debt - cash) / ebitda
    dividend_coverage = None
    if not is_bank and fcf is not None and dividends_paid and dividends_paid > 0:
        dividend_coverage = fcf / dividends_paid
    graham = None
    if eps and bvps and eps > 0 and bvps > 0:
        graham = math.sqrt(22.5 * eps * bvps)

    fundamentals = {
        "price": price,
        "shares": shares,
        "revenue": revenue or 0.0,
        "gross_profit": gross_profit or 0.0,
        "operating_income": operating_income or 0.0,
        "net_income": net_income or 0.0,
        "ebitda": ebitda,
        "total_assets": total_assets,
        "total_equity": total_equity or 0.0,
        "total_debt": total_debt or 0.0,
        "cash": cash,
        "current_assets": current_assets,
        "current_liabilities": current_liabilities,
        "inventory": inventory,
        "interest_expense": interest_expense,
        "fcf": fcf,
        "dividends_paid": dividends_paid,
        "eps": eps,
        "bvps": bvps,
        "dps": dps,
        "market_cap": market_cap or 0.0,
        "ev": ev,
        "nopat": nopat,
        "invested_capital": invested_capital,
        "roic": roic,
        "roa": roa,
        "equity_assets": equity_assets,
        "pe": pe,
        "forward_eps": forward_eps,
        "forward_pe": forward_pe,
        "peg": peg,
        "pb": pb,
        "ps": ps,
        "ev_ebitda": ev_ebitda,
        "ev_sales": ev_sales,
        "debt_equity": debt_equity,
        "net_debt_ebitda": net_debt_ebitda,
        "current_ratio": current_ratio,
        "quick_ratio": quick_ratio,
        "interest_coverage": interest_coverage,
        "dividend_yield": dividend_yield,
        "payout": payout,
        "fcf_yield": fcf_yield,
        "earnings_yield": earnings_yield,
        "graham": graham,
        "dividend_coverage": dividend_coverage,
        "gross_margin": gross_margin,
        "operating_margin": operating_margin,
        "net_margin": net_margin,
        "roe": roe,
        "revenue_growth": revenue_growth,
        "eps_growth": eps_growth,
        "forward_eps_growth": forward_eps_growth,
    }
    financials = _financial_rows(statements, fundamentals, is_bank)
    return fundamentals, financials


def _growth_from_series(statements: dict, section: str, names: Iterable[str]) -> float | None:
    latest = _row_value(statements, section, names, 0)
    prior = _row_value(statements, section, names, 1)
    if latest is None or prior in (None, 0):
        return None
    return latest / prior - 1


def _financial_rows(statements: dict, fundamentals: dict, is_bank: bool) -> list[dict]:
    dates = _statement_dates(statements, "income") or _statement_dates(statements, "balance")
    if not dates:
        return []
    rows = []
    for index, day in enumerate(dates[:4]):
        revenue = _row_millions(statements, "income", ["Total Revenue", "Operating Revenue"], index)
        gross = _row_millions(statements, "income", ["Gross Profit"], index)
        operating = _row_millions(statements, "income", ["Operating Income", "EBIT", "Pretax Income"], index)
        net = _row_millions(statements, "income", ["Net Income Common Stockholders", "Net Income"], index)
        eps = _row_value(statements, "income", ["Diluted EPS", "Basic EPS"], index)
        fcf = _row_millions(statements, "cash", ["Free Cash Flow"], index)
        debt = _row_millions(statements, "balance", ["Total Debt"], index)
        equity = _row_millions(statements, "balance", ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"], index)
        if is_bank:
            gross = revenue
            fcf = None
        rows.append({
            "year": int(str(day)[:4]) if str(day)[:4].isdigit() else None,
            "revenue": revenue,
            "grossProfit": gross,
            "operatingIncome": operating,
            "netIncome": net,
            "eps": eps,
            "fcf": fcf,
            "totalDebt": debt,
            "equity": equity,
        })
    return rows


# ---------------------------------------------------------------------------
# Riesgo con series reales
# ---------------------------------------------------------------------------

def _aligned_returns(history: list[dict], benchmark: list[dict], window: int = 504) -> tuple[list[float], list[float]]:
    benchmark_map = {point["d"]: point["c"] for point in benchmark}
    pairs = [
        (point["c"], benchmark_map[point["d"]])
        for point in history
        if point["d"] in benchmark_map
    ]
    if len(pairs) < 60:
        return [], []
    asset_prices = [pair[0] for pair in pairs]
    bench_prices = [pair[1] for pair in pairs]
    asset_returns = [asset_prices[i] / asset_prices[i - 1] - 1 for i in range(1, len(asset_prices)) if asset_prices[i - 1]]
    bench_returns = [bench_prices[i] / bench_prices[i - 1] - 1 for i in range(1, len(bench_prices)) if bench_prices[i - 1]]
    size = min(len(asset_returns), len(bench_returns), window)
    return asset_returns[-size:], bench_returns[-size:]


def risk_profile_live(history: list[dict], benchmark: list[dict] | None = None) -> dict:
    risk = risk_profile(history, None)
    if benchmark:
        asset_returns, bench_returns = _aligned_returns(history, benchmark)
        if len(asset_returns) >= 60 and len(bench_returns) >= 60:
            bench_var = statistics.variance(bench_returns)
            if bench_var:
                mean_a = statistics.mean(asset_returns)
                mean_b = statistics.mean(bench_returns)
                covariance = sum(
                    (a - mean_a) * (b - mean_b)
                    for a, b in zip(asset_returns, bench_returns)
                ) / (len(asset_returns) - 1)
                risk["beta"] = covariance / bench_var
                stdev_a = statistics.stdev(asset_returns)
                stdev_b = statistics.stdev(bench_returns)
                risk["correlation"] = covariance / (stdev_a * stdev_b) if stdev_a and stdev_b else None
    return risk


# ---------------------------------------------------------------------------
# Construcción de activos
# ---------------------------------------------------------------------------

def _live_spec(spec: dict, parsed: dict, info: dict, fundamentals: dict | None = None) -> dict:
    live = dict(spec)
    quote = parsed["quote"]
    live["price"] = quote["price"]
    live["change_pct"] = quote["changePct"]
    live["change_pp"] = quote["changePp"]
    live["volume"] = quote.get("volume")
    live["avg_volume"] = quote.get("avgVolume")
    live["currency"] = quote.get("currency") or spec.get("currency", "USD")
    live["exchange"] = quote.get("exchange") or spec.get("exchange", "")
    asset_type = spec.get("type")
    if asset_type == "stock" and fundamentals:
        live["shares"] = fundamentals.get("shares") or spec.get("shares")
        live["target"] = _positive((info or {}).get("targetMeanPrice")) or quote["price"]
        live["revenue_growth"] = fundamentals.get("revenue_growth") if fundamentals.get("revenue_growth") is not None else 0.0
        live["eps_growth"] = fundamentals.get("eps_growth") if fundamentals.get("eps_growth") is not None else 0.0
        live["forward_eps_growth"] = fundamentals.get("forward_eps_growth") if fundamentals.get("forward_eps_growth") is not None else 0.0
        live["gross_margin"] = fundamentals.get("gross_margin") if fundamentals.get("gross_margin") is not None else 0.0
        live["op_margin"] = fundamentals.get("operating_margin") if fundamentals.get("operating_margin") is not None else 0.0
        live["net_margin"] = fundamentals.get("net_margin") if fundamentals.get("net_margin") is not None else 0.0
        live["roe"] = fundamentals.get("roe") if fundamentals.get("roe") is not None else 0.0
        live["payout"] = fundamentals.get("payout") if fundamentals.get("payout") is not None else 0.0
        live["fcf_conversion"] = 1.0
        live["revenue"] = fundamentals.get("revenue") or spec.get("revenue", 0.0)
    elif asset_type == "etf":
        total_assets = _info_scaled(info or {}, "totalAssets", 1_000_000)
        if total_assets:
            live["aum"] = total_assets
        yahoo_yield = _info_number(info or {}, "dividendYield")
        if yahoo_yield is not None:
            live["yield"] = yahoo_yield / 100 if yahoo_yield > 1 else yahoo_yield
        for key in ("netExpenseRatio", "annualReportExpenseRatio"):
            value = _info_number(info or {}, key)
            if value is not None:
                live["ter"] = value / 100 if value > 0.1 else value
                break
    elif asset_type == "crypto":
        market_cap = _info_scaled(info or {}, "marketCap", 1_000_000)
        if market_cap:
            live["market_cap"] = market_cap
    return live


def _provenance(symbol: str, quote: dict, notes: list[str] | None = None) -> dict:
    return {
        "provider": SOURCE_NAME,
        "providerUrl": SOURCE_URL,
        "symbol": symbol,
        "dataMode": "live",
        "fetchedAt": _iso_now(),
        "quoteAsOf": quote.get("asOf"),
        "delay": SOURCE_DELAY,
        "official": False,
        "license": SOURCE_LICENSE,
        "notes": notes or [],
        "disclaimer": SOURCE_DISCLAIMER,
    }


def _attach_provenance(payload: dict, symbol: str, quote: dict, notes: list[str] | None = None) -> dict:
    payload["dataMode"] = "live"
    payload["asOf"] = quote.get("asOf") or _iso_now()
    payload["source"] = SOURCE_NAME
    payload["sourceNote"] = SOURCE_DELAY
    payload["provenance"] = _provenance(symbol, quote, notes)
    return payload


def _demo_fallback(ticker: str, error: str) -> tuple[dict, dict]:
    demo_universe = demo_data.build_universe()
    summary = next((item for item in demo_universe["summaries"] if item["ticker"] == ticker), None)
    detail = demo_universe["details"].get(ticker)
    if summary is None or detail is None:
        raise LiveDataError(f"Sin datos para {ticker}")
    summary = dict(summary)
    detail = dict(detail)
    note = {
        "provider": "Datos simulados de Meridiano",
        "dataMode": "demo",
        "error": error,
        "disclaimer": "Este activo no se pudo actualizar con Yahoo Finance; se muestra el dato simulado de respaldo.",
    }
    for payload in (summary, detail):
        payload["dataMode"] = "demo"
        payload["source"] = "Datos simulados de Meridiano"
        payload["sourceNote"] = "Respaldo simulado: la fuente real no respondió para este activo."
        payload["provenance"] = note
    return summary, detail


_NEWS_STOPWORDS = {
    "inc", "corp", "corporation", "company", "the", "and", "plc", "ltd",
    "limited", "sa", "se", "ag", "nv", "group", "holding", "holdings",
    "class", "common", "stock", "etf", "index", "fund", "trust",
}


def _news_needles(spec: dict, symbol: str) -> set[str]:
    """Palabras que permiten saber si un titular habla del activo."""
    ticker = (spec.get("ticker") or "").lower()
    name = (spec.get("name") or "").lower()
    needles = set(NEWS_ALIASES.get(ticker, []))
    if len(ticker) >= 3:
        needles.add(ticker)
    base = ticker.split(".")[0]
    if len(base) >= 3:
        needles.add(base)
    for token in re.findall(r"[a-z0-9]+", name):
        if len(token) >= 3 and token not in _NEWS_STOPWORDS:
            needles.add(token)
    return {needle for needle in needles if needle}


def _relevant_news(items: list[dict], spec: dict, symbol: str, count: int = 4) -> list[dict]:
    """Ordena por relevancia y descarta titulares que no mencionan el activo.

    Yahoo etiqueta muchas noticias generales con decenas de tickers. Mostrarlas
    sin filtrar hace que una ficha de Apple parezca la de Nvidia.
    """
    if not items:
        return []
    needles = _news_needles(spec, symbol)
    if not needles:
        return items[:count]
    scored: list[tuple[int, int, dict]] = []
    for order, item in enumerate(items):
        title = str(item.get("title") or "").lower()
        summary = str(item.get("summary") or "").lower()
        score = 0
        for needle in needles:
            if needle in title:
                score += 3
            elif needle in summary:
                score += 1
        if score:
            scored.append((score, order, item))
    scored.sort(key=lambda row: (-row[0], row[1]))
    return [item for _, _, item in scored[:count]]


def build_pro_profile(
    provider: Any,
    symbol: str,
    price: float,
    info: dict | None = None,
    *,
    fundamentals: dict | None = None,
) -> dict:
    """Recoge y normaliza las secciones Pro sin tumbar la ficha si falla una."""
    result: dict[str, Any] = {"errors": [], "sections": []}

    def attempt(name: str, method: str, normalizer: Callable[[Any], Any]) -> Any:
        fetcher = getattr(provider, method, None)
        if fetcher is None:
            return None
        try:
            raw = fetcher(symbol)
        except Exception as exc:  # noqa: BLE001
            result["errors"].append(f"{name}: {str(exc)[:180]}")
            return None
        try:
            value = normalizer(raw)
        except Exception as exc:  # noqa: BLE001
            result["errors"].append(f"{name}: {str(exc)[:180]}")
            return None
        if value:
            result[name] = value
            result["sections"].append(name)
        return value

    attempt(
        "analyst",
        "fetch_analyst",
        lambda raw: pro_data.normalise_analyst(raw, info or {}, price),
    )
    attempt(
        "dividendProfile",
        "fetch_dividends",
        lambda raw: pro_data.normalise_dividends(
            raw, price, (fundamentals or {}).get("payout")
        ),
    )
    attempt("ownership", "fetch_ownership", pro_data.normalise_ownership)
    attempt("earnings", "fetch_earnings", pro_data.normalise_earnings)
    return result


def build_options_profile(
    ticker: str,
    expiry: str | None = None,
    provider: Any | None = None,
) -> dict:
    """Cadena de opciones bajo demanda, con spot y griegas."""
    provider = provider or YahooProvider()
    key = ticker.upper().strip()
    symbol = YAHOO_SYMBOLS.get(key, key)
    parsed = parse_chart(provider.fetch_chart(symbol, range_="5d"), {
        "ticker": key, "type": "stock", "currency": "USD",
    })
    spot = _positive(parsed["quote"].get("price"))
    if not spot:
        raise LiveDataError(f"Sin precio para {key}.")
    raw = provider.fetch_options(symbol, expiry)
    payload = pro_data.normalise_options(raw, spot)
    payload.update({
        "ticker": key,
        "symbol": symbol,
        "dataMode": "live",
        "source": SOURCE_NAME,
        "sourceNote": SOURCE_DELAY,
        "asOf": parsed["quote"].get("asOf") or _iso_now(),
        "provenance": _provenance(symbol, parsed["quote"], [
            "Opciones y volatilidad implícita de Yahoo Finance; pueden tener retraso.",
            "Las griegas se estiman con Black-Scholes y no incluyen dividendos.",
        ]),
    })
    return payload


def _pro_summary_fields(pro: dict) -> dict:
    """Campos resumidos del perfil Pro para listas y screener."""
    analyst = pro.get("analyst") or {}
    targets = analyst.get("targets") or {}
    rating = analyst.get("rating") or {}
    dividend = pro.get("dividendProfile") or {}
    ownership = pro.get("ownership") or {}
    earnings = pro.get("earnings") or {}
    next_dividend = dividend.get("next") or {}
    return {
        "analystTarget": targets.get("mean"),
        "analystUpside": targets.get("upside"),
        "analystCount": targets.get("analysts") or rating.get("count"),
        "analystRating": rating.get("label"),
        "analystRatingMean": rating.get("mean"),
        "analystHigh": targets.get("high"),
        "analystLow": targets.get("low"),
        "dividendGrowth5y": dividend.get("growth5y"),
        "dividendStreak": dividend.get("streak"),
        "dividendTtm": dividend.get("ttm"),
        "dividendFrequency": dividend.get("frequencyLabel"),
        "institutionsPct": ownership.get("institutionsPct"),
        "insidersPct": ownership.get("insidersPct"),
        "nextEarnings": (earnings.get("next") or {}).get("date"),
        "nextExDividend": next_dividend.get("exDate"),
    }


COUNTRY_CODES = {
    "EE. UU.": "US", "Estados Unidos": "US", "Zona euro": "EU", "Alemania": "DE",
    "Francia": "FR", "Reino Unido": "GB", "Japón": "JP", "China": "CN",
    "Suiza": "CH", "Países Bajos": "NL", "España": "ES", "Canadá": "CA",
    "Australia": "AU", "Corea del Sur": "KR", "Taiwán": "TW", "Brasil": "BR",
    "India": "IN", "Hong Kong": "HK", "Suecia": "SE", "Dinamarca": "DK",
}

COUNTRY_LABELS = {"Estados Unidos": "EE. UU."}


def _spanish_amount(value: float, currency: str) -> str:
    """Formatea un importe con coma decimal y la divisa del activo."""
    return f"{value:.2f} {currency}".replace(".", ",")


def _pro_calendar_events(spec: dict, pro: dict) -> list[dict]:
    """Convierte resultados y dividendos próximos en eventos de calendario."""
    ticker = spec.get("ticker") or ""
    name = spec.get("name") or ticker
    raw_country = spec.get("country") or "Internacional"
    country = COUNTRY_LABELS.get(raw_country, raw_country)
    currency = spec.get("currency") or "USD"
    code = COUNTRY_CODES.get(raw_country, raw_country[:2].upper() if raw_country else "")
    events: list[dict] = []

    earnings = pro.get("earnings") or {}
    last_reported = None
    for row in earnings.get("last") or []:
        if row.get("reportedEps") is not None:
            last_reported = row
            break
    for row in earnings.get("upcoming") or []:
        estimate = row.get("epsEstimate")
        events.append({
            "date": row.get("date"),
            "time": "Por confirmar",
            "country": country,
            "code": code,
            "event": f"{name} ({ticker}): resultados",
            "importance": 3,
            "actual": None,
            "forecast": _spanish_amount(estimate, currency) if estimate is not None else "Sin estimación",
            "forecastLabel": "BPA estimado",
            "previous": (
                f"BPA {_spanish_amount(last_reported['reportedEps'], currency)}"
                if last_reported and last_reported.get("reportedEps") is not None else "—"
            ),
            "unit": f"{currency}/acción",
            "currency": currency,
            "explain": (
                "Presentación de resultados trimestrales. El mercado compara el beneficio por acción "
                "con la estimación y, sobre todo, mira la guía futura. La fecha puede cambiar."
            ),
            "affects": [ticker],
            "kind": "earnings",
            "ticker": ticker,
            "assetName": name,
            "dataMode": "live",
        })

    dividend = pro.get("dividendProfile") or {}
    next_div = dividend.get("next") or {}
    if next_div.get("exDate"):
        amount = dividend.get("ttm")
        events.append({
            "date": next_div["exDate"],
            "time": "Por confirmar",
            "country": country,
            "code": code,
            "event": f"{name} ({ticker}): fecha ex-dividendo",
            "importance": 2,
            "actual": None,
            "forecast": _spanish_amount(amount, currency) if amount else "Dividendo anunciado",
            "forecastLabel": "Últimos 12m",
            "previous": (
                _spanish_amount(dividend['lastPayment']['amount'], currency) if dividend.get("lastPayment") else "—"
            ),
            "unit": f"{currency}/acción",
            "currency": currency,
            "explain": (
                "Desde la fecha ex-dividendo, comprar la acción ya no da derecho al próximo pago. "
                "El precio suele ajustarse aproximadamente por el importe del dividendo."
            ),
            "affects": [ticker],
            "kind": "dividend",
            "ticker": ticker,
            "assetName": name,
            "dataMode": "live",
        })
    return [event for event in events if event.get("date")]


def build_live_universe(
    provider: Any | None = None,
    *,
    include_statements: bool = True,
    include_news: bool = True,
    include_pro: bool = True,
    include_sec: bool = True,
    sec_provider: Any | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict:
    """Construye el universo completo con datos reales y respaldo por activo."""
    provider = provider or YahooProvider()
    log = progress or (lambda _message: None)
    specs = _all_specs()

    # EDGAR es opcional: si el mapa de tickers no se puede descargar, el
    # snapshot sigue adelante sin hechos SEC en lugar de reintentar por activo.
    if include_sec and sec_provider is None:
        sec_provider = sec_data.SecProvider()
    if sec_provider is not None:
        try:
            sec_provider.ticker_map()
        except Exception as exc:  # noqa: BLE001
            log(f"  SEC no disponible, se omite: {str(exc)[:160]}")
            sec_provider = None

    log("Descargando benchmark S&P 500…")
    benchmark_parsed = parse_chart(provider.fetch_chart("^GSPC"), {"ticker": "SPX", "type": "index", "currency": "USD"})
    benchmark = benchmark_parsed["history"]

    items: list[dict] = []
    failed: list[dict] = []
    for index, spec in enumerate(specs, start=1):
        ticker = spec["ticker"]
        symbol = YAHOO_SYMBOLS.get(ticker, ticker)
        log(f"[{index:02d}/{len(specs)}] {ticker} ({symbol})")
        try:
            parsed = parse_chart(provider.fetch_chart(symbol), spec)
            info: dict = {}
            statements: dict = {}
            if spec.get("type") in {"stock", "etf", "crypto"}:
                try:
                    info = provider.fetch_info(symbol)
                except Exception:  # noqa: BLE001
                    info = {}
            fundamentals = None
            financials: list[dict] = []
            if spec.get("type") == "stock":
                if include_statements:
                    try:
                        statements = provider.fetch_statements(symbol)
                    except Exception:  # noqa: BLE001
                        statements = {}
                fundamentals, financials = build_fundamentals(spec, info, statements, parsed["quote"])
            live_spec = _live_spec(spec, parsed, info, fundamentals)
            risk = risk_profile_live(parsed["history"], benchmark)
            pro_profile: dict = {}
            if include_pro and spec.get("type") == "stock":
                price = _positive(parsed["quote"].get("price")) or 0.0
                pro_profile = build_pro_profile(
                    provider, symbol, price, info, fundamentals=fundamentals
                )
            news_items = []
            if include_news and spec.get("type") == "stock":
                news_items = _relevant_news(provider.fetch_news(symbol, count=6), spec, symbol, 4)
            sec_facts = None
            if sec_provider is not None and spec.get("type") == "stock":
                try:
                    sec_facts = sec_provider.fetch_filings(ticker)
                except Exception:  # noqa: BLE001 - la ficha no depende de EDGAR
                    sec_facts = None
            items.append({
                "spec": live_spec,
                "source_spec": spec,
                "symbol": symbol,
                "parsed": parsed,
                "info": info,
                "statements": statements,
                "fundamentals": fundamentals,
                "financials": financials,
                "risk": risk,
                "news": news_items,
                "pro": pro_profile,
                "sec": sec_facts,
                "dataMode": "live",
            })
        except Exception as exc:  # noqa: BLE001
            message = str(exc)[:240]
            log(f"  fallback demo: {message}")
            failed.append({"ticker": ticker, "symbol": symbol, "error": message})
            summary, detail = _demo_fallback(ticker, message)
            items.append({
                "spec": dict(spec),
                "source_spec": spec,
                "symbol": symbol,
                "parsed": None,
                "info": {},
                "statements": {},
                "fundamentals": None,
                "financials": [],
                "risk": None,
                "news": [],
                "pro": {},
                "sec": None,
                "dataMode": "demo",
                "fallback_summary": summary,
                "fallback_detail": detail,
            })

    # Medianas sectoriales y percentiles con los fundamentales reales.
    stocks = [item for item in items if item["source_spec"].get("type") == "stock" and item.get("fundamentals")]
    metric_keys = [
        "pe", "forward_pe", "peg", "pb", "ps", "ev_ebitda", "fcf_yield", "earnings_yield",
        "roe", "roa", "roic", "gross_margin", "operating_margin", "net_margin",
        "debt_equity", "net_debt_ebitda", "current_ratio", "quick_ratio", "interest_coverage",
        "revenue_growth", "eps_growth", "forward_eps_growth", "dividend_yield", "payout", "dividend_coverage",
    ]
    sector_values: dict[str, dict[str, list[float]]] = {}
    for item in stocks:
        sector = item["source_spec"].get("sector") or "Sin sector"
        bucket = sector_values.setdefault(sector, {key: [] for key in metric_keys})
        for key in metric_keys:
            value = item["fundamentals"].get(key)
            if value is not None:
                bucket[key].append(value)
    sector_medians = {
        sector: {key: (statistics.median(values) if values else None) for key, values in bucket.items()}
        for sector, bucket in sector_values.items()
    }

    stock_summaries: list[dict] = []
    stock_details: dict[str, dict] = {}
    corporate_calendar: list[dict] = []
    for item in items:
        if item["source_spec"].get("type") != "stock":
            continue
        if item.get("dataMode") == "demo":
            stock_summaries.append(item["fallback_summary"])
            stock_details[item["source_spec"]["ticker"]] = item["fallback_detail"]
            continue
        spec = item["spec"]
        fundamentals = item["fundamentals"]
        risk = item["risk"]
        sector = spec.get("sector") or "Sin sector"
        medians = sector_medians.get(sector, {})
        health = health_score({**fundamentals, "beta": risk.get("beta") or spec.get("beta_input") or 1.0}, bool(spec.get("is_bank")))
        fair = _fair_value(spec, fundamentals, medians)
        summary = demo_data._summary_from_stock(spec, fundamentals, risk, item["parsed"]["history"], health, fair)
        summary["change"] = item["parsed"]["quote"]["change"]
        summary["changePct"] = item["parsed"]["quote"]["changePct"]
        if not _positive((item["info"] or {}).get("targetMeanPrice")):
            summary["analystTarget"] = None
            summary["analystUpside"] = None
        pro_profile = item.get("pro") or {}
        if pro_profile:
            summary.update({
                key: value
                for key, value in _pro_summary_fields(pro_profile).items()
                if value is not None
            })
        notes = _asset_notes(spec, item["symbol"])
        _attach_provenance(summary, item["symbol"], item["parsed"]["quote"], notes)
        item["health"] = health
        item["fair"] = fair
        item["summary"] = summary
        stock_summaries.append(summary)

    for item in items:
        if item["source_spec"].get("type") != "stock" or item.get("dataMode") == "demo":
            continue
        spec = item["spec"]
        fundamentals = item["fundamentals"]
        risk = item["risk"]
        sector = spec.get("sector") or "Sin sector"
        medians = sector_medians.get(sector, {})
        percentiles = {}
        for key in metric_keys:
            better = "low" if key in {"pe", "forward_pe", "peg", "pb", "ps", "ev_ebitda", "debt_equity", "net_debt_ebitda", "payout"} else "high"
            values = [other["fundamentals"].get(key) for other in stocks if (other["source_spec"].get("sector") or "Sin sector") == sector]
            percentiles[key] = _percentile(fundamentals.get(key), values, better == "high")
        peers = [
            summary for summary in stock_summaries
            if summary["ticker"] in (spec.get("peers") or []) and summary["ticker"] != spec["ticker"]
        ][:3]
        summary = item["summary"]
        detail = demo_data._stock_detail(
            spec, summary, fundamentals, risk, item["parsed"]["history"],
            item["health"], item["fair"], medians, percentiles, peers,
        )
        detail["financials"] = item["financials"]
        detail["quote"] = _detail_quote(item["parsed"]["quote"], summary, fundamentals, spec)
        detail["news"] = item["news"]
        if item.get("sec"):
            detail["sec"] = item["sec"]
        pro_profile = item.get("pro") or {}
        if pro_profile:
            for section in ("analyst", "dividendProfile", "ownership", "earnings"):
                if pro_profile.get(section):
                    detail[section] = pro_profile[section]
            detail["pro"] = {
                "sections": pro_profile.get("sections", []),
                "errors": pro_profile.get("errors", []),
                "note": (
                    "Consenso, dividendos, propiedad y resultados recogidos de Yahoo Finance. "
                    "Son datos gratuitos y orientativos, no asesoramiento ni una recomendación de Meridiano."
                ),
            }
            corporate_calendar.extend(_pro_calendar_events(spec, pro_profile))
        _attach_provenance(detail, item["symbol"], item["parsed"]["quote"], _asset_notes(spec, item["symbol"]))
        stock_details[spec["ticker"]] = detail

    other_summaries: list[dict] = []
    other_details: dict[str, dict] = {}
    for item in items:
        if item["source_spec"].get("type") == "stock":
            continue
        if item.get("dataMode") == "demo":
            other_summaries.append(item["fallback_summary"])
            other_details[item["source_spec"]["ticker"]] = item["fallback_detail"]
            continue
        spec = item["spec"]
        risk = item["risk"]
        summary = demo_data._other_summary(spec, risk, item["parsed"]["history"])
        summary["change"] = item["parsed"]["quote"]["change"]
        summary["changePct"] = item["parsed"]["quote"]["changePct"]
        summary["changePp"] = item["parsed"]["quote"]["changePp"]
        notes = _asset_notes(spec, item["symbol"])
        _attach_provenance(summary, item["symbol"], item["parsed"]["quote"], notes)
        detail = demo_data._other_detail(spec, summary, risk, item["parsed"]["history"])
        detail["quote"] = _detail_quote(item["parsed"]["quote"], summary, None, spec)
        detail["news"] = item["news"]
        _attach_provenance(detail, item["symbol"], item["parsed"]["quote"], notes)
        other_summaries.append(summary)
        other_details[spec["ticker"]] = detail

    all_summaries = stock_summaries + other_summaries
    all_details = {**stock_details, **other_details}

    # Sectores y amplitud.
    sector_perf: dict[str, list[float]] = {}
    for stock in stock_summaries:
        sector_perf.setdefault(stock.get("sector") or "Sin sector", []).append(stock.get("changePct") or 0.0)
    sectors = [
        {"name": name, "changePct": sum(values) / len(values), "count": len(values)}
        for name, values in sector_perf.items()
    ]
    sectors.sort(key=lambda item: item["changePct"], reverse=True)
    advancers = sum(1 for stock in stock_summaries if (stock.get("changePct") or 0) > 0)
    decliners = sum(1 for stock in stock_summaries if (stock.get("changePct") or 0) < 0)
    unchanged = len(stock_summaries) - advancers - decliners

    screens = []
    for screen in editorial.SCREENS:
        matches = demo_data._apply_filters(stock_summaries, screen["filters"])
        matches = sorted(matches, key=lambda item: item.get("score") or 0, reverse=True)[:4]
        screens.append({**screen, "tickers": [item["ticker"] for item in matches], "results": matches})

    top_gainers = sorted(stock_summaries, key=lambda item: item.get("changePct") or 0, reverse=True)[:5]
    top_losers = sorted(stock_summaries, key=lambda item: item.get("changePct") or 0)[:5]

    general_news = []
    if include_news:
        try:
            general_news = provider.fetch_general_news(8)
        except Exception:  # noqa: BLE001
            general_news = []

    live_count = sum(1 for item in items if item.get("dataMode") == "live")
    data_mode = "live" if live_count == len(items) else ("mixed" if live_count else "demo")
    corporate_calendar.sort(key=lambda event: (event.get("date") or "", event.get("ticker") or ""))
    deduped_calendar: list[dict] = []
    seen_events: set[tuple[str, str, str]] = set()
    for event in corporate_calendar:
        key = (event.get("date") or "", event.get("ticker") or "", event.get("kind") or "")
        if key in seen_events:
            continue
        seen_events.add(key)
        deduped_calendar.append(event)
    corporate_calendar = deduped_calendar
    pro_sections = sum(len(item.get("pro", {}).get("sections", [])) for item in items)
    pro_errors = sum(len(item.get("pro", {}).get("errors", [])) for item in items)
    sec_companies = sum(1 for item in items if item.get("sec"))
    sec_filings = sum(len((item.get("sec") or {}).get("filings", [])) for item in items)
    quote_times = [
        item["parsed"]["quote"]["asOf"]
        for item in items
        if item.get("parsed") and item["parsed"].get("quote", {}).get("asOf")
    ]
    meta = {
        "asOf": _iso_now(),
        "quoteAsOf": max(quote_times) if quote_times else None,
        "demo": data_mode == "demo",
        "dataMode": data_mode,
        "provider": SOURCE_NAME if live_count else "Datos simulados de Meridiano",
        "providerUrl": SOURCE_URL,
        "universeSize": len(all_summaries),
        "currency": "USD",
        "marketStatus": demo_data.market_status(),
        "delay": SOURCE_DELAY if live_count else "Datos simulados.",
        "disclaimer": SOURCE_DISCLAIMER if live_count else demo_data.get_bootstrap()["meta"]["disclaimer"],
        "license": SOURCE_LICENSE if live_count else "Datos simulados con fines educativos.",
        "coverage": {
            "requested": len(items),
            "live": live_count,
            "fallback": len(failed),
        },
        "pro": {
            "enabled": include_pro,
            "sections": pro_sections,
            "errors": pro_errors,
            "calendarEvents": len(corporate_calendar),
        },
        "sec": {
            "enabled": include_sec,
            "companies": sec_companies,
            "filings": sec_filings,
        },
        "failed": failed,
        "version": "1.2.0",
    }

    return {
        "summaries": all_summaries,
        "details": all_details,
        "stocks": stock_summaries,
        "sectors": sectors,
        "breadth": {"advancers": advancers, "decliners": decliners, "unchanged": unchanged},
        "screens": screens,
        "topGainers": top_gainers,
        "topLosers": top_losers,
        "news": general_news,
        "calendarEvents": corporate_calendar,
        "meta": meta,
        "manifest": {
            "schemaVersion": 2,
            "generatedAt": meta["asOf"],
            "provider": meta["provider"],
            "providerUrl": SOURCE_URL,
            "dataMode": data_mode,
            "delay": meta["delay"],
            "license": meta["license"],
            "disclaimer": meta["disclaimer"],
            "count": len(all_summaries),
            "tickers": [item["ticker"] for item in all_summaries],
            "failed": failed,
            "coverage": meta["coverage"],
            "pro": meta["pro"],
            "sec": meta["sec"],
            "calendarEvents": len(corporate_calendar),
            "symbols": {spec["ticker"]: YAHOO_SYMBOLS.get(spec["ticker"], spec["ticker"]) for spec in specs},
            "notes": [f"{ticker}: {note}" for ticker, note in SYMBOL_NOTES.items()],
        },
    }


def _fair_value(spec: dict, fundamentals: dict, medians: dict) -> dict:
    from .metrics import fair_value

    return fair_value(
        price=spec.get("price") or 0.0,
        eps=fundamentals.get("eps"),
        fcf_per_share=safe_div(fundamentals.get("fcf"), spec.get("shares")),
        dividend_per_share=fundamentals.get("dps"),
        growth=fundamentals.get("revenue_growth") or 0.0,
        sector_pe=medians.get("pe"),
    )


def _percentile(value: float | None, values: Iterable[float | None], higher_is_better: bool) -> int | None:
    from .metrics import percentile_rank

    return percentile_rank(value, values, higher_is_better)


def _asset_notes(spec: dict, symbol: str) -> list[str]:
    notes = []
    if spec["ticker"] in SYMBOL_NOTES:
        notes.append(SYMBOL_NOTES[spec["ticker"]])
    if spec.get("type") == "etf":
        notes.append("El precio y el patrimonio vienen de Yahoo Finance; el TER, la composición y el benchmark son datos de referencia editorial.")
    elif spec.get("type") == "bond":
        notes.append("El rendimiento viene de Yahoo Finance; duración, vencimiento y calificación son datos de referencia editorial.")
    elif spec.get("type") == "crypto":
        notes.append("El precio y la capitalización vienen de Yahoo Finance; la oferta circulante es un dato de referencia editorial.")
    elif spec.get("type") == "stock":
        notes.append("Los estados financieros se muestran en millones de la divisa y corresponden al último ejercicio reportado.")
    if symbol != spec["ticker"]:
        notes.append(f"Símbolo Yahoo utilizado: {symbol}.")
    return notes


def _detail_quote(quote: dict, summary: dict, fundamentals: dict | None, spec: dict) -> dict:
    is_yield = spec.get("type") == "bond"
    market_cap = None
    if fundamentals:
        market_cap = fundamentals.get("market_cap")
    else:
        market_cap = summary.get("marketCap")
    return {
        **quote,
        "high52": summary.get("high52"),
        "low52": summary.get("low52"),
        "marketCap": market_cap,
        "currency": summary.get("currency") or quote.get("currency"),
        "asOf": quote.get("asOf"),
        "marketStatus": demo_data.market_status(),
        "isYield": is_yield,
        "source": SOURCE_NAME,
        "delay": SOURCE_DELAY,
    }


# ---------------------------------------------------------------------------
# Activo on-demand
# ---------------------------------------------------------------------------

def build_live_asset(
    ticker: str,
    provider: Any | None = None,
    *,
    include_statements: bool = True,
    include_news: bool = True,
    include_pro: bool = True,
) -> dict | None:
    """Construye una ficha real para un ticker, dentro o fuera del universo."""
    provider = provider or YahooProvider()
    key = ticker.upper().strip()
    specs = _specs_by_ticker()
    spec = specs.get(key)
    symbol = YAHOO_SYMBOLS.get(key, key)
    info: dict = {}
    if spec is None:
        try:
            info = provider.fetch_info(symbol)
        except Exception as exc:  # noqa: BLE001
            raise LiveDataError(f"No se encontró el activo {key} en Yahoo Finance.") from exc
        if not info:
            raise LiveDataError(f"No se encontró el activo {key} en Yahoo Finance.")
        spec = _generic_spec(key, info)
    parsed = parse_chart(provider.fetch_chart(symbol), spec)
    if spec.get("type") in {"stock", "etf", "crypto"} and not info:
        try:
            info = provider.fetch_info(symbol)
        except Exception:  # noqa: BLE001
            info = {}
    statements = {}
    fundamentals = None
    financials: list[dict] = []
    if spec.get("type") == "stock":
        if include_statements:
            try:
                statements = provider.fetch_statements(symbol)
            except Exception:  # noqa: BLE001
                statements = {}
        fundamentals, financials = build_fundamentals(spec, info, statements, parsed["quote"])
    live_spec = _live_spec(spec, parsed, info, fundamentals)
    risk = risk_profile_live(parsed["history"], None)
    news_items = _relevant_news(provider.fetch_news(symbol, count=6), spec, symbol, 4) if include_news else []
    pro_profile: dict = {}
    if include_pro and spec.get("type") == "stock":
        price = _positive(parsed["quote"].get("price")) or 0.0
        pro_profile = build_pro_profile(provider, symbol, price, info, fundamentals=fundamentals)
    notes = _asset_notes(live_spec, symbol)
    if spec.get("type") == "stock" and fundamentals:
        health = health_score({**fundamentals, "beta": risk.get("beta") or live_spec.get("beta_input") or 1.0}, bool(spec.get("is_bank")))
        fair = _fair_value(live_spec, fundamentals, {})
        summary = demo_data._summary_from_stock(live_spec, fundamentals, risk, parsed["history"], health, fair)
        summary["change"] = parsed["quote"]["change"]
        summary["changePct"] = parsed["quote"]["changePct"]
        if not _positive(info.get("targetMeanPrice")):
            summary["analystTarget"] = None
            summary["analystUpside"] = None
        if pro_profile:
            summary.update({
                key: value
                for key, value in _pro_summary_fields(pro_profile).items()
                if value is not None
            })
        _attach_provenance(summary, symbol, parsed["quote"], notes)
        detail = demo_data._stock_detail(
            live_spec, summary, fundamentals, risk, parsed["history"], health, fair, {}, {}, [],
        )
        detail["financials"] = financials
        detail["quote"] = _detail_quote(parsed["quote"], summary, fundamentals, live_spec)
        detail["news"] = news_items
        if pro_profile:
            for section in ("analyst", "dividendProfile", "ownership", "earnings"):
                if pro_profile.get(section):
                    detail[section] = pro_profile[section]
            detail["pro"] = {
                "sections": pro_profile.get("sections", []),
                "errors": pro_profile.get("errors", []),
                "note": (
                    "Consenso, dividendos, propiedad y resultados recogidos de Yahoo Finance. "
                    "Son datos gratuitos y orientativos, no asesoramiento ni una recomendación de Meridiano."
                ),
            }
        _attach_provenance(detail, symbol, parsed["quote"], notes)
        return detail
    summary = demo_data._other_summary(live_spec, risk, parsed["history"])
    summary["change"] = parsed["quote"]["change"]
    summary["changePct"] = parsed["quote"]["changePct"]
    summary["changePp"] = parsed["quote"]["changePp"]
    _attach_provenance(summary, symbol, parsed["quote"], notes)
    detail = demo_data._other_detail(live_spec, summary, risk, parsed["history"])
    detail["quote"] = _detail_quote(parsed["quote"], summary, None, live_spec)
    detail["news"] = news_items
    _attach_provenance(detail, symbol, parsed["quote"], notes)
    return detail


def _generic_spec(ticker: str, info: dict) -> dict:
    quote_type = str(info.get("quoteType") or "EQUITY").upper()
    type_map = {
        "EQUITY": "stock", "ETF": "etf", "CRYPTOCURRENCY": "crypto",
        "CURRENCY": "currency", "INDEX": "index", "FUTURE": "commodity",
    }
    asset_type = type_map.get(quote_type, "stock")
    sector = info.get("sector") or ""
    industry = info.get("industry") or ""
    is_bank = bool(
        "bank" in industry.lower()
        or "banca" in industry.lower()
        or (sector in {"Financial Services", "Finanzas"} and "bank" in industry.lower())
    )
    return {
        "ticker": ticker,
        "name": info.get("longName") or info.get("shortName") or ticker,
        "exchange": info.get("fullExchangeName") or info.get("exchange") or "",
        "currency": info.get("currency") or "USD",
        "country": info.get("country") or "",
        "sector": sector or "Sin sector",
        "industry": industry or sector or "",
        "price": _positive(info.get("regularMarketPrice")) or _positive(info.get("currentPrice")) or 0.0,
        "change_pct": 0.0,
        "shares": _info_scaled(info, "sharesOutstanding", 1_000_000) or 0.0,
        "revenue": _info_scaled(info, "totalRevenue", 1_000_000) or 0.0,
        "gross_margin": _info_number(info, "grossMargins") or 0.0,
        "op_margin": _info_number(info, "operatingMargins") or 0.0,
        "net_margin": _info_number(info, "profitMargins") or 0.0,
        "roe": _info_number(info, "returnOnEquity") or 0.0,
        "debt_equity": (_info_number(info, "debtToEquity") or 0.0) / 100,
        "current_ratio": _info_number(info, "currentRatio"),
        "asset_turnover": 1.0,
        "fcf_conversion": 1.0,
        "payout": _info_number(info, "payoutRatio") or 0.0,
        "revenue_growth": _info_number(info, "revenueGrowth") or 0.0,
        "eps_growth": _info_number(info, "earningsGrowth") or 0.0,
        "forward_eps_growth": 0.0,
        "beta_input": _info_number(info, "beta") or 1.0,
        "target": _positive(info.get("targetMeanPrice")) or _positive(info.get("regularMarketPrice")) or 0.0,
        "volume": _finite(info.get("regularMarketVolume")),
        "avg_volume": _finite(info.get("averageVolume")),
        "employees": _finite(info.get("fullTimeEmployees")),
        "founded": None,
        "ceo": "",
        "description": _strip_html(info.get("longBusinessSummary") or info.get("description") or ""),
        "moat": "",
        "risks": "",
        "peers": [],
        "cagr": 0.08,
        "vol": 0.25,
        "is_bank": is_bank,
        "current_asset_pct": 0.35,
        "inventory_pct": 0.18,
        "interest_rate": 0.045,
        "cash_ratio": 0.55,
        "website": info.get("website") or "",
        "type": asset_type,
    }


# ---------------------------------------------------------------------------
# Snapshot en disco
# ---------------------------------------------------------------------------

def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temporary.replace(path)


def _bootstrap_from_universe(universe_data: dict) -> dict:
    summaries = universe_data["summaries"]
    meta = dict(universe_data["meta"])
    return {
        "meta": meta,
        "market": {
            "indices": [item for item in summaries if item["type"] == "index"],
            "stocks": [item for item in summaries if item["type"] == "stock"],
            "etfs": [item for item in summaries if item["type"] == "etf"],
            "crypto": [item for item in summaries if item["type"] == "crypto"],
            "currencies": [item for item in summaries if item["type"] == "currency"],
            "commodities": [item for item in summaries if item["type"] == "commodity"],
            "bonds": [item for item in summaries if item["type"] == "bond"],
        },
        "sectors": universe_data["sectors"],
        "breadth": universe_data["breadth"],
        "screens": universe_data["screens"],
        "topGainers": universe_data["topGainers"],
        "topLosers": universe_data["topLosers"],
        "news": universe_data["news"][:6] if universe_data["news"] else editorial.NEWS[:6],
        "calendar": editorial.CALENDAR[:8],
        "calendarEvents": universe_data.get("calendarEvents", []),
        "principles": editorial.PRINCIPLES,
        "proMap": editorial.PRO_MAP,
        "glossaryCategories": demo_data.glossary.CATEGORIES,
        "guides": [
            {key: guide[key] for key in ("slug", "title", "subtitle", "category", "read_time")}
            for guide in editorial.GUIDES
        ],
    }


def refresh_snapshot(
    output_dir: str | Path,
    *,
    provider: Any | None = None,
    include_statements: bool = True,
    include_news: bool = True,
    include_pro: bool = True,
    include_sec: bool = True,
    sec_provider: Any | None = None,
    progress: Callable[[str], None] | None = None,
) -> dict:
    """Genera el snapshot live que consume la API y el frontend estático."""
    output = Path(output_dir)
    universe_data = build_live_universe(
        provider,
        include_statements=include_statements,
        include_news=include_news,
        include_pro=include_pro,
        include_sec=include_sec,
        sec_provider=sec_provider,
        progress=progress,
    )
    bootstrap = _bootstrap_from_universe(universe_data)
    calendar_events = sorted(
        [*editorial.CALENDAR, *universe_data.get("calendarEvents", [])],
        key=lambda event: (event.get("date") or "", event.get("time") or ""),
    )
    _write_json(output / "bootstrap.json", bootstrap)
    _write_json(output / "news.json", universe_data["news"] or editorial.NEWS[:8])
    _write_json(output / "calendar.json", calendar_events)
    _write_json(output / "manifest.json", universe_data["manifest"])
    for ticker, detail in universe_data["details"].items():
        _write_json(output / "assets" / f"{ticker}.json", detail)
    return universe_data["manifest"]


# ---------------------------------------------------------------------------
# Store para la API
# ---------------------------------------------------------------------------

class LiveStore:
    """Lee el snapshot live y degrada a demo si no está disponible."""

    def __init__(self, directory: str | Path, mode: str | None = None):
        self.directory = Path(directory)
        self.mode = (mode or os.getenv("MERIDIAN_DATA_MODE", "auto")).lower()
        if self.mode not in {"auto", "live", "demo"}:
            self.mode = "auto"
        self._bootstrap: dict | None = None
        self._manifest: dict | None = None
        self._news: list[dict] | None = None
        self._assets: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._refreshing = False
        self._last_error: str | None = None
        self.load()

    def load(self) -> bool:
        if self.mode == "demo":
            self._bootstrap = None
            self._manifest = None
            return False
        try:
            manifest = json.loads((self.directory / "manifest.json").read_text(encoding="utf-8"))
            bootstrap = json.loads((self.directory / "bootstrap.json").read_text(encoding="utf-8"))
            if not bootstrap.get("market"):
                raise ValueError("bootstrap sin mercado")
            self._manifest = manifest
            self._bootstrap = bootstrap
            self._news = None
            self._assets = {}
            return True
        except Exception as exc:  # noqa: BLE001
            self._last_error = str(exc)[:240]
            self._bootstrap = None
            self._manifest = None
            return False

    @property
    def live_available(self) -> bool:
        return self._bootstrap is not None

    def bootstrap(self) -> dict:
        if self._bootstrap is not None:
            return self._bootstrap
        payload = demo_data.get_bootstrap()
        payload["meta"] = {
            **payload["meta"],
            "dataMode": "demo",
            "provider": "Datos simulados de Meridiano",
            "liveAvailable": False,
            "fallbackReason": self._last_error or "Snapshot live no disponible.",
        }
        return payload

    def news(self) -> list[dict]:
        if self._news is None:
            if self._bootstrap is not None:
                try:
                    self._news = json.loads((self.directory / "news.json").read_text(encoding="utf-8"))
                except Exception:  # noqa: BLE001
                    self._news = list(self._bootstrap.get("news") or [])
            else:
                self._news = editorial.NEWS
        return self._news

    def calendar(self) -> list[dict]:
        """Calendario editorial más resultados y dividendos reales del universo."""
        events = list(editorial.CALENDAR)
        if self._bootstrap is not None:
            events.extend(self._bootstrap.get("calendarEvents") or [])
        # Si existe el fichero del snapshot, es la fuente más completa.
        path = self.directory / "calendar.json"
        if self._bootstrap is not None and path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
        events.sort(key=lambda event: (event.get("date") or "", event.get("time") or ""))
        return events

    def asset(self, ticker: str) -> dict | None:
        key = ticker.upper()
        if self._bootstrap is None:
            return demo_data.get_asset(key)
        if key in self._assets:
            return self._assets[key]
        path = self.directory / "assets" / f"{key}.json"
        if path.exists():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                self._assets[key] = payload
                return payload
            except Exception:  # noqa: BLE001
                return None
        return None

    def screener(self, filters: dict | None = None, sort: str = "marketCapUsd", order: str = "desc", query: str = "", sector: str = "") -> dict:
        stocks = list((self.bootstrap().get("market") or {}).get("stocks") or [])
        if query:
            needle = query.lower().strip()
            stocks = [stock for stock in stocks if needle in stock["ticker"].lower() or needle in stock["name"].lower()]
        if sector:
            stocks = [stock for stock in stocks if stock.get("sector") == sector]
        stocks = demo_data._apply_filters(stocks, filters)
        reverse = order != "asc"
        if sort:
            present = [item for item in stocks if item.get(sort) is not None]
            missing = [item for item in stocks if item.get(sort) is None]
            present.sort(key=lambda item: item.get(sort), reverse=reverse)
            stocks = present + missing
        return {"count": len(stocks), "results": stocks, "filters": filters or {}}

    def search(self, query: str) -> dict:
        needle = query.strip().lower()
        if not needle:
            return {"query": query, "results": []}
        results = []
        for group in (self.bootstrap().get("market") or {}).values():
            for item in group or []:
                if needle in item["ticker"].lower() or needle in item["name"].lower():
                    results.append({
                        "ticker": item["ticker"], "name": item["name"], "type": item["type"],
                        "price": item["price"], "changePct": item["changePct"], "currency": item["currency"],
                        "dataMode": item.get("dataMode"),
                    })
        for entry in demo_data.get_glossary()["entries"]:
            if needle in entry["term"].lower() or needle in entry["short"].lower():
                results.append({"ticker": f"glosario:{entry['slug']}", "name": entry["term"], "type": "glossary"})
        return {"query": query, "results": results[:12]}

    def sources(self) -> dict:
        manifest = self._manifest or {}
        return {
            "dataMode": manifest.get("dataMode", "demo"),
            "provider": manifest.get("provider", "Datos simulados de Meridiano"),
            "providerUrl": manifest.get("providerUrl", ""),
            "generatedAt": manifest.get("generatedAt"),
            "delay": manifest.get("delay"),
            "license": manifest.get("license"),
            "disclaimer": manifest.get("disclaimer", demo_data.get_bootstrap()["meta"]["disclaimer"]),
            "count": manifest.get("count", len(self.bootstrap().get("market", {}).get("stocks", []))),
            "coverage": manifest.get("coverage", {}),
            "failed": manifest.get("failed", []),
            "notes": manifest.get("notes", []),
            "symbols": manifest.get("symbols", {}),
            "liveAvailable": self.live_available,
            "snapshotAgeSeconds": self._snapshot_age_seconds(),
        }

    def status(self) -> dict:
        bootstrap = self.bootstrap()
        meta = bootstrap.get("meta") or {}
        return {
            "status": "ok",
            "dataMode": meta.get("dataMode", "demo"),
            "demo": meta.get("dataMode", "demo") == "demo",
            "liveAvailable": self.live_available,
            "provider": meta.get("provider", "Datos simulados de Meridiano"),
            "generatedAt": (self._manifest or {}).get("generatedAt"),
            "snapshotAgeSeconds": self._snapshot_age_seconds(),
            "stale": (self._snapshot_age_seconds() or 0) > 3600,
            "assets": len((bootstrap.get("market") or {}).get("stocks", [])) + sum(
                len((bootstrap.get("market") or {}).get(key, []))
                for key in ("indices", "etfs", "crypto", "currencies", "commodities", "bonds")
            ),
            "coverage": (self._manifest or {}).get("coverage", {}),
            "failed": (self._manifest or {}).get("failed", []),
            "delay": meta.get("delay"),
            "disclaimer": meta.get("disclaimer"),
            "refreshing": self._refreshing,
            "lastError": self._last_error,
            "version": "1.2.0",
        }

    def _snapshot_age_seconds(self) -> int | None:
        generated = (self._manifest or {}).get("generatedAt")
        if not generated:
            return None
        try:
            moment = datetime.fromisoformat(generated)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            return max(0, int((_utc_now() - moment).total_seconds()))
        except ValueError:
            return None

    def refresh(self, provider: Any | None = None, *, include_statements: bool = True, include_news: bool = True, include_pro: bool = True, include_sec: bool = True) -> dict:
        with self._lock:
            if self._refreshing:
                return {"status": "busy", "message": "Ya hay una actualización en curso."}
            self._refreshing = True
            self._last_error = None
        try:
            manifest = refresh_snapshot(
                self.directory,
                provider=provider,
                include_statements=include_statements,
                include_news=include_news,
                include_pro=include_pro,
                include_sec=include_sec,
            )
            self.load()
            return {"status": "ok", "manifest": manifest}
        except Exception as exc:  # noqa: BLE001
            self._last_error = str(exc)[:240]
            return {"status": "error", "error": self._last_error}
        finally:
            with self._lock:
                self._refreshing = False
