/* Actualización automática de cotizaciones.
   Consulta solo los tickers visibles, actualiza el DOM sin re-renderizar y se
   detiene cuando la pestaña está oculta o el usuario pausa el refresco.
   No promete tiempo real: la etiqueta y el diálogo de fuentes explican el
   retraso de Yahoo Finance. */

import { loadQuotes, quotesEnabled } from "./data.js";
import { changeAbs, dateTimeShort, num, price } from "./format.js";
import { activeAlertTickers, checkLocalAlerts, getWatchlist } from "./store.js";
import { connectCrypto, cryptoTickers, disconnectCrypto, isCrypto } from "./crypto.js";

const STORAGE_KEY = "meridiano:auto-refresh";
const MAX_TICKERS = 30;
const FAST_MS = 15000;
const SLOW_MS = 30000;

const MARKET_STATE = {
  open: "Mercado abierto",
  closed: "Mercado cerrado",
  pre: "Antes de la apertura",
  post: "Después del cierre",
  unknown: "Estado no disponible",
};

const state = {
  timer: null,
  kick: null,
  tickers: [],
  paused: false,
  busy: false,
  lastKind: "idle",
  lastAt: null,
  lastPayload: null,
  dataMode: "demo",
  cryptoLive: false,
  failures: 0,
  lastAttemptAt: null,
  lastSuccessAt: null,
  lastError: "",
  lastErrorStatus: null,
  nextRetryAt: null,
};

function baseDelay() {
  return state.tickers.length <= 3 ? FAST_MS : SLOW_MS;
}

function retryDelay() {
  return Math.min(120000, baseDelay() * 2 ** Math.min(state.failures, 3));
}

function nextDelay() {
  return state.failures ? retryDelay() : baseDelay();
}

function errorCount() {
  return Object.keys(state.lastPayload?.errors || {}).length;
}

function retryText() {
  if (!state.nextRetryAt) return "";
  const seconds = Math.max(1, Math.ceil((state.nextRetryAt - Date.now()) / 1000));
  return ` Reintento en ${seconds} s.`;
}

function enabled() {
  try { return localStorage.getItem(STORAGE_KEY) !== "0"; } catch (error) { return true; }
}

function saveEnabled(on) {
  try { localStorage.setItem(STORAGE_KEY, on ? "1" : "0"); } catch (error) { /* sin almacenamiento */ }
}

function agoText(timestamp) {
  if (!timestamp) return "ahora";
  const seconds = Math.max(0, Math.round((Date.now() - timestamp) / 1000));
  if (seconds < 5) return "ahora";
  if (seconds < 60) return `hace ${seconds} s`;
  const minutes = Math.round(seconds / 60);
  return `hace ${minutes} min`;
}

function statusLabel(kind) {
  if (kind === "static") return "Snapshot";
  if (kind === "demo") return "Simulado";
  if (kind === "paused") return "Pausado";
  if (kind === "loading") return "Actualizando";
  if (kind === "partial") return "Datos parciales";
  if (kind === "limited") return "Límite";
  if (kind === "error") return "Sin conexión";
  return "En vivo";
}

function statusDetail(kind) {
  if (kind === "static") {
    return state.cryptoLive
      ? "El resto de la interfaz usa la última instantánea; cripto va en tiempo real vía Binance"
      : "Modo estático: no hay servidor para actualizar cotizaciones";
  }
  if (kind === "demo") return "Datos simulados: no hay cotizaciones reales que actualizar";
  if (kind === "paused") return "Actualización automática en pausa";
  if (kind === "loading") return "Consultando las cotizaciones visibles";
  if (kind === "limited") {
    return `La fuente o Cloudflare está limitando las consultas; se mantiene el último precio.${retryText()}`;
  }
  if (kind === "partial") {
    const failed = errorCount();
    return `${failed} ${failed === 1 ? "activo no se actualizó" : "activos no se actualizaron"}; se mantiene el último precio.${retryText()}`;
  }
  if (kind === "error") {
    return `No se pudieron actualizar las cotizaciones; se mantiene el último precio.${retryText()}`;
  }
  const cadence = `el resto se consulta cada ${baseDelay() / 1000} segundos`;
  if (state.cryptoLive) return `Cripto en tiempo real vía Binance; ${cadence}`;
  return `Última actualización ${agoText(state.lastAt)}; se consulta cada ${baseDelay() / 1000} segundos`;
}

function updateStatus(kind = state.lastKind) {
  state.lastKind = kind;
  const pill = document.getElementById("live-pill");
  const text = document.getElementById("live-pill-text");
  const ago = document.getElementById("live-pill-ago");
  if (!pill) return;
  const live = quotesEnabled() && (state.dataMode === "live" || state.dataMode === "mixed");
  pill.disabled = !live;
  pill.dataset.state = kind;
  pill.setAttribute("aria-pressed", String(!state.paused));
  if (text) text.textContent = statusLabel(kind);
  if (ago) ago.textContent = kind === "ok" || kind === "partial" ? ` · ${agoText(state.lastAt)}` : "";
  // El aria-label no incluye el contador relativo para no repetirlo cada 5 s.
  if (live) {
    const caveat = state.cryptoLive
      ? "Cripto va en tiempo real; acciones y ETFs pueden llegar con retraso."
      : "Yahoo Finance puede servir los precios con retraso.";
    const failed = errorCount();
    const failureNote = kind !== "partial" && failed
      ? ` ${failed} ${failed === 1 ? "activo no se actualizó" : "activos no se actualizaron"}.`
      : "";
    const detail = statusDetail(kind).replace(/\.$/, "");
    pill.setAttribute(
      "aria-label",
      `${detail}.${failureNote} Pulsa para ${state.paused ? "reanudar" : "pausar"} la actualización automática. ${caveat}`,
    );
    pill.title = `${detail}.${failureNote} Pulsa para ${state.paused ? "reanudar" : "pausar"}. ${caveat}`;
  } else {
    pill.setAttribute("aria-label", statusDetail(kind));
    pill.title = statusDetail(kind);
  }
}

function tickerSelector(ticker) {
  const safe = window.CSS?.escape ? window.CSS.escape(ticker) : ticker;
  return `[data-live-ticker="${safe}"]`;
}

function findIn(container, attribute) {
  return container.matches?.(`[${attribute}]`) ? container : container.querySelector(`[${attribute}]`);
}

function flash(element) {
  if (!element || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  element.classList.remove("is-updated");
  void element.offsetWidth;
  element.classList.add("is-updated");
  window.setTimeout(() => element.classList.remove("is-updated"), 850);
}

function paintChange(element, quote, isYield, format) {
  const value = isYield ? quote.changePp : quote.changePct;
  element.classList.remove("up", "down", "neutral");
  if (!Number.isFinite(Number(value))) {
    element.textContent = "—";
    element.classList.add("neutral");
    return;
  }
  const cls = value > 0 ? "up" : value < 0 ? "down" : "neutral";
  const glyph = value > 0 ? "▲" : value < 0 ? "▼" : "•";
  if (isYield) {
    element.textContent = `${quote.changePp > 0 ? "+" : ""}${num(quote.changePp, 3)} pp`;
    element.classList.add(cls);
    return;
  }
  const percentage = `${quote.changePct > 0 ? "+" : ""}${num(quote.changePct * 100, 2)} %`;
  if (format === "full") {
    element.innerHTML = `<span class="change ${cls}">${glyph} ${changeAbs(quote.change, quote.currency || "USD")} · ${percentage}</span>`;
  } else if (format === "plain") {
    element.textContent = percentage;
    element.classList.add(cls);
  } else {
    element.textContent = `${glyph} ${percentage}`;
    element.classList.add(cls);
  }
}

function paintQuote(container, quote) {
  const isYield = container.dataset.liveYield === "1" || quote.isYield;
  const format = container.dataset.liveFormat || "pct";
  const priceElement = findIn(container, "data-live-price");
  if (priceElement && Number.isFinite(Number(quote.price))) {
    const next = priceElement.dataset.livePlainPrice === "1"
      ? num(quote.price, 2)
      : price(quote.price, quote.currency || "USD", isYield);
    if (priceElement.textContent !== next) {
      priceElement.textContent = next;
      flash(priceElement);
    }
  }
  const changeElement = findIn(container, "data-live-change");
  if (changeElement) paintChange(changeElement, quote, isYield, format);
  const asOf = findIn(container, "data-live-asof");
  if (asOf && quote.asOf) {
    const market = MARKET_STATE[quote.marketState] || "";
    const timestamp = Date.parse(quote.asOf);
    const ageMinutes = Number.isFinite(timestamp) ? (Date.now() - timestamp) / 60000 : 0;
    const stale = quote.marketState === "open" && ageMinutes > 30;
    const old = ageMinutes > 7 * 24 * 60;
    const suffix = stale ? " · dato con retraso" : old ? " · dato antiguo" : "";
    asOf.textContent = `Actualizado ${dateTimeShort(quote.asOf)}${market ? ` · ${market}` : ""}${suffix}`;
    asOf.classList.toggle("is-stale", stale || old);
    if (stale || old) {
      asOf.title = "La fuente no ha renovado este precio recientemente. Se mantiene el último dato disponible.";
    } else {
      asOf.removeAttribute("title");
    }
  }
}

export function applyQuotes(quotes) {
  for (const [ticker, quote] of Object.entries(quotes || {})) {
    if (!quote || !Number.isFinite(Number(quote.price))) continue;
    document.querySelectorAll(tickerSelector(ticker)).forEach((container) => {
      paintQuote(container, quote);
    });
  }
  const benchmark = quotes?.SPX;
  const status = document.getElementById("market-status");
  if (benchmark?.marketState && status && MARKET_STATE[benchmark.marketState]) {
    status.textContent = MARKET_STATE[benchmark.marketState];
  }
  // Las alertas se comprueban con cada precio que llega, venga del sondeo o
  // del WebSocket de Binance.
  checkLocalAlerts(quotes);
}

/* Estado observable de la actualización, para el diálogo de procedencia y
   para diagnosticar sin abrir las herramientas del navegador. */
export function getRealtimeStatus() {
  const payload = state.lastPayload;
  return {
    enabled: quotesEnabled(),
    paused: state.paused,
    dataMode: state.dataMode,
    tickers: [...state.tickers],
    lastKind: state.lastKind,
    lastAttemptAt: state.lastAttemptAt,
    lastSuccessAt: state.lastSuccessAt,
    lastAt: state.lastAt,
    fetchedAt: payload?.fetchedAt || null,
    source: payload?.source || "Yahoo Finance",
    requested: payload?.requested ?? state.tickers.length,
    count: payload?.count ?? null,
    errors: payload?.errors || {},
    failures: state.failures,
    lastError: state.lastError,
    lastErrorStatus: state.lastErrorStatus,
    cryptoLive: state.cryptoLive,
    nextRetryAt: state.nextRetryAt,
    cadenceMs: nextDelay(),
  };
}

/* Marca visualmente los activos que llegan por el WebSocket de Binance. */
function markCryptoNodes(live) {
  document.documentElement.dataset.cryptoLive = live ? "1" : "0";
  for (const ticker of cryptoTickers()) {
    document.querySelectorAll(tickerSelector(ticker)).forEach((node) => {
      node.classList.toggle("is-realtime", live);
    });
    const note = document.querySelector(`${tickerSelector(ticker)} [data-crypto-note]`);
    if (note) {
      const rest = quotesEnabled()
        ? "El resto de la interfaz se refresca cada 15-30 s."
        : "El resto de la interfaz usa la última instantánea guardada.";
      note.textContent = live
        ? `Tiempo real vía Binance (variación 24 h). ${rest}`
        : note.dataset.default || note.textContent;
    }
    const source = document.querySelector(`${tickerSelector(ticker)} [data-live-source]`);
    if (source) {
      source.textContent = live ? "Binance · tiempo real" : source.dataset.default || source.textContent;
    }
  }
}

function syncCrypto() {
  const wanted = state.tickers.filter((ticker) => isCrypto(ticker));
  if (state.paused || !wanted.length || state.dataMode === "demo") {
    if (state.cryptoLive) {
      state.cryptoLive = false;
      markCryptoNodes(false);
    }
    disconnectCrypto();
    return;
  }
  connectCrypto(wanted, (quote) => {
    // Un tick de Binance no toca el reloj del sondeo: la píldora sigue
    // midiendo la última consulta a Yahoo.
    applyQuotes({ [quote.ticker]: quote });
  });
  markCryptoNodes(state.cryptoLive);
}

window.addEventListener("meridiano:crypto", (event) => {
  state.cryptoLive = event.detail?.status === "open";
  markCryptoNodes(state.cryptoLive);
  if (!["paused", "demo"].includes(state.lastKind)) updateStatus(state.lastKind);
});

function stopTimer() {
  if (state.timer) window.clearTimeout(state.timer);
  if (state.kick) window.clearTimeout(state.kick);
  state.timer = null;
  state.kick = null;
  state.nextRetryAt = null;
}

function schedule() {
  stopTimer();
  if (!state.tickers.length || state.paused || !quotesEnabled()) return;
  const delay = nextDelay();
  state.nextRetryAt = Date.now() + delay;
  state.timer = window.setTimeout(async () => {
    state.timer = null;
    state.nextRetryAt = null;
    if (document.hidden || state.paused) {
      schedule();
      return;
    }
    await refreshNow();
    schedule();
  }, delay);
}

export async function refreshNow() {
  if (state.paused || state.busy || !state.tickers.length) return;
  if (!quotesEnabled() || state.dataMode === "demo") {
    updateStatus(state.dataMode === "demo" ? "demo" : "static");
    stopTimer();
    return;
  }
  state.busy = true;
  state.lastAttemptAt = Date.now();
  updateStatus("loading");
  try {
    const payload = await loadQuotes(state.tickers);
    if (!payload) {
      updateStatus("static");
      stopTimer();
      return;
    }
    state.lastPayload = payload;
    const quotes = payload.quotes || {};
    const errors = payload.errors || {};
    const errorTotal = Object.keys(errors).length;
    // Si el WebSocket de Binance está conectado, sus precios son más frescos
    // que los de Yahoo: se descartan los de cripto del sondeo para no
    // sobrescribir un tick en tiempo real con un dato retrasado.
    if (state.cryptoLive) {
      for (const ticker of cryptoTickers()) delete quotes[ticker];
    }
    const quoteTotal = Object.keys(quotes).length;
    const anyFresh = quoteTotal > 0 || state.cryptoLive;
    if (anyFresh) {
      state.failures = 0;
      state.lastSuccessAt = Date.now();
      state.lastError = "";
      state.lastErrorStatus = null;
    } else {
      state.failures += 1;
      state.lastError = Object.values(errors)[0] || "Sin cotizaciones";
      state.lastErrorStatus = null;
    }
    if (quoteTotal) {
      state.lastAt = Date.parse(payload.fetchedAt) || Date.now();
    }
    applyQuotes(quotes);
    if (!state.paused) {
      const kind = !anyFresh ? "error" : errorTotal ? "partial" : "ok";
      updateStatus(kind);
    }
  } catch (error) {
    // Se conserva el último precio visible; el siguiente intento puede
    // recuperar la conexión sin dejar la interfaz en blanco.
    state.failures += 1;
    state.lastError = error?.message || "Sin conexión";
    state.lastErrorStatus = Number(error?.status) || null;
    if (!state.paused) {
      updateStatus(state.lastErrorStatus === 429 ? "limited" : "error");
    }
  } finally {
    state.busy = false;
    // Si el endpoint no existe, no tiene sentido seguir reintentando.
    if (!state.paused && state.lastKind !== "static" && state.lastKind !== "demo") {
      schedule();
    }
  }
}

export function registerLiveTickers(root = document) {
  const canPoll = quotesEnabled() && state.dataMode !== "demo";
  const nodes = [];
  if (root?.querySelectorAll) nodes.push(...root.querySelectorAll("[data-live-ticker]"));
  const tape = document.getElementById("ticker-tape");
  if (tape && root !== tape) nodes.push(...tape.querySelectorAll("[data-live-ticker]"));
  const tickers = [];
  // El S&P 500 alimenta el estado de sesión de la cabecera: entra siempre
  // primero para que no lo deje fuera el límite de 30 tickers.
  const benchmark = nodes.find((node) => node.dataset.liveTicker === "SPX");
  const ordered = benchmark ? [benchmark, ...nodes] : nodes;
  for (const node of ordered) {
    const ticker = String(node.dataset.liveTicker || "").toUpperCase();
    if (!ticker || tickers.includes(ticker)) continue;
    tickers.push(ticker);
    if (tickers.length >= MAX_TICKERS) break;
  }
  // Las alertas activas y la watchlist también se sondean aunque no estén en
  // pantalla: si no, una alerta solo podría dispararse al abrir su ficha.
  const extra = [...activeAlertTickers(), ...getWatchlist()];
  for (const ticker of extra) {
    if (!ticker || tickers.includes(ticker)) continue;
    tickers.push(ticker);
    if (tickers.length >= MAX_TICKERS) break;
  }
  state.tickers = tickers;
  if (!tickers.length) {
    stopTimer();
    disconnectCrypto();
    updateStatus(state.dataMode === "demo" ? "demo" : canPoll ? "idle" : "static");
    return;
  }
  if (!canPoll) {
    stopTimer();
    // Sin endpoint de cotizaciones, al menos cripto puede seguir conectada al
    // WebSocket público de Binance. El resto se queda en la instantánea.
    if (!state.paused && state.dataMode !== "demo") syncCrypto();
    else disconnectCrypto();
    updateStatus(state.dataMode === "demo" ? "demo" : "static");
    return;
  }
  schedule();
  syncCrypto();
  if (!state.paused) {
    if (state.kick) window.clearTimeout(state.kick);
    state.kick = window.setTimeout(refreshNow, 120);
  }
}

export function initRealtime(bootstrap) {
  state.dataMode = bootstrap?.meta?.dataMode || "demo";
  state.paused = !enabled();
  const pill = document.getElementById("live-pill");
  pill?.addEventListener("click", () => {
    state.paused = !state.paused;
    saveEnabled(!state.paused);
    if (state.paused) {
      stopTimer();
      disconnectCrypto();
      state.cryptoLive = false;
      markCryptoNodes(false);
      updateStatus("paused");
    } else {
      schedule();
      syncCrypto();
      updateStatus("loading");
      refreshNow();
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && !state.paused && state.tickers.length) refreshNow();
  });
  window.setInterval(() => {
    if (["ok", "partial", "error", "limited", "loading"].includes(state.lastKind)) {
      updateStatus(state.lastKind);
    }
  }, 5000);
  updateStatus(
    state.dataMode === "demo"
      ? "demo"
      : !quotesEnabled()
        ? "static"
        : state.paused
          ? "paused"
          : "idle",
  );
}
