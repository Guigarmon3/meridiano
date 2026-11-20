/* Comparativa honesta con Investing.com e InvestingPro. */

import { escapeHtml } from "../format.js";
import { icon } from "../ui.js";

function comparisonRows(map) {
  return map.map((row) => `<tr>
    <td>${escapeHtml(row.area)}</td>
    <td class="col-investing" data-label="Investing.com / Pro">${escapeHtml(row.investing)}</td>
    <td class="col-meridiano" data-label="Meridiano">${escapeHtml(row.meridiano)}</td>
    <td class="col-limit" data-label="Límite honesto">${escapeHtml(row.limit)}</td>
  </tr>`).join("");
}

export function compareView(state, params = {}) {
  const proMap = state.proMap || state.bootstrap.proMap || { map: [], principles: [] };
  const principles = state.bootstrap.principles || proMap.principles || [];
  const focusPro = Boolean(params.pro);

  const html = `
  <div class="wrap">
    <section class="compare-intro">
      <div>
        <p class="kicker">Sin marketing</p>
        <h1>Lo que hace InvestingPro. Lo que hacemos <em>nosotros</em>.</h1>
        <p>Investing.com es uno de los portales financieros más completos del mundo. InvestingPro añade datos profesionales, modelos de valoración y herramientas de cartera. Meridiano no compite con su cobertura ni con su velocidad, pero ahora reúne gratis una capa Pro real —consenso, dividendos, propiedad, resultados y opciones— y la explica en lugar de esconderla tras una suscripción.</p>
        <div class="chips" style="margin-top:18px">
          <span class="tag">Sin marca copiada</span>
          <span class="tag">Sin datos propietarios</span>
          <span class="tag">Sin muro de pago</span>
        </div>
      </div>
      <blockquote class="compare-quote">
        <p>«Si no puedes explicar una métrica en una frase, no deberías usarla para decidir.»</p>
        <cite>Principio editorial de Meridiano</cite>
      </blockquote>
    </section>

    <section class="section" id="pro" aria-labelledby="compare-title">
      <div class="section__head">
        <div>
          <p class="kicker">Mapa de funciones</p>
          <h2 class="section__title" id="compare-title">${proMap.map.length} áreas, cuatro columnas</h2>
          <p class="section__deck">Qué ofrece el terminal, qué ofrece este laboratorio y, sobre todo, qué no ofrece. La columna de límites es tan importante como las otras dos.</p>
        </div>
        <span class="results-count">${proMap.map.length} áreas comparadas</span>
      </div>
      <div class="table-wrap" tabindex="0" role="region" aria-label="Comparativa entre Investing.com y Meridiano, tabla desplazable">
        <table class="data-table compare-table">
          <caption>Comparación educativa. Las funciones y precios de Investing.com pueden cambiar; consulta siempre su web oficial. Meridiano no está afiliado.</caption>
          <thead><tr>
            <th scope="col">Área</th>
            <th scope="col">Investing.com / InvestingPro</th>
            <th scope="col">Meridiano</th>
            <th scope="col">Límite honesto</th>
          </tr></thead>
          <tbody>${comparisonRows(proMap.map)}</tbody>
        </table>
      </div>
      <p class="table-foot"><span>No reproducimos textos, precios ni datos propietarios de Investing.com.</span><span>Comparación orientativa</span></p>
    </section>

    <section class="section" aria-labelledby="pro-features">
      <div class="section__head">
        <div>
          <p class="kicker">Qué es InvestingPro</p>
          <h2 class="section__title" id="pro-features">El terminal, explicado</h2>
          <p class="section__deck">Un resumen de las funciones que suele destacar su web, sin promesas ni cifras inventadas. Su modelo es freemium: parte gratis con anuncios y una suscripción de pago para el nivel profesional.</p>
        </div>
      </div>
      <div class="pro-note">
        <div class="panel">
          <p class="eyebrow">Funciones que suele ofrecer</p>
          <ul style="margin-top:10px">
            <li>Screener con más de 160 métricas y filtros avanzados.</li>
            <li>Valor razonable con varios modelos y salud financiera.</li>
            <li>ProPicks y herramientas de selección asistida por IA.</li>
            <li>Datos históricos amplios, carteras de referencia y alertas.</li>
            <li>Gráficos avanzados, análisis técnico e informes descargables.</li>
            <li>Comparación con el sector y seguimiento de resultados.</li>
          </ul>
        </div>
        <div class="panel panel--flat">
          <p class="eyebrow">Lo que Meridiano sí hace</p>
          <ul style="margin-top:10px">
            <li>Explicar cada métrica con fórmula, interpretación y advertencia.</li>
            <li>Mostrar los supuestos del valor razonable y de la salud financiera.</li>
            <li>Reunir consenso de analistas, estimaciones, dividendos, propiedad institucional, resultados y opciones con datos gratuitos de Yahoo Finance.</li>
            <li>Permitir practicar con un universo acotado y datos reales, con procedencia visible y límites declarados.</li>
            <li>Funcionar sin registro y sin cuentas: lectura, cartera, watchlist y alertas, sin anuncios ni rastreadores.</li>
            <li>Guardar cartera, watchlist y alertas solo en el navegador, con copia de seguridad JSON e instalación como PWA.</li>
            <li>Enseñar el límite de cada herramienta, incluida la nuestra.</li>
          </ul>
        </div>
      </div>
      <div class="panel panel--dark" style="margin-top:24px">
        <p class="kicker" style="color:var(--accent-bright)">La diferencia importante</p>
        <p class="small" style="color:var(--panel-muted);margin-top:8px;max-width:78ch">Un terminal profesional te da más datos y más velocidad. Meridiano te da menos datos, pero te obliga a entenderlos. Si algún día usas una herramienta de pago, ojalá llegues sabiendo qué pregunta estás respondiendo y qué supuestos estás aceptando.</p>
      </div>
    </section>

    <section class="section" aria-labelledby="principles-title">
      <div class="section__head">
        <div>
          <p class="kicker">Método</p>
          <h2 class="section__title" id="principles-title">Cuatro principios</h2>
          <p class="section__deck">No son valores de marketing. Son reglas de producto que se pueden comprobar en cada pantalla.</p>
        </div>
      </div>
      <div class="principles">
        ${principles.map((principle) => `<article class="principle">
          <span class="principle__num">${escapeHtml(principle.number)}</span>
          <h3>${escapeHtml(principle.title)}</h3>
          <p>${escapeHtml(principle.body)}</p>
        </article>`).join("")}
      </div>
    </section>

    <section class="section" style="border-bottom:0">
      <div class="panel panel--flat" style="display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap">
        <div>
          <p class="eyebrow">Pruébalo sin registro</p>
          <p class="asset-section__title" style="margin-top:6px">La mejor forma de comparar es usar la herramienta.</p>
        </div>
        <div class="chips">
          <a class="btn btn--solid" href="#/screener">Abrir el screener ${icon("arrow")}</a>
          <a class="btn" href="#/aprender">Leer el glosario</a>
        </div>
      </div>
      ${focusPro ? "" : ""}
    </section>
  </div>`;

  return { html, title: "Comparar con InvestingPro" };
}
