"""Servidor de Meridiano.

FastAPI sirve la API y el frontend estático. El modo de datos se controla con
``MERIDIAN_DATA_MODE``:

- ``auto`` (por defecto): usa el snapshot real si existe y degrada a demo.
- ``live``: intenta datos reales; si el snapshot no existe, la API sigue
  respondiendo con demo y lo declara.
- ``demo``: fuerza el universo simulado (útil para tests sin red).

El snapshot real se genera con ``python scripts/refresh_live.py``.
"""

from __future__ import annotations

import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from meridiano import accounts, data, editorial, live

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
DATA_MODE = os.getenv("MERIDIAN_DATA_MODE", "auto").lower()
if DATA_MODE not in {"auto", "live", "demo"}:
    DATA_MODE = "auto"
LIVE_ONDEMAND = os.getenv("MERIDIAN_LIVE_ONDEMAND", "1") not in {"0", "false", "no"}
STORE = live.LiveStore(WEB_DIR / "data" / "live", mode=DATA_MODE)
ACCOUNTS = accounts.AccountStore(
    os.getenv("MERIDIAN_DB", BASE_DIR / "data" / "meridiano.db")
)
SESSION_COOKIE = "meridiano_session"
SESSION_MAX_AGE = accounts.SESSION_DAYS * 24 * 3600

app = FastAPI(
    title="Meridiano API",
    description=(
        "Datos de mercado reales de Yahoo Finance con explicaciones educativas. "
        "Fuente gratuita, no oficial y con retraso; no es asesoramiento financiero."
    ),
    version="1.2.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.add_middleware(GZipMiddleware, minimum_size=800)


@app.middleware("http")
async def cache_policy(request: Request, call_next):
    """Evita que el navegador reutilice JS/CSS antiguos tras una actualización.

    Los recursos estáticos se revalidan con el ETag del servidor; las fuentes,
    que no cambian, se cachean de forma agresiva.
    """
    response = await call_next(request)
    path = request.url.path.lower()
    if path.startswith("/fonts/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path == "/" or path.endswith((".html", ".js", ".css", ".json")):
        response.headers["Cache-Control"] = "no-cache"
    return response


_on_demand: dict[str, dict] = {}
_on_demand_lock = threading.Lock()
_options_cache: dict[tuple[str, str], tuple[float, dict]] = {}
_options_lock = threading.Lock()
OPTIONS_TTL_SECONDS = 600
_quote_cache: dict[str, tuple[float, dict]] = {}
_quote_lock = threading.Lock()
QUOTE_TTL_SECONDS = live.QUOTE_CACHE_SECONDS
_refresh_lock = threading.Lock()


def _error(message: str, status: int = 404) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class AlertIn(BaseModel):
    ticker: str = Field(min_length=1, max_length=15)
    direction: Literal["above", "below"]
    target: float = Field(gt=0)
    note: str = Field(default="", max_length=accounts.MAX_NOTE)


def _session_token(request: Request) -> str | None:
    return request.cookies.get(SESSION_COOKIE)


def _current_user(request: Request) -> dict | None:
    return ACCOUNTS.user_for_token(_session_token(request))


def _require_user(request: Request) -> dict:
    user = _current_user(request)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Inicia sesión para guardar y consultar alertas.",
        )
    return user


def _set_session(response: JSONResponse, token: str, request: Request) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )


def _price_map() -> dict[str, float]:
    """Último precio disponible por ticker, sin salir a la red."""
    prices: dict[str, float] = {}
    for group in (STORE.bootstrap().get("market") or {}).values():
        for asset in group or []:
            try:
                value = float(asset.get("price"))
            except (TypeError, ValueError):
                continue
            ticker = str(asset.get("ticker") or "").upper()
            if ticker and value > 0:
                prices[ticker] = value
    return prices


@app.get("/api/health")
def health() -> dict:
    status = STORE.status()
    return {
        "status": "ok",
        "demo": status["demo"],
        "dataMode": status["dataMode"],
        "liveAvailable": status["liveAvailable"],
        "provider": status["provider"],
        "assets": status["assets"],
        "snapshotAgeSeconds": status["snapshotAgeSeconds"],
        "realtime": {
            "enabled": DATA_MODE != "demo",
            "mode": "polling",
            "refreshSeconds": live.QUOTE_REFRESH_SECONDS,
            "listRefreshSeconds": live.QUOTE_REFRESH_LIST_SECONDS,
            "cacheSeconds": live.QUOTE_CACHE_SECONDS,
        },
        "version": "1.2.0",
    }


@app.get("/api/status")
def status() -> dict:
    return STORE.status()


@app.get("/api/sources")
def sources() -> dict:
    payload = STORE.sources()
    payload["realtime"] = {
        "enabled": DATA_MODE != "demo",
        "mode": "polling",
        "refreshSeconds": live.QUOTE_REFRESH_SECONDS,
        "listRefreshSeconds": live.QUOTE_REFRESH_LIST_SECONDS,
        "cacheSeconds": live.QUOTE_CACHE_SECONDS,
        "quoteDelay": live.QUOTE_DELAY,
    }
    payload["cryptoRealtime"] = {
        "provider": "Binance",
        "transport": "websocket",
        "endpoint": "wss://stream.binance.com:443",
        "assets": ["BTC", "ETH", "SOL", "XRP", "ADA"],
        "interval": "tick",
        "changeWindow": "24 h",
        "fallback": "Yahoo Finance cada 15-30 s",
        "requiresAccount": False,
    }
    return payload


@app.get("/api/bootstrap")
def bootstrap() -> dict:
    return STORE.bootstrap()


@app.get("/api/assets/{ticker}")
def asset(ticker: str) -> dict:
    key = ticker.upper().strip()
    result = STORE.asset(key)
    if result is not None:
        return result

    if LIVE_ONDEMAND and DATA_MODE != "demo":
        with _on_demand_lock:
            cached = _on_demand.get(key)
        if cached is not None:
            return cached
        try:
            built = live.build_live_asset(key)
        except Exception:  # noqa: BLE001 - se traduce a 404
            built = None
        if built is not None:
            with _on_demand_lock:
                _on_demand[key] = built
            return built

    raise HTTPException(
        status_code=404,
        detail=(
            f"No existe el activo {key} en el universo de Meridiano. "
            "En modo real puedes probar con un ticker de Yahoo Finance."
        ),
    )


@app.get("/api/assets/{ticker}/options")
def asset_options(
    ticker: str,
    expiry: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> dict:
    """Cadena de opciones bajo demanda, con caché corta para no repetir descargas."""
    if DATA_MODE == "demo":
        raise HTTPException(
            status_code=409,
            detail="Las opciones requieren datos reales. Cambia MERIDIAN_DATA_MODE a auto o live.",
        )
    key = ticker.upper().strip()
    if not re.fullmatch(r"[A-Z0-9.^=\-]{1,15}", key):
        raise HTTPException(status_code=404, detail="Ticker no válido.")
    cache_key = (key, expiry or "")
    with _options_lock:
        cached = _options_cache.get(cache_key)
    if cached and time.time() - cached[0] < OPTIONS_TTL_SECONDS:
        return cached[1]
    try:
        payload = live.build_options_profile(key, expiry)
    except live.LiveDataError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as error:  # noqa: BLE001 - se traduce a error de proveedor
        raise HTTPException(
            status_code=502,
            detail=(
                "No hemos podido descargar la cadena de opciones de Yahoo Finance. "
                "Puede que el activo no tenga opciones o que la fuente esté limitando las peticiones."
            ),
        ) from error
    with _options_lock:
        _options_cache[cache_key] = (time.time(), payload)
    return payload


@app.get("/api/quotes")
def quotes(tickers: str = Query("", max_length=800)) -> dict:
    """Cotizaciones ligeras para refrescar la interfaz sin rehacer el snapshot.

    El servidor cachea cada símbolo unos segundos. La respuesta declara siempre
    el proveedor, la hora de la cotización y el retraso: no se presenta como un
    feed en tiempo real licenciado.
    """
    if DATA_MODE == "demo":
        raise HTTPException(
            status_code=409,
            detail="Las cotizaciones automáticas requieren datos reales. Cambia MERIDIAN_DATA_MODE a auto o live.",
        )
    keys: list[str] = []
    seen: set[str] = set()
    for raw in tickers.split(","):
        key = raw.strip().upper()
        if not key or key in seen or not re.fullmatch(r"[A-Z0-9.^=\-]{1,15}", key):
            continue
        seen.add(key)
        keys.append(key)
        if len(keys) >= live.QUOTE_MAX_TICKERS:
            break
    if not keys:
        raise HTTPException(status_code=400, detail="Indica al menos un ticker válido en «tickers».")

    now = time.time()
    cached: dict[str, dict] = {}
    missing: list[str] = []
    with _quote_lock:
        for key in keys:
            entry = _quote_cache.get(key)
            if entry and now - entry[0] < QUOTE_TTL_SECONDS:
                cached[key] = entry[1]
            else:
                missing.append(key)

    errors: dict[str, str] = {}
    fetched_at = None
    if missing:
        try:
            batch = live.build_quote_batch(missing)
        except Exception as error:  # noqa: BLE001 - se traduce a error de proveedor
            raise HTTPException(
                status_code=502,
                detail=(
                    "No hemos podido actualizar las cotizaciones de Yahoo Finance. "
                    "Se mantiene el último precio disponible."
                ),
            ) from error
        fetched_at = batch.get("fetchedAt")
        with _quote_lock:
            stamp = time.time()
            for key, quote in batch["quotes"].items():
                _quote_cache[key] = (stamp, quote)
        cached.update(batch["quotes"])
        errors = batch.get("errors") or {}

    return {
        "quotes": cached,
        "errors": errors,
        "fetchedAt": fetched_at
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": live.SOURCE_NAME,
        "sourceUrl": live.SOURCE_URL,
        "dataMode": "live",
        "delay": live.QUOTE_DELAY,
        "refreshSeconds": live.QUOTE_REFRESH_SECONDS,
        "listRefreshSeconds": live.QUOTE_REFRESH_LIST_SECONDS,
        "cacheSeconds": live.QUOTE_CACHE_SECONDS,
        "count": len(cached),
    }


@app.get("/api/screener")
def screener(request: Request, sort: str = "marketCapUsd", order: str = "desc") -> dict:
    reserved = {"sort", "order"}
    filters: dict[str, float] = {}
    for key, raw in request.query_params.items():
        if key in reserved:
            continue
        try:
            filters[key] = float(raw)
        except (TypeError, ValueError):
            continue
    query = str(request.query_params.get("q", ""))
    sector = str(request.query_params.get("sector", ""))
    filters.pop("q", None)
    filters.pop("sector", None)
    return STORE.screener(filters, sort=sort, order=order, query=query, sector=sector)


@app.get("/api/glossary")
def glossary() -> dict:
    return data.get_glossary()


@app.get("/api/glossary/{slug}")
def glossary_entry(slug: str) -> dict:
    from meridiano.glossary import GLOSSARY_BY_SLUG

    entry = GLOSSARY_BY_SLUG.get(slug)
    if entry is None:
        raise HTTPException(status_code=404, detail="Término no encontrado.")
    return entry


@app.get("/api/news")
def news() -> list[dict]:
    return STORE.news()


@app.get("/api/calendar")
def calendar() -> list[dict]:
    # El calendario macro es editorial; los resultados y dividendos sí salen
    # del snapshot real de Yahoo y se etiquetan como tales en la UI.
    return STORE.calendar()


@app.get("/api/guides")
def guides() -> list[dict]:
    return data.get_guides()


@app.get("/api/guides/{slug}")
def guide(slug: str) -> dict:
    result = data.get_guide(slug)
    if result is None:
        raise HTTPException(status_code=404, detail="Guía no encontrada.")
    return result


@app.get("/api/pro-map")
def pro_map() -> dict:
    return data.get_pro_map()


@app.post("/api/auth/register", status_code=201)
def register(payload: Credentials, request: Request) -> JSONResponse:
    try:
        user, token = ACCOUNTS.register(payload.email, payload.password)
    except accounts.AccountError as error:
        raise HTTPException(status_code=error.status, detail=error.message) from error
    response = JSONResponse({"user": user}, status_code=201)
    _set_session(response, token, request)
    return response


@app.post("/api/auth/login")
def login(payload: Credentials, request: Request) -> JSONResponse:
    try:
        user, token = ACCOUNTS.login(payload.email, payload.password)
    except accounts.AccountError as error:
        raise HTTPException(status_code=error.status, detail=error.message) from error
    response = JSONResponse({"user": user})
    _set_session(response, token, request)
    return response


@app.post("/api/auth/logout")
def logout(request: Request) -> JSONResponse:
    ACCOUNTS.logout(_session_token(request))
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@app.get("/api/auth/me")
def auth_me(request: Request) -> dict:
    return {"user": _current_user(request)}


@app.get("/api/alerts")
def list_alerts(request: Request) -> dict:
    user = _require_user(request)
    result = ACCOUNTS.evaluate_alerts(user["id"], _price_map())
    return {**result, "user": user}


@app.post("/api/alerts", status_code=201)
def create_alert(payload: AlertIn, request: Request) -> dict:
    user = _require_user(request)
    symbol = payload.ticker.strip().upper()
    if symbol not in _price_map():
        raise HTTPException(
            status_code=400,
            detail=(
                "Ese activo no tiene precio en el snapshot actual. "
                "Elige uno del universo de Meridiano."
            ),
        )
    try:
        alert = ACCOUNTS.create_alert(
            user["id"], symbol, payload.direction, payload.target, payload.note
        )
    except accounts.AccountError as error:
        raise HTTPException(status_code=error.status, detail=error.message) from error
    return {"alert": alert, "limit": accounts.MAX_ALERTS}


@app.delete("/api/alerts/{alert_id}")
def delete_alert(alert_id: int, request: Request) -> dict:
    user = _require_user(request)
    if not ACCOUNTS.delete_alert(user["id"], alert_id):
        raise HTTPException(status_code=404, detail="Alerta no encontrada.")
    return {"ok": True}


@app.post("/api/alerts/{alert_id}/reset")
def reset_alert(alert_id: int, request: Request) -> dict:
    user = _require_user(request)
    alert = ACCOUNTS.reset_alert(user["id"], alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alerta no encontrada.")
    return {"alert": alert}


@app.get("/api/search")
def search(q: str = Query("", min_length=0, max_length=80)) -> dict:
    payload = STORE.search(q)
    needle = q.strip()
    if needle and not payload["results"] and re.fullmatch(r"[A-Za-z0-9.^=\-]{1,15}", needle):
        payload["results"].append({
            "ticker": needle.upper(),
            "name": f"Buscar {needle.upper()} en Yahoo Finance",
            "type": "asset",
            "external": True,
            "dataMode": STORE.status().get("dataMode"),
        })
    return payload


def _refresh_job() -> None:
    with _refresh_lock:
        STORE.refresh(include_statements=True, include_news=True, include_pro=True)
    try:
        ACCOUNTS.evaluate_all(_price_map())
    except Exception:  # noqa: BLE001 - las alertas no deben romper el refresco
        pass


@app.post("/api/refresh")
def refresh() -> JSONResponse:
    if DATA_MODE == "demo":
        return JSONResponse(
            {"status": "disabled", "message": "El modo demo no actualiza datos reales."},
            status_code=409,
        )
    if STORE.status().get("refreshing"):
        return JSONResponse(
            {"status": "busy", "message": "Ya hay una actualización en curso."},
            status_code=202,
        )
    thread = threading.Thread(target=_refresh_job, name="meridiano-refresh", daemon=True)
    thread.start()
    return JSONResponse(
        {
            "status": "started",
            "message": "Actualización lanzada en segundo plano. Consulta /api/status para seguir el progreso.",
        },
        status_code=202,
    )


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
