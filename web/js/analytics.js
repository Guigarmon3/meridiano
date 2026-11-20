/* Analítica de cartera con los cierres históricos del snapshot.
   Funciones puras: no tocan el DOM ni hacen red. Las métricas son
   estimaciones educativas, no una auditoría ni una predicción. */

const TRADING_DAYS = 252;
const DAY_MS = 86_400_000;

function toTime(date) {
  return Date.parse(`${date}T00:00:00Z`);
}

function mean(values) {
  if (!values.length) return null;
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

function std(values) {
  if (values.length < 2) return null;
  const average = mean(values);
  const variance = values.reduce((sum, value) => sum + (value - average) ** 2, 0) / (values.length - 1);
  return Math.sqrt(variance);
}

function covariance(left, right) {
  if (left.length !== right.length || left.length < 2) return null;
  const leftMean = mean(left);
  const rightMean = mean(right);
  const sum = left.reduce((total, value, index) => total + (value - leftMean) * (right[index] - rightMean), 0);
  return sum / (left.length - 1);
}

export function pearson(left, right) {
  if (left.length !== right.length || left.length < 2) return null;
  const leftStd = std(left);
  const rightStd = std(right);
  if (!leftStd || !rightStd) return null;
  const cov = covariance(left, right);
  return cov === null ? null : cov / (leftStd * rightStd);
}

function historyMap(asset) {
  const map = new Map();
  for (const point of asset?.history || []) {
    const close = Number(point?.c);
    if (typeof point?.d === "string" && Number.isFinite(close) && close > 0) {
      map.set(point.d, close);
    }
  }
  return map;
}

function maxDrawdown(values) {
  if (!values.length) return null;
  let peak = values[0];
  let worst = 0;
  for (const value of values) {
    if (value > peak) peak = value;
    if (peak > 0) worst = Math.min(worst, value / peak - 1);
  }
  return worst;
}

function yearsBetween(start, end) {
  const days = (toTime(end) - toTime(start)) / DAY_MS;
  return days > 0 ? days / 365.25 : null;
}

/* Construye un índice de cartera con pesos constantes. Los pesos salen del
   valor actual de cada posición; los cierres se alinean por fecha y se
   arrastra el último precio disponible cuando un mercado está cerrado. */
export function buildPortfolioSeries(rows, { years = 5 } = {}) {
  const usable = (rows || []).filter((row) => row?.asset?.history?.length && Number(row.value) > 0);
  if (!usable.length) return null;

  const maps = usable.map((row) => historyMap(row.asset));
  const lastTimes = maps.map((map) => {
    const dates = [...map.keys()];
    return dates.length ? toTime(dates[dates.length - 1]) : null;
  }).filter((time) => Number.isFinite(time));
  if (!lastTimes.length) return null;

  const endTime = Math.max(...lastTimes);
  const cutoff = endTime - years * 365.25 * DAY_MS;
  const firstTimes = maps.map((map) => {
    const dates = [...map.keys()].filter((date) => toTime(date) >= cutoff);
    return dates.length ? toTime(dates[0]) : null;
  });
  if (firstTimes.some((time) => time === null)) return null;
  const startTime = Math.max(...firstTimes);

  const dateSet = new Set();
  for (const map of maps) {
    for (const date of map.keys()) {
      if (toTime(date) >= startTime && toTime(date) <= endTime) dateSet.add(date);
    }
  }
  const dates = [...dateSet].sort();
  if (dates.length < 30) return null;

  const totalValue = usable.reduce((sum, row) => sum + Number(row.value), 0);
  const weights = usable.map((row) => Number(row.value) / totalValue);
  // Último cierre anterior o igual al inicio: nunca se usa un precio futuro
  // para fijar el nivel base de una serie.
  const firstDate = dates[0];
  const lastCloses = maps.map((map) => {
    let close = null;
    for (const date of [...map.keys()].sort()) {
      if (date > firstDate) break;
      close = map.get(date);
    }
    return close;
  });
  if (lastCloses.some((close) => close === null)) return null;

  let previous = [...lastCloses];
  const values = [100];
  const returns = [null];
  for (let index = 0; index < dates.length; index += 1) {
    const date = dates[index];
    const closes = maps.map((map, assetIndex) => {
      if (map.has(date)) lastCloses[assetIndex] = map.get(date);
      return lastCloses[assetIndex];
    });
    if (index === 0) {
      previous = [...closes];
      continue;
    }
    let portfolioReturn = 0;
    for (let assetIndex = 0; assetIndex < usable.length; assetIndex += 1) {
      const assetReturn = closes[assetIndex] / previous[assetIndex] - 1;
      portfolioReturn += weights[assetIndex] * assetReturn;
    }
    values.push(values[values.length - 1] * (1 + portfolioReturn));
    returns.push(portfolioReturn);
    previous = [...closes];
  }

  return {
    dates,
    values,
    returns,
    weights,
    tickers: usable.map((row) => row.ticker),
    observations: dates.length,
    start: dates[0],
    end: dates[dates.length - 1],
    years,
  };
}

/* Alinea el histórico de un activo con las fechas de la cartera. */
export function buildAssetSeries(asset, dates) {
  const map = historyMap(asset);
  if (!map.size || !dates?.length) return null;
  let last = null;
  const values = [];
  for (const date of dates) {
    if (map.has(date)) last = map.get(date);
    if (last === null) return null;
    values.push(last);
  }
  const base = values[0];
  if (!base) return null;
  const normalized = values.map((value) => (value / base) * 100);
  const returns = [null];
  for (let index = 1; index < values.length; index += 1) {
    returns.push(values[index] / values[index - 1] - 1);
  }
  return { dates, values: normalized, returns };
}

export function riskMetrics(series, benchmark = null, { riskFree = 0.04 } = {}) {
  if (!series?.values?.length || series.values.length < 31) return null;
  const daily = series.returns.filter((value) => Number.isFinite(value));
  if (daily.length < 30) return null;
  const average = mean(daily);
  const deviation = std(daily);
  const annualVolatility = deviation === null ? null : deviation * Math.sqrt(TRADING_DAYS);
  const annualReturn = series.values[0] > 0
    ? (series.values[series.values.length - 1] / series.values[0]) ** (365.25 / Math.max(1, (toTime(series.end) - toTime(series.start)) / DAY_MS)) - 1
    : null;
  const sharpe = annualVolatility ? ((average * TRADING_DAYS) - riskFree) / annualVolatility : null;
  const downside = daily.map((value) => Math.min(0, value));
  const downsideDeviation = Math.sqrt(mean(downside.map((value) => value ** 2)) || 0);
  const sortino = downsideDeviation ? ((average * TRADING_DAYS) - riskFree) / (downsideDeviation * Math.sqrt(TRADING_DAYS)) : null;

  let beta = null;
  let correlation = null;
  if (benchmark?.returns?.length === series.returns.length) {
    const pairs = [];
    for (let index = 0; index < series.returns.length; index += 1) {
      const portfolioReturn = series.returns[index];
      const benchmarkReturn = benchmark.returns[index];
      if (Number.isFinite(portfolioReturn) && Number.isFinite(benchmarkReturn)) {
        pairs.push([portfolioReturn, benchmarkReturn]);
      }
    }
    if (pairs.length >= 30) {
      const portfolioReturns = pairs.map((pair) => pair[0]);
      const benchmarkReturns = pairs.map((pair) => pair[1]);
      const benchmarkVariance = std(benchmarkReturns) ** 2;
      const cov = covariance(portfolioReturns, benchmarkReturns);
      beta = benchmarkVariance ? cov / benchmarkVariance : null;
      correlation = pearson(portfolioReturns, benchmarkReturns);
    }
  }

  return {
    annualReturn,
    annualVolatility,
    sharpe,
    sortino,
    maxDrawdown: maxDrawdown(series.values),
    beta,
    correlation,
    positiveDays: daily.filter((value) => value > 0).length / daily.length,
    bestDay: Math.max(...daily),
    worstDay: Math.min(...daily),
    observations: daily.length,
    start: series.start,
    end: series.end,
    riskFree,
  };
}

/* Correlación de los cierres diarios de las mayores posiciones. */
export function correlationMatrix(rows, dates, { max = 6 } = {}) {
  const selected = [...(rows || [])]
    .filter((row) => row?.asset?.history?.length)
    .sort((left, right) => Number(right.value) - Number(left.value))
    .slice(0, max);
  if (selected.length < 2 || !dates?.length) return null;

  const series = selected.map((row) => buildAssetSeries(row.asset, dates));
  if (series.some((item) => !item)) return null;
  const matrix = series.map((left, leftIndex) => series.map((right, rightIndex) => {
    if (leftIndex === rightIndex) return 1;
    const pairs = [];
    for (let index = 0; index < dates.length; index += 1) {
      if (Number.isFinite(left.returns[index]) && Number.isFinite(right.returns[index])) {
        pairs.push([left.returns[index], right.returns[index]]);
      }
    }
    return pearson(pairs.map((pair) => pair[0]), pairs.map((pair) => pair[1]));
  }));

  return {
    tickers: selected.map((row) => row.ticker),
    matrix,
    omitted: Math.max(0, (rows || []).length - selected.length),
  };
}

function monthOffset(date, startDate) {
  const current = new Date(`${date}T00:00:00Z`);
  const start = new Date(`${startDate}T00:00:00Z`);
  return (current.getUTCFullYear() - start.getUTCFullYear()) * 12 + (current.getUTCMonth() - start.getUTCMonth());
}

function solveIrr(flows) {
  const npv = (rate) => flows.reduce((sum, flow) => sum + flow.amount / (1 + rate) ** flow.month, 0);
  let low = -0.9999;
  let high = 1;
  let lowValue = npv(low);
  const highValue = npv(high);
  if (!Number.isFinite(lowValue) || !Number.isFinite(highValue) || lowValue * highValue > 0) return null;
  for (let iteration = 0; iteration < 120; iteration += 1) {
    const mid = (low + high) / 2;
    const value = npv(mid);
    if (Math.abs(value) < 1e-8) return mid;
    if (lowValue * value <= 0) {
      high = mid;
    } else {
      low = mid;
      lowValue = value;
    }
  }
  return (low + high) / 2;
}

/* Aportación mensual histórica con los pesos actuales. */
export function dcaSimulation(series, { monthly = 200, years = 5 } = {}) {
  if (!series?.dates?.length || series.dates.length < 30 || !(monthly > 0)) return null;
  const endTime = toTime(series.end);
  const cutoff = endTime - years * 365.25 * DAY_MS;
  const points = series.dates
    .map((date, index) => ({ date, value: series.values[index], time: toTime(date) }))
    .filter((point) => point.time >= cutoff && Number.isFinite(point.value) && point.value > 0);
  if (points.length < 2) return null;

  const contributions = [];
  let currentMonth = "";
  for (const point of points) {
    const month = point.date.slice(0, 7);
    if (month !== currentMonth) {
      currentMonth = month;
      contributions.push(point);
    }
  }
  if (!contributions.length) return null;

  const units = contributions.reduce((sum, point) => sum + monthly / point.value, 0);
  const finalValue = units * points[points.length - 1].value;
  const invested = monthly * contributions.length;
  const start = contributions[0].date;
  const end = points[points.length - 1].date;
  const flows = contributions.map((point) => ({
    month: monthOffset(point.date, start),
    amount: -monthly,
  }));
  flows.push({ month: monthOffset(end, start), amount: finalValue });
  const monthlyRate = solveIrr(flows);
  const annualIrr = monthlyRate === null ? null : (1 + monthlyRate) ** 12 - 1;
  const elapsed = yearsBetween(start, end);

  return {
    monthly,
    invested,
    finalValue,
    gain: finalValue - invested,
    totalReturn: invested ? finalValue / invested - 1 : null,
    annualIrr,
    cagr: elapsed && invested ? (finalValue / invested) ** (1 / elapsed) - 1 : null,
    contributions: contributions.length,
    start,
    end,
    years: elapsed,
  };
}

export function rebalanceRows(rows, totalValue) {
  if (!rows?.length || rows.length < 2 || !(totalValue > 0)) return null;
  const targetWeight = 1 / rows.length;
  const targetValue = totalValue * targetWeight;
  return rows.map((row) => ({
    ticker: row.ticker,
    name: row.asset?.name || row.ticker,
    value: row.value,
    weight: row.value / totalValue,
    targetWeight,
    targetValue,
    delta: targetValue - row.value,
    action: targetValue > row.value ? "Comprar" : targetValue < row.value ? "Vender" : "Mantener",
  }));
}
