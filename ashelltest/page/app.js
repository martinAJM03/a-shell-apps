"use strict";

// Every route is under the random key in the page's address, e.g. /<key>/.
const base = location.pathname;
let state = null;
let rendered = "";
let actionError = "";
let netDown = false;

const $ = (id) => document.getElementById(id);

function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function when(sec) {
  if (!sec) return "never";
  try { return new Date(Number(sec) * 1000).toLocaleString(); } catch (e) { return ""; }
}

function viaLabel(via) {
  if (via === "GitHub" || via === "source") return via;
  if (via === "bundled copy") return "bundled copy";
  if (via === "cache") return "cache";
  return "not pulled";
}

function liveVia(via) {
  return via === "GitHub" || via === "source";
}

async function api(path, body) {
  const options = body === undefined
    ? { cache: "no-store" }
    : {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        cache: "no-store",
      };
  const res = await fetch(base + path, options);
  let data = null;
  try { data = await res.json(); } catch (e) {}
  if (!res.ok) {
    return Object.assign({ ok: false, message: "The server answered HTTP " + res.status + "." }, data || {});
  }
  return data;
}

function showStatus(kind, title, detail, busy) {
  const el = $("status");
  if (!kind) {
    el.hidden = true;
    el.innerHTML = "";
    return;
  }
  el.hidden = false;
  el.className = "banner " + kind;
  el.innerHTML = (busy ? '<span class="spinner dark"></span>' : "") +
    "<b>" + esc(title) + "</b>" + (detail ? "<span>" + esc(detail) + "</span>" : "");
}

function render() {
  if (!state) {
    if (netDown) showStatus("err", "Reconnecting…", "The local server did not answer. The page keeps trying.");
    else showStatus(null);
    return;
  }
  const s = state.source || {};
  const apps = state.apps || [];
  const task = state.task;
  const result = state.result;
  if (task) showStatus("busy", task.title || "Working…", task.step || "", true);
  else if (netDown) showStatus("err", "Reconnecting…", "The local server did not answer. The page keeps trying.");
  else showStatus(null);

  let html = "";

  // Source card
  const tagClass = s.via ? (liveVia(s.via) ? "live" : (s.via === "cache" ? "" : "fallback")) : "";
  html += '<section class="card">' +
    '<div class="card-head"><h2>Source</h2><span class="tag ' + tagClass + '">' + esc(viaLabel(s.via)) + "</span></div>" +
    '<dl class="rows">' +
      "<div><dt>Name</dt><dd>" + esc(s.name || "Not pulled yet") + "</dd></div>" +
      '<div><dt>Identifier</dt><dd class="mono">' + esc(s.identifier || "—") + "</dd></div>" +
      '<div><dt>Address</dt><dd class="mono url">' + esc(s.url || "") + "</dd></div>" +
      "<div><dt>Last pull</dt><dd>" + esc(s.fetched_at ? when(s.fetched_at) : "never") + "</dd></div>" +
    "</dl>" +
    (s.note ? '<p class="note">' + esc(s.note) + "</p>" : "") +
    '<button class="btn" data-action="refresh"' + (task ? " disabled" : "") + ">" +
      (task ? "Working…" : "Refresh from GitHub") + "</button>" +
    "</section>";

  // Task result
  if (result) {
    const cls = result.warning ? "warn" : (result.ok ? "ok" : "err");
    html += '<section class="banner ' + cls + '"><b>' + esc(result.title || "") + "</b><span>" +
      esc(result.message || "") + "</span>";
    if (result.output) html += '<pre class="output">' + esc(result.output) + "</pre>";
    html += "</section>";
  }

  // Apps in the source
  html += '<section class="card"><div class="card-head"><h2>Apps</h2><span class="count">' +
    apps.length + "</span></div>";
  if (!apps.length) {
    html += '<p class="muted">No apps yet. Refresh the source to pull the catalog.</p>';
  }
  for (const app of apps) {
    const v = (app.versions || [])[0] || {};
    const tint = /^#[0-9a-fA-F]{6}$/.test(app.tint || "") ? app.tint : "#15337f";
    const initial = (app.name || "?").trim().slice(0, 1).toUpperCase() || "?";
    const installed = !!app.installed;
    const busy = !!task;
    const command = app.command || "";
    const page = app.page || "";
    html += '<article class="app">' +
      '<div class="app-top">' +
        '<div class="icon" style="background:' + tint + '">' + esc(initial) + "</div>" +
        '<div class="app-info">' +
          '<div class="app-title"><h3>' + esc(app.name) + "</h3>" +
            '<span class="ver">' + esc(v.version || "—") + "</span>" +
            '<span class="tag ' + (installed ? "live" : "") + '">' + (installed ? "Installed" : "Not installed") + "</span></div>" +
          '<div class="dev">' + esc(app.developer || "") +
            (app.subtitle ? " · " + esc(app.subtitle) : "") + "</div>" +
          '<div class="bundle mono">' + esc(app.bundle_id) + "</div>" +
        "</div>" +
      "</div>" +
      '<p class="desc">' + esc(app.description || "") + "</p>";
    if (command) {
      html += '<div class="app-meta"><span>Command: <code>' + esc(command) + "</code></span>" +
        (v.date ? "<span>Released " + esc(String(v.date).slice(0, 10)) + "</span>" : "") + "</div>";
    }
    if (app.install_command) {
      html += '<div class="install-line"><span>Install command</span><code>' + esc(app.install_command) + "</code></div>";
    }
    html += '<div class="build-row"><div class="actions">';
    if (installed && page) {
      html += '<a class="btn small" href="' + esc(page) + '">Open</a>';
      if (app.can_install) {
        html += '<button class="btn small secondary" data-action="install" data-key="' + esc(app.key) + '"' +
          (busy ? " disabled" : "") + ">Reinstall</button>";
      }
    } else if (app.can_install) {
      html += '<button class="btn small" data-action="install" data-key="' + esc(app.key) + '"' +
        (busy ? " disabled" : "") + ">" + (busy ? "Working…" : "Install") + "</button>";
    } else if (installed) {
      html += '<span class="muted">Installed. Run <code>' + esc(command) + "</code> in a-Shell.</span>";
    } else {
      html += '<span class="muted">No install command in this source.</span>';
    }
    html += "</div></div></article>";
  }
  html += "</section>";

  if (actionError) html += '<p class="page-error">' + esc(actionError) + "</p>";
  $("content").innerHTML = html;
}

async function pollNow() {
  try {
    const next = await api("api/state");
    if (!next || !next.source) throw new Error("bad state");
    netDown = false;
    state = next;
    const sig = JSON.stringify(next) + "|" + actionError;
    if (sig !== rendered) {
      rendered = sig;
      render();
    }
  } catch (e) {
    netDown = true;
    rendered = "";
    render();
  }
}

async function act(action, extra) {
  actionError = "";
  try {
    const res = await api("api/action", Object.assign({ action: action }, extra || {}));
    if (!res || res.ok !== true) actionError = (res && res.message) || "The action did not start.";
  } catch (e) {
    actionError = "Could not reach the local server.";
  }
  rendered = "";
  await pollNow();
}

$("content").addEventListener("click", (event) => {
  const btn = event.target.closest("button[data-action]");
  if (!btn || btn.disabled) return;
  const action = btn.dataset.action;
  if (action === "refresh") act("refresh");
  else if (action === "install") act("install", { key: btn.dataset.key });
});

async function loop() {
  await pollNow();
  setTimeout(loop, 1000);
}

loop();
