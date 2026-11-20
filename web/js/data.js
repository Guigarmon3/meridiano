/* Capa de datos: API FastAPI en desarrollo, JSON estático en producción.
   En modo estático intenta primero el snapshot real (data/live/) y degrada al
   export educativo (data/) si no existe. */

const assetCache = new Map();
let mode = null;
let staticLive = null;

function withTimeout(ms = 1600) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), ms);
  return { signal: controller.signal, done: () => window.clearTimeout(timer) };
}

async function getJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { Accept: "application/json" },
    ...options,
  });
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return response.json();
}

function deployConfig() {
  return window.MERIDIAN_CONFIG || {};
}

async function getFirst(urls) {
  let lastError = null;
  for (const url of urls) {
    try {
      return await getJson(url);
    } catch (error) {
      lastError = error;
    }
  }
  throw lastError || new Error("No hay datos disponibles");
}

export async function detectMode() {
  if (mode) return mode;
  // En el despliegue publicado no existe la API completa de FastAPI: el
  // snapshot estático manda y, si hay endpoint de cotizaciones, se usa aparte.
  if (deployConfig().static) {
    mode = "static";
    return mode;
  }
  const timeout = withTimeout(1400);
  try {
    const health = await getJson("api/health", { signal: timeout.signal });
    mode = health?.status === "ok" ? "api" : "static";
  } catch (error) {
    mode = "static";
  } finally {
    timeout.done();
  }
  return mode;
}

export function dataMode() {
  return mode || "static";
}

/* Hay cotizaciones que se pueden refrescar aunque el resto de datos venga de
   un snapshot: la API local completa o un endpoint ligero en el Worker. */
export function quotesEnabled() {
  return dataMode() === "api" || Boolean(deployConfig().quotesUrl);
}

async function staticLiveAvailable() {
  if (staticLive !== null) return staticLive;
  try {
    const manifest = await getJson("data/live/manifest.json");
    staticLive = Number(manifest?.count) > 0;
  } catch (error) {
    staticLive = false;
  }
  return staticLive;
}

function coreUrl(name) {
  return mode === "api" ? `api/${name}` : `data/${name}.json`;
}

export async function loadCore() {
  await detectMode();
  let bootstrap;
  let news;
  let calendarUrls = [coreUrl("calendar")];
  if (mode === "api") {
    [bootstrap, news] = await Promise.all([
      getJson("api/bootstrap"),
      getJson("api/news"),
    ]);
    calendarUrls = ["api/calendar"];
  } else {
    const live = await staticLiveAvailable();
    [bootstrap, news] = await Promise.all([
      getJson(live ? "data/live/bootstrap.json" : "data/bootstrap.json"),
      live
        ? getFirst(["data/live/news.json", "data/news.json"])
        : getJson("data/news.json"),
    ]);
    if (live) calendarUrls = ["data/live/calendar.json", "data/calendar.json"];
  }
  const [glossary, calendar, guides, proMap] = await Promise.all([
    getJson(coreUrl("glossary")),
    getFirst(calendarUrls),
    getJson(coreUrl("guides")),
    getJson(coreUrl("pro-map")),
  ]);
  return { bootstrap, glossary, news, calendar, guides, proMap };
}

export async function loadAsset(ticker) {
  const key = String(ticker || "").toUpperCase();
  if (assetCache.has(key)) return assetCache.get(key);
  await detectMode();
  let payload;
  if (mode === "api") {
    payload = await getJson(`api/assets/${encodeURIComponent(key)}`);
  } else {
    const live = await staticLiveAvailable();
    const fallback = `data/assets/${encodeURIComponent(key)}.json`;
    payload = live
      ? await getFirst([`data/live/assets/${encodeURIComponent(key)}.json`, fallback])
      : await getJson(fallback);
  }
  assetCache.set(key, payload);
  return payload;
}

export async function loadSources() {
  await detectMode();
  if (mode === "api") {
    try {
      return await getJson("api/sources");
    } catch (error) {
      /* la API puede estar en modo demo sin manifiesto */
    }
  }
  if (await staticLiveAvailable()) {
    try {
      return await getJson("data/live/manifest.json");
    } catch (error) {
      /* sin manifiesto estático */
    }
  }
  return null;
}

export async function loadQuotes(tickers) {
  await detectMode();
  if (!quotesEnabled()) return null;
  const unique = [...new Set(
    (tickers || [])
      .map((ticker) => String(ticker || "").toUpperCase().trim())
      .filter(Boolean),
  )].slice(0, 30);
  if (!unique.length) return null;
  const endpoint = deployConfig().quotesUrl || "api/quotes";
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 9000);
  try {
    const response = await fetch(
      `${endpoint}?tickers=${encodeURIComponent(unique.join(","))}`,
      {
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal: controller.signal,
      },
    );
    if (!response.ok) {
      let detail = "";
      try {
        const body = await response.json();
        detail = body?.error || body?.message || body?.detail || "";
      } catch (error) {
        /* respuesta sin JSON */
      }
      const failure = new Error(detail || `${response.status} quotes`);
      failure.status = response.status;
      throw failure;
    }
    return await response.json();
  } finally {
    window.clearTimeout(timer);
  }
}

export async function loadOptions(ticker, expiry) {
  await detectMode();
  if (mode !== "api") {
    throw new Error("La cadena de opciones se descarga bajo demanda y necesita el servidor local de Meridiano.");
  }
  const query = expiry ? `?expiry=${encodeURIComponent(expiry)}` : "";
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 25000);
  try {
    const response = await fetch(
      `api/assets/${encodeURIComponent(ticker)}/options${query}`,
      { headers: { Accept: "application/json" }, signal: controller.signal },
    );
    if (!response.ok) {
      let detail = "";
      try {
        const payload = await response.json();
        detail = payload?.detail || payload?.error || "";
      } catch (error) {
        /* respuesta sin JSON */
      }
      throw new Error(detail || "No hemos podido descargar la cadena de opciones.");
    }
    return await response.json();
  } finally {
    window.clearTimeout(timer);
  }
}

export function getCachedAsset(ticker) {
  return assetCache.get(String(ticker || "").toUpperCase()) || null;
}

export function clearAssetCache() {
  assetCache.clear();
}
