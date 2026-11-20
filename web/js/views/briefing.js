/* Detalle de un briefing editorial o de un titular real de Yahoo Finance. */

import { escapeHtml, dateLong, timeAgo } from "../format.js";
import { icon, emptyState } from "../ui.js";

export function briefingView(state, id) {
  const items = state.news || [];
  const item = items.find((entry) => entry.id === id);
  if (!item) {
    return {
      html: `<div class="wrap">${emptyState("Briefing no encontrado", "El enlace puede estar mal escrito. Vuelve a la portada para ver los briefings disponibles.", `<a class="btn" href="#/">Volver al inicio</a>`, 1)}</div>`,
    };
  }
  const related = items.filter((entry) => entry.id !== item.id).slice(0, 3);
  const live = Boolean(item.isLive);
  const known = new Set(
    Object.values(state.bootstrap?.market || {})
      .flat()
      .map((asset) => asset.ticker),
  );

  const html = `
  <div class="wrap">
    <nav class="breadcrumb" aria-label="Migas de pan">
      <a href="#/">Inicio</a><span>/</span><a href="#/aprender">Aprender</a><span>/</span><span aria-current="page">Briefing</span>
    </nav>
    <article class="guide-body">
      <p class="kicker">${escapeHtml(item.category)} · ${item.read_time} min · ${timeAgo(item.date)}</p>
      <h1>${escapeHtml(item.title)}</h1>
      <p class="guide-body__intro">${escapeHtml(item.summary)}</p>
      <p class="small muted" style="margin-top:-18px;margin-bottom:26px">${live ? `Publicado el ${escapeHtml(dateLong(item.date))} por ${escapeHtml(item.source || "Yahoo Finance")} · Titular real · Enlace a la fuente original` : `Publicado el ${escapeHtml(dateLong(item.date))} · Texto educativo y atemporal · Datos simulados`}</p>
      ${live && item.url ? `<p style="margin-top:-12px;margin-bottom:26px"><a class="btn btn--small" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">Leer la noticia completa en ${escapeHtml(item.source || "la fuente")} ${icon("arrow")}</a></p>` : ""}

      ${(item.body || []).map((paragraph) => `<section class="guide-section"><p>${escapeHtml(paragraph)}</p></section>`).join("")}
      ${live ? `<p class="small muted">El texto se reproduce tal como lo publica la fuente, sin traducción automática. Meridiano no reescribe ni valida el contenido original.</p>` : ""}

      <div class="grid-2" style="margin-top:24px">
        <div class="panel panel--flat">
          <p class="eyebrow">Por qué importa</p>
          <p class="small" style="margin-top:8px;color:var(--ink-2)">${escapeHtml(item.why || "")}</p>
        </div>
        <div class="panel">
          <p class="eyebrow">Qué vigilar</p>
          <p class="small" style="margin-top:8px;color:var(--ink-2)">${escapeHtml(item.watch || "")}</p>
        </div>
      </div>

      ${(item.tickers || []).length ? `<div class="panel" style="margin-top:18px">
        <p class="eyebrow">Activos relacionados</p>
        <div class="chips" style="margin-top:10px">${item.tickers.map((ticker) => known.has(ticker)
          ? `<a class="tag" href="#/activo/${encodeURIComponent(ticker)}">${escapeHtml(ticker)}</a>`
          : `<span class="tag" title="Símbolo externo sin ficha en el universo">${escapeHtml(ticker)}</span>`).join("")}</div>
        <p class="small muted" style="margin-top:10px">${live ? "Los tickers del universo enlazan a su ficha con datos de mercado. Los símbolos externos se muestran sin enlace. No es una recomendación ni una señal de compra." : "Los tickers enlazan a fichas con datos simulados. No son una recomendación ni una señal de compra."}</p>
      </div>` : ""}

      <div class="panel panel--dark" style="margin-top:24px">
        <p class="kicker" style="color:var(--accent-bright)">Del texto al dato</p>
        <p class="small" style="color:var(--panel-muted);margin-top:8px">Un briefing no se usa para predecir el siguiente movimiento. Se usa para hacer mejores preguntas. Abre una ficha, busca las métricas que aparecen aquí y comprueba si el relato se sostiene con los números.</p>
        <div class="chips" style="margin-top:12px">
          <a class="btn btn--small btn--accent" href="#/mercados">Explorar mercados ${icon("arrow")}</a>
          <a class="btn btn--small" style="border-color:rgba(243,240,232,.35);color:var(--panel-text)" href="#/aprender">Abrir el glosario</a>
        </div>
      </div>
    </article>

    <section class="section" style="max-width:74ch;margin:0 auto">
      <div class="section__head">
        <div><p class="kicker">Seguir leyendo</p><h2 class="section__title">Más contexto</h2></div>
        <a class="link-arrow" href="#/">Volver a la portada ${icon("arrow")}</a>
      </div>
      <div class="briefing-list">
        ${related.map((entry, index) => `<article class="briefing-item">
          <span class="briefing-item__num">${String(index + 1).padStart(2, "0")}</span>
          <div>
            <h3><a href="#/briefing/${encodeURIComponent(entry.id)}">${escapeHtml(entry.title)}</a></h3>
            <p>${escapeHtml(entry.category)} · ${entry.read_time} min · ${timeAgo(entry.date)}</p>
          </div>
        </article>`).join("")}
      </div>
    </section>
  </div>`;

  return { html, title: item.title };
}
