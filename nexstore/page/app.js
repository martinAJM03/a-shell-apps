"use strict";

// Every route is under the random key in the page's address, e.g. /<key>/.
const base = location.pathname;
const TABS = ["sources", "library", "certificates", "settings"];
const BOOL_KEYS = [
  "ppq_protection", "dynamic_protection", "file_sharing", "itunes_file_sharing",
  "pro_motion", "game_mode", "ipad_fullscreen", "remove_url_scheme",
  "remove_provisioning", "change_language_files", "inject_into_extensions",
  "experiment_support_liquid_glass", "experiment_replace_substrate_with_ellekit",
  "post_install_app_after_signed", "post_delete_app_after_signed",
];

let state = null;
let renderedSig = "";
let contentRenderedSig = "";
let actionError = "";
let notice = "";
let noticeTimer = null;
let netDown = false;

let tab = (new URLSearchParams(location.search).get("tab") || sessionStorage.getItem("nexstore.tab") || "sources").toLowerCase();
if (!TABS.includes(tab)) tab = "sources";

let sourceView = sessionStorage.getItem("nexstore.sourceView") || "";
let certMode = sessionStorage.getItem("nexstore.certMode") || "installed";
let catalogFilter = "all";
let catalogSearch = "";
let certQuery = "";
let libFilter = "all";
let libQuery = "";
let sourceQuery = "";
const expandedGroups = new Set();
let sheet = null;
let settingsBuilt = false;
let settingsSig = "";
let featuredAsked = false;

const $ = (id) => document.getElementById(id);

function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function fmtSize(size) {
  const value = Number(size) || 0;
  if (!value) return "";
  if (value < 1024) return value + " B";
  if (value < 1048576) return (value / 1024).toFixed(1) + " KB";
  if (value < 1073741824) return (value / 1048576).toFixed(1) + " MB";
  return (value / 1073741824).toFixed(2) + " GB";
}

function fmtDate(ts) {
  if (!ts) return "never";
  try { return new Date(Number(ts) * 1000).toLocaleString(); } catch (e) { return ""; }
}

function fmtWhen(ts) {
  if (!ts) return "never";
  try { return new Date(Number(ts) * 1000).toLocaleDateString(); } catch (e) { return ""; }
}

function shortDate(text) {
  return String(text || "").slice(0, 10);
}

function viaLabel(via) {
  if (via === "GitHub" || via === "source") return via;
  if (via === "bundled copy") return "bundled copy";
  return via || "not pulled";
}

function signerLabel(signer) {
  if (signer === "zsign") return "zsign";
  if (signer === "prepared") return "profile attached";
  if (signer === "modify") return "modified only";
  return signer || "";
}

function busyAttr() {
  return state && state.task ? " disabled" : "";
}

function iconHTML(opts) {
  const name = (opts && opts.name) || "?";
  const letter = esc(name.trim().slice(0, 1).toUpperCase() || "?");
  const tint = opts && /^#[0-9a-fA-F]{6}$/.test(opts.tint || "") ? opts.tint : "#1e4ed8";
  const size = opts && opts.size ? " " + opts.size : "";
  let img = "";
  if (opts && opts.uuid) {
    img = '<img src="' + esc(base + "api/icon/" + opts.uuid) + '" alt="" onerror="this.remove()">';
  } else if (opts && opts.url) {
    img = '<img src="' + esc(opts.url) + '" alt="" loading="lazy" onerror="this.remove()">';
  }
  return '<div class="app-icon' + size + '" style="background:' + tint + '"><span class="letter">' + letter + "</span>" + img + "</div>";
}

function setNotice(text) {
  notice = text;
  if (noticeTimer) clearTimeout(noticeTimer);
  if (text) noticeTimer = setTimeout(() => { notice = ""; renderBanners(); }, 3000);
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

async function act(action, extra, opts) {
  opts = opts || {};
  if (!opts.sheet) actionError = "";
  let ok = false;
  let message = "";
  try {
    const res = await api("api/action", Object.assign({ action: action }, extra || {}));
    ok = !!(res && res.ok === true);
    if (!ok) message = (res && res.message) || "The action did not start.";
  } catch (e) {
    message = "Could not reach the local server.";
  }
  if (!ok) {
    if (opts.sheet) sheetError(message); else actionError = message;
  } else {
    if (opts.closeSheet) closeSheet();
    if (opts.notice) setNotice(opts.notice);
    if (opts.onOk) opts.onOk();
  }
  contentRenderedSig = "";
  await pollNow();
  return ok;
}

// ------------------------------------------------------------------ state lookup

function sourceByUrl(url) {
  return (state && state.sources || []).find((s) => s.url === url) || null;
}

function certByUuid(uuid) {
  return (state && state.certificates || []).find((c) => c.uuid === uuid) || null;
}

function libraryApp(uuid, kind) {
  if (!state) return null;
  const list = kind === "signed" ? state.signed : state.imported;
  return (list || []).find((a) => a.uuid === uuid) || null;
}

// ------------------------------------------------------------------ banners and tabs

function renderBanners() {
  const statusEl = $("status");
  const taskEl = $("task-banner");
  const result = state && state.result;
  if (result) {
    statusEl.hidden = false;
    statusEl.className = "banner " + (result.warning ? "warn" : (result.ok ? "ok" : "err"));
    statusEl.innerHTML = '<div class="banner-text"><b>' + esc(result.title || "") + "</b><span>" + esc(result.message || "") + "</span>" +
      (result.output ? '<pre class="output">' + esc(result.output) + "</pre>" : "") +
      '</div><button type="button" class="banner-close" data-action="dismiss-result" aria-label="Close">×</button>';
  } else if (netDown) {
    statusEl.hidden = false;
    statusEl.className = "banner err";
    statusEl.innerHTML = '<div class="banner-text"><b>Reconnecting…</b><span>The local server did not answer. The page keeps trying.</span></div>';
  } else if (actionError) {
    statusEl.hidden = false;
    statusEl.className = "banner err";
    statusEl.innerHTML = '<div class="banner-text"><b>Action failed</b><span>' + esc(actionError) + "</span></div>" +
      '<button type="button" class="banner-close" data-action="clear-error" aria-label="Close">×</button>';
  } else if (notice) {
    statusEl.hidden = false;
    statusEl.className = "banner ok";
    statusEl.innerHTML = '<div class="banner-text"><b>' + esc(notice) + "</b></div>";
  } else {
    statusEl.hidden = true;
    statusEl.innerHTML = "";
  }
  const task = state && state.task;
  if (task) {
    taskEl.hidden = false;
    const pct = typeof task.progress === "number" ? Math.max(0, Math.min(100, task.progress)) : null;
    taskEl.innerHTML = '<span class="spinner dark"></span><div class="banner-text"><b>' + esc(task.title || "Working…") +
      "</b><span>" + esc(task.step || "") + "</span>" +
      (pct !== null ? '<div class="progress"><i style="width:' + pct + '%"></i></div>' : "") + "</div>";
  } else {
    taskEl.hidden = true;
    taskEl.innerHTML = "";
  }
}

function renderTabs() {
  for (const button of document.querySelectorAll("#tabs .tab")) {
    const active = button.dataset.tab === tab;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  }
}

function contentSig() {
  return [
    tab, sourceView, libFilter, libQuery, sourceQuery, certMode, certQuery,
    catalogFilter, catalogSearch, Array.from(expandedGroups).sort().join(","),
    state ? state.rev : -1,
    state && state.task ? state.task.id : 0,
  ].join("|");
}

function render() {
  renderBanners();
  renderTabs();
  if (!state) return;
  if (tab === "settings") {
    renderSettings(false);
    return;
  }
  const sig = contentSig();
  if (sig !== contentRenderedSig) {
    contentRenderedSig = sig;
    renderContent();
  }
}

function renderContent() {
  const el = $("content");
  const active = document.activeElement;
  let searchKey = null;
  let selStart = null;
  let selEnd = null;
  if (active && active.dataset && active.dataset.search) {
    searchKey = active.dataset.search;
    selStart = active.selectionStart;
    selEnd = active.selectionEnd;
  }
  if (tab === "sources") el.innerHTML = sourcesHTML();
  else if (tab === "library") el.innerHTML = libraryHTML();
  else if (tab === "certificates") el.innerHTML = certificatesHTML();
  if (searchKey) {
    const again = el.querySelector('[data-search="' + searchKey + '"]');
    if (again) {
      again.focus();
      try { again.setSelectionRange(selStart, selEnd); } catch (e) {}
    }
  }
}

function forceContent() {
  contentRenderedSig = "";
  if (tab !== "settings") renderContent();
  else { settingsBuilt = false; renderSettings(true); }
}

function switchTab(next) {
  if (!TABS.includes(next)) return;
  tab = next;
  sessionStorage.setItem("nexstore.tab", tab);
  contentRenderedSig = "";
  settingsBuilt = false;
  render();
}

// ------------------------------------------------------------------ Sources

function appRowHTML(app, src) {
  const latest = (app.versions || [])[0] || {};
  const size = fmtSize(latest.size || app.size || 0);
  const tags = [];
  if (app.beta) tags.push('<span class="tag warn">Beta</span>');
  if (app.downloaded) tags.push('<span class="tag ok">Downloaded</span>');
  return '<article class="app">' +
    '<div class="app-top">' +
      iconHTML({ name: app.name, tint: app.tint, url: app.icon_url }) +
      '<div class="app-info">' +
        '<div class="app-title"><h3>' + esc(app.name) + '</h3><span class="ver">' + esc(latest.version || "—") + "</span>" + tags.join("") + "</div>" +
        '<div class="dev">' + esc(app.developer || "") + (app.subtitle ? " · " + esc(app.subtitle) : "") + "</div>" +
        '<div class="app-meta"><span class="mono">' + esc(app.bundle_id) + "</span>" +
          (size ? "<span>" + esc(size) + "</span>" : "") +
          (src ? "<span>" + esc(src.name) + "</span>" : "") + "</div>" +
      "</div>" +
    "</div>" +
    '<div class="build-row"><div class="row-actions">' +
      '<button type="button" class="btn small secondary" data-action="app-detail" data-source="' + esc(src ? src.url : "") + '" data-key="' + esc(app.key) + '">Details</button>' +
      '<button type="button" class="btn small" data-action="get-app" data-source="' + esc(src ? src.url : "") + '" data-key="' + esc(app.key) + '"' + busyAttr() + ">" +
        (app.downloaded ? "Download Again" : "Get") + "</button>" +
    "</div></div>" +
  "</article>";
}

function newsHTML(items) {
  if (!items || !items.length) return "";
  let html = "";
  for (const item of items.slice(0, 12)) {
    html += '<div class="app"><div class="app-title"><h3>' + esc(item.title || "") + "</h3>" +
      (item.date ? '<span class="ver">' + esc(shortDate(item.date)) + "</span>" : "") + "</div>" +
      (item.caption ? '<p class="desc">' + esc(item.caption) + "</p>" : "") +
      (item.url ? '<div class="app-meta"><a class="mono" href="' + esc(item.url) + '" target="_blank" rel="noopener">' + esc(item.url) + "</a></div>" : "") +
      "</div>";
  }
  return html;
}

function sourceDetailHTML(src) {
  const query = sourceQuery.trim().toLowerCase();
  const apps = (src.apps || []).filter((app) => {
    if (!query) return true;
    return [app.name, app.developer, app.bundle_id, app.subtitle].some((value) => String(value || "").toLowerCase().includes(query));
  });
  let html = '<section class="card">' +
    '<div class="row-actions" style="margin:0 0 10px"><button type="button" class="btn small secondary" data-action="back-sources">‹ Sources</button>' +
      '<button type="button" class="btn small secondary" data-action="refresh-source" data-url="' + esc(src.url) + '"' + busyAttr() + ">Refresh</button></div>" +
    '<div class="app-top">' +
      iconHTML({ name: src.name, tint: src.tint, url: src.icon_url, size: "lg" }) +
      '<div class="app-info"><div class="app-title"><h3>' + esc(src.name) + "</h3></div>" +
        (src.subtitle ? '<div class="dev">' + esc(src.subtitle) + "</div>" : "") +
        '<div class="app-meta"><span>' + (src.app_count || 0) + " app" + ((src.app_count || 0) === 1 ? "" : "s") + "</span>" +
        (src.fetched_at ? "<span>Updated " + esc(fmtWhen(src.fetched_at)) + "</span>" : "<span>Not pulled yet</span>") + "</div>" +
      "</div>" +
    "</div>" +
    (src.description ? '<p class="desc">' + esc(src.description) + "</p>" : "") +
    (src.website ? '<div class="app-meta"><a class="mono" href="' + esc(src.website) + '" target="_blank" rel="noopener">' + esc(src.website) + "</a></div>" : "") +
    (src.error ? '<p class="note">' + esc(src.error) + "</p>" : "") +
    (src.note ? '<p class="note">' + esc(src.note) + "</p>" : "") +
    "</section>";
  const news = src.news || [];
  if (news.length) {
    html += '<section class="card"><div class="card-head"><h2>News</h2><span class="count">' + news.length + "</span></div>" + newsHTML(news) + "</section>";
  }
  html += '<section class="card"><div class="card-head"><h2>Apps</h2><span class="count">' + apps.length + "</span></div>" +
    '<input class="searchbar" type="text" inputmode="search" placeholder="Search apps" value="' + esc(sourceQuery) + '" data-search="source" autocapitalize="off" autocorrect="off" spellcheck="false">' +
    (apps.length ? apps.map((app) => appRowHTML(app, src)).join("") : '<p class="muted" style="margin-top:12px">' + (src.apps.length ? "No apps match." : "No apps in this source yet.") + "</p>") +
    "</section>";
  return html;
}

function allSourcesHTML() {
  const query = sourceQuery.trim().toLowerCase();
  const rows = [];
  const news = [];
  for (const src of state.sources || []) {
    for (const item of src.news || []) news.push(Object.assign({ source_name: src.name }, item));
    for (const app of src.apps || []) rows.push({ app: app, src: src });
  }
  const filtered = rows.filter(({ app }) => {
    if (!query) return true;
    return [app.name, app.developer, app.bundle_id, app.subtitle].some((value) => String(value || "").toLowerCase().includes(query));
  }).sort((a, b) => String(a.app.name || "").localeCompare(String(b.app.name || "")));
  let html = '<section class="card">' +
    '<div class="row-actions" style="margin:0 0 10px"><button type="button" class="btn small secondary" data-action="back-sources">‹ Sources</button></div>' +
    '<div class="card-head" style="margin:0"><h2>All Repositories</h2><span class="count">' + filtered.length + " apps</span></div>" +
    '<input class="searchbar" type="text" inputmode="search" placeholder="Search apps" value="' + esc(sourceQuery) + '" data-search="source" autocapitalize="off" autocorrect="off" spellcheck="false">' +
    "</section>";
  if (news.length) {
    html += '<section class="card"><div class="card-head"><h2>News</h2><span class="count">' + news.length + "</span></div>" + newsHTML(news) + "</section>";
  }
  html += '<section class="card">' +
    (filtered.length ? filtered.map(({ app, src }) => appRowHTML(app, src)).join("") : '<p class="muted">No apps yet. Add a source and refresh it.</p>') +
    "</section>";
  return html;
}

function sourcesHTML() {
  if (!state) return "";
  const sources = state.sources || [];
  if (sourceView === "all") return allSourcesHTML();
  if (sourceView) {
    const src = sourceByUrl(sourceView);
    if (src) return sourceDetailHTML(src);
    sourceView = "";
    sessionStorage.removeItem("nexstore.sourceView");
  }
  let html = '<section class="card">' +
    '<div class="card-head"><h2>Sources</h2><span class="count">' + sources.length + "</span></div>" +
    '<div class="row-actions" style="margin-top:0">' +
      '<button type="button" class="btn small" data-action="open-add-source">Add Source</button>' +
      '<button type="button" class="btn small secondary" data-action="refresh-all"' + busyAttr() + ">Refresh All</button>" +
    "</div>" +
    '<p class="muted" style="margin-top:10px">AltSource repositories. Tap a source to see its apps and download an IPA into the Library.</p>' +
    "</section>";
  if (!sources.length) {
    html += '<section class="card"><div class="empty"><h3>No Sources</h3><p>Add an AltSource repository to get apps.</p>' +
      '<button type="button" class="btn" data-action="open-add-source">Add Source</button></div></section>';
    return html;
  }
  html += '<section class="card source-card" data-action="open-source" data-url="all" role="button" tabindex="0">' +
    '<div class="source-top">' +
      iconHTML({ name: "Repositories", tint: "#1e4ed8" }) +
      '<div class="app-info"><div class="app-title"><h3>All Repositories</h3></div><div class="dev">See all apps from your sources</div>' +
        '<div class="app-meta"><span>' + sources.reduce((sum, s) => sum + (s.app_count || 0), 0) + " apps</span></div></div>" +
      '<span class="chev">›</span>' +
    "</div></section>";
  for (const src of sources) {
    const count = src.app_count || 0;
    html += '<article class="card">' +
      '<div class="source-top">' +
        iconHTML({ name: src.name, tint: src.tint, url: src.icon_url }) +
        '<div class="app-info" data-action="open-source" data-url="' + esc(src.url) + '" role="button" tabindex="0">' +
          '<div class="app-title"><h3>' + esc(src.name) + "</h3></div>" +
          '<div class="dev">' + esc(src.subtitle || src.identifier || src.url) + "</div>" +
          '<div class="app-meta"><span>' + count + " app" + (count === 1 ? "" : "s") + "</span>" +
            (src.fetched_at ? "<span>Updated " + esc(fmtWhen(src.fetched_at)) + "</span>" : "<span>Not pulled yet</span>") +
            (src.via ? '<span class="tag ' + (src.via === "bundled copy" ? "fallback" : "live") + '">' + esc(viaLabel(src.via)) + "</span>" : "") +
          "</div>" +
        "</div>" +
      "</div>" +
      (src.error ? '<p class="note">' + esc(src.error) + "</p>" : "") +
      (src.note ? '<p class="note">' + esc(src.note) + "</p>" : "") +
      '<div class="row-actions">' +
        '<button type="button" class="btn small" data-action="open-source" data-url="' + esc(src.url) + '">View Apps</button>' +
        '<button type="button" class="btn small secondary" data-action="refresh-source" data-url="' + esc(src.url) + '"' + busyAttr() + ">Refresh</button>" +
        '<button type="button" class="btn small danger" data-action="remove-source" data-url="' + esc(src.url) + '"' + busyAttr() + ">Remove</button>" +
      "</div>" +
      "</article>";
  }
  return html;
}

// ------------------------------------------------------------------ Library

function signedCardHTML(app) {
  const cert = app.certificate_name || "No certificate";
  const tags = [];
  if (app.installed) tags.push('<span class="tag ok">Installed</span>');
  else tags.push('<span class="tag">Not installed</span>');
  if (app.signer) tags.push('<span class="tag ' + (app.signer === "zsign" ? "ok" : "accent") + '">' + esc(signerLabel(app.signer)) + "</span>");
  return '<article class="app">' +
    '<div class="app-top">' +
      iconHTML({ name: app.name, uuid: app.has_icon ? app.uuid : "", size: "sm" }) +
      '<div class="app-info">' +
        '<div class="app-title"><h3>' + esc(app.name) + '</h3><span class="ver">' + esc(app.version || "—") + "</span>" + tags.join("") + "</div>" +
        '<div class="app-meta"><span class="mono">' + esc(app.identifier) + "</span></div>" +
        '<div class="dev">' + esc(cert) + " · signed " + esc(fmtWhen(app.signed_at || app.date)) +
          (app.installed_at ? " · installed " + esc(fmtWhen(app.installed_at)) : "") + "</div>" +
      "</div>" +
    "</div>" +
    '<div class="build-row"><div class="row-actions">' +
      '<button type="button" class="btn small" data-action="install-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">" +
        (app.installed ? "Install Again" : "Install") + "</button>" +
      '<button type="button" class="btn small secondary" data-action="app-info" data-kind="signed" data-uuid="' + esc(app.uuid) + '">Info</button>' +
      '<button type="button" class="btn small danger" data-action="delete-app" data-kind="signed" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Delete</button>" +
    "</div></div>" +
  "</article>";
}

function importedCardHTML(app) {
  return '<article class="app">' +
    '<div class="app-top">' +
      iconHTML({ name: app.name, uuid: app.has_icon ? app.uuid : "", size: "sm" }) +
      '<div class="app-info">' +
        '<div class="app-title"><h3>' + esc(app.name) + '</h3><span class="ver">' + esc(app.version || "—") + '</span><span class="tag">Imported</span></div>' +
        '<div class="app-meta"><span class="mono">' + esc(app.identifier) + "</span></div>" +
        '<div class="dev">Added ' + esc(fmtWhen(app.date)) + (app.source ? " · " + esc(shortSource(app.source)) : "") + "</div>" +
      "</div>" +
    "</div>" +
    '<div class="build-row"><div class="row-actions">' +
      '<button type="button" class="btn small" data-action="sign-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Sign</button>" +
      '<button type="button" class="btn small secondary" data-action="app-info" data-kind="imported" data-uuid="' + esc(app.uuid) + '">Info</button>' +
      '<button type="button" class="btn small danger" data-action="delete-app" data-kind="imported" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Delete</button>" +
    "</div></div>" +
  "</article>";
}

function shortSource(source) {
  if (!source) return "";
  if (/^https?:\/\//i.test(source)) {
    try { return new URL(source).hostname; } catch (e) { return source; }
  }
  return source;
}

function libraryHTML() {
  const signed = state.signed || [];
  const imported = state.imported || [];
  const query = libQuery.trim().toLowerCase();
  const match = (app) => {
    if (!query) return true;
    return [app.name, app.identifier, app.version, app.certificate_name].some((value) => String(value || "").toLowerCase().includes(query));
  };
  const showSigned = libFilter !== "imported";
  const showImported = libFilter !== "signed";
  const signedList = showSigned ? signed.filter(match) : [];
  const importedList = showImported ? imported.filter(match) : [];
  let html = '<section class="card">' +
    '<div class="card-head"><h2>Library</h2><span class="count">' + (signed.length + imported.length) + " apps</span></div>" +
    '<div class="row-actions" style="margin-top:0">' +
      '<button type="button" class="btn small" data-action="open-import">Import IPA</button>' +
      '<button type="button" class="btn small secondary" data-action="refresh-all"' + busyAttr() + ">Refresh Sources</button>" +
    "</div>" +
    '<div class="segmented">' +
      ["all", "signed", "imported"].map((mode) => '<button type="button" class="' + (libFilter === mode ? "active" : "") + '" data-action="lib-filter" data-filter="' + mode + '">' +
        (mode === "all" ? "All" : mode === "signed" ? "Signed (" + signed.length + ")" : "Imported (" + imported.length + ")") + "</button>").join("") +
    "</div>" +
    '<input class="searchbar" type="text" inputmode="search" placeholder="Search apps" value="' + esc(libQuery) + '" data-search="lib" autocapitalize="off" autocorrect="off" spellcheck="false">' +
    "</section>";
  if (!signed.length && !imported.length) {
    html += '<section class="card"><div class="empty"><h3>No Apps</h3>' +
      "<p>Download an app from a source or import an IPA file. Then sign it with a certificate.</p>" +
      '<button type="button" class="btn" data-action="open-import">Import IPA</button></div></section>';
    return html;
  }
  if (showSigned) {
    html += '<section class="card"><div class="card-head"><h2>Signed</h2><span class="count">' + signedList.length + "</span></div>" +
      (signedList.length ? signedList.map(signedCardHTML).join("") : '<p class="muted">No signed apps match.</p>') + "</section>";
  }
  if (showImported) {
    html += '<section class="card"><div class="card-head"><h2>Imported</h2><span class="count">' + importedList.length + "</span></div>" +
      (importedList.length ? importedList.map(importedCardHTML).join("") : '<p class="muted">No imported apps match.</p>') + "</section>";
  }
  return html;
}

// ------------------------------------------------------------------ Certificates

function certStatusTag(status, title) {
  const cls = status === "signed" ? "ok" : (status === "unknown" ? "warn" : "err");
  return '<span class="tag ' + cls + '">' + esc(title || status) + "</span>";
}

function certCardHTML(cert) {
  const pills = [];
  if (cert.is_default) pills.push('<span class="tag accent">Default</span>');
  pills.push(certStatusTag(cert.status, cert.status_title));
  const apple = cert.apple_status || {};
  if (apple.status && apple.status !== "unknown") {
    pills.push('<span class="tag ' + (apple.status === "signed" ? "ok" : "err") + '">Apple: ' + esc(apple.raw || apple.status) + "</span>");
  }
  if (cert.expiration_text) {
    const warn = typeof cert.days_left === "number" && cert.days_left <= 14;
    pills.push('<span class="tag ' + (cert.days_left !== null && cert.days_left <= 0 ? "err" : warn ? "warn" : "") + '">' + esc(cert.expiration_text) + "</span>");
  }
  if (cert.ppq_check) pills.push('<span class="tag err">PPQCheck</span>');
  if (cert.signed_count) pills.push('<span class="tag">' + cert.signed_count + " signed app" + (cert.signed_count === 1 ? "" : "s") + "</span>");
  const origin = cert.source === "NexCerts" && cert.nexcerts_id != null ? "NexCerts #" + cert.nexcerts_id : (cert.origin || "Certificate files");
  return '<article class="cert-row">' +
    '<div class="app-top">' +
      iconHTML({ name: cert.display_name, tint: "#1e4ed8" }) +
      '<div class="app-info">' +
        '<div class="cert-name">' + esc(cert.display_name) + "</div>" +
        '<div class="dev">' + esc(cert.subtitle || cert.team_name || "") + "</div>" +
        '<div class="pills">' + pills.join("") + "</div>" +
        '<div class="app-meta"><span>' + esc(origin) + "</span>" + (cert.team_name ? "<span>" + esc(cert.team_name) + "</span>" : "") + "</div>" +
      "</div>" +
    "</div>" +
    '<div class="build-row"><div class="row-actions">' +
      (cert.is_default ? "" : '<button type="button" class="btn small" data-action="cert-select" data-uuid="' + esc(cert.uuid) + '"' + busyAttr() + '>Make Default</button>') +
      '<button type="button" class="btn small secondary" data-action="cert-info" data-uuid="' + esc(cert.uuid) + '">Info</button>' +
      '<button type="button" class="btn small secondary" data-action="cert-status" data-uuid="' + esc(cert.uuid) + '"' + busyAttr() + '>Refresh Status</button>' +
      '<button type="button" class="btn small danger" data-action="cert-delete" data-uuid="' + esc(cert.uuid) + '"' + busyAttr() + '>Delete</button>' +
    "</div></div>" +
  "</article>";
}

function catalogItemHTML(item) {
  const imported = (state.cert_catalog.imported_ids || []).includes(Number(item.id));
  const name = item.name || item.display_name || "";
  const nickname = item.nickname && item.nickname !== name ? '<span class="dev">Nickname: ' + esc(item.nickname) + "</span>" : "";
  return '<div class="cert-row">' +
    '<div class="app-top">' +
      '<div class="app-info">' +
        '<div class="cert-name">#' + esc(item.id) + " · " + esc(name) + "</div>" +
        nickname +
        '<div class="pills">' + certStatusTag(item.status, item.status_title) +
          (item.valid_to ? '<span class="tag">Valid to ' + esc(shortDate(item.valid_to)) + "</span>" : "") + "</div>" +
        '<div class="app-meta"><span class="mono">' + esc(item.subtitle || "") + "</span></div>" +
      "</div>" +
    "</div>" +
    '<div class="build-row"><div class="row-actions">' +
      (imported
        ? '<span class="tag ok">Installed</span>'
        : '<button type="button" class="btn small" data-action="cert-import" data-id="' + esc(item.id) + '"' + busyAttr() + ">Import</button>") +
    "</div></div>" +
  "</div>";
}

function catalogHTML() {
  const catalog = state.cert_catalog || { items: [], sections: [] };
  const items = catalog.items || [];
  let html = '<section class="card">' +
    '<div class="card-head"><h2>NexCerts</h2><span class="count">' + (catalog.count || items.length) + "</span></div>" +
    '<div class="row-actions" style="margin-top:0">' +
      '<button type="button" class="btn small" data-action="cert-catalog-refresh"' + busyAttr() + ">Refresh NexCerts</button>" +
      '<button type="button" class="btn small secondary" data-action="cert-mode" data-mode="installed">Installed Certificates</button>' +
    "</div>" +
    (catalog.note ? '<p class="note">' + esc(catalog.note) + "</p>" : "") +
    (catalog.fetched_at ? '<div class="app-meta"><span>Via ' + esc(catalog.via || "NexCerts API") + "</span><span>Pulled " + esc(fmtWhen(catalog.fetched_at)) + "</span></div>" : "") +
    '<input class="searchbar" type="text" inputmode="search" placeholder="Search certificates" value="' + esc(catalogSearch) + '" data-search="catalog" autocapitalize="off" autocorrect="off" spellcheck="false">' +
    '<div class="chips">' +
      [["all", "All"], ["signed", "Signed"], ["revoked", "Revoked"], ["expired", "Expired"]].map(([value, label]) =>
        '<button type="button" class="chip ' + (catalogFilter === value ? "active" : "") + '" data-action="catalog-filter" data-filter="' + value + '">' + label + "</button>").join("") +
    "</div>" +
    "</section>";
  if (!items.length) {
    html += '<section class="card"><div class="empty"><h3>No Catalog Yet</h3>' +
      "<p>Pull the NexCerts list to import a certificate pair.</p>" +
      '<button type="button" class="btn" data-action="cert-catalog-refresh"' + busyAttr() + ">Pull NexCerts</button></div></section>";
    return html;
  }
  const query = catalogSearch.trim().toLowerCase();
  const filtered = items.filter((item) => {
    if (catalogFilter !== "all" && item.status !== catalogFilter) return false;
    if (!query) return true;
    return [item.name, item.nickname, item.folder_name, String(item.id)].some((value) => String(value || "").toLowerCase().includes(query));
  });
  html += '<section class="card">';
  if (!filtered.length) {
    html += '<p class="muted">No certificates match.</p>';
  } else if (catalogFilter === "all" && !query) {
    for (const section of catalog.sections || []) {
      if (section.is_group) {
        const open = expandedGroups.has(section.id);
        html += '<div class="group-row" data-action="toggle-group" data-group="' + esc(section.id) + '" role="button" tabindex="0">' +
          '<div class="app-info"><div class="group-title">' + esc(section.title) + "</div>" +
          '<div class="dev">' + esc(section.subtitle || "") + "</div>" +
          '<div class="pills">' + certStatusTag(section.status, section.status_title) + "</div></div>" +
          '<span class="chev">' + (open ? "⌄" : "›") + "</span></div>";
        if (open) {
          for (const item of section.certificates) html += catalogItemHTML(item);
        }
      } else {
        html += catalogItemHTML(section.certificates[0]);
      }
    }
  } else {
    for (const item of filtered) html += catalogItemHTML(item);
  }
  html += "</section>";
  return html;
}

function certificatesHTML() {
  const certificates = state.certificates || [];
  const query = certQuery.trim().toLowerCase();
  const filtered = certificates.filter((cert) => {
    if (!query) return true;
    return [cert.display_name, cert.name, cert.nickname, cert.team_name, cert.app_id_name, cert.origin].some((value) => String(value || "").toLowerCase().includes(query));
  });
  let html = '<section class="card">' +
    '<div class="card-head"><h2>Certificates</h2><span class="count">' + certificates.length + " installed</span></div>" +
    '<div class="segmented">' +
      '<button type="button" class="' + (certMode === "installed" ? "active" : "") + '" data-action="cert-mode" data-mode="installed">Installed</button>' +
      '<button type="button" class="' + (certMode === "catalog" ? "active" : "") + '" data-action="cert-mode" data-mode="catalog">NexCerts</button>' +
    "</div>";
  if (certMode === "installed") {
    html += '<div class="row-actions">' +
      '<button type="button" class="btn small" data-action="open-add-cert">Add Certificate</button>' +
      '<button type="button" class="btn small secondary" data-action="cert-mode" data-mode="catalog">Official (NexCerts)</button>' +
    "</div>" +
    '<input class="searchbar" type="text" inputmode="search" placeholder="Search certificates" value="' + esc(certQuery) + '" data-search="cert" autocapitalize="off" autocorrect="off" spellcheck="false">' +
    "</section>";
    if (!certificates.length) {
      html += '<section class="card"><div class="empty"><h3>No Certificates</h3>' +
        "<p>Import a certificate from NexCerts or from certificate files to sign apps.</p>" +
        '<button type="button" class="btn" data-action="open-add-cert">Import Certificate</button></div></section>';
    } else {
      html += '<section class="card">' +
        (filtered.length ? filtered.map(certCardHTML).join("") : '<p class="muted">No certificates match.</p>') +
        "</section>";
    }
    return html;
  }
  html += "</section>";
  return html + catalogHTML();
}

// ------------------------------------------------------------------ Settings

function selOptions(value, pairs) {
  return pairs.map(([val, label]) => '<option value="' + esc(val) + '"' + (String(value) === String(val) ? " selected" : "") + ">" + esc(label) + "</option>").join("");
}

function optText(prefix, key, label, value, placeholder, hint) {
  return '<label class="field"><span>' + esc(label) + '</span><input type="text" id="' + prefix + key + '" value="' + esc(value == null ? "" : value) + '" placeholder="' + esc(placeholder || "") + '" autocapitalize="off" autocorrect="off" spellcheck="false">' +
    (hint ? '<small class="hint">' + esc(hint) + "</small>" : "") + "</label>";
}

function optSelect(prefix, key, label, value, pairs, hint) {
  return '<label class="field"><span>' + esc(label) + '</span><select id="' + prefix + key + '">' + selOptions(value, pairs) + "</select>" +
    (hint ? '<small class="hint">' + esc(hint) + "</small>" : "") + "</label>";
}

function optCheck(key, label, checked, hint, prefix) {
  return '<label class="toggle"><input type="checkbox" id="' + (prefix || "set-") + key + '"' + (checked ? " checked" : "") + ">" +
    '<span class="toggle-text"><span class="toggle-title">' + esc(label) + "</span>" +
    (hint ? '<span class="toggle-hint">' + esc(hint) + "</span>" : "") + "</span></label>";
}

function optList(prefix, key, label, list, placeholder, hint) {
  const value = Array.isArray(list) ? list.join("\n") : "";
  return '<label class="field"><span>' + esc(label) + '</span><textarea id="' + prefix + key + '" rows="3" placeholder="' + esc(placeholder || "") + '">' + esc(value) + "</textarea>" +
    (hint ? '<small class="hint">' + esc(hint) + "</small>" : "") + "</label>";
}

function optMap(prefix, key, label, map, placeholder, hint) {
  const value = map && typeof map === "object" ? Object.keys(map).map((k) => k + "=" + map[k]).join("\n") : "";
  return '<label class="field"><span>' + esc(label) + '</span><textarea id="' + prefix + key + '" rows="2" placeholder="' + esc(placeholder || "") + '">' + esc(value) + "</textarea>" +
    (hint ? '<small class="hint">' + esc(hint) + "</small>" : "") + "</label>";
}

function optionsFormHTML(prefix, o, includeCert) {
  o = o || {};
  const appearance = [["default", "Default"], ["Light", "Light"], ["Dark", "Dark"]];
  const minimum = [["default", "Default"], ["16.0", "iOS 16.0"], ["15.0", "iOS 15.0"], ["14.0", "iOS 14.0"], ["13.0", "iOS 13.0"], ["12.0", "iOS 12.0"]];
  const signing = [["default", "Sign with the certificate"], ["onlyModify", "Modify only (no signing)"]];
  const injectPath = [["@executable_path", "@executable_path"], ["@rpath", "@rpath"]];
  const injectFolder = [["/", "App root ( / )"], ["/Frameworks/", "Frameworks folder ( /Frameworks/ )"]];
  let html = '<div class="settings-block"><p class="section-label">App changes</p>' +
    "<div class='two-col'>" +
      optText(prefix, "app_name", "Name", o.app_name, "Keep the app's name", "") +
      optText(prefix, "app_version", "Version", o.app_version, "Keep the app's version", "") +
    "</div>" +
    optText(prefix, "app_identifier", "Bundle identifier", o.app_identifier, "Keep the app's identifier", "Replaces the bundle id and its extensions' prefix.") +
    "<div class='two-col'>" +
      optSelect(prefix, "app_appearance", "Appearance", o.app_appearance || "default", appearance, "") +
      optSelect(prefix, "minimum_app_requirement", "Minimum iOS", o.minimum_app_requirement || "default", minimum, "") +
    "</div>" +
    optSelect(prefix, "signing_option", "Signing option", o.signing_option || "default", signing, "") +
    "</div>";
  html += '<div class="settings-block"><p class="section-label">Protection</p>' +
    optText(prefix, "ppq_string", "PPQ string", o.ppq_string, "Random 6 characters", "Added to the bundle id when PPQ protection is on and the certificate passes PPQCheck.") +
    optCheck("ppq_protection", "PPQ Protection", !!o.ppq_protection, "Append the PPQ string to the bundle id.", prefix) +
    optCheck("dynamic_protection", "Dynamic Protection", !!o.dynamic_protection, "Append a fresh random suffix on every signing.", prefix) +
    "</div>";
  html += '<div class="settings-block"><p class="section-label">App behaviour</p>' +
    optCheck("file_sharing", "Document Browser", !!o.file_sharing, "Sets UISupportsDocumentBrowser.", prefix) +
    optCheck("itunes_file_sharing", "Files app sharing", !!o.itunes_file_sharing, "Sets UIFileSharingEnabled.", prefix) +
    optCheck("pro_motion", "ProMotion", !!o.pro_motion, "Sets CADisableMinimumFrameDurationOnPhone.", prefix) +
    optCheck("game_mode", "Game Mode", !!o.game_mode, "Sets GCSupportsGameMode.", prefix) +
    optCheck("ipad_fullscreen", "iPad fullscreen", !!o.ipad_fullscreen, "Sets UIRequiresFullScreen.", prefix) +
    optCheck("remove_url_scheme", "Remove URL schemes", !!o.remove_url_scheme, "Removes CFBundleURLTypes.", prefix) +
    optCheck("remove_provisioning", "Remove provisioning file", !!o.remove_provisioning, "Does not embed the .mobileprovision in the app.", prefix) +
    optCheck("change_language_files", "Force localize name", !!o.change_language_files, "Also edits InfoPlist.strings for the new name.", prefix) +
    "</div>";
  html += '<div class="settings-block"><p class="section-label">Tweaks</p>' +
    optList(prefix, "injection_files", "Tweaks to add (.dylib or .deb)", o.injection_files, "~/Documents/tweak.dylib\n~/Documents/tweak.deb", "Files are copied into the app. Dylibs from a .deb are unpacked. Load-command injection needs zsign.") +
    optList(prefix, "remove_files", "Files to remove from the app", o.remove_files, "Frameworks/CydiaSubstrate.framework", "Paths inside the .app bundle, one per line.") +
    optList(prefix, "disinjection_files", "Load paths to remove", o.disinjection_files, "@executable_path/demo.dylib", "Recorded for signing; removing Mach-O load paths needs zsign.") +
    "<div class='two-col'>" +
      optSelect(prefix, "inject_path", "Inject path", o.inject_path || "@executable_path", injectPath, "") +
      optSelect(prefix, "inject_folder", "Inject folder", o.inject_folder || "/Frameworks/", injectFolder, "") +
    "</div>" +
    "</div>";
  html += '<div class="settings-block"><p class="section-label">Experiments</p>' +
    optCheck("experiment_support_liquid_glass", "Enable Liquid Glass", !!o.experiment_support_liquid_glass, "Sets the SDK name to 26.0; full conversion needs binary patching.", prefix) +
    optCheck("experiment_replace_substrate_with_ellekit", "Replace Substrate with ElleKit", !!o.experiment_replace_substrate_with_ellekit, "Needs ElleKit injection (zsign) to take effect.", prefix) +
    "</div>";
  html += '<div class="settings-block"><p class="section-label">After signing</p>' +
    optCheck("post_install_app_after_signed", "Install after signing", !!o.post_install_app_after_signed, "Export the signed IPA and open the share sheet.", prefix) +
    optCheck("post_delete_app_after_signed", "Delete after signing", !!o.post_delete_app_after_signed, "Remove the imported IPA after signing.", prefix) +
    "</div>";
  html += '<div class="settings-block"><p class="section-label">Replacements</p>' +
    optMap(prefix, "identifiers", "Bundle id replacements", o.identifiers, "com.old.app=com.new.app", "One old=new pair per line.") +
    optMap(prefix, "display_names", "Name replacements", o.display_names, "Old Name=New Name", "One old=new pair per line.") +
    "</div>";
  return html;
}

function settingsHTML() {
  const o = state.options || {};
  const sourceUrls = (state.sources || []).map((s) => s.url).join("\n");
  return '<section class="card"><div class="card-head"><h2>Signing Options</h2>' +
    '<div class="row-actions"><button type="button" class="btn small secondary" data-action="reset-options"' + busyAttr() + '>Reset Defaults</button>' +
    '<button type="button" class="btn small" data-action="save-options"' + busyAttr() + ">Save</button></div></div>" +
    optionsFormHTML("set-", o, false) +
    "</section>" +
    '<section class="card"><div class="card-head"><h2>Sources</h2><span class="count">' + (state.sources || []).length + "</span></div>" +
    '<label class="field"><span>Source addresses</span><textarea id="source-export" rows="' + Math.min(6, Math.max(2, (state.sources || []).length + 1)) + '" readonly>' + esc(sourceUrls) + "</textarea>" +
    '<small class="hint">Select and copy these to move your sources to another device. Add or import sources in the Sources tab.</small></label>' +
    "</section>" +
    '<section class="card"><div class="card-head"><h2>About</h2><span class="count">' + esc(state.version) + "</span></div>" +
    '<dl class="kv">' +
      "<div><dt>Version</dt><dd>NexStore for a-Shell " + esc(state.version) + "</dd></div>" +
      "<div><dt>Data</dt><dd class='mono'>" + esc(state.export_dir ? state.export_dir.replace(/NexStore$/, ".nexstore") : "") + "</dd></div>" +
      "<div><dt>Export</dt><dd class='mono'>" + esc(state.export_dir || "") + "</dd></div>" +
      "<div><dt>Repository</dt><dd class='mono'>github.com/martinAJM03/a-shell-apps</dd></div>" +
    "</dl>" +
    '<p class="muted" style="margin-top:10px">NexStore for a-Shell uses a-Shell\'s Python. Install opens the signed IPA\'s share sheet or writes it to the export folder; real code signing needs a <code>zsign</code> command on PATH.</p>' +
    "</section>";
}

function renderSettings(force) {
  if (!state) return;
  const sig = JSON.stringify(state.options || {}) + "|" + (state.export_dir || "") + "|" + (state.sources || []).map((s) => s.url).join(",") + "|" + state.version;
  if (!force && settingsBuilt && sig === settingsSig) return;
  settingsBuilt = true;
  settingsSig = sig;
  $("content").innerHTML = settingsHTML();
}

function readOpts(prefix) {
  const out = {};
  const get = (key) => $(prefix + key);
  for (const key of ["app_name", "app_version", "app_identifier", "ppq_string"]) {
    const el = get(key);
    if (el) out[key] = el.value;
  }
  for (const key of ["app_appearance", "minimum_app_requirement", "signing_option", "inject_path", "inject_folder"]) {
    const el = get(key);
    if (el) out[key] = el.value;
  }
  for (const key of BOOL_KEYS) {
    const el = get(key);
    if (el) out[key] = !!el.checked;
  }
  for (const key of ["injection_files", "disinjection_files", "remove_files"]) {
    const el = get(key);
    if (el) out[key] = el.value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  }
  for (const key of ["identifiers", "display_names"]) {
    const el = get(key);
    if (el) {
      const map = {};
      for (const line of el.value.split(/\r?\n/)) {
        const index = line.indexOf("=");
        if (index > 0) {
          const old = line.slice(0, index).trim();
          const next = line.slice(index + 1).trim();
          if (old && next) map[old] = next;
        }
      }
      out[key] = map;
    }
  }
  return out;
}

// ------------------------------------------------------------------ Sheets

function sheetError(message) {
  const el = $("sheet-error");
  if (!el) return;
  el.hidden = !message;
  el.textContent = message || "";
}

function closeSheet() {
  sheet = null;
  const el = $("sheet");
  el.hidden = true;
  el.innerHTML = "";
  $("sheet-backdrop").hidden = true;
  document.body.classList.remove("sheet-open");
}

function openSheet(type, data) {
  sheet = Object.assign({ type: type }, data || {});
  let html = "";
  if (type === "add-source") html = addSourceSheetHTML();
  else if (type === "import") html = importSheetHTML();
  else if (type === "sign") html = signSheetHTML(sheet.uuid);
  else if (type === "add-cert") html = addCertSheetHTML();
  else if (type === "app-detail") html = appDetailSheetHTML(sheet.source, sheet.key);
  else if (type === "app-info") html = appInfoSheetHTML(sheet.uuid, sheet.kind);
  else if (type === "cert-info") html = certInfoSheetHTML(sheet.uuid);
  if (!html) { sheet = null; return; }
  const el = $("sheet");
  el.innerHTML = html;
  el.hidden = false;
  $("sheet-backdrop").hidden = false;
  document.body.classList.add("sheet-open");
  el.scrollTop = 0;
  const first = el.querySelector("input, textarea, select");
  if (first) setTimeout(() => { try { first.focus(); } catch (e) {} }, 60);
  if (type === "add-source") maybeLoadFeatured();
}

function sheetHead(title) {
  return '<div class="sheet-head"><h2>' + esc(title) + '</h2><button type="button" class="sheet-close" data-action="close-sheet">Close</button></div>' +
    '<p class="sheet-error" id="sheet-error" hidden></p>';
}

function featuredHTML() {
  const items = state.featured || [];
  if (!items.length) {
    return '<p class="muted">' + (state.task && state.task.title === "Fetching featured sources" ? "Loading featured sources…" :
      "No featured sources fetched yet.") + "</p>";
  }
  let html = "";
  for (const item of items) {
    const added = (state.sources || []).some((s) => s.url === item.url);
    html += '<div class="app"><div class="app-top">' +
      iconHTML({ name: item.name || "?", url: item.icon_url, size: "sm" }) +
      '<div class="app-info"><div class="app-title"><h3>' + esc(item.name || item.url) + "</h3></div>" +
      '<div class="mono">' + esc(item.url) + "</div>" +
      (item.ok ? '<div class="dev">' + esc(item.subtitle || "") + " · " + (item.app_count || 0) + " apps</div>" : '<div class="dev">Unavailable: ' + esc(item.error || "") + "</div>") +
      "</div></div>" +
      '<div class="build-row"><div class="row-actions">' +
        (added ? '<span class="tag ok">Added</span>' :
          '<button type="button" class="btn small secondary" data-action="featured-add" data-url="' + esc(item.url) + '"' + busyAttr() + ">Add</button>") +
      "</div></div></div>";
  }
  return html;
}

function maybeLoadFeatured() {
  const items = state.featured || [];
  const stale = !state.featured_at || (Date.now() / 1000 - state.featured_at > 86400);
  if (!featuredAsked && (!items.length || stale)) {
    featuredAsked = true;
    act("featured", {}, { sheet: true });
  }
}

function updateFeaturedInSheet() {
  const el = $("featured-list");
  if (el) el.innerHTML = featuredHTML();
}

function addSourceSheetHTML() {
  const busy = busyAttr();
  return sheetHead("Add Source") +
    '<label class="field"><span>Source URL</span>' +
      '<input type="url" id="add-source-url" placeholder="https://example.com/apps.json" autocapitalize="off" autocorrect="off" spellcheck="false" data-enter="add-source-submit"></label>' +
    '<button type="button" class="btn" data-action="add-source-submit"' + busy + ">Add Source</button>" +
    '<p class="muted" style="margin-top:8px">AltStore format sources only. AltStore PAL sources are not supported.</p>' +
    '<div class="sheet-sep"></div>' +
    '<label class="field"><span>Import code (eSign, KravaSign, MapleSign)</span>' +
      '<textarea id="add-source-code" rows="4" placeholder="Paste an import code, or one source URL per line"></textarea></label>' +
    '<button type="button" class="btn secondary" data-action="import-sources-submit"' + busy + ">Import Sources</button>" +
    '<div class="sheet-sep"></div>' +
    '<div class="card-head"><h2>Featured</h2>' +
      '<button type="button" class="btn small secondary" data-action="load-featured"' + busy + ">Reload</button></div>" +
    '<div id="featured-list">' + featuredHTML() + "</div>";
}

function importSheetHTML() {
  const busy = busyAttr();
  return sheetHead("Import IPA") +
    '<label class="field"><span>IPA file path</span>' +
      '<input type="text" id="import-path" placeholder="App.ipa or ~/Documents/App.ipa" autocapitalize="off" autocorrect="off" spellcheck="false" data-enter="import-path-submit">' +
      '<small class="hint">Put the IPA in a-Shell\'s Documents folder (Files app → On My iPhone → a-Shell), then enter its name here.</small></label>' +
    '<button type="button" class="btn" data-action="import-path-submit"' + busy + ">Import File</button>" +
    '<div class="sheet-sep"></div>' +
    '<label class="field"><span>IPA address</span>' +
      '<input type="url" id="import-url" placeholder="https://example.com/App.ipa" autocapitalize="off" autocorrect="off" spellcheck="false" data-enter="import-url-submit"></label>' +
    '<button type="button" class="btn secondary" data-action="import-url-submit"' + busy + ">Download and Import</button>";
}

function signSheetHTML(appUuid) {
  const app = libraryApp(appUuid, "imported") || libraryApp(appUuid, "signed");
  if (!app) return "";
  const o = state.options || {};
  const certificates = state.certificates || [];
  const selected = state.selected_cert || "";
  let certField = "";
  if (!certificates.length) {
    certField = '<p class="note">No certificate is installed. Add one in the Certificates tab, or choose "Modify only" below.</p>';
  } else {
    certField = '<label class="field"><span>Certificate for this signing</span><select id="sign-cert">' +
      certificates.map((cert) => '<option value="' + esc(cert.uuid) + '"' + (cert.uuid === selected ? " selected" : "") + ">" +
        esc(cert.display_name) + " — " + esc(cert.status_title) + ", " + esc(cert.expiration_text || "") + "</option>").join("") +
      "</select></label>";
  }
  return sheetHead("Sign " + app.name) +
    '<div class="card"><div class="app-top">' +
      iconHTML({ name: app.name, uuid: app.has_icon ? app.uuid : "", size: "lg" }) +
      '<div class="app-info"><div class="app-title"><h3>' + esc(app.name) + '</h3><span class="ver">' + esc(app.version || "—") + "</span></div>" +
      '<div class="bundle mono">' + esc(app.identifier) + "</div>" +
      '<div class="dev">Changes are applied to a copy; the imported IPA stays in the Library unless "Delete after signing" is on.</div></div>' +
    "</div></div>" +
    certField +
    optionsFormHTML("sign-", o, true) +
    '<div class="sheet-sep"></div>' +
    '<button type="button" class="btn" data-action="sign-submit" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Start Signing</button>";
}

function addCertSheetHTML() {
  const busy = busyAttr();
  return sheetHead("Add Certificate") +
    '<button type="button" class="btn" data-action="open-nexcerts">Official (NexCerts)</button>' +
    '<p class="muted" style="margin-top:8px">Pick a certificate pair from the NexCerts catalog.</p>' +
    '<div class="sheet-sep"></div>' +
    '<p class="section-label">Certificate files</p>' +
    '<label class="field"><span>.p12 file path or URL</span>' +
      '<input type="text" id="add-cert-p12" placeholder="~/Documents/cert.p12 or https://…/cert.p12" autocapitalize="off" autocorrect="off" spellcheck="false"></label>' +
    '<label class="field"><span>.mobileprovision file path or URL</span>' +
      '<input type="text" id="add-cert-prov" placeholder="~/Documents/cert.mobileprovision or https://…" autocapitalize="off" autocorrect="off" spellcheck="false"></label>' +
    '<label class="field"><span>Password</span>' +
      '<input type="password" id="add-cert-password" placeholder="Password for the .p12" autocapitalize="off" autocorrect="off" spellcheck="false"></label>' +
    '<label class="field"><span>Nickname (optional)</span>' +
      '<input type="text" id="add-cert-nickname" placeholder="e.g. My Certificate"></label>' +
    '<button type="button" class="btn" data-action="add-cert-submit"' + busy + ">Add Certificate</button>" +
    '<p class="muted" style="margin-top:8px">The files and password stay on this device in Documents/.nexstore/certificates.</p>';
}

function appDetailSheetHTML(sourceUrl, key) {
  const src = sourceByUrl(sourceUrl);
  const app = src ? (src.apps || []).find((item) => item.key === key) : null;
  if (!src || !app) return "";
  const versions = app.versions || [];
  const latest = versions[0] || {};
  const permissions = app.permissions || {};
  let html = sheetHead(app.name) +
    '<div class="card"><div class="app-top">' +
      iconHTML({ name: app.name, tint: app.tint, url: app.icon_url, size: "lg" }) +
      '<div class="app-info"><div class="app-title"><h3>' + esc(app.name) + '</h3><span class="ver">' + esc(latest.version || "—") + "</span>" +
      (app.beta ? '<span class="tag warn">Beta</span>' : "") + "</div>" +
      '<div class="dev">' + esc(app.developer || "") + (app.subtitle ? " · " + esc(app.subtitle) : "") + "</div>" +
      '<div class="bundle mono">' + esc(app.bundle_id) + "</div>" +
      '<div class="app-meta">' + (app.category ? "<span>" + esc(app.category) + "</span>" : "") +
        (latest.size ? "<span>" + esc(fmtSize(latest.size)) + "</span>" : "") +
        (latest.date ? "<span>" + esc(shortDate(latest.date)) + "</span>" : "") +
        "<span>" + esc(src.name) + "</span></div>" +
      "</div>" +
    "</div>" +
    (app.description ? '<p class="desc">' + esc(app.description) + "</p>" : "") +
    '<div class="row-actions">' +
      '<button type="button" class="btn small" data-action="get-app" data-source="' + esc(src.url) + '" data-key="' + esc(app.key) + '"' + busyAttr() + ">" +
        (app.downloaded ? "Download Again" : "Download IPA") + "</button>" +
    "</div></div>";
  if ((app.screenshots || []).length) {
    html += '<div class="card"><div class="card-head"><h2>Screenshots</h2></div><div class="screens">' +
      app.screenshots.map((url) => '<img src="' + esc(url) + '" alt="" loading="lazy" onerror="this.remove()">').join("") +
      "</div></div>";
  }
  html += '<div class="card"><div class="card-head"><h2>Versions</h2><span class="count">' + versions.length + "</span></div>";
  for (const version of versions) {
    html += '<div class="app"><div class="app-title"><h3>' + esc(version.version || "—") + "</h3>" +
      (version.date ? '<span class="ver">' + esc(shortDate(version.date)) + "</span>" : "") +
      (version.size ? '<span class="tag">' + esc(fmtSize(version.size)) + "</span>" : "") + "</div>" +
      (version.notes ? '<p class="desc">' + esc(version.notes) + "</p>" : "") + "</div>";
  }
  html += "</div>";
  const entitlements = permissions.entitlements || [];
  const privacy = permissions.privacy || [];
  if (entitlements.length || privacy.length) {
    html += '<div class="card"><div class="card-head"><h2>Permissions</h2></div>';
    if (entitlements.length) {
      html += '<p class="section-label">Entitlements</p><div class="pills">' + entitlements.map((name) => '<span class="tag">' + esc(name) + "</span>").join("") + "</div>";
    }
    for (const item of privacy) {
      html += '<div class="app"><div class="group-title">' + esc(item.name) + '</div><div class="dev">' + esc(item.description || "") + "</div></div>";
    }
    html += "</div>";
  }
  return html;
}

function appInfoSheetHTML(appUuid, kind) {
  const app = libraryApp(appUuid, kind);
  if (!app) return "";
  const cert = app.certificate ? certByUuid(app.certificate) : null;
  let html = sheetHead(app.name) +
    '<div class="card"><div class="app-top">' +
      iconHTML({ name: app.name, uuid: app.has_icon ? app.uuid : "", size: "lg" }) +
      '<div class="app-info"><div class="app-title"><h3>' + esc(app.name) + '</h3><span class="ver">' + esc(app.version || "—") + "</span></div>" +
      '<div class="bundle mono">' + esc(app.identifier) + "</div></div></div></div>" +
    '<div class="card"><div class="card-head"><h2>Info</h2></div><dl class="kv">' +
      "<div><dt>Name</dt><dd>" + esc(app.name) + "</dd></div>" +
      "<div><dt>Version</dt><dd>" + esc(app.version || "—") + "</dd></div>" +
      "<div><dt>Identifier</dt><dd class='mono'>" + esc(app.identifier) + "</dd></div>" +
      "<div><dt>Added</dt><dd>" + esc(fmtDate(app.date)) + "</dd></div>" +
      (kind === "signed" ? "<div><dt>Signed</dt><dd>" + esc(fmtDate(app.signed_at || app.date)) + "</dd></div>" : "") +
      (kind === "signed" ? "<div><dt>Certificate</dt><dd>" + esc(app.certificate_name || "None") + (cert ? " (" + esc(cert.status_title) + ", " + esc(cert.expiration_text || "") + ")" : "") + "</dd></div>" : "") +
      (kind === "signed" ? "<div><dt>Signer</dt><dd>" + esc(signerLabel(app.signer)) + "</dd></div>" : "") +
      (kind === "signed" ? "<div><dt>Installed</dt><dd>" + (app.installed ? "Yes, " + esc(fmtDate(app.installed_at)) : "No") + "</dd></div>" : "") +
      (kind === "signed" && app.export_path ? "<div><dt>Export</dt><dd class='mono'>" + esc(app.export_path) + "</dd></div>" : "") +
      (app.source ? "<div><dt>Source</dt><dd class='mono'>" + esc(app.source) + "</dd></div>" : "") +
      (app.path ? "<div><dt>File</dt><dd class='mono'>" + esc(app.path) + "</dd></div>" : "") +
    "</dl></div>";
  if (app.note) {
    html += '<div class="card"><div class="card-head"><h2>Signing Notes</h2></div><p class="note">' + esc(app.note) + "</p></div>";
  }
  if (kind === "signed" && app.options_used) {
    const used = app.options_used;
    const rows = [];
    for (const [key, value] of Object.entries(used)) {
      if (value === null || value === "" || value === false || value === "default" || (Array.isArray(value) && !value.length) || (value && typeof value === "object" && !Array.isArray(value) && !Object.keys(value).length)) continue;
      rows.push("<div><dt>" + esc(key) + "</dt><dd class='mono'>" + esc(typeof value === "object" ? JSON.stringify(value) : String(value)) + "</dd></div>");
    }
    if (rows.length) {
      html += '<div class="card"><div class="card-head"><h2>Options Used</h2></div><dl class="kv">' + rows.join("") + "</dl></div>";
    }
  }
  html += '<div class="card"><div class="row-actions">' +
    (kind === "imported" ? '<button type="button" class="btn" data-action="sign-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Sign</button>" : "") +
    (kind === "signed" ? '<button type="button" class="btn" data-action="install-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">" + (app.installed ? "Install Again" : "Install") + "</button>" : "") +
    '<button type="button" class="btn danger" data-action="delete-app" data-kind="' + esc(kind) + '" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Delete</button>" +
    "</div></div>";
  return html;
}

function certInfoSheetHTML(certUuid) {
  const cert = certByUuid(certUuid);
  if (!cert) return "";
  const info = cert.info || {};
  const p12 = cert.p12_info || {};
  const apples = cert.apple_status || {};
  let html = sheetHead(cert.display_name) +
    '<div class="card"><div class="pills">' +
      (cert.is_default ? '<span class="tag accent">Default</span>' : "") +
      certStatusTag(cert.status, cert.status_title) +
      (cert.expiration_text ? '<span class="tag">' + esc(cert.expiration_text) + "</span>" : "") +
      (cert.ppq_check ? '<span class="tag err">PPQCheck</span>' : "") +
    "</div>" +
    '<dl class="kv" style="margin-top:12px">' +
      "<div><dt>Name</dt><dd>" + esc(info.Name || cert.name || "") + "</dd></div>" +
      "<div><dt>App ID Name</dt><dd>" + esc(info.AppIDName || "") + "</dd></div>" +
      "<div><dt>Team Name</dt><dd>" + esc(info.TeamName || "") + "</dd></div>" +
      "<div><dt>Team ID</dt><dd class='mono'>" + esc((info.TeamIdentifier || []).join(", ")) + "</dd></div>" +
      "<div><dt>Profile UUID</dt><dd class='mono'>" + esc(info.UUID || "") + "</dd></div>" +
      "<div><dt>Created</dt><dd>" + esc(info.CreationDate || "—") + "</dd></div>" +
      "<div><dt>Expires</dt><dd>" + esc(info.ExpirationDate || "—") + " (" + esc(cert.expiration_text || "") + ")</dd></div>" +
      "<div><dt>get-task-allow</dt><dd>" + (info.get_task_allow ? "Yes" : "No") + "</dd></div>" +
      "<div><dt>PPQCheck</dt><dd>" + (info.PPQCheck ? "Yes" : "No") + "</dd></div>" +
      "<div><dt>All devices</dt><dd>" + (info.ProvisionsAllDevices ? "Yes" : "No") + "</dd></div>" +
      "<div><dt>Devices</dt><dd>" + esc(info.provisioned_device_count || 0) + "</dd></div>" +
      "<div><dt>Source</dt><dd>" + esc(cert.source === "NexCerts" && cert.nexcerts_id != null ? "NexCerts #" + cert.nexcerts_id : (cert.origin || "Certificate files")) + "</dd></div>" +
      "<div><dt>Signed apps</dt><dd>" + esc(cert.signed_count || 0) + "</dd></div>" +
      "<div><dt>Apple status</dt><dd>" + esc(apples.status && apples.status !== "unknown" ? (apples.raw || apples.status) + " (" + fmtWhen(apples.checked_at) + ")" : "Not checked") + "</dd></div>" +
      (p12.common_name ? "<div><dt>Certificate</dt><dd>" + esc(p12.common_name) + "</dd></div>" : "") +
      (p12.organization ? "<div><dt>Organization</dt><dd>" + esc(p12.organization) + "</dd></div>" : "") +
      (p12.not_valid_after ? "<div><dt>Key valid to</dt><dd>" + esc(p12.not_valid_after) + "</dd></div>" : "") +
      "<div><dt>Files</dt><dd class='mono'>" + esc((cert.files && cert.files.p12) || "") + "</dd></div>" +
    "</dl></div>";
  if (info.Entitlements && Object.keys(info.Entitlements).length) {
    html += '<div class="card"><div class="card-head"><h2>Entitlements</h2></div><pre class="code">' + esc(JSON.stringify(info.Entitlements, null, 2)) + "</pre></div>";
  }
  html += '<div class="card"><div class="row-actions">' +
    (cert.is_default ? "" : '<button type="button" class="btn" data-action="cert-select" data-uuid="' + esc(cert.uuid) + '"' + busyAttr() + ">Make Default</button>") +
    '<button type="button" class="btn secondary" data-action="cert-status" data-uuid="' + esc(cert.uuid) + '"' + busyAttr() + ">Refresh Status</button>" +
    '<button type="button" class="btn danger" data-action="cert-delete" data-uuid="' + esc(cert.uuid) + '"' + busyAttr() + ">Delete</button>" +
    "</div></div>";
  return html;
}

// ------------------------------------------------------------------ Events

async function submitAddSource() {
  const input = $("add-source-url");
  if (!input) return;
  const url = input.value.trim();
  if (!url) { sheetError("Enter a source URL."); return; }
  await act("add_source", { url: url }, { sheet: true, closeSheet: true });
}

async function submitImportSources() {
  const input = $("add-source-code");
  if (!input) return;
  const code = input.value.trim();
  if (!code) { sheetError("Paste an import code or source URLs."); return; }
  await act("import_sources", { code: code }, { sheet: true, closeSheet: true });
}

async function submitImportPath() {
  const input = $("import-path");
  if (!input) return;
  const path = input.value.trim();
  if (!path) { sheetError("Enter the path of an IPA file."); return; }
  await act("import_path", { path: path }, { sheet: true, closeSheet: true });
}

async function submitImportUrl() {
  const input = $("import-url");
  if (!input) return;
  const url = input.value.trim();
  if (!url) { sheetError("Enter an IPA address."); return; }
  await act("import_url", { url: url }, { sheet: true, closeSheet: true });
}

async function submitSign(appUuid) {
  const options = readOpts("sign-");
  const certSelect = $("sign-cert");
  options.certificate = certSelect ? certSelect.value : "";
  await act("sign", { uuid: appUuid, options: options }, { sheet: true, closeSheet: true });
}

async function submitAddCert() {
  const p12 = ($("add-cert-p12") && $("add-cert-p12").value.trim()) || "";
  const prov = ($("add-cert-prov") && $("add-cert-prov").value.trim()) || "";
  const password = ($("add-cert-password") && $("add-cert-password").value) || "";
  const nickname = ($("add-cert-nickname") && $("add-cert-nickname").value.trim()) || "";
  if (!p12) { sheetError("Enter the .p12 file path or URL."); return; }
  if (!prov) { sheetError("Enter the .mobileprovision file path or URL."); return; }
  const isUrl = /^https?:\/\//i.test(p12);
  if (isUrl) {
    await act("cert_add_urls", { p12_url: p12, provision_url: prov, password: password, nickname: nickname }, { sheet: true, closeSheet: true });
  } else {
    await act("cert_add_files", { p12_path: p12, provision_path: prov, password: password, nickname: nickname }, { sheet: true, closeSheet: true });
  }
}

async function saveSettings() {
  const options = readOpts("set-");
  const ok = await act("save_options", { options: options });
  if (ok) {
    settingsBuilt = false;
    setNotice("Signing options saved.");
    render();
  }
}

document.addEventListener("click", async (event) => {
  const tabButton = event.target.closest("[data-tab]");
  if (tabButton) {
    switchTab(tabButton.dataset.tab);
    return;
  }
  const target = event.target.closest("[data-action]");
  if (!target) return;
  const action = target.dataset.action;
  const ds = target.dataset;

  if (action === "clear-error") { actionError = ""; renderBanners(); return; }
  if (action === "dismiss-result") { await act("dismiss_result"); return; }
  if (action === "close-sheet") { closeSheet(); return; }

  if (action === "refresh-all") { await act("refresh", {}); return; }
  if (action === "refresh-source") { await act("refresh", { url: ds.url }); return; }
  if (action === "remove-source") {
    if (!window.confirm("Remove this source and its apps?")) return;
    const ok = await act("remove_source", { url: ds.url });
    if (ok) {
      if (sourceView === ds.url) { sourceView = ""; sessionStorage.removeItem("nexstore.sourceView"); }
      setNotice("Source removed.");
      forceContent();
    }
    return;
  }
  if (action === "open-source") {
    sourceView = ds.url === "all" ? "all" : ds.url;
    sourceQuery = "";
    sessionStorage.setItem("nexstore.sourceView", sourceView);
    forceContent();
    return;
  }
  if (action === "back-sources") {
    sourceView = "";
    sourceQuery = "";
    sessionStorage.removeItem("nexstore.sourceView");
    forceContent();
    return;
  }
  if (action === "open-add-source") { openSheet("add-source"); return; }
  if (action === "add-source-submit") { await submitAddSource(); return; }
  if (action === "import-sources-submit") { await submitImportSources(); return; }
  if (action === "load-featured") {
    featuredAsked = true;
    await act("featured", {}, { sheet: true, onOk: () => { const el = $("featured-list"); if (el) el.innerHTML = '<p class="muted">Fetching featured sources…</p>'; } });
    updateFeaturedInSheet();
    return;
  }
  if (action === "featured-add") {
    await act("add_source", { url: ds.url }, { sheet: true });
    updateFeaturedInSheet();
    return;
  }
  if (action === "app-detail") { openSheet("app-detail", { source: ds.source, key: ds.key }); return; }
  if (action === "get-app") {
    closeSheet();
    await act("source_download", { source: ds.source, key: ds.key });
    return;
  }
  if (action === "open-import") { openSheet("import"); return; }
  if (action === "import-path-submit") { await submitImportPath(); return; }
  if (action === "import-url-submit") { await submitImportUrl(); return; }
  if (action === "lib-filter") { libFilter = ds.filter; forceContent(); return; }
  if (action === "sign-app") { closeSheet(); openSheet("sign", { uuid: ds.uuid }); return; }
  if (action === "sign-submit") { await submitSign(ds.uuid); return; }
  if (action === "install-app") {
    closeSheet();
    await act("install", { uuid: ds.uuid });
    return;
  }
  if (action === "app-info") { openSheet("app-info", { uuid: ds.uuid, kind: ds.kind }); return; }
  if (action === "delete-app") {
    if (!window.confirm("Delete this app from the Library?")) return;
    closeSheet();
    const ok = await act("delete_app", { uuid: ds.uuid, kind: ds.kind });
    if (ok) setNotice("App deleted.");
    return;
  }
  if (action === "cert-mode") {
    certMode = ds.mode;
    sessionStorage.setItem("nexstore.certMode", certMode);
    forceContent();
    if (certMode === "catalog" && !(state.cert_catalog && (state.cert_catalog.items || []).length) && !(state.task)) {
      await act("cert_catalog", {});
      forceContent();
    }
    return;
  }
  if (action === "cert-catalog-refresh") { await act("cert_catalog", {}); return; }
  if (action === "catalog-filter") { catalogFilter = ds.filter; forceContent(); return; }
  if (action === "toggle-group") {
    if (expandedGroups.has(ds.group)) expandedGroups.delete(ds.group); else expandedGroups.add(ds.group);
    forceContent();
    return;
  }
  if (action === "cert-import") {
    await act("cert_import", { id: Number(ds.id) });
    return;
  }
  if (action === "open-add-cert") { openSheet("add-cert"); return; }
  if (action === "open-nexcerts") {
    closeSheet();
    certMode = "catalog";
    sessionStorage.setItem("nexstore.certMode", certMode);
    forceContent();
    if (!(state.cert_catalog && (state.cert_catalog.items || []).length) && !state.task) {
      await act("cert_catalog", {});
      forceContent();
    }
    return;
  }
  if (action === "add-cert-submit") { await submitAddCert(); return; }
  if (action === "cert-select") {
    closeSheet();
    await act("cert_select", { uuid: ds.uuid });
    return;
  }
  if (action === "cert-status") {
    closeSheet();
    await act("cert_status", { uuid: ds.uuid });
    return;
  }
  if (action === "cert-info") { openSheet("cert-info", { uuid: ds.uuid }); return; }
  if (action === "cert-delete") {
    if (!window.confirm("Delete this certificate? Signed apps keep their record but lose the certificate.")) return;
    closeSheet();
    const ok = await act("cert_delete", { uuid: ds.uuid });
    if (ok) setNotice("Certificate deleted.");
    return;
  }
  if (action === "save-options") { await saveSettings(); return; }
  if (action === "reset-options") {
    if (!window.confirm("Reset all signing options to their defaults?")) return;
    const ok = await act("reset_options", {});
    if (ok) {
      settingsBuilt = false;
      setNotice("Signing options reset.");
      render();
    }
    return;
  }
});

document.addEventListener("input", (event) => {
  const el = event.target;
  if (!el || !el.dataset || !el.dataset.search) return;
  const key = el.dataset.search;
  if (key === "source") sourceQuery = el.value;
  else if (key === "lib") libQuery = el.value;
  else if (key === "cert") certQuery = el.value;
  else if (key === "catalog") catalogSearch = el.value;
  const pos = el.selectionStart;
  contentRenderedSig = "";
  renderContent();
  const again = document.querySelector('[data-search="' + key + '"]');
  if (again) {
    again.focus();
    try { again.setSelectionRange(pos, pos); } catch (e) {}
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && sheet) { closeSheet(); return; }
  if (event.key === "Enter" && event.target && event.target.dataset && event.target.dataset.enter) {
    event.preventDefault();
    const button = document.querySelector('[data-action="' + event.target.dataset.enter + '"]');
    if (button && !button.disabled) button.click();
  }
});

$("sheet-backdrop").addEventListener("click", () => closeSheet());

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) pollNow();
});

// ------------------------------------------------------------------ Polling loop

async function pollNow() {
  try {
    const next = await api("api/state");
    if (!next) throw new Error("bad state");
    netDown = false;
    state = next;
    if (sheet && sheet.type === "add-source") updateFeaturedInSheet();
    render();
  } catch (e) {
    netDown = true;
    contentRenderedSig = "";
    render();
  }
}

async function loop() {
  await pollNow();
  setTimeout(loop, 1000);
}

loop();
