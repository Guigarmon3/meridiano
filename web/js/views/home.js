/* Portada editorial. */

import {
  escapeHtml, num, pct, x, price, changePct, dateShort, dateTimeShort, timeAgo, typeLabel,
  isLiveData, sourceLabel,
} from "../format.js";
import { sectionHead, infoBtn, sparkFor, changeTag, importanceDots, icon } from "../ui.js";

function pulseRow(asset) {
  const isYield = asset.type === "bond";
  const cls = asset.changePct > 0 ? "up" : asset.changePct < 0 ? "down" : "neutral";
  return `<a class="pulse-row" href="#/activo/${encodeURIComponent(asset.ticker)}" data-live-ticker="${escapeHtml(asset.ticker)}" data-live-currency="${escapeHtml(asset.currency || "USD")}" data-live-yield="${isYield ? "1" : "0"}" data-live-format="plain">
    <span class="pulse-row__name"><span class="pulse-row__ticker">${escapeHtml(asset.ticker)}</span><span class="pulse-row__label">${escapeHtml(asset.name)}</span></span>
    ${sparkFor(asset)}
    <span class="pulse-row__price" data-live-price>${price(asset.price, asset.currency, isYield)}</span>
    <span class="pulse-row__change ${cls}" data-live-change>${changePct(asset.changePct)}</span>
  </a>`;
}

function metricCard({ term, value, formula, text, slug, meta }) {
  return `<article class="metric-card">
    <div class="metric-card__head">
      <span class="metric-card__term">${escapeHtml(term)}</span>
      ${infoBtn(slug, `Explicar ${term}`)}
    </div>
    <p class="metric-card__value">${value}</p>
    <div class="metric-card__formula">${escapeHtml(formula)}</div>
    <p>${escapeHtml(text)}</p>
    ${meta ? `<p class="metric-card__meta">${escapeHtml(meta)}</p>` : ""}
  </article>`;
}

function criteriaChips(filters) {
  const labels = {
    roe_min: ["ROE ≥", "pct"],
    pe_max: ["PER ≤", "x"],
    debt_equity_max: ["D/E ≤", "x"],
    net_margin_min: ["Margen neto ≥", "pct"],
    dividend_yield_min: ["Yield ≥", "pct"],
    payout_max: ["Payout ≤", "pct"],
    fcf_yield_min: ["FCF yield ≥", "pct"],
    revenue_growth_min: ["Ingresos ≥", "pct"],
    eps_growth_min: ["BPA ≥", "pct"],
    peg_max: ["PEG ≤", "x"],
    gross_margin_min: ["Margen bruto ≥", "pct"],
    pb_max: ["P/B ≤", "x"],
  };
  return Object.entries(filters || {}).slice(0, 4).map(([key, value]) => {
    const [label, kind] = labels[key] || [key, "x"];
    const formatted = kind === "pct" ? pct(value, 0) : x(value, 1);
    return `<span class="tag">${escapeHtml(label)} ${formatted}</span>`;
  }).join("");
}

function briefingItem(item, index) {
  return `<article class="briefing-item">
    <span class="briefing-item__num">${String(index).padStart(2, "0")}</span>
    <div>
      <h4><a href="#/briefing/${encodeURIComponent(item.id)}">${escapeHtml(item.title)}</a></h4>
      <p>${escapeHtml(item.category)} · ${timeAgo(item.date)} · ${item.read_time} min</p>
    </div>
  </article>`;
}

export function homeView(state) {
  const { bootstrap, news, calendar } = state;
  const live = isLiveData(state);
  const provider = sourceLabel(state);
  const market = bootstrap.market;
  const spx = market.indices.find((asset) => asset.ticker === "SPX") || market.indices[0];
  const breadth = bootstrap.breadth || { advancers: 0, decliners: 0, unchanged: 0 };
  const totalBreadth = breadth.advancers + breadth.decliners + breadth.unchanged || 1;
  const stocks = market.stocks || [];
  const avgVol = stocks.length ? stocks.reduce((sum, stock) => sum + (stock.volatility || 0), 0) / stocks.length : null;
  const discounted = stocks.filter((stock) => (stock.fairValueUpside || 0) > 0.1).length;
  const today = new Date().toISOString().slice(0, 10);
  const upcoming = [...calendar].filter((event) => event.date >= today).sort((a, b) => a.date.localeCompare(b.date)).slice(0, 4);
  const agenda = upcoming.length ? upcoming : calendar.slice(0, 4);

  const perStock = stocks.find((stock) => stock.ticker === "AAPL") || stocks[0];
  const debtStock = stocks.find((stock) => stock.netDebtEbitda !== null && stock.netDebtEbitda !== undefined && stock.ticker !== "JPM") || stocks[0];
  const fcfStock = stocks.find((stock) => stock.ticker === "MSFT") || stocks[0];

  const lead = news[0];
  const rest = news.slice(1, 5);
  const indices = ["SPX", "NDX", "SX5E", "DAX", "MSCIW"].map((ticker) => market.indices.find((asset) => asset.ticker === ticker)).filter(Boolean);
  const fx = ["BTC", "ETH", "EURUSD", "USDJPY", "DXY"].map((ticker) => [...market.crypto, ...market.currencies].find((asset) => asset.ticker === ticker)).filter(Boolean);
  const real = ["GOLD", "WTI", "COPPER", "US10Y", "DE10Y"].map((ticker) => [...market.commodities, ...market.bonds].find((asset) => asset.ticker === ticker)).filter(Boolean);

  return `
  <section class="hero wrap">
    <div class="hero__lead">
      <p class="kicker">Edición abierta · ${escapeHtml(bootstrap.meta.marketStatus)}</p>
      <h1>El mercado no premia al que adivina. Premia al que <em>entiende</em>.</h1>
      <p class="hero__deck">Meridiano es un laboratorio para leer acciones, ETFs, bonos y divisas sin humo. Cada ratio tiene fórmula, interpretación y letra pequeña. Sin registro, sin anuncios y sin muros de pago.</p>
      <div class="hero__actions">
        <a class="btn btn--solid" href="#/screener">Abrir el screener ${icon("arrow")}</a>
        <a class="btn" href="#/aprender/guia/analizar-accion">Aprender a leer una ficha</a>
      </div>
      <p class="hero__note"><span>${bootstrap.meta.universeSize} activos ${live ? "con datos de mercado" : "simulados"}</span><span>25 métricas explicadas</span><span>Glosario de ${state.glossary.count} términos</span></p>
    </div>
    <aside class="hero__panel panel--dark" aria-label="Mesa de datos del S&P 500 ${live ? "con datos de mercado" : "simulado"}" data-live-ticker="${escapeHtml(spx.ticker)}" data-live-currency="${escapeHtml(spx.currency || "USD")}" data-live-format="full">
      <div class="hero__panel-top">
        <div>
          <p class="eyebrow">La cifra del día</p>
          <p class="hero__index" data-live-price data-live-plain-price="1">${num(spx.price, 2)}</p>
          <p class="hero__index-change" data-live-change>${changeTag(spx.changePct, { absolute: spx.change, currency: spx.currency })}</p>
        </div>
        <span class="tag tag--accent">${escapeHtml(spx.ticker)}</span>
      </div>
      ${sparkFor(spx)}
      <div class="hero__breadth">
        <p class="eyebrow">Amplitud del mercado</p>
        <div class="breadth-bar" aria-hidden="true">
          <span class="b-up" style="width:${(breadth.advancers / totalBreadth) * 100}%"></span>
          <span class="b-flat" style="width:${(breadth.unchanged / totalBreadth) * 100}%"></span>
          <span class="b-down" style="width:${(breadth.decliners / totalBreadth) * 100}%"></span>
        </div>
        <div class="breadth-legend"><span>${breadth.advancers} suben</span><span>${breadth.unchanged} planos</span><span>${breadth.decliners} bajan</span></div>
      </div>
      <dl class="hero__stats">
        <div class="hero__stat"><dt>Volatilidad media</dt><dd>${pct(avgVol)}</dd></div>
        <div class="hero__stat"><dt>Con descuento</dt><dd>${discounted} <small>/ ${stocks.length}</small></dd></div>
        <div class="hero__stat"><dt>Índices</dt><dd>${market.indices.length}</dd></div>
        <div class="hero__stat"><dt>Datos</dt><dd>${live ? "Mercado" : "Simulados"}</dd></div>
      </dl>
      <p class="tiny" style="margin-top:12px;color:var(--panel-muted)"><span data-live-asof>${live ? `Última cotización · ${dateTimeShort(bootstrap.meta.quoteAsOf || bootstrap.meta.asOf)}` : `Cierre simulado · ${dateShort(bootstrap.meta.asOf)}`}</span>${live ? ` · ${escapeHtml(provider)}` : ""}</p>
    </aside>
  </section>

  <section class="section wrap">
    ${sectionHead({ kicker: "El pulso", title: "Mercados, sin ruido", deck: live ? `Una foto del universo con datos de ${provider}. La tabla se refresca sola cada 30 s; la fuente puede mantener el mismo precio 15-20 minutos.` : "Una foto del universo de demostración. Los precios son simulados; las preguntas que plantean, no.", link: "#/mercados", linkLabel: "Ver todos los mercados" })}
    <div class="pulse-grid">
      <div class="pulse-col">
        <div class="pulse-col__head"><span>Índices</span><span>30 días</span></div>
        ${indices.map(pulseRow).join("")}
      </div>
      <div class="pulse-col">
        <div class="pulse-col__head"><span>Divisas y cripto</span><span>30 días</span></div>
        ${fx.map(pulseRow).join("")}
      </div>
      <div class="pulse-col">
        <div class="pulse-col__head"><span>Materias primas y bonos</span><span>30 días</span></div>
        ${real.map(pulseRow).join("")}
      </div>
    </div>
  </section>

  <section class="section wrap">
    ${sectionHead({ kicker: "La ficha, explicada", title: "Tres números que explican casi todo", deck: "No hace falta mirar 167 métricas. Empieza por estas tres y pregunta siempre por su contexto.", link: "#/aprender", linkLabel: "Abrir el glosario" })}
    <div class="metric-cards">
      ${metricCard({
        term: "PER · precio / beneficio",
        value: perStock ? x(perStock.pe) : "—",
        formula: "PER = precio / beneficio por acción",
        text: perStock ? `${perStock.name} cotiza a ${x(perStock.pe)} beneficios. El mercado está pagando ${x(perStock.pe)} por cada euro de beneficio anual.` : "El múltiplo más usado para comparar empresas del mismo sector.",
        slug: "per",
        meta: perStock ? `BPA ${live ? "implícito" : "simulado"} de ${price(perStock.price / (perStock.pe || 1), perStock.currency)}` : "",
      })}
      ${metricCard({
        term: "Deuda neta / EBITDA",
        value: debtStock ? x(debtStock.netDebtEbitda) : "—",
        formula: "(deuda total − caja) / EBITDA",
        text: debtStock ? `${debtStock.name} necesitaría ${x(debtStock.netDebtEbitda)} años de EBITDA para pagar su deuda neta. Menos de 2× suele ser cómodo; más de 4× exige vigilancia.` : "Mide cuántos años de beneficio operativo harían falta para pagar la deuda neta.",
        slug: "deuda-neta-ebitda",
        meta: debtStock ? `${debtStock.sector} · ${debtStock.ticker}` : "",
      })}
      ${metricCard({
        term: "FCF yield · caja libre",
        value: fcfStock ? pct(fcfStock.fcfYield) : "—",
        formula: "FCF yield = flujo de caja libre / capitalización",
        text: fcfStock ? `${fcfStock.name} genera un ${pct(fcfStock.fcfYield)} de su capitalización en caja libre. Es la caja disponible para dividendos, recompras o deuda.` : "La caja que queda después de invertir para mantener el negocio.",
        slug: "fcf-yield",
        meta: fcfStock ? `Capitalización ${num(fcfStock.marketCap / 1000, 1)} B${fcfStock.currency === "EUR" ? "€" : "$"}` : "",
      })}
    </div>
  </section>

  <section class="section wrap">
    ${sectionHead({ kicker: "Pantallas de la casa", title: "Cribas con criterio, no con promesas", deck: "Cinco formas de mirar el mercado. Cada filtro tiene una razón y un botón de información.", link: "#/screener", linkLabel: "Abrir el screener" })}
    <div class="screens-scroll">
      ${bootstrap.screens.map((screen, index) => `
        <article class="screen-card">
          <span class="screen-card__num">${String(index + 1).padStart(2, "0")}</span>
          <h3 class="screen-card__name">${escapeHtml(screen.name)}</h3>
          <p class="screen-card__desc">${escapeHtml(screen.description)}</p>
          <div class="chips">${criteriaChips(screen.filters)}</div>
          <div class="screen-card__tickers">${(screen.tickers || []).slice(0, 3).map((ticker) => `<a class="tag" href="#/activo/${encodeURIComponent(ticker)}">${escapeHtml(ticker)}</a>`).join("")}${(screen.tickers || []).length > 3 ? `<span class="tag">+${screen.tickers.length - 3}</span>` : ""}</div>
          <div class="screen-card__foot"><a class="link-arrow" href="#/screener?preset=${encodeURIComponent(screen.id)}">Abrir pantalla</a><span class="tiny muted">${(screen.results || []).length} resultados</span></div>
        </article>`).join("")}
    </div>
  </section>

  <section class="section wrap">
    ${sectionHead({ kicker: "Briefings", title: live ? "Titulares reales, contexto editorial" : "Contexto antes que titulares", deck: live ? "Titulares de Yahoo Finance y briefings editoriales. Abre siempre la fuente original antes de sacar conclusiones." : "Textos educativos y atemporales. Explican qué mirar, no qué comprar.", link: "#/aprender", linkLabel: "Más lecturas" })}
    <div class="briefings">
      ${lead ? `<article class="briefing-lead">
        <div class="briefing-meta"><span>${escapeHtml(lead.category)}</span><span>${timeAgo(lead.date)}</span><span>${lead.read_time} min</span></div>
        <h3><a href="#/briefing/${encodeURIComponent(lead.id)}">${escapeHtml(lead.title)}</a></h3>
        <p>${escapeHtml(lead.summary)}</p>
        <div style="margin-top:16px"><a class="link-arrow" href="#/briefing/${encodeURIComponent(lead.id)}">${live ? "Abrir el titular" : "Leer el briefing"} ${icon("arrow")}</a></div>
      </article>` : ""}
      <div class="briefing-list">${rest.map((item, index) => briefingItem(item, index + 2)).join("")}</div>
    </div>
  </section>

  <section class="section wrap">
    <div class="grid-2">
      <div>
        ${sectionHead({ kicker: "Agenda", title: "Lo que mueve la semana", deck: "Calendario editorial, importancia real. La sorpresa importa más que el nivel.", link: "#/calendario", linkLabel: "Ver calendario" })}
        <div class="agenda-mini">
          ${agenda.map((event) => `<a class="agenda-mini__row" href="#/calendario">
            <span class="agenda-mini__date">${dateShort(event.date)} · ${event.time}</span>
            <span><span class="agenda-mini__event">${escapeHtml(event.event)}</span><br><span class="agenda-mini__country">${escapeHtml(event.country)}</span></span>
            ${importanceDots(event.importance)}
          </a>`).join("")}
        </div>
      </div>
      <div>
        ${sectionHead({ kicker: "Método", title: "Cómo leer esta edición", deck: "Tres reglas para no confundir un dato con una decisión." })}
        <div class="stack">
          ${(bootstrap.principles || []).slice(0, 3).map((principle) => `<article class="principle" style="border-top-color:var(--line-strong)">
            <span class="principle__num">${escapeHtml(principle.number)}</span>
            <h3>${escapeHtml(principle.title)}</h3>
            <p>${escapeHtml(principle.body)}</p>
          </article>`).join("")}
        </div>
      </div>
    </div>
  </section>

  <section class="wrap" style="padding-bottom:54px">
    <div class="compare-teaser panel--dark">
      <div>
        <p class="kicker" style="color:var(--accent-bright)">InvestingPro, explicado</p>
        <h2>InvestingPro tiene 17 modelos. Nosotros preferimos que entiendas <em>uno</em>.</h2>
        <p style="margin-top:14px">Compara lo que ofrece un terminal profesional con lo que ofrece este laboratorio. Sin marcas copiadas, sin datos propietarios y sin prometer lo que no somos.</p>
      </div>
      <div class="compare-teaser__aside">
        <a class="btn btn--accent" href="#/comparar">Ver la comparación honesta ${icon("arrow")}</a>
        <a class="btn" style="border-color:rgba(243,240,232,.35);color:var(--panel-text)" href="#/screener">Probar el screener</a>
        <span class="tiny" style="color:var(--panel-muted)">Gratis · Sin registro · Sin anuncios</span>
      </div>
    </div>
  </section>`;
}
