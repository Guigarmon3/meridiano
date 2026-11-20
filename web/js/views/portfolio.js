/* Cartera y watchlist locales. Nada sale del navegador. */

import {
  escapeHtml, num, pct, price, money, compactMoney, typeLabel,
  isLiveData, sourceLabel, dateShort,
} from "../format.js";
import { donut, comparisonChart } from "../charts.js";
import { loadAsset } from "../data.js";
import {
  buildPortfolioSeries, buildAssetSeries, riskMetrics, correlationMatrix,
  dcaSimulation, rebalanceRows,
} from "../analytics.js";
import { icon, emptyState, infoBtn, changeTag, toast, statCell, sectionHead } from "../ui.js";
import {
  getPortfolio, addPosition, removePosition, clearPortfolio,
  getWatchlist, removeWatch,
  getLocalAlerts, addLocalAlert, removeLocalAlert, resetLocalAlert,
  exportData, importData,
} from "../store.js";

const CURRENCY_SYMBOLS = { USD: "$", EUR: "€", GBP: "£", CHF: "CHF", JPY: "¥" };

function allAssets(state) {
  const market = state.bootstrap.market;
  return [
    ...(market.stocks || []),
    ...(market.etfs || []),
    ...(market.crypto || []),
    ...(market.currencies || []),
    ...(market.commodities || []),
    ...(market.bonds || []),
    ...(market.indices || []),
  ];
}

function assetMap(state) {
  return new Map(allAssets(state).map((asset) => [asset.ticker, asset]));
}

function examplePositions(state) {
  const map = assetMap(state);
  return [
    { ticker: "AAPL", shares: 8, cost: 190 },
    { ticker: "MSFT", shares: 4, cost: 380 },
    { ticker: "VWCE", shares: 20, cost: 110 },
    { ticker: "NVDA", shares: 3, cost: 120 },
  ].filter((item) => map.has(item.ticker));
}

function computeRows(state) {
  const map = assetMap(state);
  const rows = [];
  for (const position of getPortfolio()) {
    const asset = map.get(position.ticker);
    if (!asset) continue;
    const value = position.shares * asset.price;
    const cost = position.shares * position.cost;
    rows.push({
      ...position,
      asset,
      value,
      cost,
      pnl: value - cost,
      pnlPct: cost ? (value - cost) / cost : null,
    });
  }
  return rows;
}

function summaryHtml(rows) {
  const totalValue = rows.reduce((sum, row) => sum + row.value, 0);
  const totalCost = rows.reduce((sum, row) => sum + row.cost, 0);
  const pnl = totalValue - totalCost;
  const pnlPct = totalCost ? pnl / totalCost : null;
  const cls = pnl > 0 ? "up" : pnl < 0 ? "down" : "";
  return `<dl class="summary-grid">
    <div class="summary-cell"><dt>Valor actual</dt><dd>${money(totalValue, "USD", 0)}</dd></div>
    <div class="summary-cell"><dt>Coste invertido</dt><dd>${money(totalCost, "USD", 0)}</dd></div>
    <div class="summary-cell"><dt>Ganancia / pérdida</dt><dd class="${cls}">${pnl > 0 ? "+" : ""}${money(pnl, "USD", 0)} <small>${pnlPct !== null ? pct(pnlPct, 1, true) : "—"}</small></dd></div>
    <div class="summary-cell"><dt>Posiciones</dt><dd>${rows.length} <small>${rows.length === 1 ? "activo" : "activos"}</small></dd></div>
  </dl>`;
}

function positionsTable(rows, totalValue, live = false) {
  if (!rows.length) {
    return emptyState("Tu cartera está vacía", `Añade una posición con el formulario o carga una cartera de ejemplo. Los precios ${live ? "llegan de la fuente de mercado y pueden tener retraso" : "son simulados"} y todo se guarda solo en este navegador.`, `<button class="btn btn--small" type="button" data-action="example-portfolio">Cargar cartera de ejemplo ${icon("arrow")}</button>`, 2);
  }
  return `<div class="table-wrap" tabindex="0" role="region" aria-label="Posiciones de la cartera, tabla desplazable">
    <table class="data-table positions-table">
      <caption>Cartera de práctica. El P&L usa el precio actual ${live ? "de mercado" : "simulado"}, no una ejecución real.</caption>
      <thead><tr>
        <th scope="col">Activo</th>
        <th scope="col" class="num">Participaciones</th>
        <th scope="col" class="num">Coste medio</th>
        <th scope="col" class="num">Precio</th>
        <th scope="col" class="num">Valor</th>
        <th scope="col" class="num">Peso</th>
        <th scope="col" class="num">P&L</th>
        <th scope="col" aria-label="Acciones"></th>
      </tr></thead>
      <tbody>${rows.map((row, index) => {
        const weight = totalValue ? (row.value / totalValue) * 100 : 0;
        const cls = row.pnl > 0 ? "up" : row.pnl < 0 ? "down" : "";
        return `<tr>
          <td><a class="row-link" href="#/activo/${encodeURIComponent(row.ticker)}"><span class="ticker">${escapeHtml(row.ticker)}</span><span class="name">${escapeHtml(row.asset.name)}</span></a></td>
          <td class="num">${num(row.shares, row.shares % 1 ? 4 : 0)}</td>
          <td class="num">${price(row.cost, row.asset.currency)}</td>
          <td class="num">${price(row.asset.price, row.asset.currency)}</td>
          <td class="num">${money(row.value, row.asset.currency, 0)}</td>
          <td class="num"><span class="weight-bar" aria-hidden="true"><span style="width:${Math.min(100, weight)}%"></span></span>${num(weight, 1)} %</td>
          <td class="num ${cls}">${row.pnl > 0 ? "+" : ""}${money(row.pnl, row.asset.currency, 0)}<br><span class="tiny">${pct(row.pnlPct, 1, true)}</span></td>
          <td><button class="icon-btn" type="button" data-action="remove-position" data-index="${index}" aria-label="Eliminar ${escapeHtml(row.ticker)} de la cartera">${icon("trash")}</button></td>
        </tr>`;
      }).join("")}</tbody>
    </table>
  </div>
  <div class="toolbar" style="margin-top:12px">
    <span class="tiny muted">Valor total ${money(totalValue, "USD", 0)}</span>
    <button class="btn btn--small btn--ghost" type="button" data-action="clear-portfolio">Vaciar cartera</button>
  </div>`;
}

function allocationPanel(rows, totalValue) {
  if (!rows.length) {
    return `<div class="panel panel--flat"><p class="eyebrow">Distribución</p><p class="small muted" style="margin-top:8px">Cuando añadas posiciones verás aquí el peso de cada activo y una advertencia sobre concentración.</p></div>`;
  }
  const segments = rows.map((row, index) => ({
    label: row.ticker,
    value: row.value,
    color: `var(--c${(index % 6) + 1})`,
  }));
  const top = [...rows].sort((a, b) => b.value - a.value)[0];
  const topWeight = totalValue ? (top.value / totalValue) * 100 : 0;
  return `<div class="panel">
    <div class="panel__head" style="display:flex;justify-content:space-between;align-items:baseline;gap:10px;border-bottom:1px solid var(--ink);padding-bottom:7px;margin-bottom:14px">
      <span class="asset-section__title">Distribución</span>
      <span class="tiny muted">Por valor</span>
    </div>
    <div class="donut-wrap">
      ${donut(segments)}
      <div class="legend">${rows.map((row, index) => `<div class="legend__item">
        <span class="legend__dot" style="background:var(--c${(index % 6) + 1})"></span>
        <span>${escapeHtml(row.ticker)}</span>
        <span class="legend__value">${num(totalValue ? (row.value / totalValue) * 100 : 0, 1)} %</span>
      </div>`).join("")}</div>
    </div>
    <p class="small muted" style="margin-top:16px">${topWeight > 40 ? `Concentración alta: ${escapeHtml(top.ticker)} pesa un ${num(topWeight, 0)} %. Una sola posición puede dominar el resultado de toda la cartera.` : `Mayor posición: ${escapeHtml(top.ticker)} con un ${num(topWeight, 0)} %. Diversificar no elimina el riesgo, pero evita que un solo activo decida todo.`}</p>
    <a class="link-arrow" href="#/aprender/guia/cartera-aguanta" style="margin-top:12px">Cómo construir una cartera ${icon("arrow")}</a>
  </div>`;
}

/* --------------------------------------------------------------------------
   Analítica de la cartera
   -------------------------------------------------------------------------- */

async function hydrateRows(rows) {
  if (!rows.length) return rows;
  const tickers = [...new Set(rows.map((row) => row.ticker))];
  const entries = await Promise.all(tickers.map(async (ticker) => {
    try {
      const asset = await loadAsset(ticker);
      return [ticker, asset];
    } catch (error) {
      return [ticker, null];
    }
  }));
  const map = new Map(entries);
  return rows.map((row) => {
    const full = map.get(row.ticker);
    return full?.history?.length
      ? { ...row, asset: { ...row.asset, history: full.history } }
      : row;
  });
}

async function loadBenchmark(state) {
  const indices = state.bootstrap.market.indices || [];
  const pick = indices.find((asset) => asset.ticker === "SPX") || indices[0];
  if (!pick) return null;
  try {
    const full = await loadAsset(pick.ticker);
    return full?.history?.length ? { ...pick, ...full } : null;
  } catch (error) {
    return null;
  }
}

function riskFreeRate(state) {
  const bill = (state.bootstrap.market.bonds || []).find((asset) => asset.ticker === "TBILL3M");
  const value = Number(bill?.price);
  if (Number.isFinite(value) && value > 0) return value > 1 ? value / 100 : value;
  return 0.04;
}

function analyticsEmpty(title, body) {
  return `<div class="panel panel--flat analytics-panel">
    <p class="eyebrow">${escapeHtml(title)}</p>
    <p class="small muted" style="margin-top:8px">${escapeHtml(body)}</p>
  </div>`;
}

function corrClass(value, diagonal = false) {
  if (diagonal) return "corr-diag";
  if (!Number.isFinite(Number(value))) return "";
  if (value >= 0.7) return "corr-high";
  if (value >= 0.3) return "corr-mid";
  return "corr-low";
}

function riskPanel(risk, series, benchmarkAsset, rows) {
  if (!rows.length) return analyticsEmpty("Riesgo histórico", "Añade una posición para calcular volatilidad, caída máxima y ratios de riesgo.");
  if (!risk || !series) return analyticsEmpty("Riesgo histórico", "Necesitamos al menos 30 cierres históricos de las posiciones. Prueba a cargar la cartera de ejemplo o añade activos con histórico.");
  const benchmarkName = benchmarkAsset?.ticker === "SPX" ? "S&P 500" : benchmarkAsset?.name || "el índice";
  return `<div class="panel analytics-panel">
    <div class="analytics-head">
      <div>
        <p class="eyebrow">Riesgo histórico</p>
        <h3 class="asset-section__title">Cómo se ha movido la cartera</h3>
      </div>
      <span class="tiny muted">${num(series.observations, 0)} cierres · ${dateShort(series.start)} – ${dateShort(series.end)}</span>
    </div>
    <dl class="stat-grid">
      ${statCell("Rentabilidad anualizada", pct(risk.annualReturn, 1, true), "interes-compuesto")}
      ${statCell("Volatilidad anual", pct(risk.annualVolatility, 1), "volatilidad")}
      ${statCell("Sharpe", num(risk.sharpe, 2), "sharpe")}
      ${statCell("Sortino", num(risk.sortino, 2), "sortino")}
      ${statCell("Máxima caída", pct(risk.maxDrawdown, 1), "max-drawdown")}
      ${statCell(`Beta vs ${benchmarkName}`, num(risk.beta, 2), "beta")}
      ${statCell("Correlación", num(risk.correlation, 2), "correlacion")}
      ${statCell("Días positivos", pct(risk.positiveDays, 0), "")}
    </dl>
    <p class="small muted">Tasa libre de riesgo ${pct(risk.riskFree, 2)}. Cálculo con cierres diarios y pesos constantes; no incluye dividendos, comisiones, impuestos ni cambios de divisa. Es una foto histórica, no una predicción.</p>
  </div>`;
}

function benchmarkPanel(series, benchmark, benchmarkAsset) {
  if (!series || !benchmark || !benchmarkAsset) {
    return analyticsEmpty("Cartera frente al índice", "No hay histórico suficiente para comparar la cartera con el S&P 500.");
  }
  const portfolioReturn = series.values[series.values.length - 1] / 100 - 1;
  const benchmarkReturn = benchmark.values[benchmark.values.length - 1] / 100 - 1;
  const difference = portfolioReturn - benchmarkReturn;
  const className = (value) => value >= 0 ? "up" : "down";
  return `<div class="panel analytics-panel analytics-panel--wide">
    <div class="analytics-head">
      <div>
        <p class="eyebrow">Referencia</p>
        <h3 class="asset-section__title">Cartera frente a ${escapeHtml(benchmarkAsset.name || benchmarkAsset.ticker)}</h3>
      </div>
      <span class="tiny muted">Base 100 · ${dateShort(series.start)}</span>
    </div>
    <div class="analytics-chart">
      ${comparisonChart(series, benchmark, {
        label: `Cartera frente a ${benchmarkAsset.name || benchmarkAsset.ticker}`,
        primaryLabel: "Cartera",
        secondaryLabel: benchmarkAsset.name || benchmarkAsset.ticker,
      })}
    </div>
    <div class="analytics-legend">
      <span><i class="legend-line legend-line--portfolio"></i>Cartera</span>
      <span><i class="legend-line legend-line--benchmark"></i>${escapeHtml(benchmarkAsset.name || benchmarkAsset.ticker)}</span>
    </div>
    <dl class="summary-grid summary-grid--3">
      <div class="summary-cell"><dt>Cartera</dt><dd class="${className(portfolioReturn)}">${pct(portfolioReturn, 1, true)}</dd></div>
      <div class="summary-cell"><dt>${escapeHtml(benchmarkAsset.ticker)}</dt><dd class="${className(benchmarkReturn)}">${pct(benchmarkReturn, 1, true)}</dd></div>
      <div class="summary-cell"><dt>Diferencia</dt><dd class="${className(difference)}">${pct(difference, 1, true)}</dd></div>
    </dl>
    <p class="small muted">Comparación normalizada a 100. La diferencia se mide en puntos porcentuales del periodo, no por año. Un buen año no convierte una estrategia en buena.</p>
  </div>`;
}

function correlationPanel(correlation) {
  if (!correlation) {
    return analyticsEmpty("Correlación diaria", "Añade al menos dos posiciones con histórico para ver si se mueven juntas o se compensan.");
  }
  return `<div class="panel analytics-panel">
    <div class="analytics-head">
      <div>
        <p class="eyebrow">Diversificación</p>
        <h3 class="asset-section__title">Correlación diaria</h3>
      </div>
      <span class="tiny muted">${correlation.tickers.length} mayores posiciones</span>
    </div>
    <div class="table-wrap" tabindex="0" role="region" aria-label="Matriz de correlación de la cartera">
      <table class="data-table corr-table">
        <caption>Correlación de cierres diarios. 1 significa moverse igual; 0, sin relación; negativo, sentido contrario.</caption>
        <thead><tr><th scope="col">Activo</th>${correlation.tickers.map((ticker) => `<th scope="col" class="num">${escapeHtml(ticker)}</th>`).join("")}</tr></thead>
        <tbody>${correlation.matrix.map((row, index) => `<tr>
          <th scope="row">${escapeHtml(correlation.tickers[index])}</th>
          ${row.map((value, column) => `<td class="num ${corrClass(value, index === column)}">${index === column ? "1,00" : num(value, 2)}</td>`).join("")}
        </tr>`).join("")}</tbody>
      </table>
    </div>
    <p class="small muted">La correlación no es estable: cambia con el régimen de mercado. ${correlation.omitted ? `Se muestran las ${correlation.tickers.length} mayores posiciones; hay ${correlation.omitted} más.` : ""}</p>
  </div>`;
}

function rebalancePanel(rebalance) {
  if (!rebalance) {
    return analyticsEmpty("Rebalanceo", "Añade al menos dos posiciones para ver cuánto habría que mover para igualar los pesos.");
  }
  return `<div class="panel analytics-panel">
    <div class="analytics-head">
      <div>
        <p class="eyebrow">Disciplina</p>
        <h3 class="asset-section__title">Rebalanceo a pesos iguales</h3>
      </div>
      <span class="tiny muted">Sin ejecutar órdenes</span>
    </div>
    <div class="table-wrap" tabindex="0" role="region" aria-label="Propuesta de rebalanceo a pesos iguales">
      <table class="data-table">
        <thead><tr><th scope="col">Activo</th><th scope="col" class="num">Peso actual</th><th scope="col" class="num">Objetivo</th><th scope="col" class="num">Ajuste</th></tr></thead>
        <tbody>${rebalance.map((row) => `<tr>
          <td><a class="row-link" href="#/activo/${encodeURIComponent(row.ticker)}"><span class="ticker">${escapeHtml(row.ticker)}</span></a></td>
          <td class="num">${pct(row.weight, 1)}</td>
          <td class="num">${pct(row.targetWeight, 1)}</td>
          <td class="num ${row.delta > 0 ? "up" : row.delta < 0 ? "down" : ""}">${row.action}${row.delta ? ` ${money(Math.abs(row.delta), "USD", 0)}` : ""}</td>
        </tr>`).join("")}</tbody>
      </table>
    </div>
    <p class="small muted">Objetivo: el mismo peso para cada posición. Vender lo que sobra y comprar lo que falta es una decisión educativa; no hay comisiones, impuestos ni ejecución real.</p>
  </div>`;
}

function dcaResultHtml(result) {
  const cls = result.gain >= 0 ? "up" : "down";
  return `<dl class="summary-grid summary-grid--3">
    <div class="summary-cell"><dt>Aportado</dt><dd>${money(result.invested, "USD", 0)}</dd></div>
    <div class="summary-cell"><dt>Valor final</dt><dd>${money(result.finalValue, "USD", 0)}</dd></div>
    <div class="summary-cell"><dt>Ganancia</dt><dd class="${cls}">${result.gain >= 0 ? "+" : ""}${money(result.gain, "USD", 0)} <small>${pct(result.totalReturn, 1, true)}</small></dd></div>
  </dl>
  <p class="small muted">${result.contributions} aportaciones · TIR anualizada ${result.annualIrr !== null ? pct(result.annualIrr, 1, true) : "—"} · ${dateShort(result.start)} – ${dateShort(result.end)}</p>`;
}

function dcaPanel(series) {
  if (!series) {
    return analyticsEmpty("Aportación periódica", "Necesitamos histórico suficiente de la cartera para simular aportaciones mensuales.");
  }
  const initial = dcaSimulation(series, { monthly: 200, years: 5 });
  return `<div class="panel analytics-panel analytics-panel--wide">
    <div class="analytics-head">
      <div>
        <p class="eyebrow">Aportación periódica</p>
        <h3 class="asset-section__title">¿Y si hubieras aportado cada mes?</h3>
      </div>
      <span class="tiny muted">Con los pesos actuales</span>
    </div>
    <form id="dca-form" class="dca-form" aria-label="Simulador de aportaciones mensuales">
      <div class="field">
        <label for="dca-monthly">Aportación mensual (USD)</label>
        <input class="input" id="dca-monthly" name="monthly" type="number" min="10" step="10" value="200" inputmode="decimal">
      </div>
      <div class="field">
        <label for="dca-years">Horizonte</label>
        <select class="select" id="dca-years" name="years">
          <option value="1">1 año</option>
          <option value="3">3 años</option>
          <option value="5" selected>5 años</option>
        </select>
      </div>
      <button class="btn btn--small btn--solid" type="submit">Simular</button>
    </form>
    <div id="dca-result" aria-live="polite">${initial ? dcaResultHtml(initial) : `<p class="small muted">No hay histórico suficiente para simular.</p>`}</div>
    <p class="small muted">Compra simulada el primer día de cada mes con los pesos actuales. No incluye comisiones, impuestos ni dividendos. La TIR es una aproximación mensual, no una promesa de rentabilidad.</p>
  </div>`;
}

function analyticsSection(rows, series, benchmark, benchmarkAsset, risk, correlation, rebalance) {
  if (!rows.length) return "";
  return `<section class="section portfolio-analytics" aria-label="Análisis de la cartera">
    ${sectionHead({
      kicker: "Riesgo y disciplina",
      title: "Análisis de la cartera",
      deck: "Volatilidad, caída máxima, correlación y una simulación de aportaciones. Todo con los cierres del snapshot y los pesos actuales; no es una predicción.",
    })}
    <div class="analytics-grid">
      ${riskPanel(risk, series, benchmarkAsset, rows)}
      ${benchmarkPanel(series, benchmark, benchmarkAsset)}
      ${correlationPanel(correlation)}
      ${rebalancePanel(rebalance)}
      ${dcaPanel(series)}
    </div>
  </section>`;
}

function formPanel(state) {
  const stocks = state.bootstrap.market.stocks || [];
  const etfs = state.bootstrap.market.etfs || [];
  const crypto = state.bootstrap.market.crypto || [];
  const option = (asset) => `<option value="${escapeHtml(asset.ticker)}" data-price="${asset.price}" data-currency="${escapeHtml(asset.currency)}">${escapeHtml(asset.ticker)} · ${escapeHtml(asset.name)}</option>`;
  return `<form class="panel" id="position-form" aria-label="Añadir una posición">
    <p class="eyebrow">Nueva posición</p>
    <p class="small muted" style="margin:4px 0 12px">Compra simulada. No se envía ninguna orden ni se conecta a un bróker.</p>
    <div class="position-form" style="grid-template-columns:1fr">
      <div class="field">
        <label for="pos-ticker">Activo</label>
        <select class="select" id="pos-ticker" name="ticker" required>
          <optgroup label="Acciones">${stocks.map(option).join("")}</optgroup>
          <optgroup label="ETFs">${etfs.map(option).join("")}</optgroup>
          <optgroup label="Cripto">${crypto.map(option).join("")}</optgroup>
        </select>
      </div>
      <div class="field">
        <label for="pos-shares">Participaciones</label>
        <input class="input" id="pos-shares" name="shares" type="number" min="0.0001" step="any" inputmode="decimal" placeholder="8" required>
      </div>
      <div class="field">
        <label for="pos-cost">Coste medio por unidad</label>
        <input class="input" id="pos-cost" name="cost" type="number" min="0" step="any" inputmode="decimal" placeholder="Precio actual">
      </div>
      <button class="btn btn--solid btn--wide" type="submit">${icon("plus")} Añadir a la cartera</button>
    </div>
    <p class="local-note">Se guarda en localStorage. Si borras los datos del navegador, la cartera desaparece. Descarga una copia JSON para conservarla o pasarla a otro dispositivo.</p>
    <p class="small muted" id="pos-price-hint" aria-live="polite" style="margin-top:10px"></p>
  </form>`;
}

function watchlistPanel(state) {
  const map = assetMap(state);
  const list = getWatchlist().map((ticker) => map.get(ticker)).filter(Boolean);
  if (!list.length) {
    return `<div class="panel panel--flat">
      <p class="eyebrow">Watchlist</p>
      <p class="small muted" style="margin-top:8px">Aún no sigues ningún activo. Pulsa la estrella en cualquier tabla o ficha para añadirlo aquí.</p>
      <a class="link-arrow" href="#/mercados" style="margin-top:12px">Explorar mercados ${icon("arrow")}</a>
    </div>`;
  }
  return `<div class="panel">
    <div style="display:flex;justify-content:space-between;align-items:baseline;gap:10px;border-bottom:1px solid var(--ink);padding-bottom:7px;margin-bottom:6px">
      <span class="asset-section__title">Watchlist</span>
      <span class="tiny muted">${list.length} ${list.length === 1 ? "activo" : "activos"}</span>
    </div>
    <div class="watchlist">${list.map((asset) => `<div class="watch-row watch-row--manage">
      <a href="#/activo/${encodeURIComponent(asset.ticker)}"><span class="watch-row__name">${escapeHtml(asset.ticker)}</span><br><span class="tiny muted">${escapeHtml(asset.name)}</span></a>
      <span class="watch-row__price">${price(asset.price, asset.currency)}</span>
      <span class="watch-row__change ${asset.changePct >= 0 ? "up" : "down"}">${pct(asset.changePct, 2, true)}</span>
      <button class="icon-btn" type="button" data-action="unwatch" data-ticker="${escapeHtml(asset.ticker)}" aria-label="Quitar ${escapeHtml(asset.ticker)} de la watchlist">${icon("close")}</button>
    </div>`).join("")}</div>
  </div>`;
}

function alertAssets(state) {
  const groups = ["stocks", "etfs", "indices", "crypto", "commodities", "currencies", "bonds"];
  const seen = new Set();
  const list = [];
  for (const key of groups) {
    for (const asset of state.bootstrap.market[key] || []) {
      const ticker = String(asset?.ticker || "").toUpperCase();
      if (!ticker || seen.has(ticker) || !Number.isFinite(Number(asset.price))) continue;
      seen.add(ticker);
      list.push(asset);
    }
  }
  return list.sort((a, b) => a.ticker.localeCompare(b.ticker));
}

function alertsPanel(state) {
  const map = assetMap(state);
  const alerts = getLocalAlerts();
  const active = alerts.filter((item) => item.active).length;
  const triggered = alerts.length - active;
  const options = alertAssets(state).map((asset) => `<option value="${escapeHtml(asset.ticker)}" data-price="${asset.price}" data-currency="${escapeHtml(asset.currency)}">${escapeHtml(asset.ticker)} · ${escapeHtml(asset.name)}</option>`).join("");
  const permission = "Notification" in window ? Notification.permission : "unsupported";
  const notify = permission === "default"
    ? `<button class="btn btn--small btn--ghost" type="button" data-action="notify-permission">Activar avisos del navegador</button>`
    : permission === "denied"
      ? `<span class="tiny muted">Avisos del navegador bloqueados. Reactívalos en los permisos del sitio.</span>`
      : permission === "granted"
        ? `<span class="tiny muted">Avisos del navegador activados.</span>`
        : "";

  return `<div class="panel" id="alerts-panel">
    <div class="alerts-head">
      <div>
        <p class="eyebrow">Alertas de precio</p>
        <h2 class="asset-section__title">Avisos guardados</h2>
      </div>
      <span class="tiny muted">${active} activas · ${triggered} activadas</span>
    </div>
    <p class="small muted" style="margin-top:8px">Se guardan en este navegador, sin cuenta. Se comprueban con cada actualización de precios, aunque estés en otra sección de Meridiano.</p>
    <form id="alert-form" class="alert-form" aria-label="Crear una alerta de precio">
      <div class="field">
        <label for="alert-ticker">Activo</label>
        <select class="select" id="alert-ticker" name="ticker" required>${options}</select>
      </div>
      <div class="field">
        <label for="alert-direction">Condición</label>
        <select class="select" id="alert-direction" name="direction">
          <option value="above">Por encima de</option>
          <option value="below">Por debajo de</option>
        </select>
      </div>
      <div class="field">
        <label for="alert-target">Precio objetivo</label>
        <input class="input" id="alert-target" name="target" type="number" min="0.0001" step="any" inputmode="decimal" placeholder="Precio actual" required>
      </div>
      <div class="field alert-form__note">
        <label for="alert-note">Nota (opcional)</label>
        <input class="input" id="alert-note" name="note" type="text" maxlength="120" placeholder="Por qué quieres que te avise">
      </div>
      <button class="btn btn--solid alert-form__submit" type="submit">${icon("plus")} Crear alerta</button>
    </form>
    <p class="small muted" id="alert-hint" aria-live="polite"></p>
    ${alerts.length ? `<ul class="alert-list">${alerts.map((item) => {
      const asset = map.get(item.ticker);
      const currency = asset?.currency || "USD";
      const condition = item.direction === "above" ? "por encima de" : "por debajo de";
      const status = item.active
        ? `<span class="tag tag--up">Activa</span>`
        : `<span class="tag tag--accent">Activada ${escapeHtml(dateShort(item.triggeredAt))} · ${price(item.triggeredPrice, currency)}</span>`;
      return `<li class="alert-item ${item.active ? "" : "is-triggered"}">
        <div class="alert-item__body">
          <a class="row-link" href="#/activo/${encodeURIComponent(item.ticker)}"><span class="ticker">${escapeHtml(item.ticker)}</span>${asset ? `<span class="name">${escapeHtml(asset.name)}</span>` : ""}</a>
          <span class="small">${condition} ${price(item.target, currency)}</span>
          ${item.note ? `<span class="tiny muted">${escapeHtml(item.note)}</span>` : ""}
        </div>
        <div class="alert-item__actions">
          ${status}
          ${item.active ? "" : `<button class="icon-btn" type="button" data-action="reset-alert" data-id="${escapeHtml(item.id)}" aria-label="Reactivar alerta de ${escapeHtml(item.ticker)}">${icon("retry")}</button>`}
          <button class="icon-btn" type="button" data-action="delete-alert" data-id="${escapeHtml(item.id)}" aria-label="Eliminar alerta de ${escapeHtml(item.ticker)}">${icon("trash")}</button>
        </div>
      </li>`;
    }).join("")}</ul>` : `<p class="small muted" style="margin-top:12px">Todavía no hay alertas. Elige un activo, una condición y un precio.</p>`}
    <div class="toolbar" style="margin-top:12px;flex-wrap:wrap">
      <button class="btn btn--small btn--ghost" type="button" data-action="check-alerts">Comprobar ahora</button>
      ${notify}
      <span class="tiny muted">Máximo 50 alertas · ${alerts.length} guardadas</span>
    </div>
  </div>`;
}

function backupPanel(rows, alerts) {
  const watched = getWatchlist().length;
  return `<div class="panel panel--flat" id="backup-panel">
    <p class="eyebrow">Tus datos</p>
    <p class="small muted" style="margin-top:8px">Todo vive en este navegador: ${watched} ${watched === 1 ? "activo seguido" : "activos seguidos"}, ${rows.length} ${rows.length === 1 ? "posición" : "posiciones"} y ${alerts.length} ${alerts.length === 1 ? "alerta" : "alertas"}. Descarga una copia antes de limpiar el navegador o para pasarla a otro dispositivo.</p>
    <div class="toolbar" style="margin-top:12px;flex-wrap:wrap">
      <button class="btn btn--small" type="button" data-action="export-data">Descargar copia JSON</button>
      <label class="btn btn--small btn--ghost" for="import-file">Restaurar copia<input id="import-file" type="file" accept="application/json,.json" hidden></label>
    </div>
    <p class="tiny muted" style="margin-top:8px">Restaurar reemplaza la cartera, la watchlist y las alertas actuales. Nada se envía a ningún servidor.</p>
  </div>`;
}

export async function portfolioView(state) {
  const rows = computeRows(state);
  const totalValue = rows.reduce((sum, row) => sum + row.value, 0);
  const live = isLiveData(state);
  const provider = sourceLabel(state);
  const alerts = getLocalAlerts();

  // La analítica necesita los cierres históricos, que no viajan en el
  // bootstrap: se piden solo para las posiciones y el índice de referencia.
  const enrichedRows = await hydrateRows(rows);
  const benchmarkAsset = rows.length ? await loadBenchmark(state) : null;
  const series = buildPortfolioSeries(enrichedRows, { years: 5 });
  const benchmark = series && benchmarkAsset ? buildAssetSeries(benchmarkAsset, series.dates) : null;
  const risk = series ? riskMetrics(series, benchmark, { riskFree: riskFreeRate(state) }) : null;
  const correlation = series ? correlationMatrix(enrichedRows, series.dates) : null;
  const rebalance = rebalanceRows(enrichedRows, totalValue);

  const html = `
  <div class="wrap">
    <header class="page-head">
      <div class="page-head__row">
        <div>
          <p class="kicker">Mesa de seguimiento</p>
          <h1>Cartera</h1>
          <p class="page-head__deck">Una cartera de práctica para medir el P&L, los pesos y la concentración. Los precios ${live ? `llegan de ${provider} y pueden llegar con retraso` : "son simulados"}; la disciplina de mirar el conjunto, no solo el activo de moda, no.</p>
        </div>
        <div class="chips">
          <span class="tag">Cartera local</span>
          <span class="tag">Alertas locales sin cuenta</span>
          <span class="tag">${live ? `Datos de mercado · ${escapeHtml(provider)}` : "Datos simulados"}</span>
        </div>
      </div>
    </header>

    ${summaryHtml(rows)}

    <div class="portfolio-layout">
      <div class="stack">
        ${positionsTable(rows, totalValue, live)}
        ${allocationPanel(rows, totalValue)}
        ${backupPanel(rows, alerts)}
      </div>
      <div class="stack">
        ${formPanel(state)}
        ${alertsPanel(state)}
        ${watchlistPanel(state)}
      </div>
    </div>

    ${analyticsSection(enrichedRows, series, benchmark, benchmarkAsset, risk, correlation, rebalance)}

    <section class="section" style="margin-top:12px">
      <div class="panel panel--flat">
        <p class="eyebrow">Letra pequeña de la cartera</p>
        <p class="small muted" style="margin-top:8px">El valor se calcula con el último precio ${live ? "de mercado disponible en la ficha" : "simulado de la ficha"}. El coste medio se actualiza al añadir más participaciones del mismo activo. No hay comisiones, impuestos, dividendos ni cambios de divisa: es un laboratorio, no un registro fiscal.</p>
        <p class="small muted" style="margin-top:8px">Una cartera concentrada puede subir mucho y caer mucho. Antes de añadir una posición, pregúntate qué parte de tu patrimonio representa y qué pasaría si el activo cae un 50 %.</p>
      </div>
    </section>
  </div>`;

  function mount(root) {
    const form = root.querySelector("#position-form");
    const ticker = root.querySelector("#pos-ticker");
    const cost = root.querySelector("#pos-cost");
    const hint = root.querySelector("#pos-price-hint");
    function updateHint() {
      const option = ticker?.selectedOptions?.[0];
      if (!option || !hint) return;
      const value = Number(option.dataset.price);
      const currency = option.dataset.currency || "USD";
      hint.textContent = `Precio ${live ? "de mercado" : "simulado"} actual: ${price(value, currency)}. Si dejas el coste vacío, se usará este precio.`;
    }
    ticker?.addEventListener("change", () => {
      updateHint();
      if (cost && !cost.value) cost.placeholder = "Precio actual";
    });
    updateHint();

    form?.addEventListener("submit", (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const symbol = String(data.get("ticker") || "");
      const shares = Number(data.get("shares"));
      const rawCost = String(data.get("cost") || "").trim();
      const option = ticker?.selectedOptions?.[0];
      const fallback = Number(option?.dataset.price);
      const unitCost = rawCost ? Number(rawCost.replace(",", ".")) : fallback;
      if (!symbol || !Number.isFinite(shares) || shares <= 0 || !Number.isFinite(unitCost) || unitCost < 0) {
        hint.textContent = "Revisa las participaciones y el coste: deben ser números positivos.";
        return;
      }
      addPosition({ ticker: symbol, shares, cost: unitCost });
      window.location.hash = "#/cartera";
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    });

    root.querySelector("[data-action='example-portfolio']")?.addEventListener("click", () => {
      for (const item of examplePositions(state)) addPosition(item);
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    });

    const alertForm = root.querySelector("#alert-form");
    const alertTicker = root.querySelector("#alert-ticker");
    const alertTarget = root.querySelector("#alert-target");
    const alertHint = root.querySelector("#alert-hint");
    function updateAlertHint() {
      const option = alertTicker?.selectedOptions?.[0];
      if (!option || !alertHint) return;
      const value = Number(option.dataset.price);
      const currency = option.dataset.currency || "USD";
      alertHint.textContent = `Precio actual: ${price(value, currency)}. La alerta se activará cuando el precio cruce tu objetivo.`;
    }
    alertTicker?.addEventListener("change", updateAlertHint);
    updateAlertHint();

    alertForm?.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(alertForm);
      const target = Number(String(data.get("target") || "").replace(",", "."));
      if (!Number.isFinite(target) || target <= 0) {
        alertHint.textContent = "Escribe un precio objetivo mayor que cero.";
        return;
      }
      const submit = alertForm.querySelector("button[type='submit']");
      submit.disabled = true;
      try {
        const ticker = String(data.get("ticker") || "");
        const direction = String(data.get("direction") || "above");
        addLocalAlert({ ticker, direction, target, note: String(data.get("note") || "") });
        const option = alertTicker?.selectedOptions?.[0];
        const current = Number(option?.dataset.price);
        const already = Number.isFinite(current) && (direction === "above" ? current >= target : current <= target);
        toast(already ? "Alerta creada; el precio ya cumple la condición y se activará al refrescar" : "Alerta creada");
        window.dispatchEvent(new HashChangeEvent("hashchange"));
      } catch (error) {
        alertHint.textContent = error.message;
        submit.disabled = false;
      }
    });

    root.querySelector("#import-file")?.addEventListener("change", async (event) => {
      const input = event.target;
      const file = input.files?.[0];
      if (!file) return;
      if (!window.confirm("Restaurar esta copia reemplazará tu cartera, watchlist y alertas actuales. ¿Continuar?")) {
        input.value = "";
        return;
      }
      try {
        const payload = JSON.parse(await file.text());
        const counts = importData(payload);
        toast(`Copia restaurada: ${counts.portfolio} posiciones, ${counts.watchlist} seguidos, ${counts.alerts} alertas`);
        window.dispatchEvent(new HashChangeEvent("hashchange"));
      } catch (error) {
        toast(error.message || "No se pudo leer la copia");
        input.value = "";
      }
    });

    // El simulador recalcula en el sitio: no recarga ni vuelve a pedir datos.
    const dcaForm = root.querySelector("#dca-form");
    const dcaResult = root.querySelector("#dca-result");
    dcaForm?.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!series || !dcaResult) return;
      const data = new FormData(dcaForm);
      const monthly = Number(String(data.get("monthly") || "").replace(",", "."));
      const years = Number(data.get("years")) || 5;
      if (!Number.isFinite(monthly) || monthly < 10) {
        dcaResult.innerHTML = `<p class="small muted">La aportación mensual debe ser de al menos 10 USD.</p>`;
        return;
      }
      const result = dcaSimulation(series, { monthly, years });
      dcaResult.innerHTML = result
        ? dcaResultHtml(result)
        : `<p class="small muted">No hay histórico suficiente para ese horizonte. Prueba con menos años.</p>`;
    });
  }

  return { html, mount };
}
