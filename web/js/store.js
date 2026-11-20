/* Persistencia local: watchlist, cartera y alertas. Nada sale del navegador. */

const WATCH_KEY = "meridiano:watchlist";
const PORTFOLIO_KEY = "meridiano:portfolio";
const ALERTS_KEY = "meridiano:local-alerts";
const ALERTS_MAX = 50;

function read(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return parsed ?? fallback;
  } catch (error) {
    return fallback;
  }
}

function write(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch (error) {
    return false;
  }
}

export function getWatchlist() {
  const list = read(WATCH_KEY, []);
  return Array.isArray(list) ? list.filter((item) => typeof item === "string") : [];
}

export function isWatched(ticker) {
  return getWatchlist().includes(String(ticker || "").toUpperCase());
}

export function toggleWatch(ticker) {
  const key = String(ticker || "").toUpperCase();
  const list = getWatchlist();
  const index = list.indexOf(key);
  if (index >= 0) {
    list.splice(index, 1);
    write(WATCH_KEY, list);
    return false;
  }
  list.unshift(key);
  write(WATCH_KEY, list);
  return true;
}

export function removeWatch(ticker) {
  const key = String(ticker || "").toUpperCase();
  const list = getWatchlist().filter((item) => item !== key);
  write(WATCH_KEY, list);
}

export function getPortfolio() {
  const list = read(PORTFOLIO_KEY, []);
  if (!Array.isArray(list)) return [];
  return list
    .filter((item) => item && typeof item.ticker === "string" && Number.isFinite(Number(item.shares)) && Number(item.shares) > 0)
    .map((item) => ({
      ticker: item.ticker.toUpperCase(),
      shares: Number(item.shares),
      cost: Number.isFinite(Number(item.cost)) ? Number(item.cost) : 0,
    }));
}

export function savePortfolio(items) {
  write(PORTFOLIO_KEY, items);
}

export function addPosition(position) {
  const list = getPortfolio();
  const key = position.ticker.toUpperCase();
  const existing = list.find((item) => item.ticker === key);
  if (existing) {
    const totalShares = existing.shares + position.shares;
    existing.cost = totalShares ? ((existing.shares * existing.cost) + (position.shares * position.cost)) / totalShares : position.cost;
    existing.shares = totalShares;
  } else {
    list.push({ ticker: key, shares: position.shares, cost: position.cost });
  }
  savePortfolio(list);
}

export function removePosition(index) {
  const list = getPortfolio();
  list.splice(index, 1);
  savePortfolio(list);
}

export function clearPortfolio() {
  savePortfolio([]);
}

/* --------------------------------------------------------------------------
   Alertas locales
   -------------------------------------------------------------------------- */

function normalizeAlert(item) {
  if (!item || typeof item.ticker !== "string") return null;
  const target = Number(item.target);
  if (!Number.isFinite(target) || target <= 0) return null;
  const direction = item.direction === "below" ? "below" : "above";
  return {
    id: String(item.id || `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`),
    ticker: item.ticker.toUpperCase().slice(0, 15),
    direction,
    target,
    note: typeof item.note === "string" ? item.note.slice(0, 120) : "",
    createdAt: typeof item.createdAt === "string" ? item.createdAt : new Date().toISOString(),
    active: item.active !== false,
    triggeredAt: typeof item.triggeredAt === "string" ? item.triggeredAt : null,
    triggeredPrice: Number.isFinite(Number(item.triggeredPrice)) ? Number(item.triggeredPrice) : null,
  };
}

export function getLocalAlerts() {
  const list = read(ALERTS_KEY, []);
  if (!Array.isArray(list)) return [];
  return list.map(normalizeAlert).filter(Boolean).slice(0, ALERTS_MAX);
}

function saveAlerts(list) {
  write(ALERTS_KEY, list.map(normalizeAlert).filter(Boolean).slice(0, ALERTS_MAX));
}

export function addLocalAlert({ ticker, direction, target, note = "" }) {
  const alert = normalizeAlert({
    ticker,
    direction,
    target,
    note,
    id: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
    createdAt: new Date().toISOString(),
    active: true,
  });
  if (!alert) throw new Error("La alerta necesita un activo y un precio mayor que cero.");
  const list = getLocalAlerts();
  if (list.length >= ALERTS_MAX) throw new Error(`Ya tienes ${ALERTS_MAX} alertas. Elimina alguna antes de crear otra.`);
  list.unshift(alert);
  saveAlerts(list);
  return alert;
}

export function removeLocalAlert(id) {
  saveAlerts(getLocalAlerts().filter((alert) => alert.id !== String(id)));
}

export function resetLocalAlert(id) {
  const list = getLocalAlerts();
  const alert = list.find((item) => item.id === String(id));
  if (!alert) return null;
  alert.active = true;
  alert.triggeredAt = null;
  alert.triggeredPrice = null;
  saveAlerts(list);
  return alert;
}

export function activeAlertTickers() {
  return [...new Set(getLocalAlerts().filter((alert) => alert.active).map((alert) => alert.ticker))];
}

/* Comprueba las alertas con el último precio disponible y las marca como
   activadas. Devuelve solo las que acaban de cruzar su objetivo para que la
   interfaz pueda avisar una única vez. */
let lastCheckAt = 0;
export function checkLocalAlerts(quotes, { force = false } = {}) {
  if (!quotes || typeof quotes !== "object") return [];
  // Con el WebSocket de cripto llegan varios ticks por segundo; no hace falta
  // leer localStorage en cada uno.
  const now = Date.now();
  if (!force && now - lastCheckAt < 800) return [];
  lastCheckAt = now;
  const list = getLocalAlerts();
  if (!list.some((alert) => alert.active)) return [];
  const triggered = [];
  let changed = false;
  for (const alert of list) {
    if (!alert.active) continue;
    const quote = quotes[alert.ticker];
    const price = Number(quote?.price);
    if (!Number.isFinite(price)) continue;
    const hit = alert.direction === "below" ? price <= alert.target : price >= alert.target;
    if (!hit) continue;
    alert.active = false;
    alert.triggeredAt = new Date().toISOString();
    alert.triggeredPrice = price;
    triggered.push(alert);
    changed = true;
  }
  if (changed) saveAlerts(list);
  if (triggered.length) {
    try {
      window.dispatchEvent(new CustomEvent("meridiano:alerts", { detail: { triggered } }));
    } catch (error) {
      /* sin CustomEvent no hay aviso emergente */
    }
  }
  return triggered;
}

/* --------------------------------------------------------------------------
   Copia de seguridad
   -------------------------------------------------------------------------- */

export function exportData() {
  return {
    app: "meridiano",
    version: 1,
    exportedAt: new Date().toISOString(),
    watchlist: getWatchlist(),
    portfolio: getPortfolio(),
    alerts: getLocalAlerts(),
  };
}

export function importData(payload) {
  if (!payload || payload.app !== "meridiano") {
    throw new Error("El archivo no es una copia de Meridiano.");
  }
  const watchlist = Array.isArray(payload.watchlist)
    ? [...new Set(payload.watchlist.filter((item) => typeof item === "string" && item).map((item) => item.toUpperCase()))]
    : [];
  const portfolio = Array.isArray(payload.portfolio)
    ? payload.portfolio
      .filter((item) => item && typeof item.ticker === "string" && Number.isFinite(Number(item.shares)) && Number(item.shares) > 0)
      .map((item) => ({
        ticker: item.ticker.toUpperCase(),
        shares: Number(item.shares),
        cost: Number.isFinite(Number(item.cost)) ? Number(item.cost) : 0,
      }))
    : [];
  const alerts = Array.isArray(payload.alerts) ? payload.alerts.map(normalizeAlert).filter(Boolean) : [];
  write(WATCH_KEY, watchlist);
  write(PORTFOLIO_KEY, portfolio);
  saveAlerts(alerts);
  return { watchlist: watchlist.length, portfolio: portfolio.length, alerts: alerts.length };
}
