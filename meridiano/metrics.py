"""Cálculos financieros y de riesgo de Meridiano.

Todo se calcula a partir de series simuladas y fundamentales de demostración.
Las fórmulas son reales; los datos no. Sirven para aprender, no para operar.
"""

from __future__ import annotations

import math
import random
import statistics
import zlib
from datetime import date, timedelta
from typing import Iterable, Sequence


RISK_FREE = 0.04
TRADING_DAYS = 252


# ---------------------------------------------------------------------------
# Utilidades numéricas
# ---------------------------------------------------------------------------

def safe_div(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    try:
        value = numerator / denominator
    except (TypeError, ZeroDivisionError):
        return None
    return value if math.isfinite(value) else None


def median(values: Iterable[float | None]) -> float | None:
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return statistics.median(clean) if clean else None


def percentile_rank(value: float | None, values: Sequence[float | None], higher_is_better: bool = True) -> int | None:
    """Devuelve un percentil 0-100 (100 = mejor) dentro del grupo."""
    if value is None:
        return None
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if len(clean) < 3:
        return None
    below = sum(1 for v in clean if v < value)
    equal = sum(1 for v in clean if v == value)
    rank = (below + 0.5 * equal) / len(clean) * 100
    return round(rank if higher_is_better else 100 - rank)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def scale_score(value: float | None, bad: float, good: float) -> float | None:
    """Convierte un valor en una nota 0-100 entre dos umbrales."""
    if value is None:
        return None
    if good == bad:
        return 50.0
    return clamp((value - bad) / (good - bad) * 100, 0, 100)


def weighted_average(items: Sequence[tuple[float | None, float]]) -> float | None:
    usable = [(v, w) for v, w in items if v is not None and w > 0]
    if not usable:
        return None
    total_weight = sum(w for _, w in usable)
    return sum(v * w for v, w in usable) / total_weight


# ---------------------------------------------------------------------------
# Formato español
# ---------------------------------------------------------------------------

def fmt_num(value: float | None, decimals: int = 2) -> str:
    if value is None or not math.isfinite(float(value)):
        return "—"
    text = f"{float(value):,.{decimals}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(value: float | None, decimals: int = 1, signed: bool = False) -> str:
    if value is None:
        return "—"
    sign = "+" if signed and value > 0 else ""
    return f"{sign}{fmt_num(value * 100, decimals)} %"


def fmt_x(value: float | None, decimals: int = 1) -> str:
    return "—" if value is None else f"{fmt_num(value, decimals)}×"


def fmt_money(value: float | None, currency: str = "USD", decimals: int = 2) -> str:
    if value is None:
        return "—"
    symbols = {"USD": "$", "EUR": "€", "GBP": "£", "CHF": "CHF", "JPY": "¥"}
    symbol = symbols.get(currency, currency)
    return f"{fmt_num(value, decimals)} {symbol}"


def fmt_compact_money(value_millions: float | None, currency: str = "USD") -> str:
    """value_millions está expresado en millones de la divisa."""
    if value_millions is None:
        return "—"
    symbols = {"USD": "$", "EUR": "€", "GBP": "£", "CHF": "CHF", "JPY": "¥"}
    symbol = symbols.get(currency, currency)
    absolute = abs(value_millions)
    if absolute >= 1_000_000:
        return f"{fmt_num(value_millions / 1_000_000, 2)} T{symbol}"
    if absolute >= 1_000:
        return f"{fmt_num(value_millions / 1_000, 1)} B{symbol}"
    return f"{fmt_num(value_millions, 0)} M{symbol}"


def fmt_compact_number(value: float | None) -> str:
    if value is None:
        return "—"
    absolute = abs(value)
    if absolute >= 1_000_000_000:
        return f"{fmt_num(value / 1_000_000_000, 1)} MM"
    if absolute >= 1_000_000:
        return f"{fmt_num(value / 1_000_000, 1)} M"
    if absolute >= 1_000:
        return f"{fmt_num(value / 1_000, 1)} K"
    return fmt_num(value, 0)


# ---------------------------------------------------------------------------
# Series de precios simuladas
# ---------------------------------------------------------------------------

def business_days(end: date, count: int) -> list[date]:
    days: list[date] = []
    cursor = end
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    return list(reversed(days))


def make_history(
    ticker: str,
    price: float,
    cagr: float,
    volatility: float,
    *,
    end: date | None = None,
    points: int = 1305,
    beta: float = 1.0,
    benchmark: Sequence[dict] | None = None,
) -> list[dict]:
    """Genera una serie determinista que termina exactamente en ``price``.

    Sin benchmark usa un puente browniano en escala logarítmica. Con benchmark
    usa un modelo de un factor: los retornos del activo son ``beta`` veces los
    del mercado más un ruido propio. Así las betas y correlaciones que se
    muestran en la ficha son coherentes con el relato del activo, en lugar de
    ser ruido independiente.

    La serie empieza en price / (1+cagr)^5 y termina exactamente en price.
    El resultado es reproducible para el mismo ticker y fecha.
    """
    end = end or date.today()
    rng = random.Random(zlib.crc32(ticker.encode("utf-8")))
    start = max(price / ((1 + cagr) ** 5), 0.0001)
    dates = business_days(end, points)
    log_start = math.log(start)
    log_end = math.log(max(price, 0.0001))

    if benchmark and len(benchmark) >= 2:
        bench_prices = closes(benchmark)
        size = min(len(bench_prices) - 1, points - 1)
        bench_returns = [
            math.log(bench_prices[i] / bench_prices[i - 1])
            for i in range(len(bench_prices) - size, len(bench_prices))
        ]
        bench_vol = statistics.stdev(bench_returns) * math.sqrt(TRADING_DAYS) if len(bench_returns) > 2 else 0.15
        systematic = min(abs(beta) * bench_vol, volatility * 0.98)
        idio_vol = math.sqrt(max(volatility ** 2 - systematic ** 2, (volatility * 0.15) ** 2))
        daily_idio = idio_vol / math.sqrt(TRADING_DAYS)
        daily_returns = [
            beta * bench_returns[i] + rng.gauss(0.0, daily_idio)
            for i in range(size)
        ]
        # Saltos idiosincráticos: resultados, noticias, pánicos y euforias.
        jump_scale = volatility / math.sqrt(TRADING_DAYS)
        for index in range(len(daily_returns)):
            if rng.random() < 0.004:
                daily_returns[index] += rng.choice((-1, 1)) * rng.uniform(2.5, 5.5) * jump_scale
        total_log = sum(daily_returns)
        drift = (log_end - log_start - total_log) / len(daily_returns)
        values = [start]
        for value in daily_returns:
            values.append(values[-1] * math.exp(value + drift))
        values = values[:points]
    else:
        steps = [rng.gauss(0.0, 1.0) for _ in range(points - 1)]
        # Saltos ocasionales: noticias, resultados, pánicos y euforias.
        for index in range(len(steps)):
            if rng.random() < 0.008:
                steps[index] += rng.choice((-1, 1)) * rng.uniform(2.5, 5.5)

        cumulative = [0.0]
        for step in steps:
            cumulative.append(cumulative[-1] + step)

        # Puente: forzamos que el valor final del ruido sea cero.
        bridge = [
            cumulative[i] - cumulative[-1] * (i / (points - 1))
            for i in range(points)
        ]
        daily_vol = max(volatility, 0.01) / math.sqrt(TRADING_DAYS)
        values = []
        for i, noise in enumerate(bridge):
            trend = log_start + (log_end - log_start) * (i / (points - 1))
            values.append(math.exp(trend + daily_vol * noise))

    values[-1] = price
    return [
        {"d": day.isoformat(), "c": round(value, 4)}
        for day, value in zip(dates, values)
    ]


# ---------------------------------------------------------------------------
# Métricas de mercado
# ---------------------------------------------------------------------------

def closes(history: Sequence[dict]) -> list[float]:
    return [float(point["c"]) for point in history]


def daily_returns(history: Sequence[dict]) -> list[float]:
    prices = closes(history)
    return [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices)) if prices[i - 1]]


def total_return(history: Sequence[dict], days: int) -> float | None:
    prices = closes(history)
    if len(prices) <= days:
        return None
    start = prices[-days - 1]
    return prices[-1] / start - 1 if start else None


def annualized_return(history: Sequence[dict], years: int) -> float | None:
    prices = closes(history)
    days = years * TRADING_DAYS
    if len(prices) <= days:
        return None
    start = prices[-days - 1]
    if start <= 0:
        return None
    return (prices[-1] / start) ** (1 / years) - 1


def annualized_volatility(history: Sequence[dict], window: int = TRADING_DAYS) -> float | None:
    returns = daily_returns(history)[-window:]
    if len(returns) < 20:
        return None
    return statistics.stdev(returns) * math.sqrt(TRADING_DAYS)


def max_drawdown(history: Sequence[dict]) -> float | None:
    prices = closes(history)
    if not prices:
        return None
    peak = prices[0]
    worst = 0.0
    for price in prices:
        peak = max(peak, price)
        if peak:
            worst = min(worst, price / peak - 1)
    return worst


def sharpe_ratio(history: Sequence[dict], risk_free: float = RISK_FREE) -> float | None:
    returns = daily_returns(history)[-TRADING_DAYS:]
    if len(returns) < 30:
        return None
    volatility = statistics.stdev(returns) * math.sqrt(TRADING_DAYS)
    if volatility == 0:
        return None
    return (statistics.mean(returns) * TRADING_DAYS - risk_free) / volatility


def sortino_ratio(history: Sequence[dict], risk_free: float = RISK_FREE) -> float | None:
    returns = daily_returns(history)[-TRADING_DAYS:]
    if len(returns) < 30:
        return None
    downside = [min(0.0, value) for value in returns]
    downside_dev = math.sqrt(statistics.mean([value ** 2 for value in downside])) * math.sqrt(TRADING_DAYS)
    if downside_dev == 0:
        return None
    return (statistics.mean(returns) * TRADING_DAYS - risk_free) / downside_dev


def value_at_risk_95(history: Sequence[dict]) -> float | None:
    returns = sorted(daily_returns(history)[-TRADING_DAYS:])
    if len(returns) < 30:
        return None
    return returns[max(0, int(len(returns) * 0.05) - 1)]


def rsi(history: Sequence[dict], period: int = 14) -> float | None:
    prices = closes(history)
    if len(prices) <= period:
        return None
    changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    window = changes[-period:]
    gains = sum(max(0.0, change) for change in window) / period
    losses = sum(max(0.0, -change) for change in window) / period
    if losses == 0:
        return 100.0
    rs = gains / losses
    return 100 - 100 / (1 + rs)


def moving_average(history: Sequence[dict], period: int) -> float | None:
    prices = closes(history)
    if len(prices) < period:
        return None
    return statistics.mean(prices[-period:])


def beta_correlation(history: Sequence[dict], benchmark: Sequence[dict]) -> tuple[float | None, float | None]:
    asset_returns = daily_returns(history)[-504:]
    bench_returns = daily_returns(benchmark)[-504:]
    size = min(len(asset_returns), len(bench_returns))
    if size < 60:
        return None, None
    asset_returns = asset_returns[-size:]
    bench_returns = bench_returns[-size:]
    bench_var = statistics.variance(bench_returns)
    if bench_var == 0:
        return None, None
    mean_a = statistics.mean(asset_returns)
    mean_b = statistics.mean(bench_returns)
    covariance = sum((a - mean_a) * (b - mean_b) for a, b in zip(asset_returns, bench_returns)) / (size - 1)
    beta = covariance / bench_var
    correlation = covariance / (statistics.stdev(asset_returns) * statistics.stdev(bench_returns))
    return beta, correlation


def risk_profile(history: Sequence[dict], benchmark: Sequence[dict] | None = None) -> dict:
    prices = closes(history)
    last = prices[-1] if prices else None
    high52 = max(prices[-TRADING_DAYS:]) if prices else None
    low52 = min(prices[-TRADING_DAYS:]) if prices else None
    beta, correlation = beta_correlation(history, benchmark) if benchmark else (None, None)
    return {
        "ret1y": total_return(history, TRADING_DAYS),
        "ret3y": annualized_return(history, 3),
        "ret5y": annualized_return(history, 5),
        "volatility": annualized_volatility(history),
        "max_drawdown": max_drawdown(history),
        "sharpe": sharpe_ratio(history),
        "sortino": sortino_ratio(history),
        "var95": value_at_risk_95(history),
        "rsi": rsi(history),
        "ma50": moving_average(history, 50),
        "ma200": moving_average(history, 200),
        "beta": beta,
        "correlation": correlation,
        "high52": high52,
        "low52": low52,
        "price": last,
        "range52": safe_div(last - low52, high52 - low52) if last is not None and high52 is not None and low52 is not None and high52 != low52 else None,
    }


# ---------------------------------------------------------------------------
# Valoración
# ---------------------------------------------------------------------------

def dcf_per_share(
    fcf_per_share: float | None,
    growth: float,
    discount: float = 0.09,
    terminal: float = 0.025,
    years: int = 5,
) -> float | None:
    if fcf_per_share is None or fcf_per_share <= 0 or discount <= terminal:
        return None
    growth = clamp(growth, -0.05, 0.20)
    present = 0.0
    cash_flow = fcf_per_share
    for year in range(1, years + 1):
        cash_flow *= 1 + growth
        present += cash_flow / ((1 + discount) ** year)
    terminal_value = cash_flow * (1 + terminal) / (discount - terminal)
    present += terminal_value / ((1 + discount) ** years)
    return present


def dividend_model(dividend_per_share: float | None, growth: float, required: float = 0.09) -> float | None:
    if dividend_per_share is None or dividend_per_share <= 0:
        return None
    growth = clamp(growth, 0.0, 0.06)
    if required <= growth:
        return None
    return dividend_per_share * (1 + growth) / (required - growth)


def fair_value(
    *,
    price: float,
    eps: float | None,
    fcf_per_share: float | None,
    dividend_per_share: float | None,
    growth: float,
    sector_pe: float | None,
) -> dict:
    methods: list[dict] = []
    dcf = dcf_per_share(fcf_per_share, growth)
    if dcf is not None:
        methods.append({"name": "Flujo de caja descontado", "value": dcf, "weight": 0.45, "note": "Proyección a 5 años + valor terminal."})
    target_pe = clamp(sector_pe or 18.0, 8.0, 35.0)
    if eps is not None and eps > 0:
        multiple = eps * target_pe
        methods.append({"name": "Múltiplo de beneficios", "value": multiple, "weight": 0.40, "note": f"BPA × PER objetivo de {target_pe:.1f}×."})
    dividend = dividend_model(dividend_per_share, growth)
    if dividend is not None:
        methods.append({"name": "Descuento de dividendos", "value": dividend, "weight": 0.15, "note": "Modelo Gordon-Shapiro con crecimiento sostenible."})

    if not methods:
        return {
            "base": price,
            "low": price * 0.85,
            "high": price * 1.15,
            "upside": 0.0,
            "label": "Sin estimación",
            "methods": [],
            "assumptions": {},
            "note": "No hay beneficios ni flujo de caja positivos suficientes para estimar un valor razonable.",
        }

    total_weight = sum(method["weight"] for method in methods)
    base = sum(method["value"] * method["weight"] for method in methods) / total_weight
    values = [method["value"] for method in methods]
    low = min(values) if len(values) > 1 else base * 0.85
    high = max(values) if len(values) > 1 else base * 1.15
    low, high = min(low, high), max(low, high)
    upside = base / price - 1 if price else 0
    if upside > 0.10:
        label = "Infravalorada"
    elif upside < -0.10:
        label = "Sobrevalorada"
    else:
        label = "Cerca de su valor razonable"

    return {
        "base": round(base, 2),
        "low": round(low, 2),
        "high": round(high, 2),
        "upside": upside,
        "label": label,
        "methods": [
            {**method, "value": round(method["value"], 2), "weight": round(method["weight"] / total_weight, 3)}
            for method in methods
        ],
        "assumptions": {
            "growth": growth,
            "discount": 0.09,
            "terminal": 0.025,
            "target_pe": target_pe,
        },
        "note": "Estimación educativa con supuestos visibles. No es un precio objetivo ni una recomendación.",
    }


# ---------------------------------------------------------------------------
# Salud financiera propia
# ---------------------------------------------------------------------------

def health_score(metrics: dict, is_bank: bool = False) -> dict:
    profitability = weighted_average([
        (scale_score(metrics.get("net_margin"), 0.0, 0.25), 0.35),
        (scale_score(metrics.get("roe"), 0.05, 0.25), 0.35),
        (scale_score(metrics.get("roic"), 0.03, 0.18), 0.30),
    ])
    if is_bank:
        solvency = weighted_average([
            (scale_score(metrics.get("equity_assets"), 0.04, 0.12), 0.55),
            (scale_score(metrics.get("roa"), 0.003, 0.015), 0.45),
        ])
    else:
        solvency = weighted_average([
            (scale_score(-(metrics.get("debt_equity") or 0), -2.0, -0.2), 0.35),
            (scale_score(metrics.get("current_ratio"), 0.8, 2.5), 0.20),
            (scale_score(metrics.get("interest_coverage"), 1.5, 12.0), 0.25),
            (scale_score(-(metrics.get("net_debt_ebitda") or 0), -5.0, 0.0), 0.20),
        ])
    growth = weighted_average([
        (scale_score(metrics.get("revenue_growth"), -0.05, 0.25), 0.55),
        (scale_score(metrics.get("eps_growth"), -0.10, 0.30), 0.45),
    ])
    efficiency = weighted_average([
        (scale_score(metrics.get("gross_margin"), 0.15, 0.65), 0.30),
        (scale_score(metrics.get("operating_margin"), 0.03, 0.30), 0.30),
        (scale_score(metrics.get("fcf_yield"), 0.0, 0.08), 0.40),
    ])

    pillars = [
        {"key": "rentabilidad", "label": "Rentabilidad", "score": round(profitability or 0), "weight": 0.30},
        {"key": "solidez", "label": "Solidez", "score": round(solvency or 0), "weight": 0.25},
        {"key": "crecimiento", "label": "Crecimiento", "score": round(growth or 0), "weight": 0.20},
        {"key": "eficiencia", "label": "Eficiencia y caja", "score": round(efficiency or 0), "weight": 0.25},
    ]
    total = round(sum(pillar["score"] * pillar["weight"] for pillar in pillars))
    if total >= 85:
        label = "Excepcional"
    elif total >= 70:
        label = "Sólida"
    elif total >= 55:
        label = "Correcta"
    else:
        label = "Frágil"
    return {
        "total": total,
        "label": label,
        "pillars": pillars,
        "note": "Modelo propio de Meridiano (0-100). No es una calificación crediticia ni una recomendación.",
    }
