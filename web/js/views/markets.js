/* Mercados: índices, acciones, ETFs, cripto, divisas, materias primas y bonos. */

import {
  escapeHtml, num, pct, x, price, changePct, typePlural, typeLabel, compactMoney,
  isLiveData, sourceLabel,
} from "../format.js";
import { sparkFor, changeTag, infoBtn, icon, emptyState } from "../ui.js";
import { isWatched } from "../store.js";

const TABS = [
  { id: "indices", label: "Índices", type: "index" },
  { id: "acciones", label: "Acciones", type: "stock" },
  { id: "etfs", label: "ETFs", type: "etf" },
  { id: "cripto", label: "Cripto", type: "crypto" },
  { id: "divisas", label: "Divisas", type: "currency" },
  { id: "materias", label: "Materias primas", type: "commodity" },
  { id: "bonos", label: "Bonos", type: "bond" },
];

function marketKey(type) {
  return {
    index: "indices",
    stock: "stocks",
    etf: "etfs",
    crypto: "crypto",
    currency: "currencies",
    commodity: "commodities",
    bond: "bonds",
  }[type];
}

function sortLink(label, key, { clase, sort, order }) {
  const active = sort === key;
  const next = active && order === "desc" ? "asc" : "desc";
  const arrow = active ? (order === "desc" ? "▼" : "▲") : "↕";
  return `<a class="sort-btn" href="#/mercados?clase=${clase}&sort=${key}&order=${next}" ${active ? `data-dir="${order}"` : ""}>${label}<span class="sort-arrow" aria-hidden="true">${arrow}</span></a>`;
}

function star(ticker) {
  const on = isWatched(ticker);
  return `<button class="star-btn ${on ? "is-on" : ""}" type="button" data-action="watch" data-ticker="${escapeHtml(ticker)}" aria-pressed="${on}" aria-label="${on ? "Quitar de la watchlist" : "Añadir a la watchlist"}">${icon("star")}</button>`;
}

function columnsFor(type, params) {
  const commonStart = `
    <th scope="col" aria-label="Watchlist"></th>
    <th scope="col">${sortLink("Activo", "ticker", params)}</th>
    <th scope="col" class="num">${sortLink("Precio", "price", params)}</th>
    <th scope="col" class="num">${sortLink("Cambio", "changePct", params)}</th>
    <th scope="col" class="num">30 días</th>`;
  const commonEnd = `
    <th scope="col" class="num">${sortLink("1 año", "ret1y", params)}</th>
    <th scope="col" class="num">${sortLink("Volatilidad", "volatility", params)}</th>`;
  if (type === "stock") {
    return `${commonStart}${commonEnd}
      <th scope="col" class="num">${sortLink("PER", "pe", params)}</th>
      <th scope="col" class="num">${sortLink("Yield", "dividendYield", params)}</th>
      <th scope="col" class="num">${sortLink("Salud", "score", params)}</th>
      <th scope="col" class="num">${sortLink("Capitalización", "marketCapUsd", params)}</th>`;
  }
  if (type === "etf") {
    return `${commonStart}${commonEnd}
      <th scope="col" class="num">${sortLink("TER", "ter", params)}</th>
      <th scope="col" class="num">${sortLink("Yield", "dividendYield", params)}</th>
      <th scope="col" class="num">${sortLink("Patrimonio", "marketCapUsd", params)}</th>`;
  }
  if (type === "bond") {
    return `<th scope="col" aria-label="Watchlist"></th>
      <th scope="col">${sortLink("Bono", "ticker", params)}</th>
      <th scope="col" class="num">${sortLink("Rendimiento", "price", params)}</th>
      <th scope="col" class="num">${sortLink("Variación", "changePp", params)}</th>
      <th scope="col" class="num">30 días</th>
      <th scope="col" class="num">${sortLink("1 año", "ret1y", params)}</th>
      <th scope="col" class="num">${sortLink("Volatilidad", "volatility", params)}</th>`;
  }
  return `${commonStart}${commonEnd}
    <th scope="col" class="num">${sortLink("Rango 52s", "range52", params)}</th>`;
}

function cellValue(asset, type) {
  const isYield = type === "bond";
  if (type === "stock") {
    return `<td class="num">${x(asset.pe)}</td>
      <td class="num">${asset.dividendYield ? pct(asset.dividendYield) : "—"}</td>
      <td class="num">${asset.score !== null && asset.score !== undefined ? `${asset.score}<span class="tiny muted">/100</span>` : "—"}</td>
      <td class="num">${compactMoney(asset.marketCapUsd, "USD")}</td>`;
  }
  if (type === "etf") {
    return `<td class="num">${asset.ter !== undefined && asset.ter !== null ? pct(asset.ter, 2) : "—"}</td>
      <td class="num">${asset.dividendYield ? pct(asset.dividendYield) : "—"}</td>
      <td class="num">${compactMoney(asset.marketCap, asset.currency)}</td>`;
  }
  return `<td class="num">${asset.range52 !== null && asset.range52 !== undefined ? `${num(asset.range52 * 100, 0)} %` : "—"}</td>`;
}

function rowFor(asset, type) {
  const isYield = type === "bond";
  const name = type === "bond"
    ? `<span class="ticker">${escapeHtml(asset.name)}</span><span class="name">${escapeHtml(asset.ticker)}</span>`
    : `<span class="ticker">${escapeHtml(asset.ticker)}</span><span class="name">${escapeHtml(asset.name)}</span>`;
  const change = type === "bond"
    ? `<td class="num" data-live-change>${asset.changePp > 0 ? "+" : ""}${num(asset.changePp, 3)} pp</td>`
    : `<td class="num" data-live-change>${changeTag(asset.changePct, { absolute: asset.change, currency: asset.currency })}</td>`;
  const tail = type === "bond"
    ? `<td class="num">${sparkFor(asset)}</td>
       <td class="num">${pct(asset.ret1y, 1, true)}</td>
       <td class="num">${pct(asset.volatility)}</td>`
    : `<td class="num">${sparkFor(asset)}</td>
       <td class="num">${pct(asset.ret1y, 1, true)}</td>
       <td class="num">${pct(asset.volatility)}</td>
       ${cellValue(asset, type)}`;
  return `<tr data-search="${escapeHtml(`${asset.ticker} ${asset.name} ${asset.sector || ""}`.toLowerCase())}" data-sector="${escapeHtml(asset.sector || "")}" data-live-ticker="${escapeHtml(asset.ticker)}" data-live-currency="${escapeHtml(asset.currency || "USD")}" data-live-yield="${isYield ? "1" : "0"}" data-live-format="full">
    <td>${star(asset.ticker)}</td>
    <td><a class="row-link" href="#/activo/${encodeURIComponent(asset.ticker)}">${name}</a></td>
    <td class="num" data-live-price>${price(asset.price, asset.currency, isYield)}</td>
    ${change}
    ${tail}
  </tr>`;
}

function radarItem(asset) {
  return `<a class="watch-row" href="#/activo/${encodeURIComponent(asset.ticker)}" data-live-ticker="${escapeHtml(asset.ticker)}" data-live-currency="${escapeHtml(asset.currency || "USD")}" data-live-format="plain">
    <span><span class="watch-row__name">${escapeHtml(asset.ticker)}</span><br><span class="tiny muted">${escapeHtml(asset.name)}</span></span>
    <span class="watch-row__price" data-live-price>${price(asset.price, asset.currency)}</span>
    <span class="watch-row__change ${asset.changePct >= 0 ? "up" : "down"}" data-live-change>${changePct(asset.changePct)}</span>
  </a>`;
}

export function marketsView(state, params) {
  const clase = TABS.some((tab) => tab.id === params.clase) ? params.clase : "indices";
  const live = isLiveData(state);
  const provider = sourceLabel(state);
  const tab = TABS.find((item) => item.id === clase);
  const type = tab.type;
  const assets = [...(state.bootstrap.market[marketKey(type)] || [])];
  const sort = params.sort || (type === "stock" ? "marketCapUsd" : "changePct");
  const order = params.order === "asc" ? "asc" : "desc";
  const sectors = [...new Set((state.bootstrap.market.stocks || []).map((stock) => stock.sector).filter(Boolean))].sort();
  assets.sort((a, b) => {
    const av = a[sort];
    const bv = b[sort];
    if (av === null || av === undefined) return 1;
    if (bv === null || bv === undefined) return -1;
    if (typeof av === "string" || typeof bv === "string") {
      return order === "asc" ? String(av).localeCompare(String(bv), "es") : String(bv).localeCompare(String(av), "es");
    }
    return order === "asc" ? av - bv : bv - av;
  });
  const paramsForSort = { clase, sort, order };
  const gainers = state.bootstrap.topGainers || [];
  const losers = state.bootstrap.topLosers || [];

  const html = `
  <div class="wrap">
    <header class="page-head">
      <div class="page-head__row">
        <div>
          <p class="kicker">Mesa de datos</p>
          <h1>Mercados</h1>
          <p class="page-head__deck">Siete clases de activos, un mismo lenguaje: precio, riesgo y contexto. ${live ? `Los precios se refrescan solos cada 30 s desde ${provider}; la fuente puede servirlos con 15-20 minutos de retraso.` : "Los datos son simulados; las fórmulas y las preguntas son reales."}</p>
        </div>
        <div class="chips" aria-label="Resumen del universo">
          <span class="tag">${state.bootstrap.meta.universeSize} activos</span>
          <span class="tag">${state.bootstrap.market.stocks.length} acciones</span>
          <span class="tag">${live ? `Datos de mercado · ${escapeHtml(provider)}` : "Datos simulados"}</span>
        </div>
      </div>
    </header>

    <section class="section" style="padding-top:26px;padding-bottom:30px">
      <div class="grid-2">
        <div>
          <div class="results-head"><h2>Mayores subidas</h2><span class="results-count">Hoy · ${live ? "mercado" : "simulado"}</span></div>
          <div class="watchlist">${gainers.map(radarItem).join("")}</div>
        </div>
        <div>
          <div class="results-head"><h2>Mayores caídas</h2><span class="results-count">Hoy · ${live ? "mercado" : "simulado"}</span></div>
          <div class="watchlist">${losers.map(radarItem).join("")}</div>
        </div>
      </div>
    </section>

    <section class="section" style="border-bottom:0;padding-top:0">
      <div class="tabs" role="tablist" aria-label="Clases de activo">
        ${TABS.map((item) => `<a class="tab" role="tab" aria-selected="${item.id === clase}" href="#/mercados?clase=${item.id}">${item.label}</a>`).join("")}
      </div>
      <div class="toolbar">
        <div class="toolbar__left">
          <label class="search-inline" aria-label="Buscar en ${escapeHtml(tab.label)}">
            ${icon("search")}
            <input id="market-search" type="search" placeholder="Filtrar por ticker o nombre…" autocomplete="off">
          </label>
          ${type === "stock" ? `<select class="select" id="market-sector" aria-label="Filtrar por sector" style="width:auto"><option value="">Todos los sectores</option>${sectors.map((sector) => `<option value="${escapeHtml(sector)}">${escapeHtml(sector)}</option>`).join("")}</select>` : ""}
        </div>
        <div class="toolbar__right">
          <span class="results-count" id="market-count">${assets.length} ${assets.length === 1 ? "activo" : "activos"}</span>
          <a class="btn btn--small" href="#/screener">Screener ${icon("arrow")}</a>
        </div>
      </div>
      <div class="table-wrap" tabindex="0" role="region" aria-label="Tabla de ${escapeHtml(tab.label)} desplazable">
        <table class="data-table">
          <caption>${escapeHtml(typePlural(type))} del universo de Meridiano. Ordena pulsando las cabeceras. ${live ? `Datos de ${escapeHtml(provider)}; la tabla se actualiza cada 30 s y la fuente puede servirlos con retraso.` : "Datos simulados."}</caption>
          <thead><tr>${columnsFor(type, paramsForSort)}</tr></thead>
          <tbody id="market-body">${assets.map((asset) => rowFor(asset, type)).join("")}</tbody>
        </table>
      </div>
      <p class="table-foot"><span>${live ? `Precios y fundamentales de ${escapeHtml(provider)} · actualización automática; pueden llegar con retraso` : "Precios y fundamentales simulados · No son cotizaciones reales"}</span><span>Haz clic en una fila para abrir la ficha</span></p>
    </section>
  </div>`;

  function mount(root) {
    const input = root.querySelector("#market-search");
    const sector = root.querySelector("#market-sector");
    const body = root.querySelector("#market-body");
    const count = root.querySelector("#market-count");
    if (!input || !body) return;
    function filter() {
      const needle = input.value.trim().toLowerCase();
      const chosenSector = sector?.value || "";
      let visible = 0;
      body.querySelectorAll("tr").forEach((row) => {
        const matchText = !needle || row.dataset.search.includes(needle);
        const matchSector = !chosenSector || row.dataset.sector === chosenSector;
        const show = matchText && matchSector;
        row.hidden = !show;
        if (show) visible += 1;
      });
      if (count) count.textContent = `${visible} ${visible === 1 ? "activo" : "activos"}`;
    }
    input.addEventListener("input", filter);
    sector?.addEventListener("change", filter);
  }

  return { html, mount };
}
