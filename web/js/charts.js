/* Gráficos SVG propios. Sin librerías, sin canvas, sin dependencias. */

import { price as fmtPrice, dateShort } from "./format.js";
export const CHART = { width: 800, height: 320, pad: { top: 18, right: 58, bottom: 28, left: 8 } };
let gradientId = 0;

export function downsample(history, target = 180) {
  if (!Array.isArray(history) || history.length <= target) return history || [];
  const bucket = history.length / target;
  const out = [history[0]];
  for (let i = 0; i < target; i += 1) {
    const start = Math.floor(i * bucket);
    const end = Math.min(history.length, Math.floor((i + 1) * bucket));
    if (end <= start) continue;
    let min = history[start];
    let max = history[start];
    for (let j = start + 1; j < end; j += 1) {
      if (history[j].c < min.c) min = history[j];
      if (history[j].c > max.c) max = history[j];
    }
    if (min.d <= max.d) {
      out.push(min);
      if (max !== min) out.push(max);
    } else {
      out.push(max);
      if (max !== min) out.push(min);
    }
  }
  if (out[out.length - 1]?.d !== history[history.length - 1].d) out.push(history[history.length - 1]);
  return out;
}

export function sparkline(values, { width = 92, height = 26, positive = true } = {}) {
  if (!Array.isArray(values) || values.length < 2) {
    return `<svg class="spark" viewBox="0 0 ${width} ${height}" aria-hidden="true"></svg>`;
  }
  const clean = values.filter((v) => Number.isFinite(Number(v))).map(Number);
  const min = Math.min(...clean);
  const max = Math.max(...clean);
  const span = max - min || 1;
  const step = width / (clean.length - 1);
  const path = clean.map((value, index) => {
    const x = index * step;
    const y = height - 2 - ((value - min) / span) * (height - 4);
    return `${index === 0 ? "M" : "L"}${x.toFixed(2)} ${y.toFixed(2)}`;
  }).join(" ");
  const color = positive ? "var(--up)" : "var(--down)";
  return `<svg class="spark" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true"><path d="${path}" fill="none" stroke="${color}" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`;
}

export function lineChart(history, { currency = "USD", isYield = false, label = "Gráfico de precio" } = {}) {
  const points = downsample(history, 190);
  const { width, height, pad } = CHART;
  if (points.length < 2) {
    return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Sin datos suficientes para dibujar el gráfico"><rect width="${width}" height="${height}" fill="transparent"/></svg>`;
  }
  const values = points.map((p) => p.c);
  let min = Math.min(...values);
  let max = Math.max(...values);
  if (min === max) { min -= 1; max += 1; }
  const margin = (max - min) * 0.06;
  min -= margin;
  max += margin;
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const x = (index) => pad.left + (index / (points.length - 1)) * plotW;
  const y = (value) => pad.top + ((max - value) / (max - min)) * plotH;

  const line = points.map((point, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(2)} ${y(point.c).toFixed(2)}`).join(" ");
  const area = `${line} L${x(points.length - 1).toFixed(2)} ${(pad.top + plotH).toFixed(2)} L${pad.left.toFixed(2)} ${(pad.top + plotH).toFixed(2)} Z`;
  const gid = `chartGradient${gradientId += 1}`;

  const grid = [];
  for (let i = 0; i <= 4; i += 1) {
    const value = max - (i / 4) * (max - min);
    const yy = y(value);
    grid.push(`<line x1="${pad.left}" y1="${yy.toFixed(2)}" x2="${width - pad.right}" y2="${yy.toFixed(2)}" stroke="var(--line)" stroke-width="1" vector-effect="non-scaling-stroke"/>`);
    grid.push(`<text x="${width - pad.right + 8}" y="${(yy + 3).toFixed(2)}" fill="var(--ink-3)" font-size="10" font-family="Inter, sans-serif">${fmtPrice(value, currency, isYield)}</text>`);
  }

  const xLabels = [];
  const count = 5;
  for (let i = 0; i < count; i += 1) {
    const index = Math.round((i / (count - 1)) * (points.length - 1));
    const anchor = i === 0 ? "start" : i === count - 1 ? "end" : "middle";
    xLabels.push(`<text x="${x(index).toFixed(2)}" y="${height - 8}" text-anchor="${anchor}" fill="var(--ink-3)" font-size="9" font-family="Inter, sans-serif" letter-spacing=".04em">${dateShort(points[index].d)}</text>`);
  }

  return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${label}. Usa las flechas izquierda y derecha para recorrer los datos.">
    <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="var(--accent)" stop-opacity=".22"/><stop offset="100%" stop-color="var(--accent)" stop-opacity="0"/></linearGradient></defs>
    ${grid.join("")}
    <path d="${area}" fill="url(#${gid})"/>
    <path d="${line}" fill="none" stroke="var(--accent)" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
    ${xLabels.join("")}
    <line class="chart-cross" x1="${pad.left}" y1="${pad.top}" x2="${pad.left}" y2="${pad.top + plotH}"/>
    <circle class="chart-dot" cx="${x(points.length - 1).toFixed(2)}" cy="${y(points[points.length - 1].c).toFixed(2)}" r="4"/>
    <rect class="chart-hit" x="${pad.left}" y="${pad.top}" width="${plotW}" height="${plotH}" fill="transparent" style="cursor:crosshair"/>
  </svg>`;
}

/* Dos series normalizadas a 100 para comparar una cartera con un índice. */
export function comparisonChart(primary, secondary, {
  label = "Comparación normalizada",
  primaryLabel = "Cartera",
  secondaryLabel = "Referencia",
} = {}) {
  const { width, height, pad } = CHART;
  if (!primary?.values?.length || !secondary?.values?.length) {
    return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Sin datos suficientes para comparar"><rect width="${width}" height="${height}" fill="transparent"/></svg>`;
  }
  const length = Math.min(primary.values.length, secondary.values.length);
  const step = Math.max(1, Math.ceil(length / 180));
  const indices = [];
  for (let index = 0; index < length; index += step) indices.push(index);
  if (indices[indices.length - 1] !== length - 1) indices.push(length - 1);

  const normalize = (values) => {
    const base = values[0] || 1;
    return values.map((value) => (value / base) * 100);
  };
  const first = normalize(primary.values.slice(0, length));
  const second = normalize(secondary.values.slice(0, length));
  const values = [...indices.map((index) => first[index]), ...indices.map((index) => second[index])];
  let min = Math.min(...values);
  let max = Math.max(...values);
  if (min === max) { min -= 1; max += 1; }
  const margin = (max - min) * 0.08;
  min -= margin;
  max += margin;
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const x = (index) => pad.left + (index / (indices.length - 1)) * plotW;
  const y = (value) => pad.top + ((max - value) / (max - min)) * plotH;
  const path = (series) => indices
    .map((index, position) => `${position === 0 ? "M" : "L"}${x(position).toFixed(2)} ${y(series[index]).toFixed(2)}`)
    .join(" ");

  const grid = [];
  for (let i = 0; i <= 4; i += 1) {
    const value = max - (i / 4) * (max - min);
    const yy = y(value);
    grid.push(`<line x1="${pad.left}" y1="${yy.toFixed(2)}" x2="${width - pad.right}" y2="${yy.toFixed(2)}" stroke="var(--line)" stroke-width="1" vector-effect="non-scaling-stroke"/>`);
    grid.push(`<text x="${width - pad.right + 8}" y="${(yy + 3).toFixed(2)}" fill="var(--ink-3)" font-size="10" font-family="Inter, sans-serif">${value.toFixed(0)}</text>`);
  }

  const xLabels = [0, Math.floor((indices.length - 1) / 2), indices.length - 1].map((position, index) => {
    const anchor = index === 0 ? "start" : index === 2 ? "end" : "middle";
    return `<text x="${x(position).toFixed(2)}" y="${height - 8}" text-anchor="${anchor}" fill="var(--ink-3)" font-size="9" font-family="Inter, sans-serif" letter-spacing=".04em">${dateShort(primary.dates[indices[position]])}</text>`;
  });

  const firstChange = first[indices[indices.length - 1]] - 100;
  const secondChange = second[indices[indices.length - 1]] - 100;
  return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${label}: ${primaryLabel} ${firstChange >= 0 ? "+" : ""}${firstChange.toFixed(1)} % frente a ${secondaryLabel} ${secondChange >= 0 ? "+" : ""}${secondChange.toFixed(1)} %">
    ${grid.join("")}
    <path d="${path(second)}" fill="none" stroke="var(--ink-3)" stroke-width="1.4" stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/>
    <path d="${path(first)}" fill="none" stroke="var(--accent)" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
    ${xLabels.join("")}
  </svg>`;
}

export function wireChart(container, history, { currency = "USD", isYield = false, label = "Gráfico de precio" } = {}) {
  const svg = container.querySelector("svg");
  const tooltip = container.querySelector(".chart__tooltip");
  if (!svg || !tooltip) return;
  const points = downsample(history, 190);
  if (points.length < 2) return;
  const { width, height, pad } = CHART;
  const values = points.map((p) => p.c);
  let min = Math.min(...values);
  let max = Math.max(...values);
  if (min === max) { min -= 1; max += 1; }
  const margin = (max - min) * 0.06;
  min -= margin;
  max += margin;
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const cross = svg.querySelector(".chart-cross");
  const dot = svg.querySelector(".chart-dot");
  let active = -1;

  function show(index) {
    active = Math.max(0, Math.min(points.length - 1, index));
    const point = points[active];
    const px = pad.left + (active / (points.length - 1)) * plotW;
    const py = pad.top + ((max - point.c) / (max - min)) * plotH;
    cross.setAttribute("x1", px);
    cross.setAttribute("x2", px);
    cross.setAttribute("y1", pad.top);
    cross.setAttribute("y2", pad.top + plotH);
    cross.style.opacity = "0.7";
    dot.setAttribute("cx", px);
    dot.setAttribute("cy", py);
    dot.style.opacity = "1";
    const rect = svg.getBoundingClientRect();
    const scaleX = rect.width / width;
    const scaleY = rect.height / height;
    tooltip.innerHTML = `<strong>${fmtPrice(point.c, currency, isYield)}</strong>${dateShort(point.d)}`;
    tooltip.style.left = `${Math.max(52, Math.min(rect.width - 52, px * scaleX))}px`;
    tooltip.style.top = `${Math.max(40, py * scaleY)}px`;
    tooltip.classList.add("is-on");
  }

  function hide() {
    active = -1;
    cross.style.opacity = "0";
    dot.style.opacity = "0";
    tooltip.classList.remove("is-on");
  }

  const hit = svg.querySelector(".chart-hit");
  if (hit) {
    hit.addEventListener("pointermove", (event) => {
      const rect = svg.getBoundingClientRect();
      const localX = ((event.clientX - rect.left) / rect.width) * width;
      const index = Math.round(((localX - pad.left) / plotW) * (points.length - 1));
      show(index);
    });
    hit.addEventListener("pointerleave", hide);
  }

  container.tabIndex = 0;
  container.setAttribute("role", "group");
  container.setAttribute("aria-label", `${label}, ${points.length} puntos. Usa las flechas izquierda y derecha para recorrer el histórico.`);
  container.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      const base = active < 0 ? points.length - 1 : active;
      show(base + (event.key === "ArrowRight" ? 1 : -1));
    } else if (event.key === "Escape") {
      hide();
    }
  });
  container.addEventListener("blur", hide);
  dot.style.opacity = "0";
}

export function donut(segments, { size = 168, thickness = 24 } = {}) {
  const total = segments.reduce((sum, item) => sum + Math.max(0, item.value), 0) || 1;
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  const circles = segments.map((item, index) => {
    const length = (Math.max(0, item.value) / total) * circumference;
    const circle = `<circle cx="${size / 2}" cy="${size / 2}" r="${radius}" fill="none" stroke="${item.color || `var(--c${(index % 6) + 1})`}" stroke-width="${thickness}" stroke-dasharray="${length.toFixed(2)} ${(circumference - length).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 ${size / 2} ${size / 2})"/>`;
    offset += length;
    return circle;
  }).join("");
  return `<svg class="donut" viewBox="0 0 ${size} ${size}" role="img" aria-label="Distribución de la cartera">${circles}</svg>`;
}
