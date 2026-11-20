/* Screener: filtros explicados, presets, ordenación, URL compartible y CSV. */

import {
  escapeHtml, num, pct, x, price, changePct, csvEscape, compactMoney,
  isLiveData, sourceLabel,
} from "../format.js";
import { infoBtn, icon, emptyState, changeTag } from "../ui.js";
import { isWatched } from "../store.js";

const FILTERS = [
  { key: "pe_max", label: "PER máximo", short: "PER ≤", placeholder: "25", kind: "x", field: "pe", slug: "per" },
  { key: "peg_max", label: "PEG máximo", short: "PEG ≤", placeholder: "2", kind: "x", field: "peg", slug: "peg" },
  { key: "pb_max", label: "P/B máximo", short: "P/B ≤", placeholder: "5", kind: "x", field: "pb", slug: "precio-valor-contable" },
  { key: "roe_min", label: "ROE mínimo", short: "ROE ≥", placeholder: "15", kind: "pct", field: "roe", slug: "roe" },
  { key: "net_margin_min", label: "Margen neto mínimo", short: "Margen neto ≥", placeholder: "10", kind: "pct", field: "netMargin", slug: "margen-neto" },
  { key: "debt_equity_max", label: "Deuda / equity máximo", short: "D/E ≤", placeholder: "1", kind: "x", field: "debtEquity", slug: "deuda-equity" },
  { key: "fcf_yield_min", label: "FCF yield mínimo", short: "FCF yield ≥", placeholder: "3", kind: "pct", field: "fcfYield", slug: "fcf-yield" },
  { key: "dividend_yield_min", label: "Dividendo mínimo", short: "Yield ≥", placeholder: "2", kind: "pct", field: "dividendYield", slug: "dividend-yield" },
  { key: "revenue_growth_min", label: "Crecimiento de ingresos mínimo", short: "Ingresos ≥", placeholder: "10", kind: "pct", field: "revenueGrowth", slug: "crecimiento-ingresos" },
  { key: "eps_growth_min", label: "Crecimiento del BPA mínimo", short: "BPA ≥", placeholder: "10", kind: "pct", field: "epsGrowth", slug: "crecimiento-bpa" },
  { key: "payout_max", label: "Payout máximo", short: "Payout ≤", placeholder: "70", kind: "pct", field: "payout", slug: "payout" },
  { key: "score_min", label: "Salud mínima (0-100)", short: "Salud ≥", placeholder: "60", kind: "score", field: "score", slug: "salud-financiera" },
  { key: "analyst_upside_min", label: "Potencial del consenso mínimo", short: "Consenso ≥", placeholder: "10", kind: "pct", field: "analystUpside", slug: "consenso-analistas" },
  { key: "analyst_count_min", label: "Nº mínimo de analistas", short: "Analistas ≥", placeholder: "10", kind: "score", field: "analystCount", slug: "consenso-analistas" },
  { key: "dividend_growth_min", label: "Crecimiento del dividendo 5a mínimo", short: "Div. 5a ≥", placeholder: "5", kind: "pct", field: "dividendGrowth5y", slug: "dividendo" },
  { key: "institutions_min", label: "Propiedad institucional mínima", short: "Instituciones ≥", placeholder: "50", kind: "pct", field: "institutionsPct", slug: "propiedad-institucional" },
  { key: "beta_max", label: "Beta máxima", short: "Beta ≤", placeholder: "1.5", kind: "x", field: "beta", slug: "beta" },
  { key: "rsi_max", label: "RSI máximo (0-100)", short: "RSI ≤", placeholder: "70", kind: "score", field: "rsi", slug: "rsi" },
  { key: "ret_1y_min", label: "Retorno 1 año mínimo", short: "1 año ≥", placeholder: "0", kind: "pct", field: "ret1y", slug: "cagr" },
];

const SORTS = {
  ticker: "Activo",
  price: "Precio",
  pe: "PER",
  roe: "ROE",
  netMargin: "Margen neto",
  debtEquity: "Deuda / equity",
  dividendYield: "Dividendo",
  revenueGrowth: "Crecimiento",
  score: "Salud",
  analystUpside: "Consenso",
  analystCount: "Analistas",
  dividendGrowth5y: "Crecimiento del dividendo",
  institutionsPct: "Instituciones",
  beta: "Beta",
  rsi: "RSI",
  ret1y: "Retorno 1 año",
};

function fmtFilter(def, value) {
  if (def.kind === "pct") return `${num(value, value < 1 ? 2 : 1)} %`;
  if (def.kind === "score") return num(value, 0);
  return x(value, 2);
}

function readFilters(params) {
  const values = {};
  for (const def of FILTERS) {
    const raw = params[def.key];
    if (raw === undefined || raw === null || raw === "") continue;
    const parsed = Number(String(raw).replace(",", "."));
    if (Number.isFinite(parsed)) values[def.key] = parsed;
  }
  return values;
}

function presetFilters(preset) {
  if (!preset) return {};
  return Object.fromEntries(
    Object.entries(preset.filters || {})
      .filter(([, value]) => Number.isFinite(Number(value)))
      .map(([key, value]) => {
        const def = FILTERS.find((item) => item.key === key);
        const display = def?.kind === "pct" ? Number(value) * 100 : Number(value);
        return [key, Math.round(display * 1000) / 1000];
      }),
  );
}

function matches(stock, filters) {
  for (const def of FILTERS) {
    const value = filters[def.key];
    if (value === undefined || value === null) continue;
    const current = stock[def.field];
    if (current === null || current === undefined) return false;
    const target = def.kind === "pct" ? value / 100 : value;
    if (def.key.endsWith("_min") && current < target) return false;
    if (def.key.endsWith("_max") && current > target) return false;
  }
  return true;
}

function buildQuery({ filters, sector, q, preset, sort, order }) {
  const query = new URLSearchParams();
  if (preset) query.set("preset", preset);
  for (const def of FILTERS) {
    const value = filters[def.key];
    if (value !== undefined && value !== null && value !== "") query.set(def.key, String(value));
  }
  if (sector) query.set("sector", sector);
  if (q) query.set("q", q);
  if (sort && sort !== "marketCapUsd") query.set("sort", sort);
  if (order && order !== "desc") query.set("order", order);
  const text = query.toString();
  return text ? `#/screener?${text}` : "#/screener";
}

function sortHref(label, key, { filters, sector, q, preset, sort, order }) {
  const active = sort === key;
  const next = active && order === "desc" ? "asc" : "desc";
  const arrow = active ? (order === "desc" ? "▼" : "▲") : "↕";
  const href = buildQuery({ filters, sector, q, preset, sort: key, order: next });
  return `<a class="sort-btn" href="${href}" ${active ? `data-dir="${order}"` : ""}>${label}<span class="sort-arrow" aria-hidden="true">${arrow}</span></a>`;
}

function star(ticker) {
  const on = isWatched(ticker);
  return `<button class="star-btn ${on ? "is-on" : ""}" type="button" data-action="watch" data-ticker="${escapeHtml(ticker)}" aria-pressed="${on}" aria-label="${on ? "Quitar de la watchlist" : "Añadir a la watchlist"}">${icon("star")}</button>`;
}

function row(stock) {
  return `<tr data-ticker="${escapeHtml(stock.ticker)}">
    <td>${star(stock.ticker)}</td>
    <td><a class="row-link" href="#/activo/${encodeURIComponent(stock.ticker)}"><span class="ticker">${escapeHtml(stock.ticker)}</span><span class="name">${escapeHtml(stock.name)}</span></a></td>
    <td class="num">${price(stock.price, stock.currency)}</td>
    <td class="num">${x(stock.pe)}</td>
    <td class="num">${pct(stock.roe)}</td>
    <td class="num">${pct(stock.netMargin)}</td>
    <td class="num">${x(stock.debtEquity)}</td>
    <td class="num">${stock.dividendYield ? pct(stock.dividendYield) : "—"}</td>
    <td class="num">${pct(stock.revenueGrowth, 1, true)}</td>
    <td class="num ${stock.analystUpside >= 0 ? "up" : "down"}">${stock.analystUpside !== null && stock.analystUpside !== undefined ? pct(stock.analystUpside, 1, true) : "—"}</td>
    <td class="num">${stock.institutionsPct !== null && stock.institutionsPct !== undefined ? pct(stock.institutionsPct) : "—"}</td>
    <td class="num">${stock.score !== null && stock.score !== undefined ? `${stock.score}<span class="tiny muted">/100</span>` : "—"}</td>
  </tr>`;
}

function presetChips(screens, activePreset) {
  return `<div class="presets" aria-label="Pantallas predefinidas">
    <a class="chip ${!activePreset ? "is-active" : ""}" href="#/screener">Todo el universo</a>
    ${screens.map((screen) => `<a class="chip ${activePreset === screen.id ? "is-active" : ""}" href="#/screener?preset=${encodeURIComponent(screen.id)}" title="${escapeHtml(screen.description)}">${escapeHtml(screen.name)}</a>`).join("")}
  </div>`;
}

function filterSummary(filters, { sector, q, preset, sort, order }) {
  const chips = [];
  for (const def of FILTERS) {
    const value = filters[def.key];
    if (value === undefined || value === null || value === "") continue;
    const rest = { ...filters };
    delete rest[def.key];
    chips.push(`<a class="tag tag--accent" href="${buildQuery({ filters: rest, sector, q, preset, sort, order })}" title="Quitar este filtro">${escapeHtml(def.short)} ${fmtFilter(def, value)} ×</a>`);
  }
  if (sector) chips.push(`<a class="tag" href="${buildQuery({ filters, sector: "", q, preset, sort, order })}" title="Quitar sector">${escapeHtml(sector)} ×</a>`);
  if (q) chips.push(`<a class="tag" href="${buildQuery({ filters, sector, q: "", preset, sort, order })}" title="Quitar búsqueda">«${escapeHtml(q)}» ×</a>`);
  return chips.length ? `<div class="filter-summary" aria-label="Filtros activos">${chips.join("")}</div>` : "";
}

export function screenerView(state, params) {
  const stocks = state.bootstrap.market.stocks || [];
  const screens = state.bootstrap.screens || [];
  const live = isLiveData(state);
  const provider = sourceLabel(state);
  const activePreset = screens.find((screen) => screen.id === params.preset) || null;
  const filters = { ...presetFilters(activePreset), ...readFilters(params) };
  const sector = params.sector || "";
  const q = params.q || "";
  const sort = SORTS[params.sort] ? params.sort : "marketCapUsd";
  const order = params.order === "asc" ? "asc" : "desc";

  const needle = q.trim().toLowerCase();
  const filtered = stocks.filter((stock) => {
    if (sector && stock.sector !== sector) return false;
    if (needle && !`${stock.ticker} ${stock.name} ${stock.sector}`.toLowerCase().includes(needle)) return false;
    return matches(stock, filters);
  });
  filtered.sort((a, b) => {
    const av = a[sort];
    const bv = b[sort];
    if (av === null || av === undefined) return 1;
    if (bv === null || bv === undefined) return -1;
    if (typeof av === "string" || typeof bv === "string") {
      return order === "asc" ? String(av).localeCompare(String(bv), "es") : String(bv).localeCompare(String(av), "es");
    }
    return order === "asc" ? av - bv : bv - av;
  });

  const sectors = [...new Set(stocks.map((stock) => stock.sector).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es"));
  const queryState = { filters, sector, q, preset: activePreset?.id || "", sort, order };
  const shareUrl = buildQuery(queryState);

  const html = `
  <div class="wrap">
    <header class="page-head">
      <div class="page-head__row">
        <div>
          <p class="kicker">Criba abierta</p>
          <h1>Screener</h1>
          <p class="page-head__deck">${stocks.length} acciones, ${FILTERS.length} filtros y una regla: si no entiendes por qué un valor aparece, no lo uses. Cada criterio tiene su explicación y su letra pequeña. Incluye consenso de analistas, dividendo, propiedad institucional, beta, RSI y retorno.</p>
        </div>
        <div class="chips">
          <span class="tag">${live ? `Datos de mercado · ${escapeHtml(provider)}` : "Datos simulados"}</span>
          <span class="tag">Sin registro</span>
          <span class="tag">URL compartible</span>
        </div>
      </div>
    </header>

    <section style="padding-top:20px">
      ${presetChips(screens, activePreset?.id || "")}
      ${activePreset ? `<div class="panel panel--flat" style="margin-bottom:18px"><p class="eyebrow">Pantalla: ${escapeHtml(activePreset.name)}</p><p class="small muted" style="margin-top:6px">${escapeHtml(activePreset.why || activePreset.description)}</p></div>` : ""}

      <div class="screener-layout">
        <form class="filters is-collapsed" id="screener-form" aria-label="Filtros del screener">
          <div class="filters__head">
            <span class="filters__title">Filtros</span>
            <button class="filters__toggle" type="button" aria-controls="screener-filter-fields" aria-expanded="false">
              <span data-filter-label>Mostrar filtros</span> ${icon("chevron")}
            </button>
            <a class="tiny muted" href="#/screener">Limpiar todo</a>
          </div>
          <div class="filters__body" id="screener-filter-fields">
            <div class="filters__grid">
              <div class="field">
                <label for="screen-q">Buscar</label>
                <input class="input" id="screen-q" name="q" type="search" value="${escapeHtml(q)}" placeholder="Ticker o empresa" autocomplete="off">
              </div>
              <div class="field">
                <label for="screen-sector">Sector</label>
                <select class="select" id="screen-sector" name="sector">
                  <option value="">Todos los sectores</option>
                  ${sectors.map((item) => `<option value="${escapeHtml(item)}" ${item === sector ? "selected" : ""}>${escapeHtml(item)}</option>`).join("")}
                </select>
              </div>
              ${FILTERS.map((def) => `<div class="field">
                <label for="f-${def.key}">${escapeHtml(def.label)} ${infoBtn(def.slug, `Explicar ${def.label}`)}</label>
                <input class="input" id="f-${def.key}" name="${def.key}" type="number" inputmode="decimal" step="any" min="0" value="${filters[def.key] ?? ""}" placeholder="${def.placeholder}">
              </div>`).join("")}
            </div>
            <div class="filters__actions">
              <button class="btn btn--solid btn--wide" type="submit">Aplicar filtros</button>
              <a class="btn btn--ghost btn--wide" href="#/screener">Restablecer</a>
            </div>
            <p class="small muted" style="margin-top:12px">Los porcentajes se escriben en tanto por ciento: 15 significa 15 %. Los múltiplos, en veces: 25 significa 25×.</p>
          </div>
        </form>

        <div>
          <div class="results-head">
            <div>
              <h2>Resultados</h2>
              <span class="results-count" id="screen-count">${filtered.length} de ${stocks.length} acciones</span>
            </div>
            <div class="toolbar__right">
              <button class="btn btn--small" type="button" id="screen-csv">${icon("download")} CSV</button>
              <button class="btn btn--small btn--ghost" type="button" data-action="copy-link" data-copy-url="${escapeHtml(shareUrl)}">Copiar enlace</button>
            </div>
          </div>
          ${filterSummary(filters, queryState)}
          ${filtered.length ? `
          <div class="table-wrap" tabindex="0" role="region" aria-label="Resultados del screener, tabla desplazable">
            <table class="data-table screener-table">
              <caption>Acciones que cumplen los filtros activos. Ordena pulsando las cabeceras. ${live ? `Datos de ${escapeHtml(provider)}; la tabla se actualiza cada 30 s y la fuente puede servirlos con retraso.` : "Datos simulados."}</caption>
              <thead><tr>
                <th scope="col" aria-label="Watchlist"></th>
                <th scope="col">${sortHref("Activo", "ticker", queryState)}</th>
                <th scope="col" class="num">${sortHref("Precio", "price", queryState)}</th>
                <th scope="col" class="num">${sortHref("PER", "pe", queryState)}</th>
                <th scope="col" class="num">${sortHref("ROE", "roe", queryState)}</th>
                <th scope="col" class="num">${sortHref("Margen neto", "netMargin", queryState)}</th>
                <th scope="col" class="num">${sortHref("D/E", "debtEquity", queryState)}</th>
                <th scope="col" class="num">${sortHref("Yield", "dividendYield", queryState)}</th>
                <th scope="col" class="num">${sortHref("Crecimiento", "revenueGrowth", queryState)}</th>
                <th scope="col" class="num">${sortHref("Consenso", "analystUpside", queryState)}</th>
                <th scope="col" class="num">${sortHref("Inst.", "institutionsPct", queryState)}</th>
                <th scope="col" class="num">${sortHref("Salud", "score", queryState)}</th>
              </tr></thead>
              <tbody id="screen-body">${filtered.map(row).join("")}</tbody>
            </table>
          </div>
          <p class="table-foot"><span>Una criba no es una recomendación. Verifica siempre el negocio y el contexto.</span><span>${filtered.length} ${filtered.length === 1 ? "resultado" : "resultados"}</span></p>
          ` : emptyState("Ninguna acción cumple todos los filtros", "Prueba a relajar un criterio o a quitar un filtro. Un screener demasiado estricto también es una forma de sesgo.", `<a class="btn btn--small" href="#/screener">Quitar filtros ${icon("arrow")}</a>`)}
        </div>
      </div>
    </section>
  </div>`;

  function mount(root) {
    const form = root.querySelector("#screener-form");
    const toggle = form?.querySelector(".filters__toggle");
    toggle?.addEventListener("click", () => {
      const collapsed = form.classList.toggle("is-collapsed");
      toggle.setAttribute("aria-expanded", String(!collapsed));
      const label = toggle.querySelector("[data-filter-label]");
      if (label) label.textContent = collapsed ? "Mostrar filtros" : "Ocultar filtros";
    });
    form?.addEventListener("submit", (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const next = {};
      for (const def of FILTERS) {
        const raw = String(data.get(def.key) || "").trim();
        if (!raw) continue;
        const parsed = Number(raw.replace(",", "."));
        if (Number.isFinite(parsed)) next[def.key] = parsed;
      }
      const nextSector = String(data.get("sector") || "");
      const nextQ = String(data.get("q") || "").trim();
      const href = buildQuery({ filters: next, sector: nextSector, q: nextQ, preset: "", sort, order });
      window.location.hash = href;
    });

    root.querySelector("#screen-csv")?.addEventListener("click", () => {
      const headers = ["Ticker", "Empresa", "Sector", "Precio", "Divisa", "PER", "ROE", "Margen neto", "Deuda/Equity", "Dividendo", "Crecimiento ingresos", "Consenso", "Instituciones", "Salud"];
      const lines = [headers.map(csvEscape).join(";")];
      for (const stock of filtered) {
        lines.push([
          stock.ticker, stock.name, stock.sector, stock.price, stock.currency,
          stock.pe, stock.roe, stock.netMargin, stock.debtEquity,
          stock.dividendYield, stock.revenueGrowth, stock.analystUpside,
          stock.institutionsPct, stock.score,
        ].map(csvEscape).join(";"));
      }
      const blob = new Blob([`\uFEFF${lines.join("\r\n")}`], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "meridiano-screener.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    });
  }

  return { html, mount };
}
