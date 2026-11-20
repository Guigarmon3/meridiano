/* Ficha de activo: cotización, gráfico, métricas, valoración, riesgo, perfil y noticias. */

import {
  escapeHtml, num, pct, x, price, changePct, dateShort, dateTimeShort, typeLabel,
  compactMoney, compactNumber, money, currencyLabel,
} from "../format.js";
import { lineChart, wireChart } from "../charts.js";
import {
  infoBtn, changeTag, icon, metricList, rangeBarHtml, statCell, emptyState, tag,
} from "../ui.js";
import { isWatched } from "../store.js";
import { loadOptions } from "../data.js";

const GROUP_LABELS = {
  valuation: "Valoración",
  quality: "Calidad y rentabilidad",
  solvency: "Solidez",
  growth: "Crecimiento",
  dividends: "Dividendos",
  risk: "Riesgo de mercado",
  performance: "Rendimiento y riesgo",
  etf: "Datos del ETF",
  bond: "Datos del bono",
  commodity: "Datos de la materia prima",
  currency: "Datos de la divisa",
  crypto: "Datos de la cripto",
};

const GROUP_ORDER = ["valuation", "quality", "solvency", "growth", "dividends", "risk"];

const RANGES = [
  { id: "1m", label: "1M", points: 23 },
  { id: "6m", label: "6M", points: 126 },
  { id: "1a", label: "1A", points: 252 },
  { id: "3a", label: "3A", points: 756 },
  { id: "5a", label: "5A", points: 0 },
];

function primaryGroup(asset) {
  return { stock: "valuation", etf: "etf", bond: "bond", commodity: "commodity", currency: "currency", crypto: "crypto", index: "performance" }[asset.type] || "performance";
}

function statCells(asset) {
  const cells = [];
  const isYield = asset.type === "bond";
  if (asset.type === "stock") {
    cells.push(statCell("Capitalización", compactMoney(asset.marketCapUsd, "USD")));
    cells.push(statCell("Volumen medio", compactNumber(asset.avgVolume)));
    cells.push(statCell("PER", x(asset.pe), "per"));
    cells.push(statCell("Salud", asset.score !== null && asset.score !== undefined ? `${asset.score}<small>/100</small>` : "—", "salud-financiera"));
  } else {
    const primary = asset.stats?.[primaryGroup(asset)] || [];
    primary.slice(0, 3).forEach((item) => {
      cells.push(statCell(item.label, escapeHtml(item.display || "—"), item.slug));
    });
    if (asset.marketCapUsd) cells.push(statCell("Patrimonio", compactMoney(asset.marketCapUsd, asset.currency)));
    else cells.push(statCell("Tipo", typeLabel(asset.type)));
  }
  cells.push(statCell("Beta", num(asset.beta, 2), "beta"));
  cells.push(statCell("Volatilidad", pct(asset.volatility), "volatilidad"));
  cells.push(statCell("Caída máxima", pct(asset.maxDrawdown), "max-drawdown"));
  cells.push(statCell("Retorno 1 año", pct(asset.ret1y, 1, true), "cagr"));
  if (isYield) cells.push(statCell("RSI", num(asset.rsi, 0), "rsi"));
  return cells.slice(0, 8);
}

function healthPanel(asset, live = false) {
  if (!asset.health) {
    return `<aside class="health-panel" aria-label="Salud financiera no aplicable">
      <div>
        <p class="eyebrow">Salud financiera</p>
        <p class="asset-section__title">No aplica</p>
      </div>
      <p class="small muted">La salud financiera mide rentabilidad, solidez, crecimiento y eficiencia de una empresa. Este activo no es una acción, así que no tiene beneficios, deuda ni capital propio comparables.</p>
      <div class="stack" style="gap:9px">
        <div class="metric"><div class="metric__head"><span class="metric__label">Volatilidad anual</span><span class="metric__value">${pct(asset.volatility)}</span></div><p class="metric__meta">Se calcula con retornos diarios ${live ? "reales de los últimos 5 años" : "simulados"}.</p></div>
        <div class="metric"><div class="metric__head"><span class="metric__label">Caída máxima</span><span class="metric__value">${pct(asset.maxDrawdown)}</span></div><p class="metric__meta">Peor descenso desde un máximo previo.</p></div>
      </div>
      <p class="health-note">${live ? `Datos de mercado de ${escapeHtml(asset.source || "Yahoo Finance")}.` : "Los datos son simulados."} No es una calificación crediticia ni una recomendación.</p>
    </aside>`;
  }
  const health = asset.health;
  return `<aside class="health-panel" aria-label="Salud financiera ${health.total} sobre 100">
    <div>
      <p class="eyebrow">Salud financiera</p>
      <div class="health-score"><strong>${health.total}</strong><span>/ 100</span></div>
      <p class="health-label">${escapeHtml(health.label)}</p>
    </div>
    <div class="stack" style="gap:9px">
      ${(health.pillars || []).map((pillar) => `<div class="pillar">
        <span class="pillar__label">${escapeHtml(pillar.label)} <span class="muted">· ${Math.round(pillar.weight * 100)} %</span></span>
        <span class="pillar__score">${pillar.score}</span>
        <div class="pillar__bar" aria-hidden="true"><span style="width:${Math.max(1, Math.min(100, pillar.score))}%"></span></div>
      </div>`).join("")}
    </div>
    <p class="health-note">${escapeHtml(health.note)}</p>
    <a class="link-arrow" href="#/aprender?q=salud%20financiera">Cómo se calcula ${icon("arrow")}</a>
  </aside>`;
}

function fairValuePanel(asset, live = false) {
  const fv = asset.fairValueDetail;
  if (!fv) {
    return `<div class="fair-value">
      <div class="fair-value__head">
        <div><p class="eyebrow">Valor razonable</p><p class="fair-value__label">No aplica</p></div>
      </div>
      <p class="small muted" style="margin-top:10px">El valor razonable se calcula para acciones con beneficios y flujos de caja. En divisas, materias primas, bonos y cripto no hay un beneficio empresarial que descontar.</p>
      <div class="stack" style="gap:8px;margin-top:14px">
        <div class="metric"><div class="metric__head"><span class="metric__label">Retorno 1 año</span><span class="metric__value">${pct(asset.ret1y, 1, true)}</span></div></div>
        <div class="metric"><div class="metric__head"><span class="metric__label">Rango 52 semanas</span><span class="metric__value">${price(asset.low52, asset.currency)} – ${price(asset.high52, asset.currency)}</span></div></div>
      </div>
    </div>`;
  }
  const labelClass = (fv.upside || 0) >= 0 ? "up" : "down";
  return `<div class="fair-value">
    <div class="fair-value__head">
      <div>
        <p class="eyebrow">Valor razonable · tres modelos</p>
        <p class="fair-value__label">${escapeHtml(fv.label)}</p>
      </div>
      <span class="fair-value__upside ${labelClass}">${pct(fv.upside, 1, true)} frente al precio</span>
    </div>
    ${rangeBarHtml(fv.low, fv.base, fv.high, asset.price, asset.currency)}
    <div class="table-wrap" style="border-top:1px solid var(--line);margin-top:16px" tabindex="0" role="region" aria-label="Métodos y pesos del valor razonable, tabla desplazable">
      <table class="data-table fv-methods">
        <caption>Métodos y pesos del valor razonable ${live ? "estimado" : "simulado"}.</caption>
        <thead><tr><th scope="col">Modelo</th><th scope="col" class="num">Valor</th><th scope="col" class="num">Peso</th><th scope="col">Qué mide</th></tr></thead>
        <tbody>${(fv.methods || []).map((method) => `<tr>
          <td>${escapeHtml(method.name)}</td>
          <td class="num">${price(method.value, asset.currency)}</td>
          <td class="num">${pct(method.weight, 0)}</td>
          <td class="small muted">${escapeHtml(method.note)}</td>
        </tr>`).join("")}</tbody>
      </table>
    </div>
    <dl class="fv-assumptions">
      <div><dt>Crecimiento</dt><dd>${pct(fv.assumptions?.growth)}</dd></div>
      <div><dt>Descuento</dt><dd>${pct(fv.assumptions?.discount)}</dd></div>
      <div><dt>Valor terminal</dt><dd>${pct(fv.assumptions?.terminal)}</dd></div>
      <div><dt>PER objetivo</dt><dd>${x(fv.assumptions?.target_pe)}</dd></div>
    </dl>
    <p class="small muted" style="margin-top:12px">${escapeHtml(fv.note || "")} Los supuestos son fijos y educativos: cambia el crecimiento o el descuento y el resultado cambiará.</p>
  </div>`;
}

function signalsPanel(asset) {
  const signals = asset.signals || [];
  if (!signals.length) {
    return `<p class="small muted">No hay señales destacadas con los umbrales de este modelo. Eso no significa que el activo sea mejor o peor: significa que no cruza ninguna regla.</p>`;
  }
  return `<div class="signals">${signals.map((signal) => {
    const mark = signal.type === "positive" ? "+" : signal.type === "negative" ? "−" : "·";
    return `<div class="signal signal--${escapeHtml(signal.type || "neutral")}">
      <span class="signal__mark" aria-hidden="true">${mark}</span>
      <p>${escapeHtml(signal.text)}</p>
      ${signal.slug ? infoBtn(signal.slug, "Explicar esta señal") : ""}
    </div>`;
  }).join("")}</div>`;
}

function financialsTable(asset, live = false) {
  if (!asset.financials?.length) {
    return `<p class="small muted">No hay estados financieros para este tipo de activo. Una divisa, un bono o una materia prima no tienen cuenta de resultados.</p>`;
  }
  const rows = [
    ["Ingresos", "revenue", "money"],
    ["Beneficio bruto", "grossProfit", "money"],
    ["Beneficio operativo", "operatingIncome", "money"],
    ["Beneficio neto", "netIncome", "money"],
    ["BPA", "eps", "perShare"],
    ["Flujo de caja libre", "fcf", "money"],
    ["Deuda total", "totalDebt", "money"],
    ["Patrimonio neto", "equity", "money"],
  ];
  const years = asset.financials.map((row) => row.year);
  return `<div class="table-wrap" style="border-top:1px solid var(--line)" tabindex="0" role="region" aria-label="Estados financieros simplificados, tabla desplazable">
    <table class="data-table">
      <caption>Estados financieros simplificados. Cifras en millones de ${escapeHtml(asset.currency)} salvo el BPA. ${live ? "Último reporte disponible en Yahoo Finance." : "Datos simulados."}</caption>
      <thead><tr><th scope="col">Concepto</th>${years.map((year) => `<th scope="col" class="num">${year}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(([label, key, kind]) => `<tr>
        <td>${label}</td>
        ${asset.financials.map((row) => `<td class="num">${kind === "perShare" ? money(row[key], asset.currency, 2) : compactMoney(row[key], asset.currency)}</td>`).join("")}
      </tr>`).join("")}</tbody>
    </table>
  </div>`;
}

function peersTable(asset, live = false) {
  if (!asset.peers?.length) return "";
  return `<section class="asset-section">
    <div class="asset-section__head"><h2 class="asset-section__title">Comparables</h2><span class="asset-section__note">Mismo sector · ${live ? "datos de mercado" : "datos simulados"}</span></div>
    <div class="table-wrap" style="border-top:1px solid var(--line)" tabindex="0" role="region" aria-label="Empresas comparables, tabla desplazable">
      <table class="data-table">
        <caption>Empresas del mismo sector. Comparar múltiplos sin comparar negocios es una mala idea.</caption>
        <thead><tr><th scope="col">Activo</th><th scope="col" class="num">Precio</th><th scope="col" class="num">PER</th><th scope="col" class="num">Yield</th><th scope="col" class="num">1 año</th><th scope="col" class="num">Salud</th></tr></thead>
        <tbody>${asset.peers.map((peer) => `<tr>
          <td><a class="row-link" href="#/activo/${encodeURIComponent(peer.ticker)}"><span class="ticker">${escapeHtml(peer.ticker)}</span><span class="name">${escapeHtml(peer.name)}</span></a></td>
          <td class="num">${price(peer.price, peer.currency)}</td>
          <td class="num">${x(peer.pe)}</td>
          <td class="num">${peer.dividendYield ? pct(peer.dividendYield) : "—"}</td>
          <td class="num ${peer.ret1y >= 0 ? "up" : "down"}">${pct(peer.ret1y, 1, true)}</td>
          <td class="num">${peer.score !== null && peer.score !== undefined ? `${peer.score}/100` : "—"}</td>
        </tr>`).join("")}</tbody>
      </table>
    </div>
  </section>`;
}

function proNote(text) {
  return `<p class="pro-disclaimer">${escapeHtml(text)}</p>`;
}

function proStats(items) {
  const variant = items.length === 4 ? " pro-stats--4" : "";
  return `<dl class="pro-stats${variant}">${items.map(([label, value, hint]) => `<div class="pro-stat">
    <dt>${escapeHtml(label)}</dt>
    <dd>${escapeHtml(value || "—")}${hint ? `<span class="pro-stat__hint">${escapeHtml(hint)}</span>` : ""}</dd>
  </div>`).join("")}</dl>`;
}

function analystPanel(asset, live = false) {
  const analyst = asset.analyst;
  if (!analyst) {
    return `<section class="asset-section">${emptyState(
      "Sin consenso de analistas",
      "Yahoo Finance no devolvió objetivos ni estimaciones para este activo. Puede ser un valor poco cubierto o una fuente temporalmente limitada.",
      `<a class="btn btn--small" href="#/aprender?q=consenso%20de%20analistas">Cómo se lee el consenso ${icon("arrow")}</a>`,
    )}</section>`;
  }
  const targets = analyst.targets || {};
  const rating = analyst.rating || {};
  const distribution = rating.distribution?.[0] || {};
  const totalRatings = ["strongBuy", "buy", "hold", "sell", "strongSell"]
    .reduce((sum, key) => sum + (distribution[key] || 0), 0);
  const ratingRows = [
    ["Compra fuerte", distribution.strongBuy, "rating--strong-buy"],
    ["Comprar", distribution.buy, "rating--buy"],
    ["Mantener", distribution.hold, "rating--hold"],
    ["Vender", distribution.sell, "rating--sell"],
    ["Venta fuerte", distribution.strongSell, "rating--strong-sell"],
  ];
  const upsideClass = (targets.upside || 0) >= 0 ? "up" : "down";
  return `
  <section class="asset-section pro-section">
    <div class="asset-section__head">
      <h2 class="asset-section__title">Consenso de analistas</h2>
      <span class="asset-section__note">Terceros · ${live ? "Yahoo Finance" : "datos simulados"}</span>
    </div>
    <div class="pro-hero">
      <div>
        <p class="eyebrow">Objetivo medio a 12 meses</p>
        <p class="pro-hero__value">${price(targets.mean, asset.currency)}</p>
        <p class="small muted">Mediana ${price(targets.median, asset.currency)} · ${targets.analysts ? `${num(targets.analysts, 0)} analistas` : "número no disponible"}</p>
      </div>
      <div class="pro-hero__side">
        <span class="pro-upside ${upsideClass}">${pct(targets.upside, 1, true)}</span>
        <p class="small muted">Potencial frente al precio actual, no una promesa.</p>
      </div>
      <div class="pro-rating">
        <span class="tag tag--accent">${escapeHtml(rating.label || "Sin consenso")}</span>
        ${rating.mean !== null && rating.mean !== undefined ? `<p class="small muted">Nota media ${num(rating.mean, 2)} / 5 (1 = compra fuerte)</p>` : ""}
      </div>
    </div>
    ${[targets.low, targets.mean, targets.high].every((value) => Number.isFinite(Number(value)))
      ? rangeBarHtml(targets.low, targets.mean, targets.high, asset.price, asset.currency)
      : ""}
    <div class="grid-2" style="margin-top:22px">
      <div>
        <p class="eyebrow">Reparto de recomendaciones</p>
        ${totalRatings ? `<div class="rating-bars">${ratingRows.map(([label, count, cls]) => `<div class="rating-bar ${cls}">
          <span class="rating-bar__label">${label}</span>
          <div class="rating-bar__track" aria-hidden="true"><span style="width:${Math.max(count ? 2 : 0, (count / totalRatings) * 100)}%"></span></div>
          <span class="rating-bar__count">${count || 0}</span>
        </div>`).join("")}</div>` : `<p class="small muted">La fuente no publica el reparto de recomendaciones.</p>`}
      </div>
      <div>
        <p class="eyebrow">Estimaciones de beneficio por acción</p>
        ${(analyst.epsEstimates || []).length ? `<div class="table-wrap" tabindex="0" role="region" aria-label="Estimaciones de BPA, tabla desplazable">
          <table class="data-table">
            <caption>Estimaciones de consenso. No son resultados garantizados.</caption>
            <thead><tr><th scope="col">Periodo</th><th scope="col" class="num">Media</th><th scope="col" class="num">Rango</th><th scope="col" class="num">Crecimiento</th></tr></thead>
            <tbody>${(analyst.epsEstimates || []).map((row) => `<tr>
              <td>${escapeHtml(row.label)}</td>
              <td class="num">${num(row.avg, 2)}</td>
              <td class="num">${num(row.low, 2)} – ${num(row.high, 2)}</td>
              <td class="num ${row.growth >= 0 ? "up" : "down"}">${pct(row.growth, 1, true)}</td>
            </tr>`).join("")}</tbody>
          </table>
        </div>` : `<p class="small muted">Sin estimaciones de BPA publicadas.</p>`}
      </div>
    </div>
    ${(analyst.revenueEstimates || []).length ? `<div class="table-wrap" style="margin-top:18px" tabindex="0" role="region" aria-label="Estimaciones de ingresos, tabla desplazable">
      <table class="data-table">
        <caption>Ingresos estimados en millones de ${escapeHtml(asset.currency)}.</caption>
        <thead><tr><th scope="col">Periodo</th><th scope="col" class="num">Media</th><th scope="col" class="num">Rango</th><th scope="col" class="num">Crecimiento</th></tr></thead>
        <tbody>${(analyst.revenueEstimates || []).map((row) => `<tr>
          <td>${escapeHtml(row.label)}</td>
          <td class="num">${compactMoney(row.avg, row.currency)}</td>
          <td class="num">${compactMoney(row.low, row.currency)} – ${compactMoney(row.high, row.currency)}</td>
          <td class="num ${row.growth >= 0 ? "up" : "down"}">${pct(row.growth, 1, true)}</td>
        </tr>`).join("")}</tbody>
      </table>
    </div>` : ""}
    ${(analyst.upgrades || []).length ? `<div style="margin-top:22px">
      <p class="eyebrow">Cambios recientes de rating</p>
      <ul class="pro-list">${(analyst.upgrades || []).map((row) => `<li>
        <span class="pro-list__date">${row.date ? dateShort(row.date) : "—"}</span>
        <span><strong>${escapeHtml(row.firm || "Casa de análisis")}</strong> · ${escapeHtml(row.actionLabel || "Cambia")}${row.from || row.to ? ` de ${escapeHtml(row.from || "—")} a ${escapeHtml(row.to || "—")}` : ""}</span>
        <span class="pro-list__value">${row.target !== null && row.target !== undefined ? price(row.target, asset.currency) : "—"}</span>
      </li>`).join("")}</ul>
    </div>` : ""}
    ${proNote(analyst.note || "Consenso de terceros. No es una recomendación de Meridiano.")}
  </section>`;
}

function earningsPanel(asset, live = false) {
  const earnings = asset.earnings;
  if (!earnings) {
    return `<section class="asset-section">${emptyState(
      "Sin calendario de resultados",
      "Yahoo Finance no devolvió próximas fechas ni resultados recientes para este activo.",
      `<a class="btn btn--small" href="#/calendario?kind=earnings">Ver resultados del universo ${icon("arrow")}</a>`,
    )}</section>`;
  }
  const next = earnings.next || {};
  const last = earnings.last || [];
  const latest = last[0] || null;
  const surprise = latest && latest.surprise !== null && latest.surprise !== undefined
    ? pct(latest.surprise / 100, 1, true)
    : "—";
  return `
  <section class="asset-section pro-section">
    <div class="asset-section__head">
      <h2 class="asset-section__title">Resultados</h2>
      <span class="asset-section__note">${live ? "Calendario y sorpresas · Yahoo Finance" : "Datos simulados"}</span>
    </div>
    ${proStats([
      ["Próxima fecha", next.date ? dateShort(next.date) : "Sin confirmar", "Fecha estimada por la fuente. Puede cambiar."],
      ["BPA estimado", next.epsEstimate !== null && next.epsEstimate !== undefined ? money(next.epsEstimate, asset.currency) : "—", "Beneficio por acción que espera el consenso para el próximo trimestre."],
      ["Último BPA", latest && latest.reportedEps !== null && latest.reportedEps !== undefined ? money(latest.reportedEps, asset.currency) : "—", "Beneficio por acción reportado en el último trimestre."],
      ["Sorpresa", surprise, "Diferencia entre lo reportado y lo estimado. No mide la reacción de la bolsa."],
    ])}
    ${last.length ? `<div class="table-wrap" style="margin-top:20px" tabindex="0" role="region" aria-label="Últimos resultados trimestrales, tabla desplazable">
      <table class="data-table earnings-table">
        <caption>Últimos trimestres reportados. BPA en ${escapeHtml(asset.currency)} por acción; la sorpresa compara el dato con la estimación de consenso.</caption>
        <thead><tr><th scope="col">Fecha</th><th scope="col" class="num">BPA estimado</th><th scope="col" class="num">BPA reportado</th><th scope="col" class="num">Sorpresa</th></tr></thead>
        <tbody>${last.map((row) => `<tr>
          <td>${row.date ? dateShort(row.date) : "—"}</td>
          <td class="num">${row.epsEstimate !== null && row.epsEstimate !== undefined ? money(row.epsEstimate, asset.currency) : "—"}</td>
          <td class="num">${row.reportedEps !== null && row.reportedEps !== undefined ? money(row.reportedEps, asset.currency) : "—"}</td>
          <td class="num ${row.surprise >= 0 ? "up" : "down"}">${row.surprise !== null && row.surprise !== undefined ? pct(row.surprise / 100, 1, true) : "—"}</td>
        </tr>`).join("")}</tbody>
      </table>
    </div>` : `<p class="small muted" style="margin-top:18px">Sin resultados trimestrales publicados.</p>`}
    ${proNote(earnings.note || "Resultados y estimaciones de Yahoo Finance. No son una recomendación.")}
  </section>`;
}

function dividendPanel(asset, live = false) {
  const dividend = asset.dividendProfile;
  if (!dividend) {
    return `<section class="asset-section">${emptyState(
      "Sin datos de dividendos",
      "Yahoo Finance no devolvió historial de dividendos para este activo. Puede que no reparta o que el dato no esté disponible.",
      `<a class="btn btn--small" href="#/aprender?q=dividendo">Qué es un dividendo ${icon("arrow")}</a>`,
    )}</section>`;
  }
  const next = dividend.next || {};
  return `
  <section class="asset-section pro-section">
    <div class="asset-section__head">
      <h2 class="asset-section__title">Dividendos</h2>
      <span class="asset-section__note">${live ? "Pagos reales · Yahoo Finance" : "Datos simulados"}</span>
    </div>
    ${proStats([
      ["Dividendo TTM", dividend.ttm ? money(dividend.ttm, asset.currency, 2) : "—", "Últimos doce meses de pagos, no una promesa."],
      ["Rentabilidad actual", dividend.yield !== null && dividend.yield !== undefined ? pct(dividend.yield) : "—", "TTM dividido entre el precio de hoy."],
      ["Crecimiento 5 años", dividend.growth5y !== null && dividend.growth5y !== undefined ? pct(dividend.growth5y, 1, true) : "—", "Tasa anual compuesta del dividendo."],
      ["Racha", dividend.streak ? `${num(dividend.streak, 0)} años` : "—", "Años consecutivos con pago, según los datos disponibles."],
      ["Frecuencia", dividend.frequencyLabel || "—", "Pagos observados en los últimos doce meses."],
      ["Payout", dividend.payout !== null && dividend.payout !== undefined ? pct(dividend.payout) : "—", "Parte del beneficio que se reparte. Un payout muy alto puede ser frágil."],
    ])}
    <div class="grid-2" style="margin-top:20px">
      <div>
        <p class="eyebrow">Próximas fechas</p>
        <dl class="pro-facts">
          <div><dt>Ex-dividendo</dt><dd>${next.exDate ? dateShort(next.exDate) : (next.lastExDate ? `Última: ${dateShort(next.lastExDate)}` : "Sin fecha confirmada")}</dd></div>
          <div><dt>Pago</dt><dd>${next.payDate ? dateShort(next.payDate) : "Sin fecha confirmada"}</dd></div>
          <div><dt>Último pago</dt><dd>${dividend.lastPayment ? `${money(dividend.lastPayment.amount, asset.currency, 2)} · ${dateShort(dividend.lastPayment.date)}` : "—"}</dd></div>
        </dl>
      </div>
      <div>
        <p class="eyebrow">Dividendo anual por ejercicio</p>
        ${(dividend.history || []).length ? `<div class="table-wrap" tabindex="0" role="region" aria-label="Historial anual de dividendos, tabla desplazable">
          <table class="data-table">
            <caption>Suma de pagos por año natural.</caption>
            <thead><tr><th scope="col">Año</th><th scope="col" class="num">Dividendo</th></tr></thead>
            <tbody>${(dividend.history || []).slice().reverse().map((row) => `<tr><td>${row.year}</td><td class="num">${money(row.amount, asset.currency, 2)}</td></tr>`).join("")}</tbody>
          </table>
        </div>` : `<p class="small muted">Sin historial anual suficiente.</p>`}
      </div>
    </div>
    ${(dividend.payments || []).length ? `<div style="margin-top:20px">
      <p class="eyebrow">Últimos pagos</p>
      <ul class="pro-list">${(dividend.payments || []).slice(-8).reverse().map((row) => `<li>
        <span class="pro-list__date">${dateShort(row.date)}</span>
        <span>Pago por acción</span>
        <span class="pro-list__value">${money(row.amount, asset.currency, 2)}</span>
      </li>`).join("")}</ul>
    </div>` : ""}
    ${proNote(dividend.note || "Dividendos según Yahoo Finance.")}
  </section>`;
}

function ownershipPanel(asset, live = false) {
  const ownership = asset.ownership;
  if (!ownership) {
    return `<section class="asset-section">${emptyState(
      "Sin datos de propiedad",
      "Yahoo Finance no devolvió participaciones institucionales ni operaciones de directivos para este activo.",
      `<a class="btn btn--small" href="#/aprender?q=propiedad%20institucional">Qué es la propiedad institucional ${icon("arrow")}</a>`,
    )}</section>`;
  }
  return `
  <section class="asset-section pro-section">
    <div class="asset-section__head">
      <h2 class="asset-section__title">Propiedad</h2>
      <span class="asset-section__note">${live ? "Declaraciones 13F y directivos · Yahoo Finance" : "Datos simulados"}</span>
    </div>
    ${proStats([
      ["Instituciones", ownership.institutionsPct !== null && ownership.institutionsPct !== undefined ? pct(ownership.institutionsPct) : "—", "Porcentaje del capital en manos de fondos y gestoras."],
      ["Directivos", ownership.insidersPct !== null && ownership.insidersPct !== undefined ? pct(ownership.insidersPct) : "—", "Participación de consejeros y directivos."],
      ["Sobre el free float", ownership.institutionsFloatPct !== null && ownership.institutionsFloatPct !== undefined ? pct(ownership.institutionsFloatPct) : "—", "Parte de las acciones disponibles que tienen las instituciones."],
      ["Nº de instituciones", ownership.institutionsCount ? num(ownership.institutionsCount, 0) : "—", "Entidades declarantes, no personas."],
      ["Top 10", ownership.top10Pct ? pct(ownership.top10Pct) : "—", "Concentración de los diez mayores accionistas institucionales."],
    ])}
    <div class="grid-2" style="margin-top:20px">
      <div>
        <p class="eyebrow">Mayores instituciones</p>
        ${(ownership.institutions || []).length ? `<div class="table-wrap" tabindex="0" role="region" aria-label="Mayores accionistas institucionales, tabla desplazable">
          <table class="data-table">
            <caption>Participaciones declaradas. Pueden llegar con retraso trimestral.</caption>
            <thead><tr><th scope="col">Titular</th><th scope="col" class="num">%</th><th scope="col" class="num">Cambio</th><th scope="col">Fecha</th></tr></thead>
            <tbody>${(ownership.institutions || []).map((row) => `<tr>
              <td>${escapeHtml(row.holder)}</td>
              <td class="num">${pct(row.pct)}</td>
              <td class="num ${row.change >= 0 ? "up" : "down"}">${row.change !== null && row.change !== undefined ? pct(row.change, 2, true) : "—"}</td>
              <td>${row.date ? dateShort(row.date) : "—"}</td>
            </tr>`).join("")}</tbody>
          </table>
        </div>` : `<p class="small muted">Sin desglose de instituciones.</p>`}
      </div>
      <div>
        <p class="eyebrow">Operaciones de directivos</p>
        ${(ownership.insiders || []).length ? `<ul class="pro-list">${(ownership.insiders || []).map((row) => `<li>
          <span class="pro-list__date">${row.date ? dateShort(row.date) : "—"}</span>
          <span><strong>${escapeHtml(row.insider)}</strong>${row.position ? ` · ${escapeHtml(row.position)}` : ""}${row.transaction ? `<br><span class="tiny muted">${escapeHtml(row.transaction)}</span>` : ""}</span>
          <span class="pro-list__value">${row.value
            ? (Math.abs(row.value) >= 1_000_000 ? compactMoney(row.value / 1_000_000, asset.currency) : money(row.value, asset.currency, 0))
            : (row.shares ? `${num(row.shares, 0)} acc.` : "—")}</span>
        </li>`).join("")}</ul>` : `<p class="small muted">Sin operaciones de directivos publicadas.</p>`}
      </div>
    </div>
    ${proNote(ownership.note || "Participaciones declaradas. No equivalen a compras de hoy.")}
  </section>`;
}

function optionsPanel(asset, live = false) {
  if (!live || asset.type !== "stock") {
    return `<section class="asset-section">${emptyState(
      "Opciones solo con datos reales",
      "La cadena de opciones se descarga bajo demanda de Yahoo Finance y solo está disponible para acciones en modo live.",
      `<a class="btn btn--small" href="#/aprender?q=opciones">Qué es una opción ${icon("arrow")}</a>`,
    )}</section>`;
  }
  return `<section class="asset-section pro-section" id="options-panel" data-ticker="${escapeHtml(asset.ticker)}">
    <div class="asset-section__head">
      <h2 class="asset-section__title">Opciones</h2>
      <span class="asset-section__note">Bajo demanda · Yahoo Finance</span>
    </div>
    <div class="options-intro">
      <div>
        <p class="small muted">La cadena de opciones no se guarda en el snapshot para no inflarlo. Pulsa para descargarla cuando la necesites. Las griegas se estiman con Black-Scholes.</p>
        <p class="small muted" style="margin-top:6px">Open interest, volatilidad implícita y max pain son datos de mercado; no son una estrategia ni una recomendación.</p>
      </div>
      <button class="btn btn--small" type="button" data-action="load-options">Cargar cadena de opciones ${icon("arrow")}</button>
    </div>
    <div id="options-body" aria-live="polite"></div>
  </section>`;
}

function optionRow(row, currency) {
  const moneyClass = row.inTheMoney ? " is-itm" : "";
  return `<tr class="${moneyClass.trim()}">
    <td class="num">${price(row.strike, currency)}</td>
    <td class="num">${num(row.last, 2)}</td>
    <td class="num">${num(row.bid, 2)} / ${num(row.ask, 2)}</td>
    <td class="num">${pct(row.iv)}</td>
    <td class="num">${num(row.delta, 2)}</td>
    <td class="num">${num(row.openInterest, 0)}</td>
    <td class="num">${num(row.volume, 0)}</td>
  </tr>`;
}

function optionsTable(rows, title, currency, note) {
  return `<div class="table-wrap" tabindex="0" role="region" aria-label="${escapeHtml(title)}, tabla desplazable">
    <table class="data-table options-table">
      <caption>${escapeHtml(note)}</caption>
      <thead><tr>
        <th scope="col" class="num">Strike</th><th scope="col" class="num">Último</th>
        <th scope="col" class="num">Bid / Ask</th><th scope="col" class="num">VI</th>
        <th scope="col" class="num">Delta</th><th scope="col" class="num">Open interest</th>
        <th scope="col" class="num">Volumen</th>
      </tr></thead>
      <tbody>${rows.map((row) => optionRow(row, currency)).join("")}</tbody>
    </table>
  </div>`;
}

function optionsContent(payload, currency) {
  const summary = payload.summary || {};
  return `
    <div class="options-summary">
      <label class="field" style="max-width:230px">
        <span>Vencimiento</span>
        <select class="select" id="options-expiry" aria-label="Elegir vencimiento de opciones">
          ${(payload.expirations || [payload.expiry]).map((item) => `<option value="${escapeHtml(item)}" ${item === payload.expiry ? "selected" : ""}>${dateShort(item)}</option>`).join("")}
        </select>
      </label>
      ${proStats([
        ["Volatilidad implícita ATM", summary.atmIv !== null && summary.atmIv !== undefined ? pct(summary.atmIv) : "—", "Media de las opciones más cercanas al precio actual."],
        ["Put / Call OI", summary.putCallOi !== null && summary.putCallOi !== undefined ? num(summary.putCallOi, 2) : "—", "Más de 1 indica más open interest en puts que en calls."],
        ["Max pain", summary.maxPain !== null && summary.maxPain !== undefined ? price(summary.maxPain, currency) : "—", "Strike donde el valor de las opciones abiertas vence con menor coste teórico."],
      ])}
    </div>
    <p class="tiny muted options-meta">Vencimiento ${dateShort(payload.expiry)} · ${num(payload.days, 0)} días · precio spot ${price(payload.spot, currency)} · ${payload.asOf ? dateTimeShort(payload.asOf) : ""}</p>
    <div class="options-grid">
      <div>
        <p class="eyebrow">Calls</p>
        ${optionsTable(payload.calls || [], "Calls", currency, "Calls ordenadas por strike cercano al precio. Delta positivo.")}
      </div>
      <div>
        <p class="eyebrow">Puts</p>
        ${optionsTable(payload.puts || [], "Puts", currency, "Puts ordenadas por strike cercano al precio. Delta negativo.")}
      </div>
    </div>
    ${proNote(payload.note || "Opciones de Yahoo Finance. No es una recomendación de trading.")}`;
}

function newsPanel(asset, live = false) {
  const head = `<div class="asset-section__head"><h2 class="asset-section__title">Noticias</h2><span class="asset-section__note">${live ? "Titulares de terceros · enlace a la fuente" : "Contexto editorial"}</span></div>`;
  if (!asset.news?.length) {
    return `<section class="asset-section">${head}<div style="margin-top:14px">${emptyState(
      "Sin noticias para este activo",
      live
        ? "La fuente no devolvió titulares para este activo. Puedes leer los briefings generales para entender el contexto."
        : "El universo de demostración no tiene una noticia asociada. Puedes leer los briefings generales para entender el contexto.",
      `<a class="btn btn--small" href="#/aprender">Ir a aprender ${icon("arrow")}</a>`,
    )}</div></section>`;
  }
  return `<section class="asset-section">${head}<div class="news-list" style="margin-top:8px">${asset.news.map((item) => {
    const external = Boolean(item.isLive && item.url);
    const href = external ? item.url : `#/briefing/${encodeURIComponent(item.id)}`;
    const attrs = external ? ' target="_blank" rel="noopener noreferrer"' : "";
    return `<article class="news-item">
      <time datetime="${escapeHtml(item.date)}">${dateShort(item.date)}</time>
      <div>
        <h3><a href="${escapeHtml(href)}"${attrs}>${escapeHtml(item.title)}</a></h3>
        <p>${escapeHtml(item.summary)}</p>
        ${external ? `<p class="tiny muted">${escapeHtml(item.source || "Yahoo Finance")} · Enlace a la fuente original</p>` : ""}
      </div>
    </article>`;
  }).join("")}</div></section>`;
}

function secPanel(asset) {
  const sec = asset.sec || {};
  const filings = sec.filings || [];
  const facts = [
    ["CIK", sec.cik],
    ["Clasificación SIC", sec.sic ? `${sec.sic} · ${sec.sicDescription || ""}` : sec.sicDescription],
    ["Cierre fiscal", sec.fiscalYearEnd],
    ["Constitución", sec.stateOfIncorporation],
  ].filter(([, value]) => value !== undefined && value !== null && value !== "");
  return `<section class="asset-section sec-section">
    <div class="asset-section__head">
      <h2 class="asset-section__title">Formularios oficiales ante la SEC</h2>
      <span class="asset-section__note">EDGAR · documentos originales</span>
    </div>
    <p class="small muted sec-intro">La SEC es el regulador de los mercados de Estados Unidos. EDGAR publica los documentos que las compañías cotizadas están obligadas a presentar. Meridiano no interpreta su contenido ni lo convierte en una recomendación: enlaza el documento original para que puedas leerlo completo.</p>
    ${facts.length ? `<dl class="profile-facts sec-facts">${facts.map(([label, value]) => `<div class="profile-fact"><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(String(value))}</dd></div>`).join("")}</dl>` : ""}
    ${filings.length ? `<div class="table-wrap sec-table-wrap" tabindex="0" role="region" aria-label="Formularios presentados ante la SEC, tabla desplazable">
      <table class="data-table sec-table">
        <caption>Últimos formularios disponibles en el snapshot. Los formularios 3, 4 y 5 se limitan a cuatro para no tapar los informes periódicos.</caption>
        <thead><tr><th>Formulario</th><th>Presentado</th><th>Periodo</th><th>Qué es</th><th>Documento</th></tr></thead>
        <tbody>${filings.map((filing) => `<tr>
          <td><strong>${escapeHtml(filing.form)}</strong></td>
          <td class="num">${dateShort(filing.date)}</td>
          <td class="num">${filing.reportDate ? dateShort(filing.reportDate) : "—"}</td>
          <td>${escapeHtml(filing.category || "Otro formulario")}</td>
          <td><a class="sec-link" href="${escapeHtml(filing.url)}" target="_blank" rel="noopener noreferrer" aria-label="Abrir ${escapeHtml(filing.form)} del ${escapeHtml(filing.date)} en la SEC">Ver original ${icon("arrow")}</a></td>
        </tr>`).join("")}</tbody>
      </table>
    </div>` : `<p class="small muted" style="margin-top:12px">No hay formularios recientes disponibles para este activo.</p>`}
    <p class="tiny muted sec-note">Fuente: <a href="${escapeHtml(sec.sourceUrl || "https://www.sec.gov/edgar/search/")}" target="_blank" rel="noopener noreferrer">SEC EDGAR</a> · consultado ${sec.asOf ? dateShort(sec.asOf) : "en el último snapshot"}. ${escapeHtml(sec.note || "")}</p>
    <div class="chips sec-chips">
      <a class="tag" href="#/aprender?q=10-k">10-K</a>
      <a class="tag" href="#/aprender?q=10-q">10-Q</a>
      <a class="tag" href="#/aprender?q=8-k">8-K</a>
      <a class="tag" href="#/aprender?q=form-4">Formulario 4</a>
      <a class="tag" href="#/aprender?q=edgar">EDGAR</a>
    </div>
  </section>`;
}

function profilePanel(asset) {
  const profile = asset.profile || {};
  const facts = [
    ["Sector", profile.sector || asset.sector],
    ["Industria", profile.industry || asset.industry],
    ["País", profile.country || asset.country],
    ["Bolsa", profile.exchange || asset.exchange],
    ["Divisa", profile.currency || asset.currency],
    ["Empleados", profile.employees ? num(profile.employees, 0) : ""],
    ["Fundación", profile.founded || ""],
    ["Consejero delegado", profile.ceo || ""],
    ["Categoría", profile.category || ""],
    ["Unidad", profile.unit || ""],
    ["Sitio web", profile.website || ""],
  ].filter(([, value]) => value !== undefined && value !== null && value !== "");
  return `<div class="profile-grid">
    <div class="profile-text">
      <p>${escapeHtml(profile.description || asset.description || "")}</p>
      ${profile.moat ? `<p><strong>Foso competitivo.</strong> ${escapeHtml(profile.moat)}</p>` : ""}
      ${profile.risks ? `<p><strong>Riesgos a vigilar.</strong> ${escapeHtml(profile.risks)}</p>` : ""}
      ${!profile.moat && !profile.risks ? `<p class="small muted">Este activo no tiene foso competitivo ni ventajas empresariales: su precio depende de la oferta, la demanda y el contexto macro.</p>` : ""}
    </div>
    <dl class="profile-facts">${facts.map(([label, value]) => `<div class="profile-fact"><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(String(value))}</dd></div>`).join("")}</dl>
  </div>`;
}

function groupsHtml(asset, live = false) {
  const primary = primaryGroup(asset);
  const keys = asset.type === "stock"
    ? GROUP_ORDER.filter((key) => asset.stats?.[key]?.length)
    : [primary, "performance"].filter((key, index, list) => asset.stats?.[key]?.length && list.indexOf(key) === index);
  return keys.map((key) => `<section class="asset-section">
    <div class="asset-section__head">
      <h2 class="asset-section__title">${GROUP_LABELS[key] || key}</h2>
      <span class="asset-section__note">${key === "valuation" ? "Comparado con su sector" : key === "performance" ? (live ? "Serie real de 5 años" : "Serie simulada de 5 años") : (live ? "Datos de mercado" : "Datos simulados")}</span>
    </div>
    ${metricList(asset.stats[key])}
  </section>`).join("");
}

function chartHtml(asset, live = false, rangeId = "1a") {
  const range = RANGES.find((item) => item.id === rangeId) || RANGES[2];
  const history = range.points ? asset.history.slice(-range.points) : asset.history;
  return `<div class="chart" id="asset-chart">
    <div class="chart__tooltip" aria-hidden="true"></div>
    ${lineChart(history, { currency: asset.currency, isYield: asset.type === "bond", label: live ? "Gráfico de precio de mercado" : "Gráfico de precio simulado" })}
  </div>`;
}

function range52Html(asset) {
  const low = asset.low52;
  const high = asset.high52;
  const current = asset.price;
  if (![low, high, current].every((value) => Number.isFinite(Number(value))) || high <= low) return "";
  const pos = Math.max(0, Math.min(100, ((current - low) / (high - low)) * 100));
  return `<div class="range52" aria-label="Rango de 52 semanas: mínimo ${price(low, asset.currency)}, máximo ${price(high, asset.currency)}, precio actual ${price(current, asset.currency)}">
    <div class="range52__labels"><span>Mín. 52s ${price(low, asset.currency)}</span><span>Máx. 52s ${price(high, asset.currency)}</span></div>
    <div class="range52__bar"><div class="range52__fill" style="width:100%"></div><div class="range52__marker" style="left:${pos}%"></div></div>
    <div class="range52__labels"><span>Actual ${price(current, asset.currency)}</span><span>Posición ${num(pos, 0)} %</span></div>
  </div>`;
}

export async function assetView(state, params, extra) {
  const asset = extra?.asset;
  if (!asset) return { html: emptyState("Activo no encontrado", "No hemos podido cargar esta ficha. Vuelve a mercados y elige otro activo.", `<a class="btn" href="#/mercados">Volver a mercados</a>`, 1) };
  const live = asset.dataMode === "live";
  const isYield = asset.type === "bond";
  const watched = isWatched(asset.ticker);
  const change = isYield
    ? `<span class="change ${asset.changePp > 0 ? "up" : asset.changePp < 0 ? "down" : "neutral"}">${asset.changePp > 0 ? "+" : ""}${num(asset.changePp, 3)} pp</span>`
    : changeTag(asset.changePct, { absolute: asset.change, currency: asset.currency });
  const isCrypto = asset.type === "crypto";
  const quoteNote = isCrypto
    ? "Actualización automática cada 15 s. Binance añade precios en tiempo real cuando el WebSocket está disponible."
    : "Actualización automática cada 15 s. Yahoo puede mantener este precio 15-20 min.";
  const proAvailable = live && asset.type === "stock" && Boolean(asset.pro || asset.analyst || asset.ownership || asset.dividendProfile || asset.earnings);
  const secAvailable = live && asset.type === "stock" && Boolean(asset.sec?.filings?.length);
  const tabDefs = [
    ["resumen", "Resumen"],
    ["metricas", "Métricas"],
    ["valoracion", "Valoración"],
    ["riesgo", "Riesgo"],
    ["perfil", "Perfil"],
    ["noticias", `Noticias${asset.news?.length ? ` (${asset.news.length})` : ""}`],
  ];
  if (secAvailable) {
    tabDefs.push(["sec", "SEC"]);
  }
  if (proAvailable) {
    tabDefs.push(["analistas", "Analistas"], ["resultados", "Resultados"], ["dividendos", "Dividendos"], ["propiedad", "Propiedad"], ["opciones", "Opciones"]);
  }
  const tab = tabDefs.some(([id]) => id === params.tab) ? params.tab : "resumen";

  const html = `
  <div class="wrap">
    <nav class="breadcrumb" aria-label="Migas de pan">
      <a href="#/">Inicio</a><span>/</span><a href="#/mercados">Mercados</a><span>/</span><a href="#/mercados?clase=${asset.type === "stock" ? "acciones" : asset.type === "index" ? "indices" : asset.type === "bond" ? "bonos" : asset.type === "commodity" ? "materias" : asset.type === "currency" ? "divisas" : asset.type === "crypto" ? "cripto" : "etfs"}">${typeLabel(asset.type)}</a><span>/</span><span aria-current="page">${escapeHtml(asset.ticker)}</span>
    </nav>

    <header class="asset-head">
      <div>
        <div class="asset-id">
          <span class="asset-id__ticker">${escapeHtml(asset.ticker)}</span>
          <span class="asset-id__exchange">${escapeHtml(asset.exchange || "")}</span>
          <span class="tag">${typeLabel(asset.type)}</span>
          ${live ? `<button class="tag tag--up" type="button" data-action="sources" title="Ver procedencia y límites de los datos">${escapeHtml(asset.type === "crypto" ? "Yahoo + Binance" : `${asset.source || "Yahoo Finance"} · con posible retraso`)}</button>` : `<span class="tag">Datos simulados</span>`}
          ${(asset.tags || []).map((item) => tag(item)).join("")}
        </div>
        <h1>${escapeHtml(asset.name)}</h1>
        <p class="asset-head__sub">${escapeHtml(asset.sector || asset.industry || asset.country || "")}${asset.country && asset.sector ? ` · ${escapeHtml(asset.country)}` : ""} · ${escapeHtml(currencyLabel(asset.currency))}</p>
        <div class="asset-head__tags">
          ${proAvailable ? `<span class="tag tag--accent" title="Consenso, resultados, dividendos, propiedad y opciones con datos gratuitos">Datos Pro gratis</span>` : ""}
          ${asset.score !== null && asset.score !== undefined ? `<span class="tag tag--accent">Salud ${asset.score}/100</span>` : ""}
          ${asset.fairValueLabel ? `<span class="tag ${asset.fairValueUpside >= 0 ? "tag--up" : "tag--down"}">${escapeHtml(asset.fairValueLabel)}</span>` : ""}
          ${asset.analystUpside !== null && asset.analystUpside !== undefined ? `<span class="tag">Consenso ${pct(asset.analystUpside, 1, true)}</span>` : ""}
        </div>
      </div>
      <div class="asset-quote" data-live-ticker="${escapeHtml(asset.ticker)}" data-live-currency="${escapeHtml(asset.currency || "USD")}" data-live-yield="${isYield ? "1" : "0"}" data-live-format="full">
        <p class="asset-quote__price" data-live-price>${price(asset.price, asset.currency, isYield)}</p>
        <p class="asset-quote__change" data-live-change>${change}</p>
        <p class="asset-quote__meta"><span data-live-asof>${live ? `Última cotización · ${dateTimeShort(asset.quote?.asOf || state.bootstrap.meta.quoteAsOf || state.bootstrap.meta.asOf)}${asset.quote?.marketStatus ? ` · ${escapeHtml(asset.quote.marketStatus)}` : ""}` : `Cierre simulado · ${dateTimeShort(asset.quote?.asOf || state.bootstrap.meta.asOf)} · ${escapeHtml(state.bootstrap.meta.marketStatus)}`}</span>${live ? ` · <span data-live-source data-default="${escapeHtml(asset.source || "Yahoo Finance")}">${escapeHtml(asset.source || "Yahoo Finance")}</span>` : ""}</p>
        ${live ? `<p class="quote-live-note" ${isCrypto ? `data-crypto-note data-default="${escapeHtml(quoteNote)}"` : ""}>${quoteNote}</p>` : ""}
        <div class="asset-actions">
          <button class="btn btn--small ${watched ? "btn--solid" : ""}" type="button" data-action="watch" data-ticker="${escapeHtml(asset.ticker)}" aria-pressed="${watched}">
            ${icon("star")}<span data-watch-label>${watched ? "En seguimiento" : "Seguir"}</span>
          </button>
          <button class="btn btn--small btn--ghost" type="button" data-action="copy-link">Copiar enlace</button>
        </div>
      </div>
    </header>

    <div class="asset-grid">
      <section class="chart-panel" aria-label="${live ? "Gráfico de precio de mercado" : "Gráfico de precio simulado"}">
        <div class="chart-toolbar">
          <div>
            <p class="eyebrow">${live ? "Precio de mercado" : "Precio simulado"}</p>
            <p class="asset-section__title" style="font-family:var(--serif);font-size:1.5rem">${escapeHtml(asset.name)}</p>
          </div>
          <div class="chart-ranges" role="group" aria-label="Rango temporal del gráfico">
            ${RANGES.map((range) => `<button class="range-btn ${range.id === "1a" ? "is-active" : ""}" type="button" data-range="${range.id}" aria-pressed="${range.id === "1a"}">${range.label}</button>`).join("")}
          </div>
        </div>
        ${chartHtml(asset, live)}
        <div class="chart-note"><span>Flechas ← → para recorrer el histórico</span><span>${live ? `${escapeHtml(asset.source || "Yahoo Finance")} · ${asset.history.length} sesiones` : `Serie determinista · ${asset.history.length} sesiones`}</span></div>
        ${range52Html(asset)}
      </section>
      ${healthPanel(asset, live)}
    </div>

    <dl class="stat-grid">${statCells(asset).join("")}</dl>

    <div class="tabs asset-tabs" role="tablist" aria-label="Secciones de la ficha">
      ${tabDefs.map(([id, label]) => `<button class="tab" type="button" role="tab" id="tab-${id}" aria-controls="panel-${id}" aria-selected="${id === tab}" tabindex="${id === tab ? "0" : "-1"}">${escapeHtml(label)}</button>`).join("")}
    </div>

    <div id="panel-resumen" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-resumen" ${tab === "resumen" ? "" : "hidden"}>
      <div class="grid-2">
        <div>
          <section class="asset-section">
            <div class="asset-section__head"><h2 class="asset-section__title">La tesis, en corto</h2><span class="asset-section__note">Qué hace y qué puede salir mal</span></div>
            <div class="profile-text" style="margin-top:12px">
              <p>${escapeHtml(asset.profile?.description || asset.description || "")}</p>
              ${asset.profile?.moat ? `<p><strong>Por qué puede defenderlo.</strong> ${escapeHtml(asset.profile.moat)}</p>` : ""}
              ${asset.profile?.risks ? `<p><strong>Qué vigilar.</strong> ${escapeHtml(asset.profile.risks)}</p>` : ""}
            </div>
          </section>
          <section class="asset-section">
            <div class="asset-section__head"><h2 class="asset-section__title">Señales del modelo</h2><span class="asset-section__note">Reglas simples, no recomendaciones</span></div>
            <div style="margin-top:10px">${signalsPanel(asset)}</div>
          </section>
          ${peersTable(asset, live)}
        </div>
        <div class="stack">
          ${fairValuePanel(asset, live)}
          <div class="panel panel--flat">
            <p class="eyebrow">Cómo leer esta ficha</p>
            <p class="small muted" style="margin-top:8px">Cada métrica tiene una explicación. Pulsa la «i» para ver definición, fórmula, interpretación y letra pequeña. El modo <strong>Explícame</strong> de la cabecera muestra las definiciones junto a los datos.</p>
            <div class="chips" style="margin-top:12px">
              <a class="tag" href="#/aprender/guia/analizar-accion">Guía: analizar una acción</a>
              <a class="tag" href="#/aprender?q=valor%20razonable">Glosario</a>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div id="panel-metricas" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-metricas" ${tab === "metricas" ? "" : "hidden"}>
      ${groupsHtml(asset, live)}
    </div>

    <div id="panel-valoracion" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-valoracion" ${tab === "valoracion" ? "" : "hidden"}>
      <div class="grid-2">
        <div>${fairValuePanel(asset, live)}</div>
        <div class="panel">
          <p class="eyebrow">Tres formas de mirar el precio</p>
          <div class="stack" style="gap:12px;margin-top:12px">
            <div class="metric"><div class="metric__head"><span class="metric__label">PER ${infoBtn("per")}</span><span class="metric__value">${x(asset.pe)}</span></div><p class="metric__explain" style="display:block">Precio dividido entre el beneficio por acción. Un PER alto exige crecimiento; uno bajo puede esconder un negocio en declive.</p></div>
            <div class="metric"><div class="metric__head"><span class="metric__label">EV / EBITDA ${infoBtn("ev-ebitda")}</span><span class="metric__value">${x(asset.evEbitda)}</span></div><p class="metric__explain" style="display:block">Incluye deuda y caja. Útil para comparar empresas con estructuras de capital distintas.</p></div>
            <div class="metric"><div class="metric__head"><span class="metric__label">FCF yield ${infoBtn("fcf-yield")}</span><span class="metric__value">${pct(asset.fcfYield)}</span></div><p class="metric__explain" style="display:block">Caja libre dividida entre capitalización. Es lo que queda para dividendos, recompras o reducir deuda.</p></div>
          </div>
        </div>
      </div>
    </div>

    <div id="panel-riesgo" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-riesgo" ${tab === "riesgo" ? "" : "hidden"}>
      <div class="grid-2">
        <div>${asset.stats?.performance?.length ? metricList(asset.stats.performance) : ""}</div>
        <div class="panel panel--flat">
          <p class="eyebrow">Qué significa el riesgo</p>
          <p class="small muted" style="margin-top:8px">La volatilidad mide cuánto oscila el precio, no la probabilidad de perder dinero. La caída máxima muestra el peor descenso desde un máximo. El Sharpe compara el retorno con el riesgo asumido; el VaR estima una pérdida diaria extrema con un 95 % de confianza.</p>
          <p class="small muted" style="margin-top:8px">Todo se calcula con la serie ${live ? "real" : "simulada"} de 5 años. En una inversión real, el pasado no garantiza el futuro.</p>
          <div class="chips" style="margin-top:12px">
            <a class="tag" href="#/aprender?q=volatilidad">Volatilidad</a>
            <a class="tag" href="#/aprender?q=sharpe">Sharpe</a>
            <a class="tag" href="#/aprender?q=var">VaR</a>
          </div>
        </div>
      </div>
    </div>

    <div id="panel-perfil" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-perfil" ${tab === "perfil" ? "" : "hidden"}>
      ${profilePanel(asset)}
      <section class="asset-section" style="margin-top:28px">
        <div class="asset-section__head"><h2 class="asset-section__title">Estados financieros</h2><span class="asset-section__note">Hasta cuatro ejercicios · millones ${escapeHtml(asset.currency)}</span></div>
        ${financialsTable(asset, live)}
      </section>
    </div>

    <div id="panel-noticias" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-noticias" ${tab === "noticias" ? "" : "hidden"}>
      ${newsPanel(asset, live)}
    </div>
    ${secAvailable ? `
    <div id="panel-sec" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-sec" ${tab === "sec" ? "" : "hidden"}>
      ${secPanel(asset)}
    </div>` : ""}
    ${proAvailable ? `
    <div id="panel-analistas" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-analistas" ${tab === "analistas" ? "" : "hidden"}>
      ${analystPanel(asset, live)}
    </div>
    <div id="panel-resultados" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-resultados" ${tab === "resultados" ? "" : "hidden"}>
      ${earningsPanel(asset, live)}
    </div>
    <div id="panel-dividendos" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-dividendos" ${tab === "dividendos" ? "" : "hidden"}>
      ${dividendPanel(asset, live)}
    </div>
    <div id="panel-propiedad" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-propiedad" ${tab === "propiedad" ? "" : "hidden"}>
      ${ownershipPanel(asset, live)}
    </div>
    <div id="panel-opciones" class="asset-tab-panel" role="tabpanel" aria-labelledby="tab-opciones" ${tab === "opciones" ? "" : "hidden"}>
      ${optionsPanel(asset, live)}
    </div>` : ""}
  </div>`;

  function mount(root) {
    const chart = root.querySelector("#asset-chart");
    if (chart) wireChart(chart, asset.history, { currency: asset.currency, isYield: asset.type === "bond", label: live ? "Gráfico de precio de mercado" : "Gráfico de precio simulado" });
    root.querySelectorAll("[data-range]").forEach((button) => {
      button.addEventListener("click", () => {
        const range = button.dataset.range;
        root.querySelectorAll("[data-range]").forEach((item) => {
          item.classList.toggle("is-active", item === button);
          item.setAttribute("aria-pressed", String(item === button));
        });
        const holder = root.querySelector("#asset-chart");
        const selected = RANGES.find((item) => item.id === range) || RANGES[2];
        const history = selected.points ? asset.history.slice(-selected.points) : asset.history;
        holder.innerHTML = `<div class="chart__tooltip" aria-hidden="true"></div>${lineChart(history, { currency: asset.currency, isYield: asset.type === "bond", label: live ? "Gráfico de precio de mercado" : "Gráfico de precio simulado" })}`;
        wireChart(holder, history, { currency: asset.currency, isYield: asset.type === "bond", label: live ? "Gráfico de precio de mercado" : "Gráfico de precio simulado" });
      });
    });

    const tabs = [...root.querySelectorAll(".asset-tabs .tab")];
    const panels = tabs.map((tab) => root.querySelector(`#${tab.getAttribute("aria-controls")}`));
    function selectTab(index, focus = false) {
      tabs.forEach((tab, i) => {
        const on = i === index;
        tab.setAttribute("aria-selected", String(on));
        tab.tabIndex = on ? 0 : -1;
        if (panels[i]) panels[i].hidden = !on;
      });
      if (focus) tabs[index]?.focus();
    }
    tabs.forEach((tab, index) => tab.addEventListener("click", () => selectTab(index)));
    root.querySelector(".asset-tabs")?.addEventListener("keydown", (event) => {
      const current = tabs.findIndex((tab) => tab.getAttribute("aria-selected") === "true");
      if (event.key === "ArrowRight") { event.preventDefault(); selectTab((current + 1) % tabs.length, true); }
      else if (event.key === "ArrowLeft") { event.preventDefault(); selectTab((current - 1 + tabs.length) % tabs.length, true); }
      else if (event.key === "Home") { event.preventDefault(); selectTab(0, true); }
      else if (event.key === "End") { event.preventDefault(); selectTab(tabs.length - 1, true); }
    });

    const optionsPanelElement = root.querySelector("#options-panel");
    if (optionsPanelElement) {
      const body = root.querySelector("#options-body");
      const loadButton = optionsPanelElement.querySelector('[data-action="load-options"]');
      let loading = false;
      async function fetchOptions(expiry) {
        if (loading) return;
        loading = true;
        loadButton.disabled = true;
        loadButton.setAttribute("aria-busy", "true");
        body.innerHTML = `<p class="small muted" style="margin-top:14px">Descargando cadena de opciones de Yahoo Finance…</p>`;
        try {
          const payload = await loadOptions(asset.ticker, expiry);
          body.innerHTML = optionsContent(payload, asset.currency);
          loadButton.textContent = "Actualizar cadena";
          root.querySelector("#options-expiry")?.addEventListener("change", (event) => {
            fetchOptions(event.target.value);
          });
        } catch (error) {
          body.innerHTML = `<div class="options-error" role="alert"><p>${escapeHtml(error.message || "No hemos podido descargar la cadena de opciones.")}</p><button class="btn btn--small btn--ghost" type="button" data-action="retry-options">Reintentar</button></div>`;
          body.querySelector('[data-action="retry-options"]')?.addEventListener("click", () => fetchOptions(expiry));
        } finally {
          loading = false;
          loadButton.disabled = false;
          loadButton.removeAttribute("aria-busy");
        }
      }
      loadButton?.addEventListener("click", () => fetchOptions());
    }
  }

  return { html, mount };
}
