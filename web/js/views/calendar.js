/* Calendario económico editorial, agrupado por fecha y con detalle expandible. */

import { escapeHtml, dateLong, dateShort } from "../format.js";
import { icon, importanceDots, emptyState, infoBtn } from "../ui.js";

function importanceLabel(level) {
  return { 3: "Alta", 2: "Media", 1: "Baja" }[level] || "Baja";
}

function row(event) {
  const corporate = event.kind === "earnings" || event.kind === "dividend";
  const kindLabel = event.kind === "earnings" ? "Resultados" : event.kind === "dividend" ? "Dividendo" : "Macro";
  return `<details class="cal-row">
    <summary>
      <span class="cal-date">${dateShort(event.date)}</span>
      <span class="cal-time">${escapeHtml(event.time || "—")}</span>
      <span class="cal-country">${escapeHtml(event.country)}</span>
      <span class="cal-event">${escapeHtml(event.event)} <span class="tag cal-kind ${corporate ? "cal-kind--corporate" : ""}">${kindLabel}</span></span>
      <span class="cal-value cal-value--actual">${escapeHtml(event.actual || "—")}<small>Actual</small></span>
      <span class="cal-value cal-value--forecast">${escapeHtml(event.forecast || "—")}<small>${escapeHtml(event.forecastLabel || (corporate ? "Estimación" : "Previsión"))}</small></span>
      <span class="cal-chevron" aria-hidden="true">${icon("chevron")}</span>
    </summary>
    <div class="cal-detail">
      <div>
        <p>${escapeHtml(event.explain || "")}</p>
        ${corporate
          ? `<p class="small muted" style="margin-top:8px">Evento corporativo real del universo, recogido de Yahoo Finance. La fecha puede cambiar. Dato anterior: ${escapeHtml(event.previous || "—")}.</p>`
          : `<p class="small muted" style="margin-top:8px">Dato anterior: ${escapeHtml(event.previous || "—")}. Importancia ${importanceLabel(event.importance).toLowerCase()} para el mercado. El nivel importa menos que la sorpresa frente a la previsión.</p>`}
        <div class="cal-detail__affects" aria-label="Activos afectados">
          ${(event.affects || []).map((ticker) => `<a class="tag" href="#/activo/${encodeURIComponent(ticker)}">${escapeHtml(ticker)}</a>`).join("")}
        </div>
      </div>
      <div class="panel panel--flat" style="padding:14px">
        <p class="eyebrow">${corporate ? "Cómo leerlo" : "Cómo leerlo"}</p>
        <p class="small muted" style="margin-top:6px">${corporate
          ? `Los resultados y dividendos mueven la cotización de una empresa concreta. Compara la cifra con la estimación, pero recuerda que la reacción del mercado también depende de la guía y del contexto.`
          : `Compara el dato con la previsión y con el anterior. Una cifra buena puede ser mala si el mercado esperaba aún mejor. No operes solo con el titular: mira la revisión y el contexto.`}</p>
        <a class="link-arrow" href="#/aprender?q=${corporate ? (event.kind === "earnings" ? "resultados" : "dividendo") : "inflaci%C3%B3n"}" style="margin-top:10px">Glosario ${icon("arrow")}</a>
      </div>
    </div>
  </details>`;
}

export function calendarView(state, params) {
  const events = [...(state.calendar || [])];
  const importance = params.importance ? Number(params.importance) : null;
  const country = params.country || "";
  const kind = params.kind || "";
  const countries = [...new Set(events.map((event) => event.country).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es"));
  const hasCorporate = events.some((event) => event.kind === "earnings" || event.kind === "dividend");

  const filtered = events.filter((event) => {
    if (importance && event.importance !== importance) return false;
    if (country && event.country !== country) return false;
    if (kind === "macro" && (event.kind === "earnings" || event.kind === "dividend")) return false;
    if (kind && kind !== "macro" && event.kind !== kind) return false;
    return true;
  });
  filtered.sort((a, b) => `${a.date}${a.time}`.localeCompare(`${b.date}${b.time}`));

  const groups = [];
  for (const event of filtered) {
    const last = groups[groups.length - 1];
    if (last && last.date === event.date) last.events.push(event);
    else groups.push({ date: event.date, events: [event] });
  }

  const today = new Date().toISOString().slice(0, 10);
  const queryFor = (nextImportance, nextCountry, nextKind) => {
    const query = new URLSearchParams();
    if (nextImportance) query.set("importance", String(nextImportance));
    if (nextCountry) query.set("country", nextCountry);
    if (nextKind) query.set("kind", nextKind);
    const text = query.toString();
    return text ? `#/calendario?${text}` : "#/calendario";
  };

  const html = `
  <div class="wrap">
    <header class="page-head">
      <div class="page-head__row">
        <div>
          <p class="kicker">Agenda</p>
          <h1>Calendario</h1>
          <p class="page-head__deck">Macro editorial y, ahora también, resultados y dividendos reales del universo. Cada evento indica su tipo, su fuente y qué mirar. La agenda macro sigue siendo una muestra educativa, no un terminal en tiempo real.</p>
        </div>
        <div class="chips">
          <span class="tag">${events.length} eventos</span>
          <span class="tag">Macro editorial</span>
          ${hasCorporate ? `<span class="tag tag--accent">Resultados y dividendos reales</span>` : ""}
        </div>
      </div>
    </header>

    <section style="padding-top:22px">
      <form class="cal-filters" id="calendar-form" aria-label="Filtros del calendario">
        <div class="chips" role="group" aria-label="Filtrar por tipo">
          <a class="chip ${!kind ? "is-active" : ""}" href="${queryFor(importance, country, "")}">Todo</a>
          <a class="chip ${kind === "macro" ? "is-active" : ""}" href="${queryFor(importance, country, "macro")}">Macro</a>
          ${hasCorporate ? `<a class="chip ${kind === "earnings" ? "is-active" : ""}" href="${queryFor(importance, country, "earnings")}">Resultados</a>
          <a class="chip ${kind === "dividend" ? "is-active" : ""}" href="${queryFor(importance, country, "dividend")}">Dividendos</a>` : ""}
        </div>
        <div class="chips" role="group" aria-label="Filtrar por importancia">
          <a class="chip ${!importance ? "is-active" : ""}" href="${queryFor(null, country, kind)}">Todas</a>
          <a class="chip ${importance === 3 ? "is-active" : ""}" href="${queryFor(3, country, kind)}">Alta</a>
          <a class="chip ${importance === 2 ? "is-active" : ""}" href="${queryFor(2, country, kind)}">Media</a>
          <a class="chip ${importance === 1 ? "is-active" : ""}" href="${queryFor(1, country, kind)}">Baja</a>
        </div>
        <div class="field" style="flex-direction:row;align-items:center;gap:8px">
          <label for="cal-country" style="white-space:nowrap">País</label>
          <select class="select" id="cal-country" name="country" style="width:auto;min-width:170px">
            <option value="">Todos</option>
            ${countries.map((item) => `<option value="${escapeHtml(item)}" ${item === country ? "selected" : ""}>${escapeHtml(item)}</option>`).join("")}
          </select>
          <button class="btn btn--small" type="submit">Filtrar</button>
        </div>
        <span class="results-count" style="margin-left:auto">${filtered.length} ${filtered.length === 1 ? "evento" : "eventos"}</span>
      </form>

      ${groups.length ? `<div class="calendar-list">
        ${groups.map((group) => `<section aria-labelledby="cal-${escapeHtml(group.date)}">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:16px 4px 8px;border-bottom:1px solid var(--ink)">
            <h2 class="asset-section__title" id="cal-${escapeHtml(group.date)}">${escapeHtml(dateLong(group.date))}</h2>
            <span class="tiny muted">${group.date === today ? "Hoy" : group.date > today ? "Próximo" : "Pasado"} · ${group.events.length} ${group.events.length === 1 ? "evento" : "eventos"}</span>
          </div>
          ${group.events.map(row).join("")}
        </section>`).join("")}
      </div>` : emptyState("No hay eventos con estos filtros", "Prueba a quitar el país o a mirar todas las importancias. El calendario es una muestra educativa, no la agenda completa de un terminal profesional.", `<a class="btn btn--small" href="#/calendario">Quitar filtros ${icon("arrow")}</a>`)}

      <p class="table-foot"><span>Eventos macro editoriales y eventos corporativos reales de Yahoo Finance. No es una agenda de trading en tiempo real ni una recomendación.</span><span>Zona horaria: editorial</span></p>
    </section>
  </div>`;

  function mount(root) {
    root.querySelector("#calendar-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const nextCountry = root.querySelector("#cal-country")?.value || "";
      const query = new URLSearchParams();
      if (importance) query.set("importance", String(importance));
      if (nextCountry) query.set("country", nextCountry);
      if (kind) query.set("kind", kind);
      const text = query.toString();
      window.location.hash = text ? `#/calendario?${text}` : "#/calendario";
    });
  }

  return { html, mount };
}
