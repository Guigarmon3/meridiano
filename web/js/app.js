/* Arranque y router de Meridiano. Rutas hash, sin dependencias. */

import { loadCore, loadAsset, quotesEnabled } from "./data.js";
import { initRealtime, registerLiveTickers } from "./realtime.js";
import {
  configureUI, initUI, setMarketMeta, renderTape, updateNav,
  setDocumentTitle, focusMain, scrollTop, toast, emptyState, icon, copyText,
  openSources,
} from "./ui.js";
import {
  toggleWatch, removeWatch, removePosition, clearPortfolio,
  removeLocalAlert, resetLocalAlert, checkLocalAlerts, exportData,
} from "./store.js";
import { num } from "./format.js";
import { homeView } from "./views/home.js";
import { marketsView } from "./views/markets.js";
import { assetView } from "./views/asset.js";
import { screenerView } from "./views/screener.js";
import { portfolioView } from "./views/portfolio.js";
import { calendarView } from "./views/calendar.js";
import { learnView, guideView } from "./views/learn.js";
import { briefingView } from "./views/briefing.js";
import { compareView } from "./views/compare.js";

const state = {
  bootstrap: null,
  glossary: null,
  news: [],
  calendar: [],
  guides: [],
  proMap: null,
};

let ready = false;
let renderToken = 0;
let firstRender = true;

function safeDecode(value) {
  try { return decodeURIComponent(value); } catch (error) { return value; }
}

function parseHash() {
  let raw = window.location.hash || "#/";
  if (raw.startsWith("#")) raw = raw.slice(1);
  if (!raw.startsWith("/")) raw = `/${raw}`;
  const [path, query = ""] = raw.split("?");
  const segments = path.split("/").filter(Boolean).map(safeDecode);
  let params = {};
  try {
    params = Object.fromEntries(new URLSearchParams(query));
  } catch (error) {
    params = {};
  }
  return { segments, params };
}

function notFoundView() {
  return {
    html: `<div class="wrap">${emptyState("Esta página no existe", "El enlace puede estar mal escrito o la sección ya no está disponible. Desde la portada puedes llegar a todo lo demás.", `<a class="btn" href="#/">Volver al inicio ${icon("arrow")}</a>`, 1)}</div>`,
    title: "Página no encontrada",
  };
}

function resolveRoute() {
  const { segments, params } = parseHash();
  const [head, second, third] = segments;
  if (!head) {
    return { name: "inicio", nav: "inicio", title: "", view: () => homeView(state) };
  }
  if (head === "mercados") {
    return { name: "mercados", nav: "mercados", title: "Mercados", view: () => marketsView(state, params) };
  }
  if (head === "screener") {
    return { name: "screener", nav: "screener", title: "Screener", view: () => screenerView(state, params) };
  }
  if (head === "activo" && second) {
    return {
      name: "activo",
      nav: "mercados",
      title: second.toUpperCase(),
      view: async () => {
        const asset = await loadAsset(second);
        return assetView(state, params, { asset });
      },
      notFound: "activo",
    };
  }
  if (head === "cartera") {
    return { name: "cartera", nav: "cartera", title: "Cartera", view: () => portfolioView(state) };
  }
  if (head === "calendario") {
    return { name: "calendario", nav: "calendario", title: "Calendario", view: () => calendarView(state, params) };
  }
  if (head === "aprender" && second === "guia" && third) {
    return {
      name: "guia",
      nav: "aprender",
      title: "Guía",
      view: () => guideView(state, third),
    };
  }
  if (head === "aprender") {
    return { name: "aprender", nav: "aprender", title: "Aprender", view: () => learnView(state, params) };
  }
  if (head === "briefing" && second) {
    return {
      name: "briefing",
      nav: "aprender",
      title: "Briefing",
      view: () => briefingView(state, second),
    };
  }
  if (head === "comparar" || head === "pro") {
    return {
      name: "comparar",
      nav: "comparar",
      title: "InvestingPro, explicado",
      view: () => compareView(state, { ...params, pro: head === "pro" }),
    };
  }
  return { name: "404", nav: "", title: "Página no encontrada", view: () => notFoundView() };
}

function loadingHtml() {
  return `<div class="wrap loading-page" aria-live="polite">
    <p class="eyebrow">Cargando</p>
    <p class="loading-page__text">Preparando la mesa de datos…</p>
  </div>`;
}

function errorHtml(message) {
  return `<div class="wrap" style="padding-top:40px">${emptyState(
    "No hemos podido cargar esta página",
    message || "Puede que el servidor local no esté disponible o que el activo no exista en el universo de Meridiano.",
    `<button class="btn" type="button" data-action="retry">Reintentar ${icon("arrow")}</button> <a class="btn btn--ghost" href="#/">Volver al inicio</a>`,
    1,
  )}</div>`;
}

async function render({ focus = true } = {}) {
  if (!ready) return;
  const token = ++renderToken;
  const route = resolveRoute();
  const view = document.getElementById("view");
  if (!view) return;

  view.innerHTML = loadingHtml();
  view.setAttribute("aria-busy", "true");
  try {
    const result = await route.view();
    if (token !== renderToken) return;
    const html = typeof result === "string" ? result : result?.html;
    view.innerHTML = html || errorHtml();
    view.removeAttribute("aria-busy");
    if (result && typeof result === "object") result.mount?.(view);
    registerLiveTickers(view);
    updateNav(route.nav);
    setDocumentTitle(result?.title ?? route.title);
    if (!firstRender) {
      scrollTop();
      if (focus) focusMain();
    }
    firstRender = false;
  } catch (error) {
    if (token !== renderToken) return;
    view.removeAttribute("aria-busy");
    console.error("Meridiano · error al renderizar:", error);
    const message = route.notFound === "activo"
      ? `No existe el activo «${escapeTicker(parseHash().segments[1] || "")}» en el universo de Meridiano. Comprueba el ticker o vuelve a mercados.`
      : "Revisa que el servidor local siga en marcha. Si abres el archivo directamente con file://, el navegador bloquea la carga de datos.";
    view.innerHTML = errorHtml(message);
    updateNav(route.nav);
    setDocumentTitle("Error de carga");
    if (!firstRender) focusMain();
    firstRender = false;
  }
}

function escapeTicker(value) {
  return String(value).replace(/[<>&"']/g, "");
}

function syncWatchButtons(ticker, on) {
  document.querySelectorAll("[data-action='watch']").forEach((button) => {
    if (button.dataset.ticker !== ticker) return;
    button.setAttribute("aria-pressed", String(on));
    button.classList.toggle("is-on", on);
    button.classList.toggle("btn--solid", on);
    const label = button.querySelector("[data-watch-label]");
    if (label) label.textContent = on ? "En seguimiento" : "Seguir";
    button.setAttribute("aria-label", on ? `Quitar ${ticker} de la watchlist` : `Añadir ${ticker} a la watchlist`);
  });
}

function quotesFromBootstrap(bootstrap) {
  const quotes = {};
  const market = bootstrap?.market || {};
  for (const list of Object.values(market)) {
    if (!Array.isArray(list)) continue;
    for (const asset of list) {
      if (!asset?.ticker || !Number.isFinite(Number(asset.price))) continue;
      quotes[asset.ticker] = { price: asset.price };
    }
  }
  return quotes;
}

function downloadBackup() {
  const payload = exportData();
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `meridiano-copia-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  toast("Copia descargada");
}

function announceAlerts(triggered) {
  if (!triggered?.length) return;
  const summary = triggered
    .map((alert) => `${alert.ticker} ${alert.direction === "above" ? "superó" : "bajó de"} ${num(alert.target, 2)}`)
    .join(" · ");
  toast(`Alerta: ${summary}`);
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  for (const alert of triggered) {
    try {
      new Notification(`Meridiano · ${alert.ticker}`, {
        body: `${alert.direction === "above" ? "Superó" : "Bajó de"} ${num(alert.target, 2)}. Último precio: ${num(alert.triggeredPrice, 2)}.`,
        tag: `meridiano-alerta-${alert.id}`,
      });
    } catch (error) {
      /* el navegador puede bloquear la notificación aunque haya permiso */
    }
  }
}

async function handleAction(event) {
  const action = event.target.closest("[data-action]");
  if (!action) return;
  const name = action.dataset.action;
  if (name === "delete-alert") {
    event.preventDefault();
    removeLocalAlert(action.dataset.id);
    toast("Alerta eliminada");
    await render({ focus: false });
    return;
  }
  if (name === "reset-alert") {
    event.preventDefault();
    resetLocalAlert(action.dataset.id);
    toast("Alerta reactivada");
    await render({ focus: false });
    return;
  }
  if (name === "check-alerts") {
    event.preventDefault();
    const triggered = checkLocalAlerts(quotesFromBootstrap(state.bootstrap), { force: true });
    await render({ focus: false });
    if (!triggered.length) toast("Alertas comprobadas con el último precio disponible");
    return;
  }
  if (name === "notify-permission") {
    event.preventDefault();
    if (!("Notification" in window)) {
      toast("Este navegador no admite avisos emergentes");
      return;
    }
    const result = await Notification.requestPermission();
    toast(result === "granted" ? "Avisos del navegador activados" : "No se activaron los avisos");
    if (result === "granted") await render({ focus: false });
    return;
  }
  if (name === "export-data") {
    event.preventDefault();
    downloadBackup();
    return;
  }
  if (name === "watch") {
    event.preventDefault();
    const ticker = action.dataset.ticker;
    if (!ticker) return;
    const on = toggleWatch(ticker);
    syncWatchButtons(ticker, on);
    toast(on ? `${ticker} añadido a la watchlist` : `${ticker} fuera de la watchlist`);
    return;
  }
  if (name === "unwatch") {
    event.preventDefault();
    const ticker = action.dataset.ticker;
    if (!ticker) return;
    removeWatch(ticker);
    toast(`${ticker} fuera de la watchlist`);
    render({ focus: false });
    return;
  }
  if (name === "remove-position") {
    event.preventDefault();
    const index = Number(action.dataset.index);
    if (!Number.isInteger(index)) return;
    removePosition(index);
    toast("Posición eliminada de la cartera");
    render({ focus: false });
    return;
  }
  if (name === "clear-portfolio") {
    event.preventDefault();
    if (window.confirm("¿Vaciar toda la cartera? Esta acción no se puede deshacer.")) {
      clearPortfolio();
      toast("Cartera vaciada");
      render({ focus: false });
    }
    return;
  }
  if (name === "copy-link") {
    event.preventDefault();
    const target = action.dataset.copyUrl;
    const url = target ? new URL(target, window.location.href).href : window.location.href;
    copyText(url);
    return;
  }
  if (name === "sources") {
    event.preventDefault();
    openSources();
    return;
  }
  if (name === "retry") {
    event.preventDefault();
    render();
  }
}

function closeDialogs() {
  document.querySelectorAll("dialog[open]").forEach((dialog) => {
    try { dialog.close(); } catch (error) { /* nada */ }
  });
}

async function boot() {
  try {
    const core = await loadCore();
    Object.assign(state, core);
    ready = true;
    configureUI({
      getState: () => state,
      navigate: (hash) => {
        window.location.hash = hash.startsWith("#") ? hash : `#${hash}`;
      },
    });
    initUI();
    initRealtime(state.bootstrap);
    checkLocalAlerts(quotesFromBootstrap(state.bootstrap), { force: true });
    setMarketMeta(state.bootstrap, { autoRefresh: quotesEnabled() });
    renderTape(state.bootstrap);
    await render({ focus: false });
  } catch (error) {
    ready = false;
    const view = document.getElementById("view");
    if (view) {
      view.innerHTML = errorHtml("No se han podido cargar los datos. Arranca el servidor con «python -m uvicorn app:app --reload» o sirve la carpeta web con «python -m http.server». Abrir el archivo con file:// no funciona porque el navegador bloquea fetch.");
    }
    setDocumentTitle("Error de carga");
  }
}

document.addEventListener("click", handleAction);
window.addEventListener("meridiano:alerts", (event) => announceAlerts(event.detail?.triggered));
window.addEventListener("hashchange", () => {
  if (window.location.hash && !window.location.hash.startsWith("#/")) return;
  closeDialogs();
  render();
});

// La app se puede instalar y seguir abriendo si el servidor local no está.
// El service worker solo cachea el shell y los JSON; nunca las rutas de auth.
if ("serviceWorker" in navigator && window.location.protocol.startsWith("http")) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch(() => {
      /* sin service worker la app sigue funcionando igual */
    });
  });
}

boot();
