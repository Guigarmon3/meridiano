/* Cuenta opcional: sesión, diálogo de acceso y alertas de precio.
   Todo vive en el servidor local; no hay correos ni servicios externos. */

import { escapeHtml, dateShort } from "./format.js";
import { toast } from "./ui.js";

let user = null;
let authMode = "login";

async function request(path, options = {}) {
  const init = {
    method: options.method || "GET",
    credentials: "same-origin",
    headers: {},
  };
  if (options.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body);
  }
  const response = await fetch(path, init);
  let data = {};
  try {
    data = await response.json();
  } catch (error) {
    data = {};
  }
  if (!response.ok) {
    let message = data.detail || data.error || "No se pudo completar la operación.";
    if (Array.isArray(message)) message = "Revisa los datos: hay un campo no válido.";
    throw new Error(message);
  }
  return data;
}

export function getUser() {
  return user;
}

function updateAccountButton() {
  const button = document.getElementById("account-open");
  const label = document.getElementById("account-label");
  if (!button || !label) return;
  if (user) {
    const local = user.email.split("@")[0];
    label.textContent = local;
    button.classList.add("is-live");
    button.setAttribute("aria-label", `${local}. Cuenta de ${user.email}. Abrir ajustes y alertas`);
  } else {
    label.textContent = "Entrar";
    button.classList.remove("is-live");
    button.setAttribute("aria-label", "Entrar o crear una cuenta gratuita para guardar alertas");
  }
}

function dispatchAuth() {
  window.dispatchEvent(new CustomEvent("meridiano:auth", { detail: { user } }));
}

function authFormHtml(mode) {
  const login = mode === "login";
  return `<div class="auth-tabs" role="group" aria-label="Entrar o crear cuenta">
      <button class="chip ${login ? "is-active" : ""}" type="button" data-auth-mode="login" aria-pressed="${login}">Entrar</button>
      <button class="chip ${!login ? "is-active" : ""}" type="button" data-auth-mode="register" aria-pressed="${!login}">Crear cuenta</button>
    </div>
    <h2 id="auth-title">${login ? "Entra en tu cuenta" : "Crea una cuenta gratuita"}</h2>
    <p class="small muted">${login
      ? "Solo se usa para guardar tus alertas de precio en este servidor. No hay anuncios ni suscripciones."
      : "Una cuenta opcional para conservar tus alertas. Sin correo de verificación, sin anuncios y sin coste."}</p>
    <form id="auth-form" class="auth-form" novalidate>
      <div class="field">
        <label for="auth-email">Correo</label>
        <input class="input" id="auth-email" name="email" type="email" autocomplete="email" inputmode="email" placeholder="nombre@dominio.com" required>
      </div>
      <div class="field">
        <label for="auth-password">Contraseña</label>
        <input class="input" id="auth-password" name="password" type="password" autocomplete="${login ? "current-password" : "new-password"}" minlength="8" placeholder="Mínimo 8 caracteres" required>
      </div>
      <p class="form-error" id="auth-error" role="alert"></p>
      <button class="btn btn--solid btn--wide" type="submit">${login ? "Entrar" : "Crear cuenta gratis"}</button>
    </form>
    <p class="tiny muted auth-note">La cuenta se guarda en una base SQLite de este servidor. No hay recuperación de contraseña ni verificación de correo: si la pierdes, tendrás que crear otra. La cartera y la watchlist siguen siendo locales del navegador.</p>`;
}

function accountHtml() {
  return `<h2 id="auth-title">Tu cuenta</h2>
    <p class="small muted">Sesión iniciada como <strong>${escapeHtml(user.email)}</strong>.</p>
    <dl class="sources-grid auth-meta">
      <div><dt>Cuenta creada</dt><dd>${escapeHtml(dateShort(user.createdAt))}</dd></div>
      <div><dt>Almacenamiento</dt><dd>SQLite local, sin nube</dd></div>
    </dl>
    <p class="small muted">Las alertas se comprueban cuando abres la cartera o cuando se actualiza el snapshot de datos. No hay avisos por correo ni notificaciones push.</p>
    <div class="auth-actions">
      <a class="btn btn--solid" href="#/cartera" data-close>Ir a mis alertas</a>
      <button class="btn btn--ghost" type="button" data-auth-logout>Cerrar sesión</button>
    </div>
    <p class="tiny muted auth-note">Si cierras sesión, las alertas siguen guardadas en el servidor. Puedes volver a entrar cuando quieras.</p>`;
}

function renderAuthDialog(mode = authMode) {
  authMode = mode;
  const dialog = document.getElementById("auth-dialog");
  const content = document.getElementById("auth-content");
  if (!dialog || !content) return;
  const previousEmail = content.querySelector("#auth-email")?.value || "";
  content.innerHTML = user ? accountHtml() : authFormHtml(mode);
  if (!user) {
    const email = content.querySelector("#auth-email");
    if (email && previousEmail) email.value = previousEmail;
  }
  wireDialog(dialog, content);
}

function wireDialog(dialog, content) {
  content.querySelectorAll("[data-auth-mode]").forEach((button) => {
    button.addEventListener("click", () => {
      renderAuthDialog(button.dataset.authMode);
      content.querySelector("#auth-email")?.focus();
    });
  });

  const form = content.querySelector("#auth-form");
  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const email = form.email.value.trim();
      const password = form.password.value;
      const errorBox = content.querySelector("#auth-error");
      const submit = form.querySelector("button[type='submit']");
      if (!email || !password) {
        errorBox.textContent = "Escribe tu correo y tu contraseña.";
        return;
      }
      submit.disabled = true;
      errorBox.textContent = "";
      try {
        const data = await request(authMode === "login" ? "/api/auth/login" : "/api/auth/register", {
          method: "POST",
          body: { email, password },
        });
        user = data.user;
        updateAccountButton();
        dialog.close();
        toast(authMode === "login" ? `Sesión iniciada como ${user.email}` : "Cuenta creada. Ya puedes guardar alertas.");
        dispatchAuth();
      } catch (error) {
        errorBox.textContent = error.message;
        submit.disabled = false;
      }
    });
  }

  content.querySelector("[data-auth-logout]")?.addEventListener("click", async () => {
    await logout();
    renderAuthDialog("login");
  });
}

export function openAuth(mode = "login") {
  const dialog = document.getElementById("auth-dialog");
  if (!dialog) return;
  renderAuthDialog(mode);
  if (!dialog.open) dialog.showModal();
  dialog.querySelector("#auth-email")?.focus();
}

export async function logout() {
  try {
    await request("/api/auth/logout", { method: "POST" });
  } catch (error) {
    /* La sesión local se limpia igualmente. */
  }
  user = null;
  updateAccountButton();
  toast("Sesión cerrada");
  dispatchAuth();
}

export async function initAuth() {
  const dialog = document.getElementById("auth-dialog");
  document.getElementById("account-open")?.addEventListener("click", () => openAuth());
  dialog?.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
    if (event.target.closest("[data-close]")) dialog.close();
  });
  try {
    const data = await request("/api/auth/me");
    user = data.user || null;
  } catch (error) {
    user = null;
  }
  updateAccountButton();
}

export async function fetchAlerts() {
  return request("/api/alerts");
}

export async function createPriceAlert(alert) {
  return request("/api/alerts", { method: "POST", body: alert });
}

export async function deletePriceAlert(id) {
  return request(`/api/alerts/${id}`, { method: "DELETE" });
}

export async function resetPriceAlert(id) {
  return request(`/api/alerts/${id}/reset`, { method: "POST" });
}
