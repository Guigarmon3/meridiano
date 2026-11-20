/* Componentes de interfaz, diálogos, tema y búsqueda. */

import {
  escapeHtml, num, pct, x, price, changePct, changeAbs, dateLong, dateShort,
  dateTimeShort, typeLabel, compactMoney, debounce,
} from "./format.js";
import { sparkline } from "./charts.js";
import { loadSources, quotesEnabled } from "./data.js";
import { getRealtimeStatus } from "./realtime.js";

const ctx = {
  getState: () => ({}),
  navigate: () => {},
};

export function configureUI(options) {
  Object.assign(ctx, options);
}

/* --------------------------------------------------------------------------
   Iconos
   -------------------------------------------------------------------------- */
const ICONS = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m16.5 16.5 4 4"/>',
  star: '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9Z"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  download: '<path d="M12 3v12M7 10l5 5 5-5M4 21h16"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M7 7l1 13h8l1-13"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  external: '<path d="M14 4h6v6M20 4 10 14M18 14v6H4V6h6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  retry: '<path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v6h-6"/>',
};

export function icon(name, className = "") {
  return `<svg class="icon ${className}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ""}</svg>`;
}

/* --------------------------------------------------------------------------
   Piezas de datos
   -------------------------------------------------------------------------- */
export function sparkFor(asset) {
  const positive = (asset?.changePct ?? 0) >= 0;
  return sparkline(asset?.spark || [], { positive });
}

export function changeTag(value, { absolute = null, currency = "USD", isYield = false, decimals = 2 } = {}) {
  if (value === null || value === undefined) return '<span class="change neutral">—</span>';
  const cls = value > 0 ? "up" : value < 0 ? "down" : "neutral";
  const glyph = value > 0 ? "▲" : value < 0 ? "▼" : "•";
  const pctText = `${value > 0 ? "+" : ""}${num(value * 100, decimals)} %`;
  const absText = absolute !== null ? changeAbs(absolute, currency, isYield) : "";
  return `<span class="change ${cls}">${glyph} ${absText ? `${absText} · ` : ""}${pctText}</span>`;
}

export function infoBtn(slug, label = "Ver explicación") {
  return `<button class="info" type="button" data-glossary="${escapeHtml(slug)}" aria-label="${escapeHtml(label)}" title="${escapeHtml(label)}">i</button>`;
}

export function tag(text, cls = "") {
  return `<span class="tag ${cls}">${escapeHtml(text)}</span>`;
}

export function tags(list) {
  return `<div class="chips">${(list || []).map((item) => tag(item)).join("")}</div>`;
}

export function assetLink(asset, { tickerOnly = false } = {}) {
  const href = `#/activo/${encodeURIComponent(asset.ticker)}`;
  if (tickerOnly) return `<a class="row-link" href="${href}"><span class="ticker">${escapeHtml(asset.ticker)}</span></a>`;
  return `<a class="row-link" href="${href}"><span class="ticker">${escapeHtml(asset.ticker)}</span><span class="name">${escapeHtml(asset.name)}</span></a>`;
}

export function sectionHead({ kicker, title, deck = "", link = "", linkLabel = "" }) {
  return `<div class="section__head">
    <div>
      ${kicker ? `<p class="kicker">${escapeHtml(kicker)}</p>` : ""}
      <h2 class="section__title">${title}</h2>
      ${deck ? `<p class="section__deck">${deck}</p>` : ""}
    </div>
    ${link ? `<a class="link-arrow" href="${link}">${escapeHtml(linkLabel)} ${icon("arrow")}</a>` : ""}
  </div>`;
}

export function metricRow(item, { showBar = true } = {}) {
  const percentile = Number.isFinite(item.percentile) ? item.percentile : null;
  const direction = item.better === "low" ? "más bajo, mejor" : item.better === "high" ? "más alto, mejor" : "sin dirección única";
  const meta = percentile !== null
    ? `Percentil ${percentile} del sector · ${direction}`
    : item.note || "";
  return `<div class="metric">
    <div class="metric__head">
      <span class="metric__label">${escapeHtml(item.label)} ${item.slug ? infoBtn(item.slug, `Explicar ${item.label}`) : ""}</span>
      <span class="metric__value">${escapeHtml(item.display || "—")}</span>
    </div>
    ${item.explain ? `<p class="metric__explain">${escapeHtml(item.explain)}</p>` : ""}
    ${showBar && percentile !== null ? `<div class="metric__bar" aria-hidden="true"><span style="width:${Math.max(2, Math.min(100, percentile))}%"></span></div>` : ""}
    ${meta ? `<div class="metric__meta">${escapeHtml(meta)}</div>` : ""}
  </div>`;
}

export function metricList(items, options = {}) {
  return `<div class="metric-list">${(items || []).map((item) => metricRow(item, options)).join("")}</div>`;
}

export function importanceDots(level) {
  return `<span class="importance" role="img" aria-label="Importancia ${level} de 3">${[1, 2, 3].map((i) => `<i class="${i <= level ? "on" : ""}"></i>`).join("")}</span>`;
}

export function emptyState(title, body, action = "", level = 3) {
  return `<div class="empty"><h${level}>${escapeHtml(title)}</h${level}><p>${escapeHtml(body)}</p>${action}</div>`;
}

export function localNote(text) {
  return `<p class="local-note">${escapeHtml(text)}</p>`;
}

export function rangeBarHtml(low, base, high, current, currency = "USD") {
  if (![low, base, high, current].every((value) => Number.isFinite(Number(value)))) return "";
  const min = Math.min(low, base, high, current);
  const max = Math.max(low, base, high, current);
  const pad = (max - min) * 0.08 || 1;
  const lo = min - pad;
  const hi = max + pad;
  const pos = (value) => `${((value - lo) / (hi - lo)) * 100}%`;
  const lowPct = Math.max(0, Math.min(100, ((low - lo) / (hi - lo)) * 100));
  const highPct = Math.max(0, Math.min(100, ((high - lo) / (hi - lo)) * 100));
  return `<div class="fv-range" aria-label="Rango de valor razonable: ${price(low, currency)} a ${price(high, currency)}. Base ${price(base, currency)}. Precio actual ${price(current, currency)}.">
    <div class="fv-range__track"></div>
    <div class="fv-range__band" style="left:${lowPct}%;width:${Math.max(1, highPct - lowPct)}%"></div>
    <div class="fv-range__marker fv-range__marker--base" style="left:${pos(base)}" title="Valor base"></div>
    <div class="fv-range__marker" style="left:${pos(current)}" title="Precio actual"></div>
  </div>
  <div class="fv-range__labels"><span>${price(low, currency)}</span><span>${price(high, currency)}</span></div>
  <div class="fv-legend"><span class="is-base">Valor base ${price(base, currency)}</span><span class="is-price">Precio ${price(current, currency)}</span></div>`;
}

export function statCell(label, value, slug = "") {
  return `<div class="stat-cell"><dt>${escapeHtml(label)} ${slug ? infoBtn(slug, `Explicar ${label}`) : ""}</dt><dd>${value}</dd></div>`;
}

/* --------------------------------------------------------------------------
   Diálogo de glosario
   -------------------------------------------------------------------------- */
function findGlossary(slug) {
  const state = ctx.getState();
  return state?.glossary?.entries?.find((entry) => entry.slug === slug) || null;
}

export function openInfo(slug) {
  const entry = findGlossary(slug);
  const dialog = document.getElementById("info-dialog");
  const content = document.getElementById("info-content");
  if (!dialog || !content) return;
  if (!entry) {
    content.innerHTML = `<h2 id="info-title">Explicación no disponible</h2><p>No hemos encontrado el término «${escapeHtml(slug)}» en el glosario. Prueba a buscarlo en la sección Aprender.</p>`;
    dialog.showModal();
    return;
  }
  content.innerHTML = `
    <p class="info-cat">${escapeHtml(entry.category)}</p>
    <h2 id="info-title">${escapeHtml(entry.term)}</h2>
    <p class="info-short">${escapeHtml(entry.short)}</p>
    <h3>Qué mide</h3>
    <p>${escapeHtml(entry.definition)}</p>
    ${entry.formula ? `<h3>Fórmula</h3><div class="info-formula">${escapeHtml(entry.formula)}</div>` : ""}
    ${entry.interpretation ? `<h3>Cómo leerlo</h3><p>${escapeHtml(entry.interpretation)}</p>` : ""}
    ${entry.example ? `<h3>Ejemplo</h3><p>${escapeHtml(entry.example)}</p>` : ""}
    ${entry.caveat ? `<div class="info-caveat"><h3>Letra pequeña</h3><p>${escapeHtml(entry.caveat)}</p></div>` : ""}
    <div class="info-actions">
      <a class="btn btn--small" href="#/aprender?q=${encodeURIComponent(entry.term)}" data-close>Ver en el glosario</a>
      <button class="btn btn--small btn--ghost" type="button" data-close>Cerrar</button>
    </div>`;
  dialog.showModal();
  const close = dialog.querySelector("[data-close]");
  if (close) close.focus({ preventScroll: true });
}

/* --------------------------------------------------------------------------
   Búsqueda
   -------------------------------------------------------------------------- */
let searchItems = [];
let searchIndex = 0;

function buildSearchItems() {
  const state = ctx.getState();
  const items = [];
  const seen = new Set();
  const groups = state?.bootstrap?.market || {};
  for (const group of Object.values(groups)) {
    for (const asset of group || []) {
      if (seen.has(asset.ticker)) continue;
      seen.add(asset.ticker);
      items.push({
        type: asset.type,
        id: asset.ticker,
        name: asset.name,
        meta: `${typeLabel(asset.type)} · ${asset.ticker}`,
        search: `${asset.ticker} ${asset.name} ${asset.sector || ""}`.toLowerCase(),
      });
    }
  }
  for (const entry of state?.glossary?.entries || []) {
    items.push({
      type: "glossary",
      id: entry.slug,
      name: entry.term,
      meta: `Glosario · ${entry.category}`,
      search: `${entry.term} ${entry.short} ${entry.category}`.toLowerCase(),
    });
  }
  for (const guide of state?.guides || []) {
    items.push({
      type: "guide",
      id: guide.slug,
      name: guide.title,
      meta: `Guía · ${guide.read_time} min`,
      search: `${guide.title} ${guide.subtitle} ${guide.category}`.toLowerCase(),
    });
  }
  return items;
}

function renderSearch(query = "") {
  const results = document.getElementById("search-results");
  if (!results) return;
  searchItems = buildSearchItems();
  const needle = query.trim().toLowerCase();
  let matches = needle
    ? searchItems.filter((item) => item.search.includes(needle))
    : searchItems.filter((item) => ["SPX", "AAPL", "BTC", "per", "deuda-neta-ebitda", "analizar-accion"].includes(item.id));
  matches = matches.slice(0, 14);
  searchIndex = 0;
  if (!matches.length) {
    results.innerHTML = `<div class="search-empty">Nada por aquí. Prueba con un ticker, «PER», «dividendo» o «cartera».</div>`;
    return;
  }
  results.innerHTML = matches.map((item, index) => `
    <button class="search-result ${index === 0 ? "is-active" : ""}" type="button" role="option" aria-selected="${index === 0}" data-type="${item.type}" data-id="${escapeHtml(item.id)}">
      <span><span class="search-result__name">${escapeHtml(item.name)}</span><span class="search-result__meta">${escapeHtml(item.meta)}</span></span>
      <span class="search-result__type">${item.type === "glossary" ? "Concepto" : item.type === "guide" ? "Guía" : "Activo"}</span>
    </button>`).join("");
  results.querySelectorAll(".search-result").forEach((button) => {
    button.addEventListener("click", () => chooseSearchResult(button));
  });
}

function chooseSearchResult(button) {
  if (!button) return;
  const { type, id } = button.dataset;
  closeSearch();
  if (type === "glossary") {
    openInfo(id);
  } else if (type === "guide") {
    ctx.navigate(`#/aprender/guia/${encodeURIComponent(id)}`);
  } else {
    ctx.navigate(`#/activo/${encodeURIComponent(id)}`);
  }
}

function moveSearch(delta) {
  const results = document.getElementById("search-results");
  if (!results) return;
  const buttons = [...results.querySelectorAll(".search-result")];
  if (!buttons.length) return;
  searchIndex = (searchIndex + delta + buttons.length) % buttons.length;
  buttons.forEach((button, index) => {
    const on = index === searchIndex;
    button.classList.toggle("is-active", on);
    button.setAttribute("aria-selected", String(on));
    if (on) button.scrollIntoView({ block: "nearest" });
  });
}

export function openSearch() {
  const dialog = document.getElementById("search-dialog");
  const input = document.getElementById("search-input");
  if (!dialog || !input) return;
  input.value = "";
  renderSearch("");
  dialog.showModal();
  window.setTimeout(() => input.focus(), 30);
}

export function closeSearch() {
  const dialog = document.getElementById("search-dialog");
  if (dialog?.open) dialog.close();
}

/* --------------------------------------------------------------------------
   Tema y modo Explícame
   -------------------------------------------------------------------------- */
export function currentTheme() {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

export function toggleTheme() {
  const next = currentTheme() === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("meridiano:theme", next); } catch (error) { /* sin almacenamiento */ }
  const button = document.getElementById("theme-toggle");
  if (button) button.setAttribute("aria-label", next === "dark" ? "Cambiar a tema claro" : "Cambiar a tema oscuro");
  toast(next === "dark" ? "Tema oscuro activado" : "Tema claro activado");
}

export function explainOn() {
  return document.documentElement.classList.contains("explain-on");
}

export function syncExplainButtons() {
  const on = explainOn();
  document.querySelectorAll("#explain-toggle, [data-explain-toggle]").forEach((button) => {
    button.setAttribute("aria-pressed", String(on));
  });
}

export function toggleExplain() {
  const next = !explainOn();
  document.documentElement.classList.toggle("explain-on", next);
  try { localStorage.setItem("meridiano:explain", next ? "1" : "0"); } catch (error) { /* sin almacenamiento */ }
  syncExplainButtons();
  toast(next ? "Definiciones visibles junto a cada métrica" : "Modo limpio: solo los datos");
}

/* --------------------------------------------------------------------------
   Varios
   -------------------------------------------------------------------------- */
let toastTimer = null;
export function toast(message) {
  const element = document.getElementById("toast");
  if (!element) return;
  element.textContent = message;
  element.classList.add("is-on");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => element.classList.remove("is-on"), 2600);
}

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Enlace copiado al portapapeles");
  } catch (error) {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try { document.execCommand("copy"); toast("Enlace copiado"); } catch (err) { toast("No se pudo copiar el enlace"); }
    area.remove();
  }
}

export function setMarketMeta(bootstrap, { autoRefresh = true } = {}) {
  const meta = bootstrap?.meta || {};
  const mode = meta.dataMode || (meta.demo ? "demo" : "live");
  const live = mode !== "demo";
  const auto = live && autoRefresh;
  const provider = meta.provider || "Yahoo Finance";
  const status = document.getElementById("market-status");
  const date = document.getElementById("edition-date");
  const footerYear = document.getElementById("footer-year");
  const badge = document.getElementById("data-badge");
  const badgeText = document.getElementById("data-badge-text");
  if (badgeText) {
    badgeText.textContent = live
      ? `${mode === "mixed" ? "Datos mixtos" : "Datos reales"} · ${provider}${mode === "mixed" ? "" : auto ? " · actualización automática" : " · snapshot"}`
      : "Datos simulados · No es asesoramiento";
  }
  if (badge) {
    badge.classList.toggle("is-live", live);
    const visible = badgeText?.textContent || (live ? `Datos reales · ${provider} · actualización automática` : "Datos simulados · No es asesoramiento");
    badge.setAttribute(
      "aria-label",
      `${visible}. Ver procedencia y límites de los datos`,
    );
  }
  if (status) status.textContent = meta.marketStatus || (live ? "Mercado" : "Mercados simulados");
  if (date && meta.asOf) {
    const iso = meta.asOf.slice(0, 10);
    date.textContent = dateLong(iso);
    date.setAttribute("datetime", iso);
  }
  const footer = document.getElementById("footer-legal");
  if (footer) {
    footer.textContent = live
      ? auto
        ? `Precios y fundamentales de ${provider}, una fuente gratuita, no oficial y con retraso. La interfaz refresca las cotizaciones cada 15-30 s, pero la fuente puede mantener el mismo precio 15-20 minutos. Noticias de sus editores originales. El calendario es editorial. No es asesoramiento financiero. Meridiano no está afiliado a Yahoo ni a Investing.com.`
        : `Instantánea de datos reales de ${provider}, una fuente gratuita, no oficial y con retraso. En modo estático no hay servidor y las cotizaciones no se actualizan solas. Noticias de sus editores originales. El calendario es editorial. No es asesoramiento financiero. Meridiano no está afiliado a Yahoo ni a Investing.com.`
      : "Precios, fundamentales, noticias y eventos simulados con fines educativos. No son cotizaciones reales ni asesoramiento financiero. Meridiano no está afiliado a Investing.com.";
  }
  const tape = document.getElementById("ticker-tape");
  if (tape) {
    tape.setAttribute(
      "aria-label",
      live ? `Cotizaciones de ${provider}${auto ? ", actualización automática con posible retraso" : ", instantánea sin actualización automática"}` : "Cotizaciones simuladas de índices, cripto y divisas",
    );
  }
  const searchNote = document.getElementById("search-data-note");
  if (searchNote) searchNote.textContent = live ? `${provider} · fuente visible` : "Datos simulados";
  if (footerYear) footerYear.textContent = String(new Date().getFullYear());
}

export function renderTape(bootstrap) {
  const track = document.getElementById("tape-track");
  const tape = document.getElementById("ticker-tape");
  if (!track || !tape) return;
  const market = bootstrap?.market || {};
  const picks = [
    ...(market.indices || []).slice(0, 4),
    ...(market.crypto || []).slice(0, 2),
    ...(market.currencies || []).slice(0, 2),
    ...(market.commodities || []).slice(0, 2),
  ];
  if (!picks.length) { tape.hidden = true; return; }
  const group = picks.map((asset) => {
    const cls = asset.changePct > 0 ? "up" : asset.changePct < 0 ? "down" : "neutral";
    const isYield = asset.type === "bond";
    return `<a class="tape__item" href="#/activo/${encodeURIComponent(asset.ticker)}" data-live-ticker="${escapeHtml(asset.ticker)}" data-live-currency="${escapeHtml(asset.currency || "USD")}" data-live-yield="${isYield ? "1" : "0"}" data-live-format="plain">
      <span class="tape__ticker">${escapeHtml(asset.ticker)}</span>
      <span class="tape__price" data-live-price>${price(asset.price, asset.currency, isYield)}</span>
      <span class="tape__change ${cls}" data-live-change>${changePct(asset.changePct)}</span>
    </a>`;
  }).join("");
  track.innerHTML = `<div class="tape__group">${group}</div><div class="tape__group" aria-hidden="true" inert>${group}</div>`;
}

/* --------------------------------------------------------------------------
   Procedencia de los datos
   -------------------------------------------------------------------------- */
function sourcesHtml(meta, sources) {
  const mode = sources?.dataMode || meta.dataMode || "demo";
  const live = mode !== "demo";
  const provider = sources?.provider || meta.provider || (live ? "Yahoo Finance" : "Datos simulados de Meridiano");
  const providerUrl = sources?.providerUrl || meta.providerUrl || "";
  const generated = sources?.generatedAt || meta.asOf;
  const quoteAsOf = meta.quoteAsOf || meta.asOf;
  const coverage = sources?.coverage || meta.coverage || {};
  const failed = sources?.failed || meta.failed || [];
  const notes = sources?.notes || meta.notes || [];
  const requested = coverage.requested || meta.universeSize || 65;
  const liveCount = coverage.live ?? (live ? requested : 0);
  const label = mode === "live" ? "Datos de mercado" : mode === "mixed" ? "Datos mixtos" : "Datos simulados";
  const auto = quotesEnabled();
  const health = getRealtimeStatus();
  const healthLabels = {
    ok: "En vivo",
    partial: "Datos parciales",
    error: "Sin conexión",
    limited: "Límite de peticiones",
    paused: "Pausado",
    static: "Snapshot",
    demo: "Simulado",
    loading: "Actualizando",
    idle: "Sin consultar",
  };
  const healthErrors = Object.entries(health.errors || {});
  const asTime = (value) => value ? dateTimeShort(new Date(value).toISOString()) : "—";
  const retrySeconds = health.nextRetryAt
    ? Math.max(0, Math.ceil((health.nextRetryAt - Date.now()) / 1000))
    : null;
  const healthRows = [
    ["Estado", healthLabels[health.lastKind] || health.lastKind || "—"],
    ["Última consulta", asTime(health.lastAttemptAt)],
    ["Última respuesta", asTime(health.lastSuccessAt)],
    ["Próximo intento", retrySeconds !== null ? `en ${retrySeconds} s` : health.paused ? "en pausa" : "—"],
    ["Cadencia", health.enabled ? `cada ${Math.round(health.cadenceMs / 1000)} s` : "sin sondeo"],
    ["Cripto", health.cryptoLive ? "WebSocket conectado" : "Sin WebSocket"],
  ];
  const healthErrorsHtml = healthErrors.length
    ? `<h3>Activos que no se actualizaron</h3>
       <ul class="sources-list">${healthErrors.map(([ticker, error]) => `<li><code>${escapeHtml(ticker)}</code>: ${escapeHtml(error)}</li>`).join("")}</ul>`
    : "";
  const healthErrorHtml = health.lastError
    ? `<p class="small muted">Último error: <code>${escapeHtml(health.lastError)}</code></p>`
    : "";
  const healthStatusHtml = health.enabled
    ? `<h3>Estado de la actualización</h3>
       <dl class="sources-grid">${healthRows.map(([term, value]) => `<div><dt>${escapeHtml(term)}</dt><dd>${escapeHtml(value)}</dd></div>`).join("")}</dl>
       ${healthErrorHtml}
       ${healthErrorsHtml}
       <p class="small muted">La cuota de Cloudflare no se puede leer desde el navegador. Si el endpoint devuelve 429, la píldora muestra «Límite» y Meridiano reintenta con una espera mayor. Los errores de un activo no borran el último precio: se conserva y se declara.</p>`
    : `<h3>Estado de la actualización</h3>
       <p>Este despliegue no tiene un endpoint de cotizaciones conectado. La interfaz usa la última instantánea y solo la cripto puede seguir actualizándose por el WebSocket público de Binance.</p>`;
  const crypto = sources?.cryptoRealtime ?? live;
  const cryptoHtml = crypto
    ? `<h3>Cripto en tiempo real</h3>
       <p>BTC, ETH, SOL, XRP, ADA, DOGE, AVAX y LINK se actualizan por el WebSocket público de Binance, sin cuenta ni clave. ${auto ? "Si la conexión falla, se usa Yahoo Finance con el sondeo normal." : "Si la conexión falla, se mantiene el último precio de la instantánea."} La variación que verás en cripto es de 24 h, no de la sesión de Wall Street.</p>`
    : "";
  const refreshLabel = live
    ? (crypto
      ? (auto ? "Cripto en tiempo real · resto cada 15-30 s" : "Cripto en tiempo real · resto snapshot")
      : (auto ? "Automática · cada 15-30 s" : "Sin actualización automática"))
    : "Sin actualización automática";
  const refreshParagraph = auto
    ? "La interfaz vuelve a consultar las cotizaciones visibles cada 15-30 segundos, sin recargar la página. Eso no convierte a la fuente en un feed en tiempo real: en acciones, ETFs e índices Yahoo Finance puede devolver el mismo precio durante 15-20 minutos. En cripto y divisas el retraso suele ser menor. El reloj de la ficha muestra la hora de la cotización, no la de la consulta."
    : "En este despliegue no hay un servidor de cotizaciones conectado: la interfaz usa la última instantánea guardada y solo la cripto puede seguir actualizándose por el WebSocket público de Binance. El reloj de la ficha muestra la hora de la cotización, no la de la consulta.";
  const providerHtml = providerUrl
    ? `<a href="${escapeHtml(providerUrl)}" rel="noopener noreferrer" target="_blank">${escapeHtml(provider)}</a>`
    : escapeHtml(provider);
  const failedHtml = failed.length
    ? `<h3>Activos con respaldo simulado</h3>
       <ul class="sources-list">${failed.map((item) => `<li><code>${escapeHtml(item.ticker)}</code> (${escapeHtml(item.symbol || "—")}): ${escapeHtml(item.error || "sin detalle")}</li>`).join("")}</ul>`
    : "";
  const notesHtml = notes.length
    ? `<h3>Notas sobre símbolos</h3>
       <ul class="sources-list">${notes.map((note) => `<li>${escapeHtml(note)}</li>`).join("")}</ul>`
    : "";
  return `<div class="sources-body">
    <p class="kicker">${label}${live ? " · fuente gratuita y no oficial" : " · respaldo educativo"}</p>
    <h2>De dónde sale cada número</h2>
    <p>Meridiano no inventa precios cuando hay una fuente disponible. Cada ficha declara el proveedor, la hora de la cotización y los límites de la fuente. Si un activo no se puede actualizar, se muestra el respaldo simulado y se avisa en la ficha.</p>
    <dl class="sources-grid">
      <div><dt>Proveedor</dt><dd>${providerHtml}</dd></div>
      <div><dt>Última cotización</dt><dd>${escapeHtml(dateShort(quoteAsOf))}</dd></div>
      <div><dt>Snapshot generado</dt><dd>${escapeHtml(dateShort(generated))}</dd></div>
      <div><dt>Actualización</dt><dd>${refreshLabel}</dd></div>
      <div><dt>Cobertura real</dt><dd>${escapeHtml(String(liveCount))} de ${escapeHtml(String(requested))} activos</dd></div>
      <div><dt>Modo de datos</dt><dd>${mode === "live" ? "Datos reales" : mode === "mixed" ? "Datos mixtos" : "Datos simulados"}</dd></div>
    </dl>
    ${healthStatusHtml}
    <h3>Qué significa «actualización automática»</h3>
    <p>${refreshParagraph}</p>
    ${cryptoHtml}
    <h3>Qué significa el retraso</h3>
    <p>${escapeHtml(meta.delay || sources?.delay || "Los precios pueden llegar con retraso y no están pensados para operar.")}</p>
    <h3>Límites y licencia</h3>
    <p>${escapeHtml(sources?.license || meta.license || "Uso educativo y personal.")}</p>
    <p>${escapeHtml(sources?.disclaimer || meta.disclaimer || "La información puede contener errores y no es asesoramiento financiero.")}</p>
    ${failedHtml}
    ${notesHtml}
    <div class="sources-callout">
      <strong>Cómo leerlo sin engañarte</strong>
      <p>Un precio con retraso sirve para aprender y comparar, no para ejecutar una orden. Si necesitas tiempo real, profundidad de mercado o datos auditados, necesitas un proveedor licenciado. Meridiano te dice qué tiene y qué no.</p>
    </div>
  </div>`;
}

export async function openSources() {
  const dialog = document.getElementById("sources-dialog");
  const content = document.getElementById("sources-content");
  if (!dialog || !content) return;
  const state = ctx.getState();
  content.innerHTML = `<div class="sources-body"><p class="small muted">Cargando la procedencia…</p></div>`;
  if (!dialog.open) dialog.showModal();
  let sources = null;
  try {
    sources = await loadSources();
  } catch (error) {
    sources = null;
  }
  content.innerHTML = sourcesHtml(state.bootstrap?.meta || {}, sources);
}

export function updateNav(routeName) {
  document.querySelectorAll("[data-nav]").forEach((link) => {
    if (link.dataset.nav === routeName) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
}

export function setDocumentTitle(title) {
  document.title = title ? `${title} · Meridiano` : "Meridiano · El mercado, explicado";
}

export function focusMain() {
  const main = document.getElementById("main");
  if (main) main.focus({ preventScroll: true });
}

export function scrollTop() {
  window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

/* --------------------------------------------------------------------------
   Inicialización
   -------------------------------------------------------------------------- */
export function initUI() {
  document.querySelector(".skip-link")?.addEventListener("click", (event) => {
    event.preventDefault();
    const main = document.getElementById("main");
    if (!main) return;
    main.focus({ preventScroll: true });
    main.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  });
  document.getElementById("theme-toggle")?.addEventListener("click", toggleTheme);
  document.getElementById("explain-toggle")?.addEventListener("click", toggleExplain);
  syncExplainButtons();
  document.getElementById("search-open")?.addEventListener("click", openSearch);

  const searchDialog = document.getElementById("search-dialog");
  const searchInput = document.getElementById("search-input");
  const results = document.getElementById("search-results");
  if (searchInput) {
    const update = debounce(() => renderSearch(searchInput.value), 90);
    searchInput.addEventListener("input", update);
    searchInput.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown") { event.preventDefault(); moveSearch(1); }
      else if (event.key === "ArrowUp") { event.preventDefault(); moveSearch(-1); }
      else if (event.key === "Enter") {
        event.preventDefault();
        chooseSearchResult(results?.querySelector(".search-result.is-active"));
      }
    });
  }
  if (results) {
    results.addEventListener("click", (event) => {
      const button = event.target.closest(".search-result");
      if (button) chooseSearchResult(button);
    });
  }
  searchDialog?.addEventListener("click", (event) => {
    if (event.target === searchDialog) searchDialog.close();
  });

  const infoDialog = document.getElementById("info-dialog");
  infoDialog?.addEventListener("click", (event) => {
    if (event.target === infoDialog) infoDialog.close();
    const close = event.target.closest("[data-close]");
    if (close) infoDialog.close();
  });

  const sourcesDialog = document.getElementById("sources-dialog");
  document.getElementById("data-badge")?.addEventListener("click", openSources);
  sourcesDialog?.addEventListener("click", (event) => {
    if (event.target === sourcesDialog) sourcesDialog.close();
    const close = event.target.closest("[data-close]");
    if (close) sourcesDialog.close();
  });

  document.addEventListener("click", (event) => {
    const info = event.target.closest("[data-glossary]");
    if (info) {
      event.preventDefault();
      openInfo(info.dataset.glossary);
    }
  });

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      openSearch();
    }
  });

  const media = window.matchMedia("(prefers-color-scheme: dark)");
  media.addEventListener?.("change", (event) => {
    let stored = null;
    try { stored = localStorage.getItem("meridiano:theme"); } catch (error) { /* sin almacenamiento */ }
    if (!stored) document.documentElement.dataset.theme = event.matches ? "dark" : "light";
  });
}
