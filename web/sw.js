/* Service worker de Meridiano.

   Objetivo: que la app se pueda instalar y que el shell siga abriendo si el
   servidor local no está. Estrategia red primero: cuando hay red siempre se
   sirve la versión fresca; la caché solo entra como respaldo.

   Nunca se cachean /api/: las cotizaciones, la sesión y las alertas del
   servidor no deben reutilizarse a ciegas. */

const VERSION = "meridiano-2026-11-13-live9";
const SHELL = [
  "./",
  "index.html",
  "styles.css",
  "manifest.webmanifest",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "icons/icon-maskable-512.png",
  "icons/apple-touch-icon.png",
  "fonts/inter-latin.woff2",
  "fonts/instrument-serif-latin.woff2",
  "fonts/instrument-serif-italic-latin.woff2",
  "js/app.js",
  "js/analytics.js",
  "js/charts.js",
  "js/crypto.js",
  "js/data.js",
  "js/format.js",
  "js/realtime.js",
  "js/store.js",
  "js/ui.js",
  "js/views/asset.js",
  "js/views/briefing.js",
  "js/views/calendar.js",
  "js/views/compare.js",
  "js/views/home.js",
  "js/views/learn.js",
  "js/views/markets.js",
  "js/views/portfolio.js",
  "js/views/screener.js",
];

const DATA = [
  "data/live/manifest.json",
  "data/live/bootstrap.json",
  "data/live/news.json",
  "data/live/calendar.json",
  "data/glossary.json",
  "data/guides.json",
  "data/pro-map.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    await cache.addAll(SHELL);
    await Promise.allSettled(DATA.map((url) => cache.add(url)));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key.startsWith("meridiano-") && key !== VERSION).map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

async function networkFirst(request) {
  const cache = await caches.open(VERSION);
  try {
    const fresh = await fetch(request);
    if (fresh && fresh.ok) {
      cache.put(request, fresh.clone()).catch(() => {});
    }
    return fresh;
  } catch (error) {
    const cached = await cache.match(request, { ignoreSearch: true });
    if (cached) return cached;
    if (request.mode === "navigate") {
      const shell = await cache.match("index.html");
      if (shell) return shell;
    }
    return new Response("Sin conexión. Abre Meridiano con el servidor local encendido.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8" },
    });
  }
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  // Nunca se cachean cotizaciones ni sesión, tampoco bajo /investing/api/.
  if (url.pathname.includes("/api/")) return;
  event.respondWith(networkFirst(request));
});
