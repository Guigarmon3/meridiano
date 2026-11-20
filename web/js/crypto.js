/* Cripto en tiempo real con el WebSocket público de Binance.

   Es el único bloque del proyecto que puede decir «tiempo real» sin mentir:
   Binance publica cada operación y no pide clave ni cuenta. El resto del
   universo sigue con Yahoo Finance y su retraso declarado.

   Si Binance no responde (red, país bloqueado, muro de oficina), se cierra el
   socket y la interfaz sigue con el sondeo normal de /api/quotes. Nunca se
   inventa un precio: si no hay mensaje, no se pinta nada. */

const STREAMS = {
  BTC: "btcusdt",
  ETH: "ethusdt",
  SOL: "solusdt",
  XRP: "xrpusdt",
  ADA: "adausdt",
  DOGE: "dogeusdt",
  AVAX: "avaxusdt",
  LINK: "linkusdt",
};

const SYMBOLS = Object.fromEntries(
  Object.entries(STREAMS).map(([ticker, stream]) => [stream.toUpperCase(), ticker]),
);

const ENDPOINTS = [
  "wss://stream.binance.com:443/stream?streams=",
  "wss://data-stream.binance.vision:443/stream?streams=",
];

const MAX_BACKOFF_MS = 30000;

const state = {
  socket: null,
  tickers: [],
  handler: null,
  attempt: 0,
  retry: null,
  endpoint: 0,
  stopped: true,
  connected: false,
};

function emit(status, detail = {}) {
  try {
    window.dispatchEvent(new CustomEvent("meridiano:crypto", {
      detail: { status, tickers: state.tickers, ...detail },
    }));
  } catch (error) {
    /* sin CustomEvent no hay aviso, pero el flujo sigue */
  }
}

export function cryptoTickers() {
  return Object.keys(STREAMS);
}

export function isCrypto(ticker) {
  return Object.prototype.hasOwnProperty.call(STREAMS, String(ticker || "").toUpperCase());
}

export function cryptoConnected() {
  return state.connected;
}

function clearRetry() {
  if (state.retry) window.clearTimeout(state.retry);
  state.retry = null;
}

function closeSocket() {
  const socket = state.socket;
  state.socket = null;
  state.connected = false;
  if (!socket) return;
  socket.onopen = null;
  socket.onmessage = null;
  socket.onerror = null;
  socket.onclose = null;
  try { socket.close(); } catch (error) { /* ya estaba cerrado */ }
}

function scheduleRetry() {
  if (state.stopped || !state.tickers.length) return;
  clearRetry();
  const wait = Math.min(MAX_BACKOFF_MS, 2000 * 2 ** Math.min(state.attempt, 4));
  state.attempt += 1;
  state.retry = window.setTimeout(() => {
    state.retry = null;
    open();
  }, wait);
}

function quoteFrom(payload) {
  const data = payload?.data || payload;
  if (!data || data.e !== "24hrMiniTicker") return null;
  const ticker = SYMBOLS[String(data.s || "").toUpperCase()];
  if (!ticker) return null;
  const price = Number(data.c);
  const open = Number(data.o);
  if (!Number.isFinite(price) || !Number.isFinite(open) || open <= 0) return null;
  const change = price - open;
  return {
    ticker,
    symbol: data.s,
    price,
    change,
    changePct: change / open,
    changePp: change,
    previousClose: open,
    open,
    dayHigh: Number(data.h) || null,
    dayLow: Number(data.l) || null,
    volume: Number(data.v) || null,
    currency: "USD",
    exchange: "Binance",
    asOf: new Date(Number(data.E) || Date.now()).toISOString(),
    marketState: "open",
    isYield: false,
    source: "Binance",
    realtime: true,
  };
}

function open() {
  if (state.stopped || !state.tickers.length) return;
  if (!("WebSocket" in window)) {
    emit("unsupported");
    return;
  }
  closeSocket();
  const streams = state.tickers
    .map((ticker) => STREAMS[ticker])
    .filter(Boolean)
    .map((stream) => `${stream}@miniTicker`)
    .join("/");
  if (!streams) return;
  const base = ENDPOINTS[state.endpoint % ENDPOINTS.length];
  let socket;
  try {
    socket = new WebSocket(`${base}${streams}`);
  } catch (error) {
    scheduleRetry();
    return;
  }
  state.socket = socket;

  socket.onopen = () => {
    state.connected = true;
    state.attempt = 0;
    emit("open");
  };

  socket.onmessage = (event) => {
    let payload;
    try { payload = JSON.parse(event.data); } catch (error) { return; }
    const quote = quoteFrom(payload);
    if (!quote) return;
    try { state.handler?.(quote); } catch (error) {
      // Un fallo pintando un tick no debe tumbar el socket.
      console.error("Meridiano · error al aplicar una cotización de Binance:", error);
    }
  };

  socket.onerror = () => {
    // El navegador ya registra el detalle; aquí solo se cambia de espejo.
    if (state.endpoint % ENDPOINTS.length === 0) state.endpoint += 1;
  };

  socket.onclose = () => {
    state.connected = false;
    state.socket = null;
    emit("closed");
    scheduleRetry();
  };
}

export function connectCrypto(tickers, handler) {
  const wanted = [...new Set(
    (tickers || [])
      .map((ticker) => String(ticker || "").toUpperCase())
      .filter((ticker) => STREAMS[ticker]),
  )].sort();
  state.handler = handler || state.handler;
  if (!wanted.length) {
    disconnectCrypto();
    return;
  }
  const same = wanted.length === state.tickers.length && wanted.every((ticker, index) => ticker === state.tickers[index]);
  if (same && (state.socket || state.retry)) return;
  state.tickers = wanted;
  state.stopped = false;
  state.attempt = 0;
  clearRetry();
  open();
}

export function disconnectCrypto() {
  state.stopped = true;
  state.tickers = [];
  clearRetry();
  closeSocket();
}

// Al recuperar la conexión se reintenta sin esperar el backoff máximo.
window.addEventListener("online", () => {
  if (!state.stopped && state.tickers.length && !state.connected) {
    state.attempt = 0;
    clearRetry();
    open();
  }
});
