/* Aprender: glosario, guías y calculadora de interés compuesto. */

import {
  escapeHtml, num, pct, money, dateShort,
} from "../format.js";
import { icon, emptyState } from "../ui.js";

function glossaryCard(entry) {
  return `<button class="gloss-card" type="button" data-glossary="${escapeHtml(entry.slug)}">
    <span class="gloss-card__term">${escapeHtml(entry.term)}</span>
    <span class="gloss-card__short">${escapeHtml(entry.short)}</span>
    <span class="gloss-card__cat">${escapeHtml(entry.category)}</span>
  </button>`;
}

function guideCard(guide) {
  return `<a class="guide-card" href="#/aprender/guia/${encodeURIComponent(guide.slug)}">
    <span class="guide-card__meta"><span>${escapeHtml(guide.category)}</span><span>${guide.read_time} min</span></span>
    <h3>${escapeHtml(guide.title)}</h3>
    <p>${escapeHtml(guide.subtitle)}</p>
    <span class="guide-card__foot link-arrow">Leer la guía ${icon("arrow")}</span>
  </a>`;
}

function calculatorHtml() {
  return `<section class="calculator panel--dark" aria-labelledby="calc-title">
    <div style="display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap">
      <div>
        <p class="kicker" style="color:var(--accent-bright)">Calculadora</p>
        <h2 id="calc-title">El interés compuesto, sin magia</h2>
      </div>
      <span class="tag" style="border-color:rgba(243,240,232,.35);color:var(--panel-muted)">Educativo</span>
    </div>
    <p class="small" style="color:var(--panel-muted);margin-top:10px;max-width:62ch">Aportación inicial, aportación mensual y una tasa constante. En la vida real la rentabilidad no es constante, pero ver el mecanismo ayuda a entender por qué el tiempo pesa tanto.</p>
    <form class="calculator__grid" id="compound-form">
      <div class="field"><label for="calc-initial" style="color:var(--panel-muted)">Capital inicial</label><input class="input" id="calc-initial" type="number" min="0" step="100" value="10000" inputmode="decimal"></div>
      <div class="field"><label for="calc-monthly" style="color:var(--panel-muted)">Aportación mensual</label><input class="input" id="calc-monthly" type="number" min="0" step="50" value="200" inputmode="decimal"></div>
      <div class="field"><label for="calc-rate" style="color:var(--panel-muted)">Rentabilidad anual</label><input class="input" id="calc-rate" type="number" min="0" max="30" step="0.1" value="7" inputmode="decimal"></div>
      <div class="field"><label for="calc-years" style="color:var(--panel-muted)">Años</label><input class="input" id="calc-years" type="number" min="1" max="60" step="1" value="20" inputmode="decimal"></div>
    </form>
    <dl class="calculator__result" aria-live="polite" id="calc-result">
      <div><dt>Capital final</dt><dd id="calc-future">—</dd></div>
      <div><dt>Total aportado</dt><dd id="calc-contributed">—</dd></div>
      <div><dt>Intereses generados</dt><dd id="calc-interest">—</dd></div>
    </dl>
    <p class="small" style="color:var(--panel-muted);margin-top:12px" id="calc-note"></p>
    <details style="margin-top:14px;border-top:1px solid rgba(243,240,232,.18);padding-top:12px">
      <summary class="small" style="color:var(--panel-text);cursor:pointer">Ver la fórmula</summary>
      <div class="info-formula" style="margin-top:10px;background:rgba(243,240,232,.08);border-left-color:var(--accent-bright);color:var(--panel-text)">VF = C₀ · (1 + r)^n + A · [((1 + r)^n − 1) / r]

C₀ = capital inicial
A = aportación mensual
r = rentabilidad mensual (anual / 12)
n = meses</div>
    </details>
  </section>`;
}

function computeCompound() {
  const initial = Math.max(0, Number(document.getElementById("calc-initial")?.value) || 0);
  const monthly = Math.max(0, Number(document.getElementById("calc-monthly")?.value) || 0);
  const annual = Math.max(0, Number(document.getElementById("calc-rate")?.value) || 0);
  const years = Math.max(1, Math.min(60, Number(document.getElementById("calc-years")?.value) || 1));
  const months = Math.round(years * 12);
  const rate = annual / 100 / 12;
  const growth = rate > 0 ? (1 + rate) ** months : 1;
  const future = initial * growth + (rate > 0 ? monthly * ((growth - 1) / rate) : monthly * months);
  const contributed = initial + monthly * months;
  const interest = future - contributed;
  const set = (id, text) => { const node = document.getElementById(id); if (node) node.textContent = text; };
  set("calc-future", money(future, "USD", 0));
  set("calc-contributed", money(contributed, "USD", 0));
  set("calc-interest", money(interest, "USD", 0));
  const note = document.getElementById("calc-note");
  if (note) {
    const multiple = contributed > 0 ? future / contributed : 0;
    note.textContent = `Cada dólar aportado se convierte en ${num(multiple, 2)} dólares al final del periodo. Sin inflación, sin comisiones y con una rentabilidad constante: supuestos deliberadamente simples.`;
  }
}

export function learnView(state, params) {
  const entries = state.glossary.entries || [];
  const categories = state.glossary.categories || [];
  const guides = state.guides || [];
  const initialQuery = params.q || "";
  const html = `
  <div class="wrap">
    <header class="page-head">
      <div class="page-head__row">
        <div>
          <p class="kicker">Escuela abierta</p>
          <h1>Aprender</h1>
          <p class="page-head__deck">${entries.length} términos, ${guides.length} guías y una calculadora. Cada definición incluye fórmula, interpretación, ejemplo y letra pequeña. Sin registro y sin versión premium de la explicación.</p>
        </div>
        <div class="chips">
          <span class="tag">${entries.length} términos</span>
          <span class="tag">${guides.length} guías</span>
          <span class="tag">Accesible</span>
        </div>
      </div>
    </header>

    <section class="section" style="padding-top:28px" aria-labelledby="glossary-title">
      <div class="section__head">
        <div>
          <p class="kicker">Glosario</p>
          <h2 class="section__title" id="glossary-title">La palabra exacta</h2>
          <p class="section__deck">Busca un término o filtra por categoría. Pulsa cualquier ficha para ver la explicación completa.</p>
        </div>
        <span class="results-count" id="glossary-count">${entries.length} términos</span>
      </div>
      <div class="glossary-toolbar">
        <label class="search-inline" style="flex:1;max-width:420px" aria-label="Buscar en el glosario">
          ${icon("search")}
          <input id="glossary-search" type="search" value="${escapeHtml(initialQuery)}" placeholder="PER, dividendo, duración, VaR…" autocomplete="off">
        </label>
        <div class="chips" id="glossary-categories" role="group" aria-label="Filtrar por categoría">
          <button class="chip is-active" type="button" data-category="" aria-pressed="true">Todas</button>
          ${categories.map((category) => `<button class="chip" type="button" data-category="${escapeHtml(category)}" aria-pressed="false">${escapeHtml(category)}</button>`).join("")}
        </div>
      </div>
      <div class="glossary-grid" id="glossary-grid">${entries.map(glossaryCard).join("")}</div>
      <div id="glossary-empty" hidden>${emptyState("Ningún término coincide", "Prueba con otra palabra o quita la categoría. También puedes buscar desde la lupa de la cabecera.", "")}</div>
    </section>

    <section class="section" aria-labelledby="guides-title">
      <div class="section__head">
        <div>
          <p class="kicker">Guías</p>
          <h2 class="section__title" id="guides-title">Un orden para mirar</h2>
          <p class="section__deck">Tres recorridos para pasar de la curiosidad al método. Sin promesas de rentabilidad.</p>
        </div>
      </div>
      <div class="guides-grid">${guides.map(guideCard).join("")}</div>
    </section>

    <section class="section" style="border-bottom:0">
      ${calculatorHtml()}
      <p class="table-foot"><span>La calculadora no predice rentabilidades. Sirve para entender el efecto del tiempo y la aportación.</span><span>Supuestos constantes</span></p>
    </section>
  </div>`;

  function mount(root) {
    const search = root.querySelector("#glossary-search");
    const grid = root.querySelector("#glossary-grid");
    const empty = root.querySelector("#glossary-empty");
    const count = root.querySelector("#glossary-count");
    const chips = [...root.querySelectorAll("#glossary-categories [data-category]")];
    let category = "";

    function filter() {
      const needle = (search?.value || "").trim().toLowerCase();
      let visible = 0;
      grid.querySelectorAll(".gloss-card").forEach((card) => {
        const text = card.textContent.toLowerCase();
        const cardCategory = card.querySelector(".gloss-card__cat")?.textContent || "";
        const show = (!needle || text.includes(needle)) && (!category || cardCategory === category);
        card.hidden = !show;
        if (show) visible += 1;
      });
      if (empty) empty.hidden = visible > 0;
      if (count) count.textContent = `${visible} ${visible === 1 ? "término" : "términos"}`;
    }

    search?.addEventListener("input", filter);
    chips.forEach((chip) => chip.addEventListener("click", () => {
      category = chip.dataset.category || "";
      chips.forEach((item) => {
        const on = item === chip;
        item.classList.toggle("is-active", on);
        item.setAttribute("aria-pressed", String(on));
      });
      filter();
    }));
    filter();

    ["calc-initial", "calc-monthly", "calc-rate", "calc-years"].forEach((id) => {
      root.querySelector(`#${id}`)?.addEventListener("input", computeCompound);
    });
    computeCompound();
  }

  return { html, mount };
}

export function guideView(state, slug) {
  const guides = state.guides || [];
  const guide = guides.find((item) => item.slug === slug);
  if (!guide) {
    return {
      html: `<div class="wrap">${emptyState("Guía no encontrada", "Puede que el enlace esté mal escrito o que la guía ya no exista. Vuelve a la sección Aprender para ver las disponibles.", `<a class="btn" href="#/aprender">Volver a aprender</a>`, 1)}</div>`,
    };
  }
  const index = guides.indexOf(guide);
  const previous = index > 0 ? guides[index - 1] : null;
  const next = index < guides.length - 1 ? guides[index + 1] : null;
  const toc = guide.sections.map((section, i) => `<li><a href="#seccion-${i + 1}" data-scroll-target="seccion-${i + 1}">${escapeHtml(section.heading)}</a></li>`).join("");

  const html = `
  <div class="wrap">
    <nav class="breadcrumb" aria-label="Migas de pan">
      <a href="#/">Inicio</a><span>/</span><a href="#/aprender">Aprender</a><span>/</span><span aria-current="page">${escapeHtml(guide.title)}</span>
    </nav>
    <article class="guide-body">
      <p class="kicker">${escapeHtml(guide.category)} · ${guide.read_time} min de lectura</p>
      <h1>${escapeHtml(guide.title)}</h1>
      <p class="small muted">${escapeHtml(guide.subtitle)}</p>
      <p class="guide-body__intro">${escapeHtml(guide.intro)}</p>

      <nav class="panel panel--flat" style="margin-bottom:24px" aria-label="Índice de la guía">
        <p class="eyebrow">En esta guía</p>
        <ol style="margin-top:10px;display:flex;flex-direction:column;gap:6px">${toc}</ol>
      </nav>

      ${guide.sections.map((section, i) => `<section class="guide-section" id="seccion-${i + 1}">
        <h2>${escapeHtml(section.heading)}</h2>
        <p>${escapeHtml(section.body)}</p>
      </section>`).join("")}

      <div class="panel panel--flat" style="margin-top:24px">
        <p class="eyebrow">Siguiente paso</p>
        <p class="small muted" style="margin-top:6px">Leer una guía no es invertir. Abre una ficha, busca las métricas que acabas de leer y comprueba si entiendes el negocio antes de mirar el precio.</p>
        <div class="chips" style="margin-top:12px">
          <a class="btn btn--small" href="#/screener">Abrir el screener ${icon("arrow")}</a>
          <a class="btn btn--small btn--ghost" href="#/mercados">Ver mercados</a>
        </div>
      </div>

      <nav class="guide-nav" aria-label="Otras guías">
        ${previous ? `<a class="link-arrow" href="#/aprender/guia/${encodeURIComponent(previous.slug)}">← ${escapeHtml(previous.title)}</a>` : "<span></span>"}
        ${next ? `<a class="link-arrow" href="#/aprender/guia/${encodeURIComponent(next.slug)}">${escapeHtml(next.title)} →</a>` : "<span></span>"}
      </nav>
    </article>
  </div>`;

  function mount(root) {
    root.querySelectorAll("[data-scroll-target]").forEach((link) => {
      link.addEventListener("click", (event) => {
        event.preventDefault();
        const target = root.querySelector(`#${link.dataset.scrollTarget}`);
        if (!target) return;
        target.setAttribute("tabindex", "-1");
        target.focus({ preventScroll: true });
        target.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
      });
    });
  }

  return { html, title: guide.title, mount };
}
