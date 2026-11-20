/* Formato español y utilidades de presentación. */

const cache = new Map();

function nf(decimals) {
  if (!cache.has(decimals)) {
    cache.set(decimals, new Intl.NumberFormat("es-ES", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }));
  }
  return cache.get(decimals);
}

export function num(value, decimals = 2) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  return nf(decimals).format(Number(value));
}

export function pct(value, decimals = 1, signed = false) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  const sign = signed && value > 0 ? "+" : "";
  return `${sign}${num(value * 100, decimals)} %`;
}

export function x(value, decimals = 1) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  return `${num(value, decimals)}×`;
}

export function money(value, currency = "USD", decimals = 2) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  const symbols = { USD: "$", EUR: "€", GBP: "£", CHF: "CHF", JPY: "¥", USX: "¢" };
  const symbol = symbols[currency] || currency;
  return `${num(value, decimals)} ${symbol}`;
}

export function currencyLabel(code = "USD") {
  const labels = { USX: "centavos (USX)" };
  return labels[code] || code;
}

export function price(value, currency = "USD", isYield = false) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  if (isYield) return `${num(value, 3)} %`;
  const decimals = Math.abs(value) < 10 ? 4 : 2;
  return money(value, currency, decimals);
}

export function compactMoney(millions, currency = "USD") {
  if (millions === null || millions === undefined || !Number.isFinite(Number(millions))) return "—";
  const symbols = { USD: "$", EUR: "€", GBP: "£", CHF: "CHF", JPY: "¥", USX: "¢" };
  const symbol = symbols[currency] || currency;
  const abs = Math.abs(millions);
  if (abs >= 1_000_000) return `${num(millions / 1_000_000, 2)} T${symbol}`;
  if (abs >= 1_000) return `${num(millions / 1_000, 1)} B${symbol}`;
  return `${num(millions, 0)} M${symbol}`;
}

export function compactNumber(value) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  const abs = Math.abs(value);
  if (abs >= 1_000_000_000) return `${num(value / 1_000_000_000, 1)} MM`;
  if (abs >= 1_000_000) return `${num(value / 1_000_000, 1)} M`;
  if (abs >= 1_000) return `${num(value / 1_000, 1)} K`;
  return num(value, 0);
}

export function signed(value, formatter = (v) => num(v, 2)) {
  if (value === null || value === undefined) return "—";
  return `${value > 0 ? "+" : ""}${formatter(value)}`;
}

export function changePct(value) {
  if (value === null || value === undefined) return "—";
  return `${value > 0 ? "+" : ""}${num(value * 100, 2)} %`;
}

export function changeAbs(value, currency, isYield = false) {
  if (value === null || value === undefined) return "—";
  if (isYield) return `${value > 0 ? "+" : ""}${num(value, 3)} pp`;
  const decimals = Math.abs(value) < 10 ? 4 : 2;
  const symbol = { USD: "$", EUR: "€", GBP: "£", CHF: "CHF", JPY: "¥", USX: "¢" }[currency] || currency;
  return `${value > 0 ? "+" : ""}${num(value, decimals)} ${symbol}`;
}

export function dateShort(iso) {
  if (!iso) return "—";
  const date = new Date(`${iso.slice(0, 10)}T12:00:00`);
  return new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short", year: "numeric" }).format(date);
}

export function dateLong(iso) {
  if (!iso) return "—";
  const date = new Date(`${iso.slice(0, 10)}T12:00:00`);
  return new Intl.DateTimeFormat("es-ES", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(date);
}

export function dateCompact(iso) {
  if (!iso) return "—";
  const date = new Date(`${iso.slice(0, 10)}T12:00:00`);
  return new Intl.DateTimeFormat("es-ES", { day: "2-digit", month: "short" }).format(date);
}

export function dateTimeShort(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return dateShort(iso);
  return new Intl.DateTimeFormat("es-ES", {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
  }).format(date);
}

export function timeAgo(iso) {
  if (!iso) return "";
  const date = new Date(`${iso.slice(0, 10)}T12:00:00`);
  const days = Math.round((Date.now() - date.getTime()) / 86_400_000);
  if (days <= 0) return "Hoy";
  if (days === 1) return "Ayer";
  if (days < 7) return `Hace ${days} días`;
  return dateShort(iso);
}

export function typeLabel(type) {
  return {
    stock: "Acción",
    index: "Índice",
    etf: "ETF",
    crypto: "Cripto",
    currency: "Divisa",
    commodity: "Materia prima",
    bond: "Bono",
    glossary: "Glosario",
    guide: "Guía",
  }[type] || type;
}

export function typePlural(type) {
  return {
    stock: "Acciones",
    index: "Índices",
    etf: "ETFs",
    crypto: "Cripto",
    currency: "Divisas",
    commodity: "Materias primas",
    bond: "Bonos",
  }[type] || type;
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function csvEscape(value) {
  const text = String(value ?? "");
  return /[",;\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function parseNumeric(value) {
  if (value === null || value === undefined) return null;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  const text = String(value).replace(/[%$\s]/g, "").replaceAll(".", "").replace(",", ".");
  const parsed = Number.parseFloat(text);
  return Number.isFinite(parsed) ? parsed : null;
}

export function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

export function debounce(fn, wait = 160) {
  let timer = null;
  return (...args) => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => fn(...args), wait);
  };
}

/* Procedencia de los datos: live, mixed o demo. */
export function dataModeOf(state) {
  return state?.bootstrap?.meta?.dataMode || "demo";
}

export function isLiveData(state) {
  const mode = dataModeOf(state);
  return mode === "live" || mode === "mixed";
}

export function dataLabel(state, { live = "Datos de mercado", demo = "Datos simulados" } = {}) {
  return isLiveData(state) ? live : demo;
}

export function sourceLabel(state) {
  const meta = state?.bootstrap?.meta || {};
  return isLiveData(state) ? (meta.provider || "Yahoo Finance") : "Datos simulados de Meridiano";
}

