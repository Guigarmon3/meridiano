"""Datos de nivel "Pro" a partir de Yahoo Finance.

Este módulo normaliza información que Yahoo publica gratis pero que no siempre
se muestra en una ficha básica: consenso de analistas, estimaciones, dividendos,
propiedad institucional, resultados y cadenas de opciones.

Todo es orientativo y no oficial. Las funciones son puras (reciben diccionarios
y listas, no objetos de pandas) para poder probarlas sin red ni yfinance.
"""

from __future__ import annotations

import math
import statistics
from datetime import date as date_cls
from datetime import datetime
from typing import Any, Iterable


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _num(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _round(value: float | None, decimals: int = 4) -> float | None:
    return round(value, decimals) if value is not None else None


def _date_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (date_cls, datetime)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    if hasattr(value, "date") and not isinstance(value, str):
        try:
            return value.date().isoformat()
        except Exception:  # noqa: BLE001
            pass
    text = str(value).strip()
    if not text:
        return None
    return text[:10] if len(text) >= 10 and text[4:5] == "-" else text[:10]


def _get(row: dict | None, *names: str) -> Any:
    """Busca una clave ignorando mayúsculas, espacios y guiones bajos."""
    if not row:
        return None
    normalised = {
        str(key).lower().replace(" ", "").replace("_", "").replace("-", ""): value
        for key, value in row.items()
    }
    for name in names:
        key = str(name).lower().replace(" ", "").replace("_", "").replace("-", "")
        if key in normalised:
            return normalised[key]
    return None


def _mean(values: Iterable[float | None]) -> float | None:
    clean = [value for value in values if value is not None]
    return sum(clean) / len(clean) if clean else None


def _first_date(value: Any) -> str | None:
    if isinstance(value, (list, tuple)):
        return _date_str(value[0]) if value else None
    return _date_str(value)


# ---------------------------------------------------------------------------
# Analistas
# ---------------------------------------------------------------------------

RATING_LABELS = {
    "strongbuy": "Compra fuerte",
    "buy": "Comprar",
    "hold": "Mantener",
    "underperform": "Vender",
    "sell": "Vender",
    "strongsell": "Venta fuerte",
}

PERIOD_LABELS = {
    "0q": "Trimestre actual",
    "+1q": "Próximo trimestre",
    "0y": "Año actual",
    "+1y": "Próximo año",
    "LTG": "Largo plazo",
}

ACTION_LABELS = {
    "up": "Sube",
    "down": "Baja",
    "main": "Mantiene",
    "init": "Inicia",
    "reit": "Reitera",
}


def _rating_label(key: str | None, mean: float | None) -> str:
    if key:
        clean = str(key).lower().replace("_", "").replace(" ", "")
        if clean in RATING_LABELS:
            return RATING_LABELS[clean]
    if mean is None:
        return "Sin consenso"
    if mean <= 1.5:
        return "Compra fuerte"
    if mean <= 2.5:
        return "Comprar"
    if mean <= 3.5:
        return "Mantener"
    if mean <= 4.5:
        return "Vender"
    return "Venta fuerte"


def _recommendation_rows(rows: Iterable[dict] | None) -> list[dict]:
    result = []
    for row in rows or []:
        result.append({
            "period": str(_get(row, "period") or ""),
            "strongBuy": int(_num(_get(row, "strongBuy")) or 0),
            "buy": int(_num(_get(row, "buy")) or 0),
            "hold": int(_num(_get(row, "hold")) or 0),
            "sell": int(_num(_get(row, "sell")) or 0),
            "strongSell": int(_num(_get(row, "strongSell")) or 0),
        })
    return result[:4]


def _estimate_rows(rows: Iterable[dict] | None, *, millions: bool = False) -> list[dict]:
    result = []
    for row in rows or []:
        period = str(_get(row, "period") or "")
        scale = 1_000_000 if millions else 1
        result.append({
            "period": period,
            "label": PERIOD_LABELS.get(period, period or "—"),
            "avg": _round((_num(_get(row, "avg")) or 0) / scale if _num(_get(row, "avg")) is not None else None, 4),
            "low": _round((_num(_get(row, "low")) or 0) / scale if _num(_get(row, "low")) is not None else None, 4),
            "high": _round((_num(_get(row, "high")) or 0) / scale if _num(_get(row, "high")) is not None else None, 4),
            "growth": _round(_num(_get(row, "growth")), 4),
            "currency": str(_get(row, "currency") or "USD"),
        })
    return result


def _growth_rows(rows: Iterable[dict] | None) -> list[dict]:
    result = []
    for row in rows or []:
        period = str(_get(row, "period") or "")
        result.append({
            "period": period,
            "label": PERIOD_LABELS.get(period, period or "—"),
            "stock": _round(_num(_get(row, "stockTrend")), 4),
            "index": _round(_num(_get(row, "indexTrend")), 4),
        })
    return result


def _upgrade_rows(rows: Iterable[dict] | None) -> list[dict]:
    result = []
    for row in rows or []:
        action = str(_get(row, "Action") or "").lower()
        date = _date_str(_get(row, "date", "index", "level_0"))
        result.append({
            "date": date,
            "firm": str(_get(row, "Firm") or ""),
            "from": str(_get(row, "FromGrade") or ""),
            "to": str(_get(row, "ToGrade") or ""),
            "action": action,
            "actionLabel": ACTION_LABELS.get(action, "Cambia"),
            "target": _round(_num(_get(row, "currentPriceTarget")), 2),
            "priorTarget": _round(_num(_get(row, "priorPriceTarget")), 2),
            "targetAction": str(_get(row, "priceTargetAction") or ""),
        })
    result = [row for row in result if row["date"] or row["firm"]]
    result.sort(key=lambda row: row["date"] or "", reverse=True)
    return result[:8]


def normalise_analyst(raw: dict | None, info: dict | None, price: float) -> dict | None:
    """Consenso, objetivos, estimaciones y cambios de rating."""
    raw = raw or {}
    info = info or {}
    targets = raw.get("targets") or {}
    mean = _num(_get(targets, "mean")) or _num(info.get("targetMeanPrice"))
    median = _num(_get(targets, "median")) or _num(info.get("targetMedianPrice"))
    high = _num(_get(targets, "high")) or _num(info.get("targetHighPrice"))
    low = _num(_get(targets, "low")) or _num(info.get("targetLowPrice"))
    current = _num(_get(targets, "current")) or price
    count = int(_num(info.get("numberOfAnalystOpinions")) or 0) or None
    recommendation_mean = _num(info.get("recommendationMean"))
    rating_key = str(info.get("recommendationKey") or "").strip().lower()
    distribution = _recommendation_rows(raw.get("recommendations"))
    if count is None and distribution:
        first = distribution[0]
        count = sum(first[key] for key in ("strongBuy", "buy", "hold", "sell", "strongSell")) or None

    if not any([
        mean is not None,
        median is not None,
        high is not None,
        low is not None,
        bool(rating_key),
        bool(distribution),
        recommendation_mean is not None,
    ]):
        return None

    upside = (mean / price - 1) if mean is not None and price > 0 else None
    return {
        "targets": {
            "current": _round(current, 4),
            "mean": _round(mean, 4),
            "median": _round(median, 4),
            "high": _round(high, 4),
            "low": _round(low, 4),
            "upside": _round(upside, 4),
            "analysts": count,
        },
        "rating": {
            "key": rating_key or None,
            "mean": _round(recommendation_mean, 2),
            "label": _rating_label(rating_key, recommendation_mean),
            "count": count,
            "distribution": distribution,
        },
        "epsEstimates": _estimate_rows(raw.get("earningsEstimate")),
        "revenueEstimates": _estimate_rows(raw.get("revenueEstimate"), millions=True),
        "growthEstimates": _growth_rows(raw.get("growthEstimates")),
        "upgrades": _upgrade_rows(raw.get("upgrades")),
        "note": (
            "Consenso publicado por terceros y recogido por Yahoo Finance. "
            "No es una recomendación de Meridiano ni una promesa de rentabilidad."
        ),
    }


# ---------------------------------------------------------------------------
# Dividendos
# ---------------------------------------------------------------------------

def _annual_totals(payments: list[dict]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for payment in payments:
        year = payment["date"][:4]
        totals[year] = totals.get(year, 0.0) + payment["amount"]
    return totals


def _ttm(payments: list[dict], last_date: str, years_back: int = 0) -> float | None:
    try:
        end = date_cls.fromisoformat(last_date)
    except ValueError:
        return None
    end = end.replace(year=end.year - years_back)
    start = date_cls.fromordinal(end.toordinal() - 364)
    total = [
        payment["amount"]
        for payment in payments
        if start <= date_cls.fromisoformat(payment["date"]) <= end
    ]
    return round(sum(total), 4) if total else None


def _payment_frequency(payments: list[dict]) -> int | None:
    """Infiere pagos al año a partir de la mediana de días entre pagos."""
    dates = [date_cls.fromisoformat(payment["date"]) for payment in payments[-9:]]
    gaps = [
        (dates[index] - dates[index - 1]).days
        for index in range(1, len(dates))
        if (dates[index] - dates[index - 1]).days > 0
    ]
    if not gaps:
        return None
    gap = statistics.median(gaps)
    if 20 <= gap <= 45:
        return 12
    if 70 <= gap <= 110:
        return 4
    if 150 <= gap <= 210:
        return 2
    if 300 <= gap <= 430:
        return 1
    return max(1, min(12, round(365 / gap)))


def _trailing_total(payments: list[dict], count: int | None, fallback_date: str) -> float | None:
    if count and len(payments) >= count:
        return round(sum(payment["amount"] for payment in payments[-count:]), 4)
    return _ttm(payments, fallback_date)


def normalise_dividends(raw: dict | None, price: float, payout: float | None = None) -> dict:
    """Historial, crecimiento, racha y próximos pagos."""
    raw = raw or {}
    payments: list[dict] = []
    for item in raw.get("payments") or []:
        if isinstance(item, dict):
            day = _date_str(_get(item, "date"))
            amount = _num(_get(item, "amount", "dividend"))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            day = _date_str(item[0])
            amount = _num(item[1])
        else:
            continue
        if day and amount is not None and amount > 0:
            payments.append({"date": day, "amount": round(amount, 6)})
    payments.sort(key=lambda item: item["date"])
    # Elimina duplicados por fecha.
    unique: list[dict] = []
    for payment in payments:
        if not unique or unique[-1]["date"] != payment["date"]:
            unique.append(payment)
    payments = unique

    calendar = raw.get("calendar") or {}
    raw_next_ex = _first_date(_get(calendar, "Ex-Dividend Date", "exDividendDate"))
    next_pay = _first_date(_get(calendar, "Dividend Date", "dividendDate"))
    earnings_date = _first_date(_get(calendar, "Earnings Date", "earningsDate"))
    today = date_cls.today().isoformat()
    next_ex = raw_next_ex if raw_next_ex and raw_next_ex >= today else None
    last_ex = raw_next_ex if raw_next_ex and raw_next_ex < today else None

    if not payments:
        return {
            "hasDividend": False,
            "ttm": 0.0,
            "yield": 0.0,
            "growth5y": None,
            "streak": 0,
            "frequency": None,
            "payout": _round(payout, 4),
            "history": [],
            "payments": [],
            "next": {"exDate": next_ex, "lastExDate": last_ex, "payDate": next_pay, "earningsDate": earnings_date},
            "note": "Yahoo no registra dividendos para este activo. Puede que no reparta o que el dato no esté disponible.",
        }

    last_date = payments[-1]["date"]
    annual = _annual_totals(payments)
    years = sorted(annual)
    frequency = _payment_frequency(payments)
    ttm = _trailing_total(payments, frequency, last_date)
    if frequency and len(payments) >= frequency * 6:
        prior_ttm = round(sum(payment["amount"] for payment in payments[-6 * frequency:-5 * frequency]), 4)
    else:
        prior_ttm = _ttm(payments, last_date, years_back=5)

    growth = None
    if ttm is not None and prior_ttm and prior_ttm > 0:
        growth = (ttm / prior_ttm) ** (1 / 5) - 1
    elif len(years) >= 6:
        latest, base = annual[years[-1]], annual[years[-6]]
        if base > 0:
            growth = (latest / base) ** (1 / 5) - 1

    complete_year = date_cls.today().year - 1
    streak = 0
    cursor = complete_year
    while str(cursor) in annual and annual[str(cursor)] > 0:
        streak += 1
        cursor -= 1

    frequency_label = {
        12: "Mensual", 4: "Trimestral", 2: "Semestral", 1: "Anual",
    }.get(frequency, f"{frequency} pagos al año" if frequency else "—")

    return {
        "hasDividend": True,
        "ttm": _round(ttm, 4),
        "yield": _round(ttm / price, 4) if ttm is not None and price > 0 else None,
        "growth5y": _round(growth, 4),
        "streak": streak,
        "frequency": frequency,
        "frequencyLabel": frequency_label,
        "payout": _round(payout, 4),
        "lastPayment": payments[-1],
        "history": [
            {"year": year, "amount": round(annual[year], 4)}
            for year in years[-12:]
        ],
        "payments": payments[-16:],
        "next": {"exDate": next_ex, "lastExDate": last_ex, "payDate": next_pay, "earningsDate": earnings_date},
        "note": (
            "Dividendos por acción según Yahoo Finance. El rendimiento se calcula con "
            "los últimos doce meses de pagos, no con una promesa futura."
        ),
    }


# ---------------------------------------------------------------------------
# Propiedad
# ---------------------------------------------------------------------------

def normalise_ownership(raw: dict | None) -> dict | None:
    raw = raw or {}
    major = raw.get("major") or {}
    institutions_raw = raw.get("institutions") or []
    insiders_raw = raw.get("insiders") or []

    insiders_pct = _num(_get(major, "insidersPct", "insidersPercentHeld"))
    institutions_pct = _num(_get(major, "institutionsPct", "institutionsPercentHeld"))
    float_pct = _num(_get(major, "institutionsFloatPct", "institutionsFloatPercentHeld"))
    institutions_count = _num(_get(major, "institutionsCount"))

    institutions = []
    for row in institutions_raw[:10]:
        institutions.append({
            "holder": str(_get(row, "Holder", "holder") or "—"),
            "pct": _round(_num(_get(row, "pctHeld", "pct")), 4),
            "shares": _round(_num(_get(row, "Shares", "shares")), 0),
            "value": _round(_num(_get(row, "Value", "value")), 0),
            "change": _round(_num(_get(row, "pctChange", "change")), 4),
            "date": _date_str(_get(row, "Date Reported", "date")),
        })

    insiders = []
    for row in insiders_raw[:10]:
        insiders.append({
            "insider": str(_get(row, "Insider", "insider") or "—"),
            "position": str(_get(row, "Position", "position") or ""),
            "date": _date_str(_get(row, "Start Date", "date")),
            "shares": _round(_num(_get(row, "Shares", "shares")), 0),
            "value": _round(_num(_get(row, "Value", "value")), 0),
            "text": str(_get(row, "Text", "text") or ""),
            "transaction": str(_get(row, "Transaction", "transaction") or ""),
            "ownership": str(_get(row, "Ownership", "ownership") or ""),
        })

    if all(value is None for value in (insiders_pct, institutions_pct, float_pct)) and not institutions:
        return None

    top10 = sum(item["pct"] for item in institutions if item["pct"] is not None)
    return {
        "insidersPct": _round(insiders_pct, 4),
        "institutionsPct": _round(institutions_pct, 4),
        "institutionsFloatPct": _round(float_pct, 4),
        "institutionsCount": int(institutions_count) if institutions_count else None,
        "top10Pct": _round(top10, 4),
        "institutions": institutions,
        "insiders": insiders,
        "note": (
            "Participaciones declaradas por instituciones y directivos. Los datos "
            "pueden llegar con retraso (13F trimestral) y no equivalen a compras de hoy."
        ),
    }


# ---------------------------------------------------------------------------
# Resultados
# ---------------------------------------------------------------------------

def normalise_earnings(raw: dict | None, today: str | None = None) -> dict | None:
    raw = raw or {}
    rows = []
    for row in raw.get("rows") or []:
        day = _date_str(_get(row, "date", "index", "level_0"))
        if not day:
            continue
        rows.append({
            "date": day,
            "epsEstimate": _round(_num(_get(row, "EPS Estimate", "epsEstimate")), 4),
            "reportedEps": _round(_num(_get(row, "Reported EPS", "reportedEps")), 4),
            "surprise": _round(_num(_get(row, "Surprise(%)", "surprise")), 2),
        })
    if not rows:
        return None
    rows.sort(key=lambda item: item["date"])
    today = today or date_cls.today().isoformat()
    future = [row for row in rows if row["date"] >= today and row["reportedEps"] is None]
    past = [row for row in rows if row["reportedEps"] is not None]
    return {
        "next": future[0] if future else None,
        "upcoming": future[:4],
        "last": list(reversed(past[-4:])),
        "note": "Fechas y estimaciones de Yahoo Finance. Pueden cambiar y no siempre incluyen la hora exacta.",
    }


# ---------------------------------------------------------------------------
# Opciones
# ---------------------------------------------------------------------------

def _norm_cdf(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def _norm_pdf(value: float) -> float:
    return math.exp(-0.5 * value * value) / math.sqrt(2.0 * math.pi)


def black_scholes_greeks(
    spot: float,
    strike: float,
    years: float,
    rate: float,
    volatility: float,
    kind: str,
) -> dict:
    """Griegas aproximadas con Black-Scholes y volatilidad implícita."""
    if not all(math.isfinite(value) for value in (spot, strike, years, rate, volatility)):
        return {}
    if spot <= 0 or strike <= 0 or years <= 0 or volatility <= 0:
        return {}
    sqrt_t = math.sqrt(years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * volatility * volatility) * years) / (volatility * sqrt_t)
    d2 = d1 - volatility * sqrt_t
    pdf = _norm_pdf(d1)
    discount = math.exp(-rate * years)
    if kind == "call":
        delta = _norm_cdf(d1)
        theta = (-spot * pdf * volatility / (2 * sqrt_t) - rate * strike * discount * _norm_cdf(d2)) / 365
        rho = strike * years * discount * _norm_cdf(d2) / 100
    else:
        delta = _norm_cdf(d1) - 1
        theta = (-spot * pdf * volatility / (2 * sqrt_t) + rate * strike * discount * _norm_cdf(-d2)) / 365
        rho = -strike * years * discount * _norm_cdf(-d2) / 100
    gamma = pdf / (spot * volatility * sqrt_t)
    vega = spot * pdf * sqrt_t / 100
    return {
        "delta": _round(delta, 4),
        "gamma": _round(gamma, 4),
        "theta": _round(theta, 4),
        "vega": _round(vega, 4),
        "rho": _round(rho, 4),
    }


def _option_row(item: dict, kind: str, spot: float, years: float, rate: float) -> dict:
    strike = _num(_get(item, "strike"))
    iv = _num(_get(item, "impliedVolatility"))
    bid = _num(_get(item, "bid"))
    ask = _num(_get(item, "ask"))
    last = _num(_get(item, "lastPrice"))
    mid = (bid + ask) / 2 if bid is not None and ask is not None and ask >= bid else None
    greeks = (
        black_scholes_greeks(spot, strike, years, rate, iv, kind)
        if strike is not None and iv is not None
        else {}
    )
    return {
        "contract": str(_get(item, "contractSymbol") or ""),
        "strike": _round(strike, 2),
        "last": _round(last, 3),
        "bid": _round(bid, 3),
        "ask": _round(ask, 3),
        "mid": _round(mid, 3),
        "volume": int(_num(_get(item, "volume")) or 0),
        "openInterest": int(_num(_get(item, "openInterest")) or 0),
        "iv": _round(iv, 4),
        "inTheMoney": bool(_get(item, "inTheMoney")),
        "lastTrade": _date_str(_get(item, "lastTradeDate")),
        **greeks,
    }


def _nearest(rows: list[dict], spot: float, limit: int = 18) -> list[dict]:
    valid = [row for row in rows if row.get("strike") is not None]
    if not valid:
        return []
    valid.sort(key=lambda row: abs(row["strike"] - spot))
    chosen = valid[:limit]
    chosen.sort(key=lambda row: row["strike"])
    return chosen


def normalise_options(raw: dict | None, spot: float, risk_free: float = 0.045) -> dict:
    raw = raw or {}
    expirations = [str(item) for item in (raw.get("expirations") or [])]
    expiry = str(raw.get("expiry") or (expirations[0] if expirations else ""))
    calls_raw = raw.get("calls") or []
    puts_raw = raw.get("puts") or []
    if not expiry or not calls_raw and not puts_raw:
        raise ValueError("Yahoo no devolvió una cadena de opciones para este activo.")

    try:
        days = max(1, (date_cls.fromisoformat(expiry) - date_cls.today()).days)
    except ValueError:
        days = 30
    years = days / 365

    calls = [_option_row(item, "call", spot, years, risk_free) for item in calls_raw]
    puts = [_option_row(item, "put", spot, years, risk_free) for item in puts_raw]
    all_calls, all_puts = calls, puts
    calls = _nearest(calls, spot)
    puts = _nearest(puts, spot)

    call_oi = sum(row["openInterest"] for row in all_calls)
    put_oi = sum(row["openInterest"] for row in all_puts)
    strikes = sorted({row["strike"] for row in all_calls + all_puts if row.get("strike") is not None})
    max_pain = None
    if strikes:
        pain = []
        for candidate in strikes:
            total = 0.0
            for row in all_calls:
                if row.get("strike") is not None:
                    total += max(0.0, candidate - row["strike"]) * row["openInterest"]
            for row in all_puts:
                if row.get("strike") is not None:
                    total += max(0.0, row["strike"] - candidate) * row["openInterest"]
            pain.append((total, candidate))
        max_pain = min(pain)[1] if pain else None

    atm_candidates = sorted(
        [(abs(row["strike"] - spot), row["iv"]) for row in all_calls + all_puts if row.get("strike") is not None and row.get("iv")],
        key=lambda item: item[0],
    )
    atm_iv = _mean([iv for _, iv in atm_candidates[:4]])

    return {
        "spot": _round(spot, 4),
        "expiry": expiry,
        "expirations": expirations,
        "days": days,
        "calls": calls,
        "puts": puts,
        "summary": {
            "atmIv": _round(atm_iv, 4),
            "maxPain": _round(max_pain, 2),
            "putCallOi": _round(put_oi / call_oi, 4) if call_oi else None,
            "callOpenInterest": call_oi,
            "putOpenInterest": put_oi,
        },
        "note": (
            "Cadena de opciones de Yahoo Finance. Las griegas son una estimación "
            "con Black-Scholes y la volatilidad implícita publicada; no incluyen "
            "dividendos ni cambios de tipo. No es una recomendación de trading."
        ),
    }
