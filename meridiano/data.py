"""Construcción del universo, las fichas y las respuestas de la API.

La capa de datos es determinista: los mismos tickers producen las mismas series
y los mismos ratios. Los fundamentales son plausibles, pero simulados.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timezone
from functools import lru_cache
from typing import Any

from . import editorial, glossary, universe
from .metrics import (
    RISK_FREE,
    clamp,
    fair_value,
    fmt_compact_money,
    fmt_money,
    fmt_num,
    fmt_pct,
    fmt_x,
    health_score,
    make_history,
    median,
    percentile_rank,
    risk_profile,
    safe_div,
    weighted_average,
)


FX_TO_USD = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27, "CHF": 1.12, "JPY": 0.0065}

# Beta de referencia de los activos que no son acciones. No se muestran como
# datos oficiales: sirven para que la serie simulada tenga una relación
# razonable con el mercado y las explicaciones sean coherentes.
BETA_TARGETS = {
    "NDX": 0.95, "DJI": 0.85, "SX5E": 0.95, "DAX": 0.90, "FTSE": 0.80,
    "N225": 0.85, "MSCIW": 0.95,
    "VWCE": 0.90, "SPY": 1.00, "QQQ": 1.10, "IWDA": 0.90, "EUNA": 0.20,
    "4GLD": 0.15, "EEM": 1.00, "VNQ": 0.80,
    "BTC": 1.60, "ETH": 1.70, "SOL": 2.00, "XRP": 1.50, "ADA": 1.80,
    "EURUSD": 0.05, "GBPUSD": 0.05, "USDJPY": 0.10, "USDCHF": 0.02,
    "EURGBP": 0.03, "DXY": 0.05,
    "GOLD": 0.10, "SILVER": 0.20, "WTI": 0.40, "BRENT": 0.40, "NGAS": 0.25,
    "COPPER": 0.60,
    "US10Y": 0.05, "US2Y": 0.02, "US30Y": 0.08, "DE10Y": 0.03,
    "ES10Y": 0.04, "TBILL3M": 0.00,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_of() -> str:
    return _now().isoformat(timespec="minutes")


def market_status(now: datetime | None = None) -> str:
    now = now or _now()
    if now.weekday() >= 5:
        return "Mercados cerrados · fin de semana"
    hour = now.hour + now.minute / 60
    if 14.5 <= hour < 21:
        return "Mercado de EE. UU. abierto"
    if 8 <= hour < 16.5:
        return "Mercado europeo abierto"
    if 0 <= hour < 8:
        return "Mercado asiático en curso"
    return "Mercados cerrados"


def _price_display(value: float | None, currency: str, is_yield: bool = False) -> str:
    if value is None:
        return "—"
    decimals = 3 if is_yield else (4 if abs(value) < 10 else 2)
    return fmt_money(value, currency, decimals) if not is_yield else f"{fmt_num(value, 3)} %"


def _change_display(value: float | None, currency: str, is_yield: bool = False) -> str:
    if value is None:
        return "—"
    if is_yield:
        return f"{fmt_num(value, 3)} pp"
    decimals = 4 if abs(value) < 10 else 2
    return fmt_money(value, currency, decimals)


def _item(
    key: str,
    label: str,
    value: float | None,
    display: str,
    slug: str,
    explain: str,
    *,
    better: str = "high",
    sector_median: float | None = None,
    percentile: int | None = None,
    note: str = "",
) -> dict:
    return {
        "key": key,
        "label": label,
        "value": value,
        "display": display,
        "slug": slug,
        "explain": explain,
        "better": better,
        "sectorMedian": sector_median,
        "percentile": percentile,
        "note": note,
    }


def _metric_item(
    key: str,
    label: str,
    value: float | None,
    display: str,
    slug: str,
    explain: str,
    better: str,
    medians: dict,
    percentiles: dict,
) -> dict:
    return _item(
        key, label, value, display, slug, explain,
        better=better,
        sector_median=medians.get(key),
        percentile=percentiles.get(key),
    )


# ---------------------------------------------------------------------------
# Acciones
# ---------------------------------------------------------------------------

def _stock_fundamentals(spec: dict) -> dict:
    revenue = spec["revenue"]
    net_income = revenue * spec["net_margin"]
    gross_profit = revenue * spec["gross_margin"]
    operating_income = revenue * spec["op_margin"]
    ebitda = operating_income * 1.15
    total_assets = revenue / spec["asset_turnover"]
    total_equity = net_income / spec["roe"] if spec["roe"] else revenue * 0.35
    total_debt = total_equity * spec["debt_equity"]
    cash = total_debt * spec["cash_ratio"]
    is_bank = spec["is_bank"]
    current_assets = None if is_bank else revenue * spec["current_asset_pct"]
    current_liabilities = None if is_bank else safe_div(current_assets, spec["current_ratio"])
    inventory = None if is_bank else (current_assets or 0) * spec["inventory_pct"]
    interest_expense = None if is_bank else total_debt * spec["interest_rate"]
    fcf = net_income * spec["fcf_conversion"]
    dividends_paid = net_income * spec["payout"]
    shares = spec["shares"]
    price = spec["price"]

    eps = safe_div(net_income, shares)
    bvps = safe_div(total_equity, shares)
    dps = safe_div(dividends_paid, shares)
    market_cap = price * shares
    ev = market_cap + total_debt - cash
    nopat = operating_income * 0.79
    invested_capital = total_equity + total_debt - cash
    roic = safe_div(nopat, invested_capital)
    roa = safe_div(net_income, total_assets)
    equity_assets = safe_div(total_equity, total_assets)
    pe = safe_div(price, eps) if eps and eps > 0 else None
    forward_eps = eps * (1 + spec["forward_eps_growth"]) if eps else None
    forward_pe = safe_div(price, forward_eps) if forward_eps and forward_eps > 0 else None
    peg = safe_div(pe, spec["eps_growth"] * 100) if pe and spec["eps_growth"] > 0 else None
    pb = safe_div(price, bvps) if bvps and bvps > 0 else None
    ps = safe_div(price, safe_div(revenue, shares))
    ev_ebitda = safe_div(ev, ebitda) if ebitda and ebitda > 0 else None
    ev_sales = safe_div(ev, revenue)
    debt_equity = safe_div(total_debt, total_equity)
    net_debt_ebitda = safe_div(total_debt - cash, ebitda) if not is_bank and ebitda and ebitda > 0 else None
    current_ratio = safe_div(current_assets, current_liabilities)
    quick_ratio = safe_div((current_assets or 0) - (inventory or 0), current_liabilities) if not is_bank else None
    interest_coverage = safe_div(operating_income, interest_expense) if not is_bank and interest_expense else None
    dividend_yield = safe_div(dps, price)
    payout = safe_div(dividends_paid, net_income)
    fcf_yield = safe_div(fcf, market_cap)
    earnings_yield = safe_div(eps, price)
    graham = math.sqrt(22.5 * eps * bvps) if eps and bvps and eps > 0 and bvps > 0 else None
    dividend_coverage = safe_div(fcf, dividends_paid) if dividends_paid and dividends_paid > 0 else None

    return {
        "price": price,
        "shares": shares,
        "revenue": revenue,
        "gross_profit": gross_profit,
        "operating_income": operating_income,
        "net_income": net_income,
        "ebitda": ebitda,
        "total_assets": total_assets,
        "total_equity": total_equity,
        "total_debt": total_debt,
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
        "market_cap": market_cap,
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
        "gross_margin": spec["gross_margin"],
        "operating_margin": spec["op_margin"],
        "net_margin": spec["net_margin"],
        "roe": spec["roe"],
        "revenue_growth": spec["revenue_growth"],
        "eps_growth": spec["eps_growth"],
        "forward_eps_growth": spec["forward_eps_growth"],
    }


def _summary_from_stock(spec: dict, fundamentals: dict, risk: dict, history: list[dict], health: dict, fair: dict) -> dict:
    currency = spec["currency"]
    market_cap_usd = fundamentals["market_cap"] * FX_TO_USD.get(currency, 1.0)
    return {
        "ticker": spec["ticker"],
        "name": spec["name"],
        "type": "stock",
        "exchange": spec["exchange"],
        "currency": currency,
        "country": spec["country"],
        "sector": spec["sector"],
        "industry": spec["industry"],
        "price": spec["price"],
        "change": spec["price"] * spec["change_pct"],
        "changePct": spec["change_pct"],
        "volume": spec["volume"],
        "avgVolume": spec["avg_volume"],
        "marketCap": fundamentals["market_cap"],
        "marketCapUsd": market_cap_usd,
        "pe": fundamentals["pe"],
        "forwardPe": fundamentals["forward_pe"],
        "peg": fundamentals["peg"],
        "pb": fundamentals["pb"],
        "ps": fundamentals["ps"],
        "evEbitda": fundamentals["ev_ebitda"],
        "evSales": fundamentals["ev_sales"],
        "fcfYield": fundamentals["fcf_yield"],
        "earningsYield": fundamentals["earnings_yield"],
        "roe": fundamentals["roe"],
        "roa": fundamentals["roa"],
        "roic": fundamentals["roic"],
        "grossMargin": fundamentals["gross_margin"],
        "operatingMargin": fundamentals["operating_margin"],
        "netMargin": fundamentals["net_margin"],
        "debtEquity": fundamentals["debt_equity"],
        "netDebtEbitda": fundamentals["net_debt_ebitda"],
        "currentRatio": fundamentals["current_ratio"],
        "quickRatio": fundamentals["quick_ratio"],
        "interestCoverage": fundamentals["interest_coverage"],
        "dividendYield": fundamentals["dividend_yield"],
        "payout": fundamentals["payout"],
        "dps": fundamentals["dps"],
        "revenueGrowth": fundamentals["revenue_growth"],
        "epsGrowth": fundamentals["eps_growth"],
        "forwardEpsGrowth": fundamentals["forward_eps_growth"],
        "beta": risk.get("beta") or spec["beta_input"],
        "volatility": risk.get("volatility"),
        "maxDrawdown": risk.get("max_drawdown"),
        "sharpe": risk.get("sharpe"),
        "sortino": risk.get("sortino"),
        "var95": risk.get("var95"),
        "rsi": risk.get("rsi"),
        "ma50": risk.get("ma50"),
        "ma200": risk.get("ma200"),
        "ret1y": risk.get("ret1y"),
        "ret3y": risk.get("ret3y"),
        "ret5y": risk.get("ret5y"),
        "high52": risk.get("high52"),
        "low52": risk.get("low52"),
        "range52": risk.get("range52"),
        "score": health["total"],
        "scoreLabel": health["label"],
        "fairValue": fair.get("base"),
        "fairValueUpside": fair.get("upside"),
        "fairValueLabel": fair.get("label"),
        "analystTarget": spec["target"],
        "analystUpside": safe_div(spec["target"], spec["price"]) - 1 if spec["price"] else None,
        "description": spec["description"],
        "tags": _tags_from_stock(spec, fundamentals, health, risk),
        "spark": [point["c"] for point in history[-30:]],
        "isBank": spec["is_bank"],
    }


def _tags_from_stock(spec: dict, fundamentals: dict, health: dict, risk: dict) -> list[str]:
    tags: list[str] = []
    if (fundamentals.get("dividend_yield") or 0) >= 0.03:
        tags.append("Dividendo")
    if (fundamentals.get("revenue_growth") or 0) >= 0.15:
        tags.append("Crecimiento")
    if (fundamentals.get("pe") or 99) <= 18:
        tags.append("Valor")
    if health["total"] >= 75:
        tags.append("Calidad")
    if (risk.get("beta") or 0) >= 1.5:
        tags.append("Alta beta")
    return tags[:3]


def _signals(spec: dict, fundamentals: dict, medians: dict, risk: dict) -> list[dict]:
    signals: list[dict] = []
    pe = fundamentals.get("pe")
    sector_pe = medians.get("pe")
    if pe and sector_pe and pe < sector_pe * 0.85:
        signals.append({"type": "positive", "text": "Cotiza por debajo de la mediana de su sector en PER.", "slug": "per"})
    if (fundamentals.get("roe") or 0) >= 0.18:
        signals.append({"type": "positive", "text": "ROE alto: genera mucho beneficio por cada euro de capital propio.", "slug": "roe"})
    if fundamentals.get("net_debt_ebitda") is not None and fundamentals["net_debt_ebitda"] < 2:
        signals.append({"type": "positive", "text": "Deuda neta controlada: menos de 2 años de EBITDA.", "slug": "deuda-neta-ebitda"})
    if (fundamentals.get("fcf_yield") or 0) >= 0.04:
        signals.append({"type": "positive", "text": "Flujo de caja libre atractivo respecto a su capitalización.", "slug": "fcf-yield"})
    if (fundamentals.get("dividend_yield") or 0) >= 0.03 and (fundamentals.get("payout") or 1) < 0.7:
        signals.append({"type": "positive", "text": "Dividendo alto y cubierto por el beneficio.", "slug": "dividendo-sostenible"})
    if (fundamentals.get("revenue_growth") or 0) >= 0.10:
        signals.append({"type": "positive", "text": "Crecimiento de ingresos de doble dígito.", "slug": "crecimiento-ingresos"})
    if pe and sector_pe and pe > sector_pe * 1.5:
        signals.append({"type": "negative", "text": "PER muy por encima de la mediana de su sector: el mercado exige mucho.", "slug": "per"})
    if (fundamentals.get("debt_equity") or 0) > 2 and not spec["is_bank"]:
        signals.append({"type": "negative", "text": "Apalancamiento elevado para una empresa no financiera.", "slug": "deuda-equity"})
    if (fundamentals.get("net_margin") or 0) < 0.05:
        signals.append({"type": "negative", "text": "Margen neto ajustado: poco colchón ante una caída de ventas.", "slug": "margen-neto"})
    if (fundamentals.get("revenue_growth") or 0) < 0:
        signals.append({"type": "negative", "text": "Los ingresos están en contracción.", "slug": "crecimiento-ingresos"})
    if (risk.get("beta") or 0) >= 1.5:
        signals.append({"type": "negative", "text": "Beta alta: amplifica los movimientos del mercado, tanto al alza como a la baja.", "slug": "beta"})
    if (fundamentals.get("payout") or 0) == 0:
        signals.append({"type": "neutral", "text": "No reparte dividendo: reinvierte todo el beneficio (o no genera caja suficiente).", "slug": "payout"})
    if not signals:
        signals.append({"type": "neutral", "text": "Sin señales extremas: conviene profundizar en la tesis y en la valoración.", "slug": "valor-razonable"})
    return signals[:6]


def _financials(spec: dict, fundamentals: dict) -> list[dict]:
    current_year = date.today().year - 1
    rows = []
    for offset in range(3):
        revenue = fundamentals["revenue"] / ((1 + spec["revenue_growth"]) ** offset)
        net_income = fundamentals["net_income"] / ((1 + max(spec["eps_growth"], -0.5)) ** offset)
        gross_profit = revenue * spec["gross_margin"]
        operating_income = revenue * spec["op_margin"]
        fcf = net_income * spec["fcf_conversion"]
        debt = fundamentals["total_debt"] * (1 - 0.04 * offset)
        equity = fundamentals["total_equity"] * (1 - 0.03 * offset)
        shares = spec["shares"]
        rows.append({
            "year": current_year - offset,
            "revenue": round(revenue, 1),
            "grossProfit": round(gross_profit, 1),
            "operatingIncome": round(operating_income, 1),
            "netIncome": round(net_income, 1),
            "eps": round(net_income / shares, 3) if shares else None,
            "fcf": round(fcf, 1),
            "totalDebt": round(debt, 1),
            "equity": round(equity, 1),
        })
    return rows


def _stock_detail(spec: dict, summary: dict, fundamentals: dict, risk: dict, history: list[dict], health: dict, fair: dict, medians: dict, percentiles: dict, peers: list[dict]) -> dict:
    currency = spec["currency"]
    stats = {
        "valuation": [
            _metric_item("pe", "PER", fundamentals["pe"], fmt_x(fundamentals["pe"]), "per",
                         f"{_price_display(spec['price'], currency)} / BPA de {_price_display(fundamentals['eps'], currency)} = {fmt_x(fundamentals['pe'])}", "low", medians, percentiles),
            _metric_item("forward_pe", "PER forward", fundamentals["forward_pe"], fmt_x(fundamentals["forward_pe"]), "per-forward",
                         f"Precio / BPA estimado de {_price_display(fundamentals['forward_eps'], currency)} = {fmt_x(fundamentals['forward_pe'])}", "low", medians, percentiles),
            _metric_item("peg", "PEG", fundamentals["peg"], fmt_x(fundamentals["peg"]), "peg",
                         f"PER {fmt_x(fundamentals['pe'])} / crecimiento esperado {fmt_pct(spec['eps_growth'])} = {fmt_x(fundamentals['peg'])}", "low", medians, percentiles),
            _metric_item("pb", "P/B", fundamentals["pb"], fmt_x(fundamentals["pb"]), "pb",
                         f"Precio {_price_display(spec['price'], currency)} / valor contable {_price_display(fundamentals['bvps'], currency)} = {fmt_x(fundamentals['pb'])}", "low", medians, percentiles),
            _metric_item("ps", "P/Ventas", fundamentals["ps"], fmt_x(fundamentals["ps"]), "ps",
                         f"Capitalización {fmt_compact_money(fundamentals['market_cap'], currency)} / ventas {fmt_compact_money(fundamentals['revenue'], currency)} = {fmt_x(fundamentals['ps'])}", "low", medians, percentiles),
            _metric_item("ev_ebitda", "EV/EBITDA", fundamentals["ev_ebitda"], fmt_x(fundamentals["ev_ebitda"]), "ev-ebitda",
                         f"EV {fmt_compact_money(fundamentals['ev'], currency)} / EBITDA {fmt_compact_money(fundamentals['ebitda'], currency)} = {fmt_x(fundamentals['ev_ebitda'])}", "low", medians, percentiles),
            _metric_item("fcf_yield", "FCF yield", fundamentals["fcf_yield"], fmt_pct(fundamentals["fcf_yield"]), "fcf-yield",
                         f"FCF {fmt_compact_money(fundamentals['fcf'], currency)} / capitalización {fmt_compact_money(fundamentals['market_cap'], currency)} = {fmt_pct(fundamentals['fcf_yield'])}", "high", medians, percentiles),
            _metric_item("earnings_yield", "Rentabilidad de beneficios", fundamentals["earnings_yield"], fmt_pct(fundamentals["earnings_yield"]), "earnings-yield",
                         f"BPA {_price_display(fundamentals['eps'], currency)} / precio {_price_display(spec['price'], currency)} = {fmt_pct(fundamentals['earnings_yield'])}", "high", medians, percentiles),
        ],
        "quality": [
            _metric_item("roe", "ROE", fundamentals["roe"], fmt_pct(fundamentals["roe"]), "roe",
                         f"Beneficio {fmt_compact_money(fundamentals['net_income'], currency)} / patrimonio {fmt_compact_money(fundamentals['total_equity'], currency)} = {fmt_pct(fundamentals['roe'])}", "high", medians, percentiles),
            _metric_item("roa", "ROA", fundamentals["roa"], fmt_pct(fundamentals["roa"]), "roa",
                         f"Beneficio {fmt_compact_money(fundamentals['net_income'], currency)} / activos {fmt_compact_money(fundamentals['total_assets'], currency)} = {fmt_pct(fundamentals['roa'])}", "high", medians, percentiles),
            _metric_item("roic", "ROIC", fundamentals["roic"], fmt_pct(fundamentals["roic"]), "roic",
                         f"NOPAT {fmt_compact_money(fundamentals['nopat'], currency)} / capital invertido {fmt_compact_money(fundamentals['invested_capital'], currency)} = {fmt_pct(fundamentals['roic'])}", "high", medians, percentiles),
            _metric_item("gross_margin", "Margen bruto", fundamentals["gross_margin"], fmt_pct(fundamentals["gross_margin"]), "margen-bruto",
                         f"Beneficio bruto {fmt_compact_money(fundamentals['gross_profit'], currency)} / ingresos {fmt_compact_money(fundamentals['revenue'], currency)} = {fmt_pct(fundamentals['gross_margin'])}", "high", medians, percentiles),
            _metric_item("operating_margin", "Margen operativo", fundamentals["operating_margin"], fmt_pct(fundamentals["operating_margin"]), "margen-operativo",
                         f"Beneficio operativo {fmt_compact_money(fundamentals['operating_income'], currency)} / ingresos {fmt_compact_money(fundamentals['revenue'], currency)} = {fmt_pct(fundamentals['operating_margin'])}", "high", medians, percentiles),
            _metric_item("net_margin", "Margen neto", fundamentals["net_margin"], fmt_pct(fundamentals["net_margin"]), "margen-neto",
                         f"Beneficio neto {fmt_compact_money(fundamentals['net_income'], currency)} / ingresos {fmt_compact_money(fundamentals['revenue'], currency)} = {fmt_pct(fundamentals['net_margin'])}", "high", medians, percentiles),
        ],
        "solvency": [
            _metric_item("debt_equity", "Deuda / patrimonio", fundamentals["debt_equity"], fmt_x(fundamentals["debt_equity"]), "deuda-equity",
                         f"Deuda {fmt_compact_money(fundamentals['total_debt'], currency)} / patrimonio {fmt_compact_money(fundamentals['total_equity'], currency)} = {fmt_x(fundamentals['debt_equity'])}", "low", medians, percentiles),
            _metric_item("net_debt_ebitda", "Deuda neta / EBITDA", fundamentals["net_debt_ebitda"], fmt_x(fundamentals["net_debt_ebitda"]), "deuda-neta-ebitda",
                         f"(Deuda {fmt_compact_money(fundamentals['total_debt'], currency)} − caja {fmt_compact_money(fundamentals['cash'], currency)}) / EBITDA {fmt_compact_money(fundamentals['ebitda'], currency)} = {fmt_x(fundamentals['net_debt_ebitda'])}" if not spec["is_bank"] else "No se calcula para bancos: la deuda forma parte de su modelo de negocio.", "low", medians, percentiles),
            _metric_item("current_ratio", "Current ratio", fundamentals["current_ratio"], fmt_x(fundamentals["current_ratio"]), "current-ratio",
                         f"Activos corrientes {fmt_compact_money(fundamentals['current_assets'], currency)} / pasivos corrientes {fmt_compact_money(fundamentals['current_liabilities'], currency)} = {fmt_x(fundamentals['current_ratio'])}" if not spec["is_bank"] else "No aplica a bancos: su balance no se estructura en corriente/no corriente.", "high", medians, percentiles),
            _metric_item("quick_ratio", "Quick ratio", fundamentals["quick_ratio"], fmt_x(fundamentals["quick_ratio"]), "quick-ratio",
                         f"(Activos corrientes − inventario) / pasivos corrientes = {fmt_x(fundamentals['quick_ratio'])}" if not spec["is_bank"] else "No aplica a bancos.", "high", medians, percentiles),
            _metric_item("interest_coverage", "Cobertura de intereses", fundamentals["interest_coverage"], fmt_x(fundamentals["interest_coverage"]), "cobertura-intereses",
                         f"Beneficio operativo {fmt_compact_money(fundamentals['operating_income'], currency)} / intereses {fmt_compact_money(fundamentals['interest_expense'], currency)} = {fmt_x(fundamentals['interest_coverage'])}" if not spec["is_bank"] else "No aplica del mismo modo a bancos: los intereses son parte de su negocio.", "high", medians, percentiles),
        ],
        "growth": [
            _metric_item("revenue_growth", "Crecimiento de ingresos", fundamentals["revenue_growth"], fmt_pct(fundamentals["revenue_growth"]), "crecimiento-ingresos",
                         f"Variación interanual de los ingresos: {fmt_pct(fundamentals['revenue_growth'])}", "high", medians, percentiles),
            _metric_item("eps_growth", "Crecimiento del BPA", fundamentals["eps_growth"], fmt_pct(fundamentals["eps_growth"]), "crecimiento-eps",
                         f"Variación interanual del beneficio por acción: {fmt_pct(fundamentals['eps_growth'])}", "high", medians, percentiles),
            _metric_item("forward_eps_growth", "Crecimiento esperado del BPA", fundamentals["forward_eps_growth"], fmt_pct(fundamentals["forward_eps_growth"]), "per-forward",
                         f"Estimación de consenso para el próximo año: {fmt_pct(fundamentals['forward_eps_growth'])}", "high", medians, percentiles),
        ],
        "dividends": [
            _metric_item("dividend_yield", "Rentabilidad por dividendo", fundamentals["dividend_yield"], fmt_pct(fundamentals["dividend_yield"]), "dividend-yield",
                         f"Dividendo por acción {_price_display(fundamentals['dps'], currency)} / precio {_price_display(spec['price'], currency)} = {fmt_pct(fundamentals['dividend_yield'])}", "high", medians, percentiles),
            _metric_item("payout", "Payout", fundamentals["payout"], fmt_pct(fundamentals["payout"]), "payout",
                         f"Dividendos {fmt_compact_money(fundamentals['dividends_paid'], currency)} / beneficio {fmt_compact_money(fundamentals['net_income'], currency)} = {fmt_pct(fundamentals['payout'])}", "low", medians, percentiles),
            _metric_item("dps", "Dividendo por acción", fundamentals["dps"], _price_display(fundamentals["dps"], currency), "dps",
                         f"Dividendos totales {fmt_compact_money(fundamentals['dividends_paid'], currency)} / {fmt_num(spec['shares'], 0)} M acciones = {_price_display(fundamentals['dps'], currency)}", "high", medians, percentiles),
            _metric_item("dividend_coverage", "Cobertura del dividendo (FCF)", fundamentals["dividend_coverage"], fmt_x(fundamentals["dividend_coverage"]), "dividendo-sostenible",
                         f"FCF {fmt_compact_money(fundamentals['fcf'], currency)} / dividendos {fmt_compact_money(fundamentals['dividends_paid'], currency)} = {fmt_x(fundamentals['dividend_coverage'])}" if fundamentals["dividend_coverage"] else "No reparte dividendo o no hay FCF positivo.", "high", medians, percentiles),
        ],
        "risk": [
            _item("beta", "Beta", risk.get("beta"), fmt_num(risk.get("beta"), 2), "beta",
                  f"Sensibilidad frente al S&P 500 calculada con 2 años de datos simulados: {fmt_num(risk.get('beta'), 2)}", better="neutral"),
            _item("volatility", "Volatilidad anual", risk.get("volatility"), fmt_pct(risk.get("volatility")), "volatilidad",
                  f"Desviación típica de los retornos diarios del último año, anualizada: {fmt_pct(risk.get('volatility'))}", better="low"),
            _item("max_drawdown", "Máxima caída (5 años)", risk.get("max_drawdown"), fmt_pct(risk.get("max_drawdown")), "max-drawdown",
                  f"Peor caída desde un máximo hasta un mínimo posterior: {fmt_pct(risk.get('max_drawdown'))}", better="high"),
            _item("sharpe", "Sharpe", risk.get("sharpe"), fmt_num(risk.get("sharpe"), 2), "sharpe",
                  f"(Retorno anual − {fmt_pct(RISK_FREE)}) / volatilidad = {fmt_num(risk.get('sharpe'), 2)}", better="high"),
            _item("sortino", "Sortino", risk.get("sortino"), fmt_num(risk.get("sortino"), 2), "sortino",
                  f"(Retorno anual − {fmt_pct(RISK_FREE)}) / desviación a la baja = {fmt_num(risk.get('sortino'), 2)}", better="high"),
            _item("var95", "VaR 95 % (1 día)", risk.get("var95"), fmt_pct(risk.get("var95")), "var",
                  f"En 1 de cada 20 sesiones, la pérdida diaria podría superar {fmt_pct(risk.get('var95'))}", better="high"),
            _item("rsi", "RSI (14)", risk.get("rsi"), fmt_num(risk.get("rsi"), 1), "rsi",
                  f"RSI de 14 sesiones: {fmt_num(risk.get('rsi'), 1)}. Por encima de 70, sobrecompra; por debajo de 30, sobreventa.", better="neutral"),
            _item("ma50", "Media 50", risk.get("ma50"), _price_display(risk.get("ma50"), currency), "media-movil",
                  f"Precio medio de las últimas 50 sesiones: {_price_display(risk.get('ma50'), currency)}", better="neutral"),
            _item("ma200", "Media 200", risk.get("ma200"), _price_display(risk.get("ma200"), currency), "media-movil",
                  f"Precio medio de las últimas 200 sesiones: {_price_display(risk.get('ma200'), currency)}", better="neutral"),
            _item("high52", "Máximo 52 semanas", risk.get("high52"), _price_display(risk.get("high52"), currency), "volatilidad",
                  f"Precio máximo de las últimas 52 semanas: {_price_display(risk.get('high52'), currency)}", better="neutral"),
            _item("low52", "Mínimo 52 semanas", risk.get("low52"), _price_display(risk.get("low52"), currency), "volatilidad",
                  f"Precio mínimo de las últimas 52 semanas: {_price_display(risk.get('low52'), currency)}", better="neutral"),
        ],
    }

    profile = {
        "description": spec["description"],
        "moat": spec["moat"],
        "risks": spec["risks"],
        "employees": spec["employees"],
        "founded": spec["founded"],
        "ceo": spec["ceo"],
        "country": spec["country"],
        "exchange": spec["exchange"],
        "currency": currency,
        "sector": spec["sector"],
        "industry": spec["industry"],
        "website": spec["website"],
    }

    quote = {
        "price": spec["price"],
        "change": spec["price"] * spec["change_pct"],
        "changePct": spec["change_pct"],
        "previousClose": spec["price"] / (1 + spec["change_pct"]),
        "open": spec["price"] * (1 - spec["change_pct"] * 0.3),
        "dayLow": spec["price"] * 0.985,
        "dayHigh": spec["price"] * 1.018,
        "volume": spec["volume"],
        "avgVolume": spec["avg_volume"],
        "high52": risk.get("high52"),
        "low52": risk.get("low52"),
        "marketCap": fundamentals["market_cap"],
        "currency": currency,
        "asOf": _as_of(),
        "marketStatus": market_status(),
    }

    related_news = [
        item for item in editorial.NEWS if spec["ticker"] in item.get("tickers", [])
    ][:3]

    return {
        **summary,
        "profile": profile,
        "quote": quote,
        "stats": stats,
        "health": health,
        "fairValueDetail": fair,
        "financials": _financials(spec, fundamentals),
        "history": history,
        "signals": _signals(spec, fundamentals, medians, risk),
        "peers": peers,
        "news": related_news,
        "fundamentals": {key: round(value, 4) if isinstance(value, float) else value for key, value in fundamentals.items()},
    }


# ---------------------------------------------------------------------------
# Otros activos
# ---------------------------------------------------------------------------

def _other_summary(spec: dict, risk: dict, history: list[dict]) -> dict:
    asset_type = spec["type"]
    currency = spec.get("currency", "USD")
    price = spec["price"]
    change_pct = spec.get("change_pct", 0)
    change = spec.get("change_pp") if asset_type == "bond" else price * change_pct
    market_cap = spec.get("market_cap") or spec.get("aum")
    tags = []
    if asset_type == "etf":
        tags.append("ETF")
        if spec.get("ter", 1) <= 0.003:
            tags.append("Bajo coste")
    elif asset_type == "index":
        tags.append("Índice")
    elif asset_type == "crypto":
        tags.append("Cripto")
    elif asset_type == "bond":
        tags.append("Renta fija")
    elif asset_type == "commodity":
        tags.append(spec.get("category", "Materia prima"))
    elif asset_type == "currency":
        tags.append("Divisa")
    return {
        "ticker": spec["ticker"],
        "name": spec["name"],
        "type": asset_type,
        "exchange": spec.get("exchange", ""),
        "currency": currency,
        "country": spec.get("country", ""),
        "sector": spec.get("category", ""),
        "industry": spec.get("category", ""),
        "price": price,
        "change": change,
        "changePct": change_pct,
        "changePp": spec.get("change_pp"),
        "volume": None,
        "avgVolume": None,
        "marketCap": market_cap,
        "marketCapUsd": (market_cap or 0) * FX_TO_USD.get(currency, 1.0) if market_cap else None,
        "pe": None,
        "forwardPe": None,
        "peg": None,
        "pb": None,
        "ps": None,
        "evEbitda": None,
        "fcfYield": None,
        "roe": None,
        "dividendYield": spec.get("yield"),
        "payout": None,
        "revenueGrowth": None,
        "epsGrowth": None,
        "beta": risk.get("beta"),
        "volatility": risk.get("volatility"),
        "maxDrawdown": risk.get("max_drawdown"),
        "sharpe": risk.get("sharpe"),
        "sortino": risk.get("sortino"),
        "var95": risk.get("var95"),
        "rsi": risk.get("rsi"),
        "ma50": risk.get("ma50"),
        "ma200": risk.get("ma200"),
        "ret1y": risk.get("ret1y"),
        "ret3y": risk.get("ret3y"),
        "ret5y": risk.get("ret5y"),
        "high52": risk.get("high52"),
        "low52": risk.get("low52"),
        "range52": risk.get("range52"),
        "score": None,
        "scoreLabel": None,
        "fairValue": None,
        "fairValueUpside": None,
        "fairValueLabel": None,
        "analystTarget": None,
        "analystUpside": None,
        "description": spec.get("description", ""),
        "tags": tags[:3],
        "spark": [point["c"] for point in history[-30:]],
        "isBank": False,
    }


def _other_detail(spec: dict, summary: dict, risk: dict, history: list[dict]) -> dict:
    asset_type = spec["type"]
    currency = spec.get("currency", "USD")
    is_yield = asset_type == "bond"
    profile = {
        "description": spec.get("description", ""),
        "category": spec.get("category", ""),
        "country": spec.get("country", ""),
        "exchange": spec.get("exchange", ""),
        "currency": currency,
    }
    if asset_type == "etf":
        profile.update({
            "ter": spec.get("ter"),
            "aum": spec.get("aum"),
            "yield": spec.get("yield"),
            "benchmark": spec.get("benchmark"),
            "holdings": spec.get("holdings", []),
            "inception": spec.get("inception"),
            "riskLevel": spec.get("risk"),
        })
    elif asset_type == "crypto":
        profile.update({"marketCap": spec.get("market_cap"), "supply": spec.get("supply")})
    elif asset_type == "currency":
        profile.update({"base": spec.get("base"), "quote": spec.get("quote")})
    elif asset_type == "commodity":
        profile.update({"unit": spec.get("unit")})
    elif asset_type == "bond":
        profile.update({
            "duration": spec.get("duration"),
            "maturity": spec.get("maturity"),
            "issuer": spec.get("issuer"),
            "rating": spec.get("rating"),
        })

    quote = {
        "price": spec["price"],
        "change": summary["change"],
        "changePct": summary["changePct"],
        "changePp": spec.get("change_pp"),
        "high52": risk.get("high52"),
        "low52": risk.get("low52"),
        "currency": currency,
        "asOf": _as_of(),
        "marketStatus": market_status(),
        "isYield": is_yield,
    }

    stats: dict[str, list[dict]] = {}
    if asset_type == "etf":
        stats["etf"] = [
            _item("ter", "TER", spec.get("ter"), fmt_pct(spec.get("ter"), 2), "ter",
                  f"Coste anual de gestión: {fmt_pct(spec.get('ter'), 2)}. Sobre 10.000 €, unos {fmt_num((spec.get('ter') or 0) * 10_000, 0)} € al año.", better="low"),
            _item("aum", "Patrimonio (AUM)", spec.get("aum"), fmt_compact_money(spec.get("aum"), currency), "etf",
                  f"Patrimonio gestionado: {fmt_compact_money(spec.get('aum'), currency)}. Un AUM alto suele facilitar liquidez.", better="high"),
            _item("yield", "Rentabilidad por dividendo", spec.get("yield"), fmt_pct(spec.get("yield")), "dividend-yield",
                  f"Dividendos repartidos en el último año: {fmt_pct(spec.get('yield'))}", better="high"),
            _item("benchmark", "Índice de referencia", None, spec.get("benchmark", "—"), "etf",
                  "Índice que el ETF intenta replicar. Revisa su composición y su metodología.", better="neutral"),
        ]
    elif asset_type == "bond":
        stats["bond"] = [
            _item("yield", "Rendimiento", spec["price"], f"{fmt_num(spec['price'], 3)} %", "riesgo-tipos",
                  f"Rendimiento del bono a {spec.get('maturity')}: {fmt_num(spec['price'], 3)} %. Si sube el rendimiento, el precio del bono baja.", better="high"),
            _item("change_pp", "Variación del rendimiento", spec.get("change_pp"), f"{fmt_num(spec.get('change_pp'), 3)} pp", "riesgo-tipos",
                  f"El rendimiento ha cambiado {fmt_num(spec.get('change_pp'), 3)} puntos porcentuales en la última sesión.", better="neutral"),
            _item("duration", "Duración", spec.get("duration"), fmt_num(spec.get("duration"), 1), "riesgo-tipos",
                  f"Duración aproximada de {fmt_num(spec.get('duration'), 1)} años. Una subida de tipos de 1 pp podría hacer caer el precio alrededor de {fmt_num(spec.get('duration'), 1)} %.", better="low"),
            _item("maturity", "Vencimiento", None, spec.get("maturity", "—"), "riesgo-tipos",
                  "Plazo hasta el vencimiento. A mayor plazo, normalmente mayor sensibilidad a los tipos.", better="neutral"),
            _item("rating", "Calificación", None, spec.get("rating", "—"), "riesgo-liquidez",
                  f"Calificación del emisor: {spec.get('rating')}. No es una garantía de pago, pero ayuda a comparar riesgo de crédito.", better="neutral"),
        ]
    elif asset_type == "crypto":
        stats["crypto"] = [
            _item("market_cap", "Capitalización", spec.get("market_cap"), fmt_compact_money(spec.get("market_cap"), "USD"), "volatilidad",
                  f"Capitalización estimada: {fmt_compact_money(spec.get('market_cap'), 'USD')}. Es una medida del tamaño, no del valor.", better="high"),
            _item("supply", "Oferta circulante", None, spec.get("supply", "—"), "volatilidad",
                  "Cantidad de tokens en circulación. La escasez no garantiza valor si no hay demanda.", better="neutral"),
        ]
    elif asset_type == "currency":
        stats["currency"] = [
            _item("base", "Divisa base", None, spec.get("base", "—"), "riesgo-divisa",
                  "La divisa que se compra o vende. En EUR/USD, el euro es la base.", better="neutral"),
            _item("quote", "Divisa cotizada", None, spec.get("quote", "—"), "riesgo-divisa",
                  "La divisa en la que se expresa el precio. En EUR/USD, el dólar es la cotizada.", better="neutral"),
            _item("correlation", "Correlación con el S&P 500", risk.get("correlation"), fmt_num(risk.get("correlation"), 2), "correlacion",
                  f"Correlación histórica con el S&P 500: {fmt_num(risk.get('correlation'), 2)}. Cerca de 0 implica poca relación lineal.", better="neutral"),
        ]
    elif asset_type == "commodity":
        stats["commodity"] = [
            _item("unit", "Unidad", None, spec.get("unit", "—"), "volatilidad",
                  "Unidad en la que se cotiza la materia prima. No es una acción: no genera beneficios ni dividendos.", better="neutral"),
            _item("category", "Categoría", None, spec.get("category", "—"), "volatilidad",
                  "Familia de la materia prima. Energía, metales y agrícolas tienen dinámicas distintas.", better="neutral"),
        ]

    stats["performance"] = [
        _item("ret1y", "Retorno 1 año", risk.get("ret1y"), fmt_pct(risk.get("ret1y"), signed=True), "cagr",
              f"Variación del precio en los últimos 12 meses: {fmt_pct(risk.get('ret1y'), signed=True)}", better="high"),
        _item("ret3y", "Retorno anualizado 3 años", risk.get("ret3y"), fmt_pct(risk.get("ret3y"), signed=True), "cagr",
              f"Tasa anual compuesta de los últimos 3 años: {fmt_pct(risk.get('ret3y'), signed=True)}", better="high"),
        _item("ret5y", "Retorno anualizado 5 años", risk.get("ret5y"), fmt_pct(risk.get("ret5y"), signed=True), "cagr",
              f"Tasa anual compuesta de los últimos 5 años: {fmt_pct(risk.get('ret5y'), signed=True)}", better="high"),
        _item("volatility", "Volatilidad anual", risk.get("volatility"), fmt_pct(risk.get("volatility")), "volatilidad",
              f"Desviación típica anualizada: {fmt_pct(risk.get('volatility'))}", better="low"),
        _item("max_drawdown", "Máxima caída (5 años)", risk.get("max_drawdown"), fmt_pct(risk.get("max_drawdown")), "max-drawdown",
              f"Peor caída desde un máximo: {fmt_pct(risk.get('max_drawdown'))}", better="high"),
        _item("sharpe", "Sharpe", risk.get("sharpe"), fmt_num(risk.get("sharpe"), 2), "sharpe",
              f"Retorno ajustado por volatilidad: {fmt_num(risk.get('sharpe'), 2)}", better="high"),
        _item("beta", "Beta vs S&P 500", risk.get("beta"), fmt_num(risk.get("beta"), 2), "beta",
              f"Sensibilidad al mercado: {fmt_num(risk.get('beta'), 2)}", better="neutral"),
        _item("rsi", "RSI (14)", risk.get("rsi"), fmt_num(risk.get("rsi"), 1), "rsi",
              f"RSI de 14 sesiones: {fmt_num(risk.get('rsi'), 1)}", better="neutral"),
    ]

    related_news = [item for item in editorial.NEWS if spec["ticker"] in item.get("tickers", [])][:3]

    return {
        **summary,
        "profile": profile,
        "quote": quote,
        "stats": stats,
        "health": None,
        "fairValueDetail": None,
        "financials": [],
        "history": history,
        "signals": [],
        "peers": [],
        "news": related_news,
    }


# ---------------------------------------------------------------------------
# Construcción global
# ---------------------------------------------------------------------------

FIELD_ALIASES = {
    "debt_equity": "debtEquity",
    "net_margin": "netMargin",
    "gross_margin": "grossMargin",
    "operating_margin": "operatingMargin",
    "revenue_growth": "revenueGrowth",
    "eps_growth": "epsGrowth",
    "forward_eps_growth": "forwardEpsGrowth",
    "dividend_yield": "dividendYield",
    "fcf_yield": "fcfYield",
    "net_debt_ebitda": "netDebtEbitda",
    "current_ratio": "currentRatio",
    "quick_ratio": "quickRatio",
    "interest_coverage": "interestCoverage",
    "forward_pe": "forwardPe",
    "ev_ebitda": "evEbitda",
    "ev_sales": "evSales",
    "earnings_yield": "earningsYield",
    "market_cap_usd": "marketCapUsd",
    "max_drawdown": "maxDrawdown",
    "ret_1y": "ret1y",
    "ret_3y": "ret3y",
    "ret_5y": "ret5y",
    "analyst_upside": "analystUpside",
    "analyst_count": "analystCount",
    "dividend_growth": "dividendGrowth5y",
    "institutions": "institutionsPct",
}


def _filter_field(name: str) -> str:
    return FIELD_ALIASES.get(name, name)


def _apply_filters(stocks: list[dict], filters: dict | None) -> list[dict]:
    filters = filters or {}
    result = []
    for stock in stocks:
        ok = True
        for key, value in filters.items():
            if value is None:
                continue
            if key.endswith("_min"):
                field = _filter_field(key[:-4])
                current = stock.get(field)
                if current is None or current < value:
                    ok = False
                    break
            elif key.endswith("_max"):
                field = _filter_field(key[:-4])
                current = stock.get(field)
                if current is None or current > value:
                    ok = False
                    break
        if ok:
            result.append(stock)
    return result


@lru_cache(maxsize=1)
def build_universe() -> dict[str, Any]:
    # Índices primero: el S&P 500 se usa como benchmark de todos los activos.
    spx_spec = next(spec for spec in universe.INDICES if spec["ticker"] == "SPX")
    benchmark = make_history(
        spx_spec["ticker"], spx_spec["price"], spx_spec["cagr"], spx_spec["vol"],
    )
    indices = []
    index_history: dict[str, list[dict]] = {"SPX": benchmark}
    for spec in universe.INDICES:
        if spec["ticker"] == "SPX":
            history = benchmark
        else:
            history = make_history(
                spec["ticker"], spec["price"], spec["cagr"], spec["vol"],
                beta=BETA_TARGETS.get(spec["ticker"], 0.9),
                benchmark=benchmark,
            )
            index_history[spec["ticker"]] = history
        indices.append((spec, history))

    stocks = []
    for spec in universe.STOCKS:
        history = make_history(
            spec["ticker"], spec["price"], spec["cagr"], spec["vol"],
            beta=spec["beta_input"], benchmark=benchmark,
        )
        risk = risk_profile(history, benchmark)
        fundamentals = _stock_fundamentals(spec)
        health = health_score({**fundamentals, "beta": risk.get("beta") or spec["beta_input"]}, spec["is_bank"])
        stocks.append({
            "spec": spec,
            "history": history,
            "risk": risk,
            "fundamentals": fundamentals,
            "health": health,
        })

    # Medianas por sector y percentiles.
    sector_values: dict[str, dict[str, list[float]]] = {}
    metric_keys = ["pe", "forward_pe", "peg", "pb", "ps", "ev_ebitda", "fcf_yield", "earnings_yield",
                   "roe", "roa", "roic", "gross_margin", "operating_margin", "net_margin",
                   "debt_equity", "net_debt_ebitda", "current_ratio", "quick_ratio", "interest_coverage",
                   "revenue_growth", "eps_growth", "forward_eps_growth", "dividend_yield", "payout", "dividend_coverage"]
    for item in stocks:
        sector = item["spec"]["sector"]
        bucket = sector_values.setdefault(sector, {key: [] for key in metric_keys})
        for key in metric_keys:
            value = item["fundamentals"].get(key)
            if value is not None:
                bucket[key].append(value)

    sector_medians = {
        sector: {key: median(values) for key, values in bucket.items()}
        for sector, bucket in sector_values.items()
    }

    stock_summaries: list[dict] = []
    stock_details: dict[str, dict] = {}
    for item in stocks:
        spec = item["spec"]
        fundamentals = item["fundamentals"]
        risk = item["risk"]
        health = item["health"]
        medians = sector_medians.get(spec["sector"], {})
        fair = fair_value(
            price=spec["price"],
            eps=fundamentals.get("eps"),
            fcf_per_share=safe_div(fundamentals.get("fcf"), spec["shares"]),
            dividend_per_share=fundamentals.get("dps"),
            growth=spec["revenue_growth"],
            sector_pe=medians.get("pe"),
        )
        summary = _summary_from_stock(spec, fundamentals, risk, item["history"], health, fair)
        stock_summaries.append(summary)

    # Percentiles y detalles después de tener todas las medianas.
    for item in stocks:
        spec = item["spec"]
        fundamentals = item["fundamentals"]
        risk = item["risk"]
        health = item["health"]
        medians = sector_medians.get(spec["sector"], {})
        percentiles = {}
        for key in metric_keys:
            better = "low" if key in {"pe", "forward_pe", "peg", "pb", "ps", "ev_ebitda", "debt_equity", "net_debt_ebitda", "payout"} else "high"
            values = [other["fundamentals"].get(key) for other in stocks if other["spec"]["sector"] == spec["sector"]]
            percentiles[key] = percentile_rank(fundamentals.get(key), values, better == "high")
        fair = fair_value(
            price=spec["price"],
            eps=fundamentals.get("eps"),
            fcf_per_share=safe_div(fundamentals.get("fcf"), spec["shares"]),
            dividend_per_share=fundamentals.get("dps"),
            growth=spec["revenue_growth"],
            sector_pe=medians.get("pe"),
        )
        peers = [
            summary for summary in stock_summaries
            if summary["ticker"] in spec["peers"] and summary["ticker"] != spec["ticker"]
        ][:3]
        summary = next(s for s in stock_summaries if s["ticker"] == spec["ticker"])
        detail = _stock_detail(spec, summary, fundamentals, risk, item["history"], health, fair, medians, percentiles, peers)
        stock_details[spec["ticker"]] = detail

    # Otros activos.
    other_summaries: list[dict] = []
    other_details: dict[str, dict] = {}
    for spec, history in indices:
        risk = risk_profile(history, benchmark)
        summary = _other_summary(spec, risk, history)
        other_summaries.append(summary)
        other_details[spec["ticker"]] = _other_detail(spec, summary, risk, history)

    for group in (universe.ETFS, universe.CRYPTO, universe.CURRENCIES, universe.COMMODITIES, universe.BONDS):
        for spec in group:
            history = make_history(
                spec["ticker"], spec["price"], spec["cagr"], spec["vol"],
                beta=BETA_TARGETS.get(spec["ticker"], 0.5),
                benchmark=benchmark,
            )
            risk = risk_profile(history, benchmark)
            summary = _other_summary(spec, risk, history)
            other_summaries.append(summary)
            other_details[spec["ticker"]] = _other_detail(spec, summary, risk, history)

    all_summaries = stock_summaries + other_summaries
    all_details = {**stock_details, **other_details}

    # Sectores y amplitud.
    sector_perf: dict[str, list[float]] = {}
    for stock in stock_summaries:
        sector_perf.setdefault(stock["sector"], []).append(stock["changePct"])
    sectors = [
        {"name": name, "changePct": sum(values) / len(values), "count": len(values)}
        for name, values in sector_perf.items()
    ]
    sectors.sort(key=lambda item: item["changePct"], reverse=True)

    advancers = sum(1 for stock in stock_summaries if stock["changePct"] > 0)
    decliners = sum(1 for stock in stock_summaries if stock["changePct"] < 0)
    unchanged = len(stock_summaries) - advancers - decliners

    # Pantallas.
    screens = []
    for screen in editorial.SCREENS:
        matches = _apply_filters(stock_summaries, screen["filters"])
        matches = sorted(matches, key=lambda item: item.get("score") or 0, reverse=True)[:4]
        screens.append({**screen, "tickers": [item["ticker"] for item in matches], "results": matches})

    top_gainers = sorted(stock_summaries, key=lambda item: item["changePct"], reverse=True)[:5]
    top_losers = sorted(stock_summaries, key=lambda item: item["changePct"])[:5]

    return {
        "summaries": all_summaries,
        "details": all_details,
        "stocks": stock_summaries,
        "sectors": sectors,
        "breadth": {"advancers": advancers, "decliners": decliners, "unchanged": unchanged},
        "screens": screens,
        "topGainers": top_gainers,
        "topLosers": top_losers,
    }


def _group(assets: list[dict], asset_type: str) -> list[dict]:
    return [asset for asset in assets if asset["type"] == asset_type]


def get_bootstrap() -> dict:
    universe_data = build_universe()
    summaries = universe_data["summaries"]
    return {
        "meta": {
            "asOf": _as_of(),
            "demo": True,
            "universeSize": len(summaries),
            "currency": "USD",
            "marketStatus": market_status(),
            "disclaimer": "Precios, fundamentales y noticias simulados con fines educativos. No son cotizaciones reales ni asesoramiento financiero.",
            "version": "1.0.0",
        },
        "market": {
            "indices": _group(summaries, "index"),
            "stocks": _group(summaries, "stock"),
            "etfs": _group(summaries, "etf"),
            "crypto": _group(summaries, "crypto"),
            "currencies": _group(summaries, "currency"),
            "commodities": _group(summaries, "commodity"),
            "bonds": _group(summaries, "bond"),
        },
        "sectors": universe_data["sectors"],
        "breadth": universe_data["breadth"],
        "screens": universe_data["screens"],
        "topGainers": universe_data["topGainers"],
        "topLosers": universe_data["topLosers"],
        "news": editorial.NEWS[:6],
        "calendar": editorial.CALENDAR[:8],
        "principles": editorial.PRINCIPLES,
        "proMap": editorial.PRO_MAP,
        "glossaryCategories": glossary.CATEGORIES,
        "guides": [{key: guide[key] for key in ("slug", "title", "subtitle", "category", "read_time")} for guide in editorial.GUIDES],
    }


def get_asset(ticker: str) -> dict | None:
    return build_universe()["details"].get(ticker.upper())


def get_screener(filters: dict | None = None, sort: str = "marketCapUsd", order: str = "desc", query: str = "", sector: str = "") -> dict:
    stocks = list(build_universe()["stocks"])
    if query:
        needle = query.lower().strip()
        stocks = [stock for stock in stocks if needle in stock["ticker"].lower() or needle in stock["name"].lower()]
    if sector:
        stocks = [stock for stock in stocks if stock["sector"] == sector]
    stocks = _apply_filters(stocks, filters)
    reverse = order != "asc"
    if sort:
        present = [item for item in stocks if item.get(sort) is not None]
        missing = [item for item in stocks if item.get(sort) is None]
        present.sort(key=lambda item: item.get(sort), reverse=reverse)
        stocks = present + missing
    return {"count": len(stocks), "results": stocks, "filters": filters or {}}


def get_glossary() -> dict:
    return {"categories": glossary.CATEGORIES, "entries": glossary.GLOSSARY, "count": len(glossary.GLOSSARY)}


def get_news() -> list[dict]:
    return editorial.NEWS


def get_calendar() -> list[dict]:
    return editorial.CALENDAR


def get_guides() -> list[dict]:
    return editorial.GUIDES


def get_guide(slug: str) -> dict | None:
    for guide in editorial.GUIDES:
        if guide["slug"] == slug:
            return guide
    return None


def get_pro_map() -> dict:
    return {"map": editorial.PRO_MAP, "principles": editorial.PRINCIPLES}
