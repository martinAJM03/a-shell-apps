"use strict";

// Every route is under the random key in the page's address, e.g. /<key>/.
const base = location.pathname;
const TABS = ["sources", "library", "settings", "certificates"];
const BOOL_KEYS = [
  "ppq_protection", "dynamic_protection", "file_sharing", "itunes_file_sharing",
  "pro_motion", "game_mode", "ipad_fullscreen", "remove_url_scheme",
  "remove_provisioning", "change_language_files", "inject_into_extensions",
  "experiment_support_liquid_glass", "experiment_replace_substrate_with_ellekit",
  "post_install_app_after_signed", "post_delete_app_after_signed",
];
const TINT_OPTIONS = [
  ["Default", "#1E4ED8"], ["Berry", "#ff7a83"], ["Cool Blue", "#4161F1"],
  ["Fuchsia", "#FF00FF"], ["Protokolle", "#4CD964"], ["Aidoku", "#FF2D55"],
  ["Clock", "#FF9500"], ["Peculiar", "#4860e8"], ["Very Peculiar", "#5394F7"],
  ["Emily", "#e18aab"],
];
const ICONS = {
  "chevron-left": '<path d="M15 5l-7 7 7 7"/>',
  "chevron-right": '<path d="M9 5l7 7-7 7"/>',
  "chevron-down": '<path d="M5 9l7 7 7-7"/>',
  "plus": '<path d="M12 5v14M5 12h14"/>',
  "xmark": '<path d="M6 6l12 12M18 6L6 18"/>',
  "search": '<circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/>',
  "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  "paintbrush": '<path d="M14 4l6 6-8.5 8.5-4 1 1-4z"/><path d="M12 6l6 6"/>',
  "signature": '<path d="M4 17c2-4 4-6 6-5s1 5 3 5 4-3 7-8"/><path d="M4 20h16"/>',
  "archivebox": '<path d="M4 7h16v3H4zM5 10v9h14v-9M9.5 13.5h5"/>',
  "download": '<circle cx="12" cy="12" r="9"/><path d="M12 7v8M8.5 12l3.5 3.5 3.5-3.5"/>',
  "ellipsis": '<circle cx="12" cy="12" r="9"/><circle cx="8" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="16" cy="12" r="1" fill="currentColor" stroke="none"/>',
  "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
  "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><circle cx="12" cy="7.5" r="1" fill="currentColor" stroke="none"/>',
  "refresh": '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v5h-5"/>',
  "cert": '<rect x="4" y="3" width="16" height="18" rx="2"/><circle cx="9.5" cy="9" r="2"/><path d="M6.5 15c.5-1.6 1.7-2.4 3-2.4s2.5.8 3 2.4M14.5 9h3M14.5 13h3"/>',
  "seal": '<path d="M12 3l2.4 1.8 3-.3 1.2 2.8 2.7 1.4-.6 2.9.6 2.9-2.7 1.4-1.2 2.8-3-.3L12 21l-2.4-1.8-3 .3-1.2-2.8-2.7-1.4.6-2.9-.6-2.9 2.7-1.4 1.2-2.8 3 .3z"/><path d="M8.5 12.2l2.4 2.4 4.6-5"/>',
  "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  "tag": '<path d="M20 13l-7 7-9-9V4h7z"/><circle cx="8.5" cy="8.5" r="1.3" fill="currentColor" stroke="none"/>',
  "share": '<path d="M12 15V4M8.5 7.5L12 4l3.5 3.5M5 13v6a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-6"/>',
  "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
  "xoct": '<polygon points="7,3 17,3 21,7 21,17 17,21 7,21 3,17 3,7"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7"/>',
  "question-app": '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M9.5 9.5a2.6 2.6 0 1 1 4.2 2.1c-.9.6-1.7 1-1.7 2.4"/><circle cx="12" cy="17" r="1" fill="currentColor" stroke="none"/>',
  "question-folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M10 11a2 2 0 1 1 3.2 1.6c-.7.5-1.2.8-1.2 1.7"/><circle cx="12" cy="17" r="0.9" fill="currentColor" stroke="none"/>',
  "copy": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h2"/>',
  "upload": '<path d="M12 15V4M8.5 7.5L12 4l3.5 3.5M5 15v4h14v-4"/>',
  "arrow-down": '<path d="M12 4v14M6.5 12L12 17.5 17.5 12M5 20h14"/>',
  "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  "shield": '<path d="M12 3l8 3v6c0 4.5-3.2 7.5-8 9-4.8-1.5-8-4.5-8-9V6z"/><path d="M8.5 12l2.4 2.4 4.6-5"/>',
  "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  "music": '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
  "gauge": '<path d="M4 16a8 8 0 1 1 16 0"/><path d="M12 16l4-4"/><circle cx="12" cy="16" r="1.3" fill="currentColor" stroke="none"/>',
  "gamepad": '<rect x="3" y="8" width="18" height="9" rx="4"/><path d="M8 11v3M6.5 12.5h3M15.5 11.5h.01M18 13.5h.01"/>',
  "ipad": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M11 18h2"/>',
  "box": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
  "doc-gear": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v5h5"/><circle cx="12" cy="14" r="2"/><path d="M12 10.5v1M12 16.5v1M8.8 12.3l.9.5M14.3 15.2l.9.5M8.8 15.7l.9-.5M14.3 12.7l.9-.5"/>',
  "bubble": '<path d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-6l-4 3v-3H6a2 2 0 0 1-2-2z"/>',
  "pencil": '<path d="M4 20h4L20 8l-4-4L4 16z"/><path d="M14 6l4 4"/>',
  "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z"/>',
  "up-right": '<path d="M7 17L17 7M9 7h8v8"/>',
  "shield-x": '<path d="M12 3l8 3v6c0 4.5-3.2 7.5-8 9-4.8-1.5-8-4.5-8-9V6z"/><path d="M9 9l6 6M15 9l-6 6"/>',
  "photo": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M4 17l5-4 4 3 3-2 4 3"/>',
};

let state = null;
let tab = (new URLSearchParams(location.search).get("tab") || sessionStorage.getItem("nexstore.tab") || "sources").toLowerCase();
if (!TABS.includes(tab)) tab = "sources";
let sourceStack = readStack("nexstore.sourceStack");
let settingsStack = readStack("nexstore.settingsStack");
if (tab === "certificates") {
  tab = "settings";
  if (!settingsStack.length || settingsStack[settingsStack.length - 1].page !== "certificates") settingsStack = [{ page: "certificates" }];
}
let libQuery = "";
let sourceQuery = "";
let expandedGroups = new Set();
const libraryInfo = null;
let sheet = null;
let alertState = null;
let actionError = "";
let notice = "";
let noticeTimer = null;
let netDown = false;
let contentRenderedSig = "";
let headerRenderedSig = "";
let featuredAsked = false;
let uploadJob = null;
let uploadQueue = [];
let queueRunning = false;
let certFiles = { p12: null, prov: null };
let theme = localStorage.getItem("nexstore.theme") || "system";
let tint = localStorage.getItem("nexstore.tint") || "#1E4ED8";
let suppressClickUntil = 0;

const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}
function icon(name) {
  const path = ICONS[name];
  if (!path) return "";
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + path + "</svg>";
}
function attrsStr(attrs) {
  if (!attrs) return "";
  let out = "";
  for (const key of Object.keys(attrs)) {
    if (attrs[key] == null) continue;
    out += ' data-' + key + '="' + esc(attrs[key]) + '"';
  }
  return out;
}
function readStack(key) {
  try {
    const value = JSON.parse(sessionStorage.getItem(key) || "[]");
    return Array.isArray(value) ? value.filter((item) => item && typeof item === "object") : [];
  } catch (e) { return []; }
}
function saveStacks() {
  try {
    sessionStorage.setItem("nexstore.sourceStack", JSON.stringify(sourceStack));
    sessionStorage.setItem("nexstore.settingsStack", JSON.stringify(settingsStack));
  } catch (e) {}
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
function shortDate(text) { return String(text || "").slice(0, 10); }
function viaLabel(via) {
  if (via === "GitHub" || via === "source") return via;
  if (via === "bundled copy") return "bundled copy";
  return via || "not pulled";
}
function signerLabel(signer) {
  if (signer === "signed") return "signed";
  if (signer === "zsign") return "zsign";
  if (signer === "prepared") return "profile attached";
  if (signer === "modify") return "modified only";
  return signer || "";
}
function busyAttr() { return state && state.task ? " disabled" : ""; }
function hexA(hex, alpha) {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex || "");
  if (!m) return "rgba(0,122,255," + alpha + ")";
  const n = parseInt(m[1], 16);
  return "rgba(" + ((n >> 16) & 255) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + alpha + ")";
}
function applyTheme() {
  const root = document.documentElement;
  if (!root || !root.setAttribute) return;
  root.setAttribute("data-theme", theme);
  root.style.setProperty("--accent", tint);
  root.style.setProperty("--accent-soft", hexA(tint, 0.14));
}
function setNotice(text) {
  notice = text;
  if (noticeTimer) clearTimeout(noticeTimer);
  if (text) noticeTimer = setTimeout(() => { notice = ""; renderBanners(); }, 3000);
}

function iconHTML(opts) {
  opts = opts || {};
  const size = String(opts.size || "56");
  const fallback = base + "assets/unknown.png";
  let src = opts.src || fallback;
  if (!opts.src) {
    if (opts.uuid) src = base + "api/icon/" + opts.uuid;
    else if (opts.url) src = opts.url;
  }
  return '<div class="app-icon size-' + size + '"><img src="' + esc(src) + '" alt="" loading="lazy" data-fallback="' + esc(fallback) + '" onerror="var f=this.getAttribute(\'data-fallback\');if(f&&this.getAttribute(\'src\')!==f){this.setAttribute(\'src\',f)}else{this.style.display=\'none\'}"></div>';
}

async function api(path, body) {
  const options = body === undefined
    ? { cache: "no-store" }
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), cache: "no-store" };
  const res = await fetch(base + path, options);
  let data = null;
  try { data = await res.json(); } catch (e) {}
  if (!res.ok) return Object.assign({ ok: false, message: "The server answered HTTP " + res.status + "." }, data || {});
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
  } catch (e) { message = "Could not reach the local server."; }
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

// ------------------------------------------------------------------ lookups

function sourceByUrl(url) { return (state && state.sources || []).find((s) => s.url === url) || null; }
function certByUuid(uuid) { return (state && state.certificates || []).find((c) => c.uuid === uuid) || null; }
function libraryApp(uuid, kind) {
  if (!state) return null;
  const list = kind === "signed" ? state.signed : state.imported;
  return (list || []).find((a) => a.uuid === uuid) || null;
}
function selectedCert() {
  if (!state) return null;
  return (state.certificates || []).find((c) => c.uuid === state.selected_cert) || (state.certificates || []).find((c) => c.is_default) || null;
}
function shortSource(source) {
  if (!source) return "";
  if (/^https?:\/\//i.test(source)) { try { return new URL(source).hostname; } catch (e) { return source; } }
  return source;
}
function copyText(text) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(text).catch(() => {}); return; }
  } catch (e) {}
  try {
    const ta = document.createElement("textarea");
    ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select(); document.execCommand("copy"); document.body.removeChild(ta);
  } catch (e) {}
}

// ------------------------------------------------------------------ badges

function certStatusBadge(status, title) {
  const cls = status === "signed" ? "green" : status === "revoked" ? "red" : status === "expired" ? "yellow" : "gray";
  const ic = status === "signed" ? "check" : status === "revoked" ? "xoct" : status === "expired" ? "clock" : "question-app";
  return '<span class="tag-pill ' + cls + '">' + icon(ic) + esc(title || status || "") + "</span>";
}
function expClass(days) {
  if (typeof days !== "number") return "gray";
  if (days <= 0) return "gray";
  if (days < 14) return "red";
  if (days < 30) return "orange";
  if (days < 60) return "yellow";
  return "green";
}
function expLabel(cert) {
  if (typeof cert.days_left === "number") {
    if (cert.days_left <= 0) return "Expired";
    return cert.days_left + " day" + (cert.days_left === 1 ? "" : "s");
  }
  return cert.expiration_text || "";
}
function expTag(cert) {
  const label = expLabel(cert);
  if (!label) return "";
  return '<span class="tag-pill ' + expClass(cert.days_left) + '">' + icon(typeof cert.days_left === "number" && cert.days_left <= 0 ? "xoct" : "clock") + esc(label) + "</span>";
}
function catalogStatusBadge(title, status) {
  const cls = status === "signed" ? "green" : status === "revoked" ? "red" : status === "expired" ? "yellow" : "gray";
  return '<span class="status-badge ' + cls + '">' + esc(title || status || "") + "</span>";
}

// ------------------------------------------------------------------ header / tabs

function settingsPage() { return settingsStack.length ? settingsStack[settingsStack.length - 1].page : ""; }
function sourceTop() { return sourceStack.length ? sourceStack[sourceStack.length - 1] : null; }
function previousSourceTitle() {
  if (sourceStack.length >= 2) {
    const prev = sourceStack[sourceStack.length - 2];
    if (prev.type === "apps") return prev.url === "all" ? ((state && state.sources || []).length + " Sources") : ((sourceByUrl(prev.url) || {}).name || "Sources");
  }
  return "Sources";
}
function navIconButton(action, iconName, label, extra) {
  return '<button type="button" class="nav-btn" data-action="' + action + '" aria-label="' + esc(label) + '"' + attrsStr(extra) + ">" + icon(iconName) + "</button>";
}
function navTextButton(action, label, extra, isStrong) {
  return '<button type="button" class="nav-btn text' + (isStrong ? " strong" : "") + '" data-action="' + action + '"' + attrsStr(extra) + ">" + esc(label) + "</button>";
}

function navSpec() {
  if (tab === "sources") {
    const top = sourceTop();
    if (!top) {
      return { large: "Sources", scrolled: "Sources", right: navIconButton("open-add-source", "plus", "Add Source") };
    }
    if (top.type === "apps") {
      const title = top.url === "all"
        ? ((state && state.sources) || []).length + " Sources"
        : ((sourceByUrl(top.url) || {}).name || "Unknown");
      return {
        back: "Sources", large: title, scrolled: title,
        search: { key: "source", value: sourceQuery, placeholder: "Search" },
        right: navIconButton("source-menu", "ellipsis", "Repository menu", { url: top.url }),
      };
    }
    if (top.type === "detail") {
      const src = sourceByUrl(top.source);
      const app = ((src && src.apps) || []).find((a) => a.key === top.key);
      return {
        back: previousSourceTitle(), inline: (app && app.name) || "App",
        right: navIconButton("share-app", "share", "Share", { source: top.source, key: top.key }),
      };
    }
  }
  if (tab === "library") {
    return {
      large: "Library", scrolled: "Library",
      search: { key: "lib", value: libQuery, placeholder: "Search" },
      right: navIconButton("open-import-menu", "plus", "Import"),
    };
  }
  if (tab === "settings") {
    const page = settingsPage();
    if (!page) return { large: "Settings", scrolled: "Settings" };
    if (page === "certificates") {
      return { back: "Settings", large: "Certificates", scrolled: "Certificates", right: navIconButton("open-add-cert", "plus", "Add Certificate") };
    }
    if (page === "signingOptions") {
      return { back: "Settings", large: "Signing Options", scrolled: "Signing Options", right: navTextButton("save-options", "Save", null, true) };
    }
    if (page === "appearance") return { back: "Settings", large: "Appearance", scrolled: "Appearance" };
    if (page === "logs") return { back: "Settings", large: "Logs", scrolled: "Logs", right: navTextButton("copy-logs", "Copy", null, true) };
    if (page === "about") return { back: "Settings", large: "About", scrolled: "About" };
    if (page === "reset") return { back: "Settings", large: "Reset", scrolled: "Reset" };
  }
  return { large: "NexStore", scrolled: "NexStore" };
}

function navbarHTML(spec) {
  let html = '<div class="nav-row">';
  html += '<div class="nav-left">';
  if (spec.back) {
    html += '<button type="button" class="nav-btn nav-back" data-action="back" aria-label="Back">' + icon("chevron-left") + "<span>" + esc(spec.back) + "</span></button>";
  }
  html += "</div>";
  if (spec.inline) html += '<div class="nav-inline-title">' + esc(spec.inline) + "</div>";
  else html += '<div class="nav-center show-when-scrolled">' + esc(spec.scrolled || spec.large || "") + "</div>";
  html += '<div class="nav-right">' + (spec.right || "") + "</div>";
  html += "</div>";
  if (spec.large) html += '<div class="large-title">' + esc(spec.large) + "</div>";
  if (spec.search) {
    html += '<div class="search-row"><label class="search-box">' + icon("search") +
      '<input type="search" data-search="' + spec.search.key + '" placeholder="' + esc(spec.search.placeholder || "Search") + '" value="' + esc(spec.search.value || "") + '" autocapitalize="off" autocorrect="off" autocomplete="off" spellcheck="false"></label></div>';
  }
  return html;
}

function renderHeader(force) {
  const spec = navSpec();
  // The search value changes while typing; keep it out of the header signature.
  const sigSpec = Object.assign({}, spec);
  if (spec.search) sigSpec.search = { key: spec.search.key, placeholder: spec.search.placeholder };
  const sig = JSON.stringify(sigSpec);
  if (!force && sig === headerRenderedSig) return;
  headerRenderedSig = sig;
  const nav = $("navbar");
  nav.innerHTML = navbarHTML(spec);
}
function renderTabs() {
  const nodes = document.querySelectorAll("#tabbar .tab");
  let activeIndex = 0;
  let index = 0;
  for (const button of nodes) {
    const active = button.dataset.tab === tab;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", active ? "true" : "false");
    if (active) activeIndex = index;
    index += 1;
  }
  const lens = $("tab-lens");
  if (lens && lens.style) lens.style.transform = "translateX(" + (activeIndex * 100) + "%)";
}

function bannersHTML() {
  const parts = [];
  if (uploadJob) {
    const pct = typeof uploadJob.progress === "number" ? Math.max(0, Math.min(100, uploadJob.progress)) : null;
    parts.push('<div class="banner"><span class="spinner"></span><div class="b-text"><b>Importing ' + esc(uploadJob.name || "file") + '</b><span>Uploading' +
      (pct !== null ? " " + Math.round(pct) + "%" : "") + "</span>" + (pct !== null ? '<div class="progress"><i style="width:' + pct + '%"></i></div>' : "") + "</div></div>");
  }
  const task = state && state.task;
  if (task) {
    const pct = typeof task.progress === "number" ? Math.max(0, Math.min(100, task.progress)) : null;
    parts.push('<div class="banner"><span class="spinner"></span><div class="b-text"><b>' + esc(task.title || "Working…") +
      "</b><span>" + esc(task.step || "") + "</span>" + (pct !== null ? '<div class="progress"><i style="width:' + pct + '%"></i></div>' : "") + "</div></div>");
  }
  const result = state && state.result;
  if (result) {
    const cls = result.warning ? "warn" : (result.ok ? "ok" : "err");
    parts.push('<div class="banner ' + cls + '"><div class="b-text"><b>' + esc(result.title || "") + "</b><span>" + esc(result.message || "") +
      (result.output ? '</span><pre class="code">' + esc(result.output) + "</pre></div>" : "</div>") +
      '<button type="button" class="close-x" data-action="dismiss-result" aria-label="Close">×</button></div>');
  }
  if (netDown) {
    parts.push('<div class="banner err"><span class="spinner"></span><div class="b-text"><b>Reconnecting…</b><span>The local server did not answer.</span></div></div>');
  } else if (actionError) {
    parts.push('<div class="banner err"><div class="b-text"><b>Action failed</b><span>' + esc(actionError) + '</span></div><button type="button" class="close-x" data-action="clear-error" aria-label="Close">×</button></div>');
  } else if (notice) {
    parts.push('<div class="banner ok"><div class="b-text"><b>' + esc(notice) + "</b></div></div>");
  }
  return parts.join("");
}
function renderBanners() {
  const el = $("banners");
  if (el) el.innerHTML = bannersHTML();
}

// ------------------------------------------------------------------ generic grouped cells

function group(inner) { return '<div class="group">' + inner + "</div>"; }
function formHeader(text) { return '<div class="form-header">' + esc(text) + "</div>"; }
function formFooter(text) { return '<div class="form-footer">' + esc(text) + "</div>"; }
function chevronIcon(down) { return '<span class="chev-icon">' + icon(down ? "chevron-down" : "chevron-right") + "</span>"; }

function cellLink(opts) {
  const iconPart = opts.iconHtml || (opts.iconName ? '<span class="cell-icon-box ' + (opts.iconClass || "") + '">' + icon(opts.iconName) + "</span>" : "");
  const value = opts.value ? '<span class="cell-value ' + (opts.valueClass || "") + '">' + esc(opts.value) + "</span>" : "";
  const chev = opts.chevron === false ? "" : chevronIcon(false);
  return '<button type="button" class="cell tappable' + (iconPart ? " icon-cell" : "") + (opts.danger ? " danger" : "") + '" data-action="' + opts.action + '"' + attrsStr(opts.attrs) + ">" +
    iconPart + '<div class="cell-body"><div class="cell-title">' + esc(opts.title) + "</div>" +
    (opts.subtitle ? '<div class="cell-subtitle line2">' + esc(opts.subtitle) + "</div>" : "") + "</div>" + value + chev + "</button>";
}
function cellToggle(prefix, key, label, checked, iconName) {
  return '<label class="cell icon-cell switch-cell"><span class="cell-icon-box">' + icon(iconName) + '</span><span class="switch-label">' + esc(label) +
    '</span><span class="switch"><input type="checkbox" id="' + prefix + key + '"' + (checked ? " checked" : "") + '><span class="knob"></span></span></label>';
}
function selOptions(value, pairs) {
  return pairs.map(([val, label]) => '<option value="' + esc(val) + '"' + (String(value) === String(val) ? " selected" : "") + ">" + esc(label) + "</option>").join("");
}
function cellSelect(prefix, key, label, value, pairs, iconName) {
  return '<label class="cell icon-cell"><span class="cell-icon-box">' + icon(iconName) + '</span><span class="switch-label">' + esc(label) +
    '</span><span class="select-wrap"><select id="' + prefix + key + '">' + selOptions(value, pairs) + "</select></span></label>";
}
function cellInput(prefix, key, label, value, placeholder, opts) {
  opts = opts || {};
  const iconPart = opts.iconName ? '<span class="cell-icon-box">' + icon(opts.iconName) + "</span>" : "";
  return '<label class="cell' + (iconPart ? " icon-cell" : "") + '"><span class="cell-label">' + esc(label) +
    '</span><span class="cell-row-input"><input class="cell-input" type="' + (opts.type || "text") + '" id="' + prefix + key + '" value="' + esc(value == null ? "" : value) +
    '" placeholder="' + esc(placeholder || "") + '" autocapitalize="off" autocorrect="off" spellcheck="false"' + (opts.enter ? ' data-enter="' + opts.enter + '"' : "") + "></span></label>";
}
function cellTextarea(prefix, key, label, value, placeholder, rows) {
  return '<label class="cell textarea-cell"><span class="cell-label">' + esc(label) + '</span><textarea id="' + prefix + key + '" rows="' + (rows || 3) +
    '" placeholder="' + esc(placeholder || "") + '" autocapitalize="off" autocorrect="off" spellcheck="false">' + esc(value == null ? "" : value) + "</textarea></label>";
}
function emptyHTML(iconName, title, desc, buttonLabel, action, attrs) {
  return '<div class="empty">' + icon(iconName) + "<h3>" + esc(title) + "</h3><p>" + esc(desc) + "</p>" +
    (buttonLabel ? '<button type="button" class="link-btn" data-action="' + action + '"' + attrsStr(attrs) + ">" + esc(buttonLabel) + "</button>" : "") + "</div>";
}

// ------------------------------------------------------------------ Sources

function sourcesHomeHTML() {
  const sources = state.sources || [];
  const query = sourceQuery.trim().toLowerCase();
  const filtered = sources.filter((src) => !query || String(src.name || "").toLowerCase().includes(query) || String(src.url || "").toLowerCase().includes(query));
  if (!filtered.length) {
    return emptyHTML("globe", "No Repositories", "Get started by adding your first repository.", "Add Source", "open-add-source");
  }
  let html = '<div style="height:8px"></div>' +
    '<div class="group"><button type="button" class="cell icon-cell tappable" data-action="open-source" data-url="all">' +
      iconHTML({ src: base + "assets/repositories.png", size: "56" }) +
      '<div class="cell-body"><div class="cell-title">All Repositories</div><div class="cell-subtitle">See all apps from your sources</div></div>' +
      chevronIcon(false) + "</button></div>" +
    '<div class="large-head">Repositories <small>' + filtered.length + "</small></div><div class=\"group\">";
  for (const src of filtered) {
    html += '<button type="button" class="cell icon-cell tappable" data-action="open-source" data-url="' + esc(src.url) + '" data-context="source" data-name="' + esc(src.name) + '">' +
      iconHTML({ name: src.name, tint: src.tint, url: src.icon_url, size: "56" }) +
      '<div class="cell-body"><div class="cell-title">' + esc(src.name || "Unknown") + '</div><div class="cell-subtitle line2">' + esc(src.url) + "</div></div>" +
      chevronIcon(false) + "</button>";
  }
  html += "</div>";
  return html;
}

function newsCardsHTML(items) {
  if (!items || !items.length) return "";
  let html = '<div class="news-row">';
  for (const item of items) {
    const bg = item.tint || "#1e4ed8";
    html += '<button type="button" class="news-card" style="background:' + esc(bg) + '" data-action="open-news" data-source="' + esc(item.srcUrl) + '" data-id="' + esc(item.id) + '">' +
      (item.image_url ? '<img src="' + esc(item.image_url) + '" alt="" loading="lazy" onerror="this.remove()">' : "") +
      "<span>" + esc(item.title || "") + "</span></button>";
  }
  return html + "</div>";
}

function sourceAppsHTML(url) {
  const isAll = url === "all";
  const list = isAll ? (state.sources || []) : (state.sources || []).filter((s) => s.url === url);
  if (!list.length) {
    return emptyHTML("globe", "Source Not Found", "This repository is no longer in your sources.", "Back", "back");
  }
  const news = [];
  for (const src of list) {
    const items = (src.news || []).slice().reverse();
    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      news.push(Object.assign({}, item, { srcUrl: src.url, id: item.identifier || String(i) }));
    }
  }
  const rows = [];
  for (const src of list) for (const app of src.apps || []) rows.push({ app: app, src: src });
  const query = sourceQuery.trim().toLowerCase();
  const filtered = rows.filter(({ app }) => {
    if (!query) return true;
    return [app.name, app.developer, app.bundle_id, app.subtitle, app.description].some((v) => String(v || "").toLowerCase().includes(query));
  });
  let html = "";
  const errors = list.filter((s) => s.error || s.note);
  if (errors.length) {
    html += '<div class="group" style="margin-top:12px">' + errors.map((s) => '<div class="note-cell ' + (s.error ? "err" : "warn") + '">' + esc(s.error || s.note) + "</div>").join("") + "</div>";
  }
  if (!query) html += newsCardsHTML(news);
  html += '<div class="large-head">' + filtered.length + " Apps</div>";
  if (!rows.length) {
    html += state.task
      ? '<div class="group"><div class="cell"><span class="spinner"></span><div class="cell-body"><div class="cell-title">Loading Apps…</div></div></div></div>'
      : emptyHTML("question-app", "No Apps", "This repository did not return any apps.");
    return html;
  }
  if (!filtered.length) {
    html += emptyHTML("search", "No Results", "No apps match your search.");
    return html;
  }
  html += '<div class="group">';
  for (const { app, src } of filtered) {
    const latest = (app.versions || [])[0] || {};
    const desc = app.description || "An awesome application";
    html += '<div class="cell icon-cell tappable" data-action="open-app" data-source="' + esc(src.url) + '" data-key="' + esc(app.key) + '">' +
      iconHTML({ name: app.name, tint: app.tint, url: app.icon_url, size: "56" }) +
      '<div class="cell-body"><div class="cell-title">' + esc(app.name) + '</div><div class="cell-subtitle line2">' + esc(latest.version || "—") + " • " + esc(desc) + "</div></div>" +
      '<button type="button" class="pill-btn" data-action="get-app" data-source="' + esc(src.url) + '" data-key="' + esc(app.key) + '"' + busyAttr() + ">Get</button></div>";
  }
  html += "</div>";
  return html;
}

function appDetailHTML(sourceUrl, key) {
  const src = sourceByUrl(sourceUrl);
  const app = src ? (src.apps || []).find((item) => item.key === key) : null;
  if (!src || !app) return emptyHTML("question-app", "App Not Found", "This app is no longer in the repository.", "Back", "back");
  const versions = app.versions || [];
  const latest = versions[0] || {};
  const permissions = app.permissions || {};
  const entitlements = permissions.entitlements || [];
  const privacy = permissions.privacy || [];
  let html = '<div class="detail-wrap">';
  html += '<div class="detail-top">' +
    iconHTML({ name: app.name, tint: app.tint, url: app.icon_url, size: "111" }) +
    '<div class="detail-info"><div class="detail-name">' + esc(app.name) + '</div><div class="detail-desc">' + esc(app.description || "An awesome application") + "</div>" +
    '<div class="detail-actions"><button type="button" class="pill-btn" data-action="get-app" data-source="' + esc(src.url) + '" data-key="' + esc(app.key) + '"' + busyAttr() + ">Get</button></div></div></div>";
  html += '<div class="detail-pills">' +
    (latest.version ? '<span class="tag-pill blue">' + icon("tag") + esc(latest.version) + "</span>" : "") +
    (latest.size ? '<span class="tag-pill">' + icon("archivebox") + esc(fmtSize(latest.size)) + "</span>" : "") +
    (app.beta ? '<span class="tag-pill orange">Beta</span>' : "") +
    (app.downloaded ? '<span class="tag-pill green">' + icon("check") + "Downloaded</span>" : "") + "</div>";
  if ((app.screenshots || []).length) {
    html += '<div class="detail-section"><h2>Screenshots</h2><div class="screens">' +
      app.screenshots.map((u) => '<img src="' + esc(u) + '" alt="" loading="lazy" onerror="this.remove()">').join("") + "</div></div>";
  }
  if (latest.version || latest.notes || latest.date) {
    html += '<div class="detail-section"><h2>What\'s New</h2><div class="version-row"><div class="version-head">' + esc(latest.version || "") +
      (latest.date ? "<small>" + esc(shortDate(latest.date)) + "</small>" : "") + "</div>" +
      (latest.notes || latest.build ? "<p>" + esc(latest.notes || ("Build " + latest.build)) + "</p>" : "") + "</div>" +
      (versions.length > 1 ? '<button type="button" class="cell tappable noicon" style="padding-left:0;padding-right:0;background:transparent;min-height:38px" data-action="open-versions" data-source="' + esc(src.url) + '" data-key="' + esc(app.key) + '"><div class="cell-body"><div class="cell-title" style="font-size:15px">Version History</div></div>' + chevronIcon(false) + "</button>" : "") +
      "</div>";
  }
  if (app.description) {
    html += '<div class="detail-section"><h2>Description</h2><div class="detail-text">' + esc(app.description) + "</div></div>";
  }
  const infoRows = [];
  if (src.name) infoRows.push(["Source", src.name]);
  if (app.developer) infoRows.push(["Developer", app.developer]);
  if (latest.size || app.size) infoRows.push(["Size", fmtSize(latest.size || app.size)]);
  if (app.category) infoRows.push(["Category", app.category]);
  if (latest.version) infoRows.push(["Version", latest.version]);
  if (latest.date) infoRows.push(["Updated", shortDate(latest.date)]);
  if (app.bundle_id) infoRows.push(["Identifier", app.bundle_id]);
  if (infoRows.length) {
    html += '<div class="detail-section"><h2>Information</h2>' +
      infoRows.map(([k, v]) => '<div class="kv-row"><span class="k">' + esc(k) + '</span><span class="v">' + esc(v) + "</span></div>").join("") + "</div>";
  }
  if (entitlements.length || privacy.length) {
    html += '<div class="detail-section"><h2>Permissions</h2>';
    if (entitlements.length) html += '<div class="kv-row"><span class="k">Entitlements</span><span class="v">' + esc(entitlements.join("\n")) + "</span></div>";
    for (const item of privacy) {
      html += '<div class="kv-row"><span class="k">' + esc(item.name || "") + '</span><span class="v">' + esc(item.description || "") + "</span></div>";
    }
    html += "</div>";
  }
  html += "</div>";
  return html;
}

// ------------------------------------------------------------------ Library

function signedExpirationButton(app) {
  const cert = app.certificate ? certByUuid(app.certificate) : null;
  if (cert && cert.revoked) {
    return '<button type="button" class="pill-btn exp red" data-action="install-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Revoked</button>";
  }
  if (cert && typeof cert.days_left === "number") {
    return '<button type="button" class="pill-btn exp ' + expClass(cert.days_left) + '" data-action="install-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">" + esc(expLabel(cert)) + "</button>";
  }
  return '<button type="button" class="pill-btn" data-action="install-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Install</button>";
}

function libraryRowHTML(app, kind) {
  const sub = (app.version && app.identifier) ? app.version + " • " + app.identifier : "Unknown";
  const pill = kind === "signed"
    ? signedExpirationButton(app)
    : '<button type="button" class="pill-btn" data-action="sign-app" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Sign</button>";
  return '<div class="cell icon-cell tappable" data-action="app-info" data-kind="' + kind + '" data-uuid="' + esc(app.uuid) + '" data-context="' + (kind === "signed" ? "signed-app" : "imported-app") + '">' +
    iconHTML({ name: app.name, uuid: app.has_icon ? app.uuid : "", size: "57" }) +
    '<div class="cell-body"><div class="cell-title">' + esc(app.name || "Unknown") + '</div><div class="cell-subtitle line2">' + esc(sub) + "</div></div>" + pill + "</div>";
}

function libraryHTML() {
  const signed = state.signed || [];
  const imported = state.imported || [];
  const query = libQuery.trim().toLowerCase();
  const match = (app) => {
    if (!query) return true;
    return [app.name, app.identifier, app.version, app.certificate_name].some((v) => String(v || "").toLowerCase().includes(query));
  };
  const signedList = signed.filter(match);
  const importedList = imported.filter(match);
  if (!signed.length && !imported.length) {
    return '<div style="height:20px"></div>' + emptyHTML("question-app", "No Apps", "Get started by importing your first IPA file.", "Import", "open-import-menu");
  }
  if (!signedList.length && !importedList.length) {
    return emptyHTML("search", "No Results", "No apps match your search.");
  }
  let html = "";
  if (signedList.length) {
    html += '<div class="large-head">Signed <small>' + signedList.length + '</small></div><div class="group">' +
      signedList.map((app) => libraryRowHTML(app, "signed")).join("") + "</div>";
  }
  if (importedList.length) {
    html += '<div class="large-head">Imported <small>' + importedList.length + '</small></div><div class="group">' +
      importedList.map((app) => libraryRowHTML(app, "imported")).join("") + "</div>";
  }
  return html;
}

// ------------------------------------------------------------------ Certificates page

function certCardHTML(cert) {
  const pills = [];
  pills.push(certStatusBadge(cert.status, cert.status_title));
  if (cert.ppq_check) pills.push('<span class="tag-pill red">' + icon("shield") + "PPQCheck</span>");
  if (cert.expiration_text) pills.push(expTag(cert));
  return '<button type="button" class="cert-card' + (cert.is_default ? " selected" : "") + '" data-action="cert-select" data-uuid="' + esc(cert.uuid) + '" data-context="cert">' +
    '<div class="cert-name">' + esc(cert.display_name || cert.name || "Unknown") + "</div>" +
    '<div class="cert-sub">' + esc(cert.app_id_name || cert.subtitle || cert.origin || "Unknown") + "</div>" +
    '<div class="pills">' + pills.join("") + "</div></button>";
}

function certificatesHTML() {
  const certificates = state.certificates || [];
  if (!certificates.length) {
    return '<div style="height:20px"></div>' + emptyHTML("question-folder", "No Certificates", "Get started signing by importing your first certificate.", "Import", "open-add-cert");
  }
  return '<div style="height:8px"></div><div class="cert-grid">' + certificates.map(certCardHTML).join("") + "</div>" +
    formFooter("Tap a certificate to select it. Touch and hold (or right-click) for Info, Refresh Status, or Delete.");
}

// ------------------------------------------------------------------ Settings pages

function optionsFormHTML(prefix, o) {
  o = o || {};
  const appearance = [["default", "Default"], ["Light", "Light"], ["Dark", "Dark"]];
  const minimum = [["default", "Default"], ["16.0", "iOS 16.0"], ["15.0", "iOS 15.0"], ["14.0", "iOS 14.0"], ["13.0", "iOS 13.0"], ["12.0", "iOS 12.0"]];
  const signing = [["default", "Default"], ["onlyModify", "Only Modify"]];
  const injectPath = [["@executable_path", "@executable_path"], ["@rpath", "@rpath"]];
  const injectFolder = [["/", "App root ( / )"], ["/Frameworks/", "Frameworks folder ( /Frameworks/ )"]];
  let html = "";
  html += formHeader("Protection") + group(
    cellToggle(prefix, "ppq_protection", "PPQ Protection", !!o.ppq_protection, "shield") +
    cellToggle(prefix, "dynamic_protection", "Dynamic Protection", !!o.dynamic_protection, "bolt") +
    cellInput(prefix, "ppq_string", "PPQ String", o.ppq_string, "Random 6 characters")
  ) + formFooter("Enabling any protection will append a random string to the bundle identifiers of the apps you sign, this is to ensure your Apple ID does not get flagged by Apple.");
  html += formHeader("General") + group(
    cellSelect(prefix, "app_appearance", "Appearance", o.app_appearance || "default", appearance, "paintbrush") +
    cellSelect(prefix, "minimum_app_requirement", "Minimum Requirement", o.minimum_app_requirement || "default", minimum, "gauge")
  );
  html += group(cellSelect(prefix, "signing_option", "Signing Type", o.signing_option || "default", signing, "signature"));
  html += formHeader("App Features") + group(
    cellToggle(prefix, "file_sharing", "File Sharing", !!o.file_sharing, "folder") +
    cellToggle(prefix, "itunes_file_sharing", "iTunes File Sharing", !!o.itunes_file_sharing, "music") +
    cellToggle(prefix, "pro_motion", "Pro Motion", !!o.pro_motion, "gauge") +
    cellToggle(prefix, "game_mode", "Game Mode", !!o.game_mode, "gamepad") +
    cellToggle(prefix, "ipad_fullscreen", "iPad Fullscreen", !!o.ipad_fullscreen, "ipad")
  );
  html += formHeader("Removal") + group(
    cellToggle(prefix, "remove_url_scheme", "Remove URL Scheme", !!o.remove_url_scheme, "link") +
    cellToggle(prefix, "remove_provisioning", "Remove Provisioning", !!o.remove_provisioning, "doc-gear")
  ) + formFooter("Removing the provisioning file will exclude the mobileprovision file from being embedded inside of the application when signing, to help prevent any detection.");
  html += group(cellToggle(prefix, "change_language_files", "Force Localize", !!o.change_language_files, "bubble")) +
    formFooter("By default, localized titles for the app won't be changed, however this option overrides it.");
  html += formHeader("Post Signing") + group(
    cellToggle(prefix, "post_install_app_after_signed", "Install After Signing", !!o.post_install_app_after_signed, "download") +
    cellToggle(prefix, "post_delete_app_after_signed", "Delete After Signing", !!o.post_delete_app_after_signed, "trash")
  ) + formFooter("This will delete your imported application after signing, to save on using unneeded space.");
  html += formHeader("Experiments") + group(
    cellToggle(prefix, "experiment_replace_substrate_with_ellekit", "Replace Substrate with ElleKit", !!o.experiment_replace_substrate_with_ellekit, "pencil") +
    cellToggle(prefix, "experiment_support_liquid_glass", "Enable Liquid Glass", !!o.experiment_support_liquid_glass, "sparkle")
  ) + formFooter("This option force converts apps to try to use the new liquid glass redesign iOS 26 introduced, this may not work for all applications due to differing frameworks.");
  html += formHeader("Tweaks") + group(
    cellTextarea(prefix, "injection_files", "Tweaks to add (.dylib or .deb)", Array.isArray(o.injection_files) ? o.injection_files.join("\n") : "", "~/Documents/tweak.dylib\n~/Documents/tweak.deb", 3) +
    cellTextarea(prefix, "remove_files", "Files to remove from the app", Array.isArray(o.remove_files) ? o.remove_files.join("\n") : "", "Frameworks/CydiaSubstrate.framework", 2) +
    cellTextarea(prefix, "disinjection_files", "Load paths to remove", Array.isArray(o.disinjection_files) ? o.disinjection_files.join("\n") : "", "@executable_path/demo.dylib", 2) +
    cellSelect(prefix, "inject_path", "Inject Path", o.inject_path || "@executable_path", injectPath, "folder") +
    cellSelect(prefix, "inject_folder", "Inject Folder", o.inject_folder || "/Frameworks/", injectFolder, "folder") +
    cellToggle(prefix, "inject_into_extensions", "Inject into Extensions", !!o.inject_into_extensions, "box")
  ) + formFooter("Files are copied into the app. Dylibs from a .deb are unpacked. Load-command changes are not applied in a-Shell.");
  html += formHeader("Replacements") + group(
    cellTextarea(prefix, "display_names", "Display Names", o.display_names && typeof o.display_names === "object" ? Object.keys(o.display_names).map((k) => k + "=" + o.display_names[k]).join("\n") : "", "Old Name=New Name", 2) +
    cellTextarea(prefix, "identifiers", "Identifiers", o.identifiers && typeof o.identifiers === "object" ? Object.keys(o.identifiers).map((k) => k + "=" + o.identifiers[k]).join("\n") : "", "com.old.app=com.new.app", 2)
  ) + formFooter("This allows you to set rules for automatically replacing the Bundle ID or Display Name when signing an app.");
  return html;
}

function signingOptionsPageHTML() {
  const o = state.options || {};
  return '<div style="height:4px"></div>' + optionsFormHTML("set-", o) +
    '<div style="height:20px"></div><div class="group"><button type="button" class="cell tappable noicon danger" data-action="reset-options"' + busyAttr() + '><div class="cell-body"><div class="cell-title" style="color:var(--red)">Reset Signing Options</div></div></button></div>' +
    formFooter("Resets every signing option to its default value.");
}

function settingsHomeHTML() {
  const cert = selectedCert();
  let html = '<div style="height:8px"></div>';
  html += group(cellLink({
    action: "open-page", attrs: { page: "about" }, title: "About NexStore",
    iconHtml: iconHTML({ src: base + "assets/icon.png", size: "29" }), iconCell: true,
  }));
  html += '<div style="height:16px"></div>' + group(cellLink({
    action: "open-page", attrs: { page: "appearance" }, title: "Appearance", iconName: "paintbrush",
  }));
  html += formHeader("Certificates");
  let certInner = "";
  if (cert) {
    certInner += '<button type="button" class="cell icon-cell tappable" data-action="cert-info" data-uuid="' + esc(cert.uuid) + '">' +
      '<span class="cert-pick-icon">' + icon("cert") + '</span><div class="cell-body"><div class="cell-title">' + esc(cert.display_name || "Certificate") +
      '</div><div class="cell-subtitle line2">' + esc(cert.app_id_name || cert.subtitle || "") + '</div><div class="pills">' + certStatusBadge(cert.status, cert.status_title) + (cert.expiration_text ? expTag(cert) : "") + "</div></div></button>";
  } else {
    certInner += '<div class="cell noicon"><div class="cell-body"><div class="cell-subtitle">No Certificate</div></div></div>';
  }
  certInner += cellLink({ action: "open-page", attrs: { page: "certificates" }, title: "Certificates", iconName: "seal" });
  html += group(certInner) + formFooter("Add and manage certificates used for signing applications.");
  html += formHeader("Options") + group(
    cellLink({ action: "open-page", attrs: { page: "signingOptions" }, title: "Signing Options", iconName: "signature" }) +
    cellLink({ action: "open-page", attrs: { page: "logs" }, title: "Logs", iconName: "doc-gear" })
  ) + formFooter("Configure custom modifications to apps and the way signing works. Logs shows what the app is doing.");
  const dataDir = (state.export_dir || "").replace(/NexStore$/, ".nexstore");
  html += formHeader("Folders") + group(
    '<button type="button" class="cell icon-cell tappable" data-action="copy-text" data-text="' + esc(dataDir) + '"><span class="cell-icon-box">' + icon("folder") + '</span><div class="cell-body"><div class="cell-title">Data Folder</div><div class="cell-subtitle mono">' + esc(dataDir) + "</div></div></button>" +
    '<button type="button" class="cell icon-cell tappable" data-action="copy-text" data-text="' + esc(state.export_dir || "") + '"><span class="cell-icon-box">' + icon("folder") + '</span><div class="cell-body"><div class="cell-title">Export Folder</div><div class="cell-subtitle mono">' + esc(state.export_dir || "") + "</div></div></button>"
  ) + formFooter("All of the apps files are contained in the documents directory. Tap a folder path to copy it.");
  html += '<div style="height:20px"></div>' + group(cellLink({
    action: "open-page", attrs: { page: "reset" }, title: "Reset", iconName: "trash", iconClass: "red",
  }) + cellLink({
    action: "quit-app", title: "Quit NexStore", iconName: "xmark", iconClass: "red", chevron: false,
  })) + formFooter("Reset the applications sources, certificates, apps, and general contents. Quit closes the page and returns to a-Shell.");
  return html;
}

function appearancePageHTML() {
  const themes = [["system", "System"], ["light", "Light"], ["dark", "Dark"]];
  let html = formHeader("Appearance") + '<div class="group"><div class="segmented">' +
    themes.map(([value, label]) => '<button type="button" class="' + (theme === value ? "active" : "") + '" data-action="set-theme" data-value="' + value + '">' + label + "</button>").join("") +
    "</div></div>";
  html += formHeader("Theme") + '<div class="group"><div class="swatches">' +
    TINT_OPTIONS.map(([name, hex]) => '<button type="button" class="swatch' + (String(tint).toLowerCase() === hex.toLowerCase() ? " selected" : "") + '" data-action="set-tint" data-color="' + hex + '" aria-label="' + esc(name) + '"><i style="background:' + hex + '"></i><span>' + esc(name) + "</span></button>").join("") +
    "</div></div>";
  html += '<div style="height:16px"></div><div class="group"><label class="cell noicon"><span class="cell-label">Custom Theme Color</span><span class="cell-row-input" style="justify-content:flex-end"><input type="color" id="tint-picker" value="' + esc(/^#[0-9a-f]{6}$/i.test(tint) ? tint : "#1E4ED8") + '" style="width:32px;height:32px;border:0;background:none;padding:0"></span></label></div>';
  return html;
}

function aboutPageHTML() {
  return '<div class="cert-hero"><img src="' + base + 'assets/icon.png" alt="" style="width:84px;height:84px;object-fit:contain;background:var(--card);border-radius:20px;padding:10px">' +
    '<h2 style="color:var(--accent)">NexStore</h2><p>Version ' + esc(state.version) + " • for a-Shell</p></div>" +
    formHeader("About") + group(
      '<div class="cell noicon"><div class="cell-body"><div class="cell-title">NexStore for a-Shell</div><div class="cell-subtitle line2">AltSource repositories, NexCerts certificates and a signing library.</div></div></div>' +
      '<div class="cell noicon"><div class="cell-body"><div class="cell-title">Repository</div><div class="cell-subtitle mono">github.com/martinAJM03/a-shell-apps</div></div></div>' +
      '<div class="cell noicon"><div class="cell-body"><div class="cell-title">Credits</div><div class="cell-subtitle line2">NexStore by NovaDev404 and contributors.</div></div></div>'
    ) + formFooter("Install exports the signed IPA to the export folder and opens the share sheet in a-Shell. Signing runs on this device with the selected certificate: code signature, entitlements and provisioning profile.");
}

function logsPageHTML() {
  const lines = (state && state.logs) || [];
  const body = lines.length ? lines.join("\n") : "No log lines yet.";
  let html = formHeader("Recent Logs") +
    '<div class="group"><pre class="logs-text" id="logs-text">' + esc(body) + "</pre></div>" +
    '<div style="height:16px"></div>' + group(
      '<button type="button" class="cell icon-cell tappable" data-action="copy-logs"><span class="cell-icon-box">' + icon("copy") + '</span><div class="cell-body"><div class="cell-title">Copy Logs</div><div class="cell-subtitle">Copy every line to send to the developer</div></div></button>' +
      '<button type="button" class="cell icon-cell tappable" data-action="refresh-logs"><span class="cell-icon-box">' + icon("refresh") + '</span><div class="cell-body"><div class="cell-title">Refresh</div><div class="cell-subtitle">Pull the latest lines</div></div></button>'
    );
  html += formFooter("Logs are also saved in Documents/.nexstore/nexstore.log. In a-Shell, type nexstore log to print them.");
  return html;
}

function resetPageHTML() {
  return '<div style="height:8px"></div>' + group(
    '<button type="button" class="cell tappable noicon danger" data-action="reset-options"' + busyAttr() + '><div class="cell-body"><div class="cell-title" style="color:var(--red)">Reset Signing Options</div></div></button>' +
    '<button type="button" class="cell tappable noicon danger" data-action="reset-appearance"><div class="cell-body"><div class="cell-title" style="color:var(--red)">Reset Appearance</div></div></button>'
  ) + formFooter("Reset settings to their defaults. This action cannot be undone.");
}

// ------------------------------------------------------------------ content dispatch

function contentSig() {
  return [
    tab, JSON.stringify(sourceStack), JSON.stringify(settingsStack),
    libQuery, sourceQuery, Array.from(expandedGroups).sort().join(","),
    theme, tint, state ? state.rev : -1, state && state.task ? state.task.id : 0,
    settingsPage() === "logs" && state ? state.log_rev : -1,
  ].join("|");
}

function renderContent() {
  const el = $("content");
  if (!state) { el.innerHTML = '<div class="empty"><span class="spinner" style="margin:0 auto 12px"></span><p>Connecting to the local server…</p></div>'; return; }
  let html = "";
  if (tab === "sources") {
    const top = sourceTop();
    if (!top) html = sourcesHomeHTML();
    else if (top.type === "apps") html = sourceAppsHTML(top.url);
    else if (top.type === "detail") html = appDetailHTML(top.source, top.key);
  } else if (tab === "library") {
    html = libraryHTML();
  } else if (tab === "settings") {
    const page = settingsPage();
    if (!page) html = settingsHomeHTML();
    else if (page === "certificates") html = certificatesHTML();
    else if (page === "signingOptions") html = signingOptionsPageHTML();
    else if (page === "appearance") html = appearancePageHTML();
    else if (page === "logs") html = logsPageHTML();
    else if (page === "about") html = aboutPageHTML();
    else if (page === "reset") html = resetPageHTML();
  }
  el.innerHTML = html;
}

function render(force) {
  applyTheme();
  renderHeader(force);
  renderTabs();
  renderBanners();
  if (!state) { contentRenderedSig = ""; renderContent(); return; }
  const sig = contentSig();
  if (sig !== contentRenderedSig || force) { contentRenderedSig = sig; renderContent(); }
  if (sheet && sheet.type === "nexcerts") updateNexcertsBody();
  if (sheet && sheet.type === "add-source") updateFeaturedInSheet();
}

function refreshView() {
  saveStacks();
  headerRenderedSig = "";
  contentRenderedSig = "";
  render(true);
  try { window.scrollTo(0, 0); } catch (e) {}
  const nav = $("navbar");
  if (nav && nav.classList) nav.classList.remove("scrolled");
}

function switchTab(next) {
  if (next === "certificates") {
    tab = "settings";
    if (!settingsStack.length || settingsStack[settingsStack.length - 1].page !== "certificates") settingsStack.push({ page: "certificates" });
  } else if (TABS.includes(next)) {
    tab = next;
  } else return;
  try { sessionStorage.setItem("nexstore.tab", tab); } catch (e) {}
  closeSheet();
  closeAlert();
  refreshView();
}

function back() {
  if (tab === "sources" && sourceStack.length) {
    sourceStack.pop();
    sourceQuery = "";
  } else if (tab === "settings" && settingsStack.length) {
    settingsStack.pop();
  } else return;
  refreshView();
}

function pushSource(entry) {
  sourceStack.push(entry);
  sourceQuery = "";
  refreshView();
}
function pushSettings(page) {
  settingsStack.push({ page: page });
  refreshView();
}

// ------------------------------------------------------------------ sheets and alerts

function sheetError(message) {
  const el = $("sheet-error");
  if (!el) return;
  el.hidden = !message;
  el.textContent = message || "";
}
function closeSheet() {
  sheet = null;
  const el = $("sheet");
  if (!el) return;
  el.hidden = true;
  el.innerHTML = "";
  el.className = "sheet";
  $("sheet-backdrop").hidden = true;
  if (!alertState) document.body.classList.remove("sheet-open");
}
function closeAlert() {
  alertState = null;
  const el = $("alert");
  if (el) { el.hidden = true; el.innerHTML = ""; }
  $("alert-backdrop").hidden = true;
  if (!sheet) document.body.classList.remove("sheet-open");
}
function openAlert(opts) {
  alertState = opts || {};
  const el = $("alert");
  el.innerHTML = '<div class="a-body"><h3>' + esc(opts.title || "") + "</h3>" +
    (opts.message ? "<p>" + esc(opts.message) + "</p>" : "") +
    (opts.input != null ? '<input class="a-input" id="alert-input" type="' + esc(opts.inputType || "text") + '" placeholder="' + esc(opts.placeholder || "") + '" value="' + esc(opts.input || "") + '" autocapitalize="off" autocorrect="off" spellcheck="false">' : "") +
    '</div><div class="a-actions"><button type="button" data-action="alert-cancel">' + esc(opts.cancelLabel || "Cancel") + '</button><button type="button" class="strong' + (opts.destructive ? " destructive" : "") + '" data-action="alert-confirm">' + esc(opts.confirmLabel || "OK") + "</button></div>";
  el.hidden = false;
  $("alert-backdrop").hidden = false;
  document.body.classList.add("sheet-open");
  if (opts.input != null) {
    const input = $("alert-input");
    setTimeout(() => { try { input.focus(); } catch (e) {} }, 80);
  }
}
function confirmAlert(title, message, confirmLabel, onConfirm) {
  openAlert({ title: title, message: message, confirmLabel: confirmLabel, destructive: true, onConfirm: onConfirm });
}
function openMenu(title, items) {
  sheet = { type: "menu" };
  let html = '<div class="menu-group">' + (title ? '<div class="menu-title">' + esc(title) + "</div>" : "");
  for (const item of items) {
    html += '<button type="button" class="' + (item.destructive ? "destructive" : "") + '" data-action="' + item.action + '"' + attrsStr(item.attrs) + ">" + esc(item.label) + "</button>";
  }
  html += '</div><button type="button" class="menu-cancel" data-action="close-sheet">Cancel</button>';
  const el = $("sheet");
  el.className = "sheet menu-sheet";
  el.innerHTML = html;
  el.hidden = false;
  $("sheet-backdrop").hidden = false;
  document.body.classList.add("sheet-open");
}

function sheetNav(title, leftHTML, rightHTML, glyph) {
  return '<div class="sheet-grabber"></div><div class="sheet-nav">' +
    '<div class="s-side">' + (leftHTML || "") + "</div>" +
    '<div class="s-title">' + (glyph ? '<img class="s-glyph" src="' + base + 'assets/icon.png" alt="">' : esc(title || "")) + "</div>" +
    '<div class="s-side right">' + (rightHTML || "") + "</div></div>";
}
function cancelSheetBtn(label) {
  return '<button type="button" class="s-btn" data-action="close-sheet">' + esc(label || "Cancel") + "</button>";
}
function doneSheetBtn(label) {
  return '<button type="button" class="s-btn strong" data-action="close-sheet">' + esc(label || "Done") + "</button>";
}
function sheetHead(title, leftHTML, rightHTML, glyph) {
  return sheetNav(title, leftHTML, rightHTML, glyph) + '<p class="sheet-error" id="sheet-error" hidden></p>';
}

function openSheet(type, data) {
  sheet = Object.assign({ type: type }, data || {});
  let html = "";
  if (type === "add-source") html = addSourceSheetHTML();
  else if (type === "import") html = importUrlSheetHTML();
  else if (type === "sign") html = signSheetHTML(sheet.uuid);
  else if (type === "add-cert") html = addCertSheetHTML();
  else if (type === "app-info") html = appInfoSheetHTML(sheet.uuid, sheet.kind);
  else if (type === "cert-info") html = certInfoSheetHTML(sheet.uuid);
  else if (type === "nexcerts") html = nexcertsSheetHTML();
  else if (type === "news") html = newsSheetHTML(sheet.source, sheet.id);
  else if (type === "versions") html = versionsSheetHTML(sheet.source, sheet.key);
  else if (type === "import-url") html = importUrlSheetHTML();
  if (!html) { sheet = null; return; }
  const el = $("sheet");
  el.className = "sheet";
  el.innerHTML = html;
  el.hidden = false;
  $("sheet-backdrop").hidden = false;
  document.body.classList.add("sheet-open");
  el.scrollTop = 0;
  if (type === "add-source") maybeLoadFeatured();
  if (type === "nexcerts") ensureCatalog();
  if (type === "add-cert") { certFiles = { p12: null, prov: null }; updateCertSave(); }
  if (type === "import-url") {
    const input = $("import-url");
    if (input) setTimeout(() => { try { input.focus(); } catch (e) {} }, 100);
  }
}

// ------------------------------------------------------------------ sheet content builders

function featuredHTML() {
  const items = state && state.featured || [];
  if (!items.length) {
    const loading = state && state.task && state.task.title === "Fetching featured sources";
    return '<div class="cell noicon"><div class="cell-body"><div class="cell-subtitle">' + (loading ? "Loading featured sources…" : "No featured sources fetched yet.") + "</div></div></div>";
  }
  let html = "";
  for (const item of items) {
    const added = (state.sources || []).some((s) => s.url === item.url);
    html += '<div class="cell icon-cell">' +
      iconHTML({ name: item.name || "?", url: item.icon_url, size: "45" }) +
      '<div class="cell-body"><div class="cell-title">' + esc(item.name || item.url) + '</div><div class="cell-subtitle line2">' + esc(item.url) + "</div>" +
      (item.ok ? '<div class="cell-subtitle">' + esc(item.subtitle || "") + " • " + (item.app_count || 0) + " apps</div>" : '<div class="cell-subtitle" style="color:var(--red)">Unavailable: ' + esc(item.error || "") + "</div>") +
      "</div>" +
      (added ? '<span class="cell-value green">Added</span>' : '<button type="button" class="pill-text" data-action="featured-add" data-url="' + esc(item.url) + '"' + busyAttr() + ">Add</button>") +
      "</div>";
  }
  return html;
}
function maybeLoadFeatured() {
  const items = state && state.featured || [];
  const stale = !state || !state.featured_at || (Date.now() / 1000 - state.featured_at > 86400);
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
  return sheetHead("Add Source", cancelSheetBtn(), '<button type="button" class="s-btn strong" data-action="add-source-submit">Save</button>') +
    formHeader("Source URL") +
    group('<div class="cell"><input class="cell-input left" type="url" id="add-source-url" placeholder="Enter Source URL" autocapitalize="off" autocorrect="off" spellcheck="false" data-enter="add-source-submit"></div>') +
    formFooter("The only supported repositories are AltStore repositories.") +
    formHeader("Import") +
    group(
      cellLink({ action: "import-sources-submit", title: "Import", iconName: "download", chevron: false }) +
      cellTextarea("add-source-", "code", "Import code (eSign, KravaSign, MapleSign)", "", "Paste an import code, or one source URL per line", 3) +
      cellLink({ action: "copy-sources", title: "Export", iconName: "copy", chevron: false })
    ) +
    formFooter("Supports importing from KravaSign/MapleSign and ESign.") +
    formHeader("Featured") +
    '<div class="group" id="featured-list">' + featuredHTML() + "</div>" +
    formFooter("Recommended repositories from NexStore.");
}

function importUrlSheetHTML() {
  return sheetHead("Import from URL", cancelSheetBtn(), '<button type="button" class="s-btn strong" data-action="import-url-submit">Import</button>') +
    formHeader("IPA URL") +
    group('<div class="cell"><input class="cell-input left" type="url" id="import-url" placeholder="https://example.com/App.ipa" autocapitalize="off" autocorrect="off" spellcheck="false" data-enter="import-url-submit"></div>') +
    formFooter("The IPA downloads into the Library. You can then sign and install it.");
}

function signSheetHTML(appUuid) {
  const app = libraryApp(appUuid, "imported") || libraryApp(appUuid, "signed");
  if (!app) return "";
  const o = state.options || {};
  const certificates = state.certificates || [];
  const selected = state.selected_cert || (certificates[0] && certificates[0].uuid) || "";
  let certBlock = "";
  if (!certificates.length) {
    certBlock = group('<div class="cell noicon"><div class="cell-body"><div class="cell-subtitle">No Certificate</div></div></div>');
  } else {
    let options = "";
    for (const cert of certificates) {
      options += '<option value="' + esc(cert.uuid) + '"' + (cert.uuid === selected ? " selected" : "") + ">" +
        esc((cert.display_name || "Certificate") + " — " + (cert.status_title || "") + (cert.expiration_text ? ", " + cert.expiration_text : "")) + "</option>";
    }
    certBlock = group(
      '<label class="cell icon-cell"><span class="cert-pick-icon">' + icon("cert") + '</span><span class="switch-label">Certificate</span><span class="select-wrap" style="flex:0 1 58%"><select id="sign-cert">' + options + "</select></span></label>"
    );
  }
  const html = sheetHead("", cancelSheetBtn(), '<button type="button" class="s-btn" data-action="sign-reset">Reset</button>', true) +
    formHeader("Customization") +
    group(
      '<div class="cell icon-cell">' + iconHTML({ name: app.name, uuid: app.has_icon ? app.uuid : "", size: "45" }) + '<div class="cell-body"><div class="cell-title">' + esc(app.name) + '</div><div class="cell-subtitle line2">' + esc(app.identifier || "") + "</div></div></div>" +
      cellInput("sign-", "app_name", "Name", o.app_name, app.name || "", { iconName: "pencil" }) +
      cellInput("sign-", "app_identifier", "Identifier", o.app_identifier, app.identifier || "", { iconName: "cert" }) +
      cellInput("sign-", "app_version", "Version", o.app_version, app.version || "", { iconName: "tag" })
    ) +
    formHeader("Signing") + certBlock +
    optionsFormHTML("sign-", o) +
    '<p class="sheet-error" id="sign-error" hidden></p>' +
    '<div class="sheet-bottom"><button type="button" class="primary-btn" data-action="sign-submit" data-uuid="' + esc(app.uuid) + '"' + busyAttr() + ">Start Signing</button></div>";
  return html;
}

function addCertSheetHTML() {
  return sheetHead("New Certificate", cancelSheetBtn(), '<button type="button" class="s-btn strong" id="cert-save-btn" data-action="add-cert-submit" disabled>Save</button>') +
    formHeader("Files") +
    group(
      '<button type="button" class="cell tappable noicon" id="cert-p12-row" data-action="pick-p12"><div class="cell-body"><div class="cell-title" style="color:var(--accent)">Import Certificate File</div><div class="cell-subtitle" id="cert-p12-name"></div></div></button>' +
      '<button type="button" class="cell tappable noicon" id="cert-prov-row" data-action="pick-prov"><div class="cell-body"><div class="cell-title" style="color:var(--accent)">Import Provisioning File</div><div class="cell-subtitle" id="cert-prov-name"></div></div></button>'
    ) +
    formHeader("Password") +
    group('<label class="cell noicon"><span class="cell-row-input"><input class="cell-input left" type="password" id="add-cert-password" placeholder="Enter Password" autocapitalize="off" autocorrect="off" spellcheck="false"></span></label>') +
    formFooter("Enter the password associated with the private key. Leave it blank if theres no password required.") +
    group('<label class="cell noicon"><span class="cell-row-input"><input class="cell-input left" type="text" id="add-cert-nickname" placeholder="Nickname (Optional)" autocapitalize="off" autocorrect="off" spellcheck="false"></span></label>') +
    '<div style="height:18px"></div>' +
    group('<button type="button" class="cell tappable noicon" data-action="toggle-cert-url"><div class="cell-body"><div class="cell-title" style="color:var(--accent)">Enter a file path or URL instead</div></div></button>') +
    '<div id="cert-url-section" hidden>' +
      formHeader("Certificate files") +
      group(
        '<label class="cell noicon"><span class="cell-label">.p12</span><span class="cell-row-input"><input class="cell-input" type="text" id="add-cert-p12" placeholder="~/Documents/cert.p12 or https://…/cert.p12" autocapitalize="off" autocorrect="off" spellcheck="false"></span></label>' +
        '<label class="cell noicon"><span class="cell-label">.mobileprovision</span><span class="cell-row-input"><input class="cell-input" type="text" id="add-cert-prov" placeholder="~/Documents/cert.mobileprovision or https://…" autocapitalize="off" autocorrect="off" spellcheck="false"></span></label>'
      ) +
    "</div>" +
    formFooter("The files and password stay on this device in Documents/.nexstore/certificates.");
}

function appInfoSheetHTML(appUuid, kind) {
  const app = libraryApp(appUuid, kind);
  if (!app) return "";
  const cert = app.certificate ? certByUuid(app.certificate) : null;
  const infoRows = [];
  infoRows.push(["Name", app.name || "Unknown"]);
  if (app.version) infoRows.push(["Version", app.version]);
  if (app.identifier) infoRows.push(["Identifier", app.identifier]);
  if (app.date) infoRows.push(["Date Added", fmtDate(app.date)]);
  if (kind === "signed") {
    if (app.signed_at || app.date) infoRows.push(["Signed", fmtDate(app.signed_at || app.date)]);
    infoRows.push(["Certificate", app.certificate_name || "None"]);
    infoRows.push(["Signer", signerLabel(app.signer) || "—"]);
    infoRows.push(["Installed", app.installed ? "Yes, " + fmtDate(app.installed_at) : "No"]);
    if (app.export_path) infoRows.push(["Export", app.export_path]);
  }
  if (app.source) infoRows.push(["Source", app.source]);
  if (app.path) infoRows.push(["File", app.path]);
  let html = sheetHead(app.name || "App", "", doneSheetBtn("Done")) +
    '<div class="cert-hero" style="padding-bottom:6px">' + iconHTML({ name: app.name, uuid: app.has_icon ? app.uuid : "", size: "107" }) + "</div>" +
    formHeader("Info") + group(infoRows.map(([k, v]) => '<div class="cell noicon"><div class="cell-body"><div class="cell-title" style="font-size:15px;font-weight:400;color:var(--label)">' + esc(k) + '</div><div class="cell-subtitle line2">' + esc(v) + "</div></div></div>").join(""));
  if (cert) {
    html += formHeader("Certificate") + group(
      '<button type="button" class="cell icon-cell tappable" data-action="cert-info" data-uuid="' + esc(cert.uuid) + '"><span class="cert-pick-icon">' + icon("cert") +
      '</span><div class="cell-body"><div class="cell-title">' + esc(cert.display_name || "Certificate") + '</div><div class="cell-subtitle line2">' + esc(cert.app_id_name || cert.subtitle || "") +
      '</div><div class="pills">' + certStatusBadge(cert.status, cert.status_title) + (cert.expiration_text ? expTag(cert) : "") + "</div></div>" + chevronIcon(false) + "</button>"
    );
  }
  if (app.note) html += formHeader("Signing Notes") + '<div class="group"><div class="note-cell">' + esc(app.note) + "</div></div>";
  if (kind === "signed" && app.options_used) {
    const used = app.options_used;
    const rows = [];
    for (const key of Object.keys(used)) {
      const value = used[key];
      if (value === null || value === "" || value === false || value === "default" || (Array.isArray(value) && !value.length) || (value && typeof value === "object" && !Array.isArray(value) && !Object.keys(value).length)) continue;
      rows.push([key, typeof value === "object" ? JSON.stringify(value) : String(value)]);
    }
    if (rows.length) {
      html += formHeader("Options Used") + group(rows.map(([k, v]) => '<div class="cell noicon"><div class="cell-body"><div class="cell-title" style="font-size:14px;font-weight:500">' + esc(k) + '</div><div class="cell-subtitle mono">' + esc(v) + "</div></div></div>").join(""));
    }
  }
  let actions = "";
  if (kind === "imported") actions += cellLink({ action: "sign-app", title: "Sign", iconName: "signature", attrs: { uuid: app.uuid }, chevron: false });
  if (kind === "signed") {
    actions += cellLink({ action: "install-app", title: app.installed ? "Install Again" : "Install", iconName: "download", attrs: { uuid: app.uuid }, chevron: false });
    actions += cellLink({ action: "sign-app", title: "Re-sign", iconName: "signature", attrs: { uuid: app.uuid }, chevron: false });
  }
  actions += cellLink({ action: "delete-app", title: "Delete", iconName: "trash", attrs: { uuid: app.uuid, kind: kind }, chevron: false, danger: true });
  html += '<div style="height:18px"></div>' + group(actions);
  return html;
}

function certInfoSheetHTML(certUuid) {
  const cert = certByUuid(certUuid);
  if (!cert) return "";
  const info = cert.info || {};
  const p12 = cert.p12_info || {};
  const apples = cert.apple_status || {};
  const rows = [];
  if (info.Name || cert.name) rows.push(["Name", info.Name || cert.name]);
  if (info.AppIDName) rows.push(["AppID Name", info.AppIDName]);
  if (info.TeamName) rows.push(["Team Name", info.TeamName]);
  rows.push(["Expires", (info.ExpirationDate || "—") + (cert.expiration_text ? " (" + cert.expiration_text + ")" : "")]);
  rows.push(["Status", cert.status_title || cert.status || "Unknown"]);
  if (info.PPQCheck != null) rows.push(["PPQCheck", info.PPQCheck ? "✓" : "✗"]);
  rows.push(["Apple Status", apples.status && apples.status !== "unknown" ? (apples.raw || apples.status) + " (" + fmtWhen(apples.checked_at) + ")" : "Not checked"]);
  rows.push(["Source", cert.source === "NexCerts" && cert.nexcerts_id != null ? "NexCerts #" + cert.nexcerts_id : (cert.origin || "Certificate files")]);
  rows.push(["Signed Apps", String(cert.signed_count || 0)]);
  if (info.UUID) rows.push(["Profile UUID", info.UUID]);
  if (info.CreationDate) rows.push(["Created", info.CreationDate]);
  if (info.TeamIdentifier) rows.push(["Team ID", (info.TeamIdentifier || []).join(", ")]);
  if (info.get_task_allow != null) rows.push(["get-task-allow", info.get_task_allow ? "Yes" : "No"]);
  if (info.ProvisionsAllDevices != null) rows.push(["All Devices", info.ProvisionsAllDevices ? "Yes" : "No"]);
  if (info.provisioned_device_count != null) rows.push(["Devices", String(info.provisioned_device_count)]);
  if (p12.common_name) rows.push(["Certificate", p12.common_name]);
  if (p12.organization) rows.push(["Organization", p12.organization]);
  if (p12.not_valid_after) rows.push(["Key Valid To", p12.not_valid_after]);
  if (cert.files && cert.files.p12) rows.push(["Files", cert.files.p12]);
  let html = sheetHead(cert.nickname || cert.display_name || "Certificate", "", doneSheetBtn("Done")) +
    '<div class="cert-hero"><img src="' + base + 'assets/cert.png" alt=""><h2>' + esc(cert.display_name || cert.name || "Unknown") + "</h2><p>" + esc(cert.app_id_name || cert.subtitle || "") + "</p>" +
    '<div class="pills" style="justify-content:center;margin-top:8px">' + certStatusBadge(cert.status, cert.status_title) + (cert.ppq_check ? '<span class="tag-pill red">' + icon("shield") + "PPQCheck</span>" : "") + (cert.expiration_text ? expTag(cert) : "") + "</div></div>";
  html += formHeader("Info") + group(rows.map(([k, v]) => '<div class="cell noicon"><div class="cell-body"><div class="cell-title" style="font-size:15px;font-weight:400">' + esc(k) + '</div><div class="cell-subtitle line2">' + esc(v) + "</div></div></div>").join(""));
  if (info.Entitlements && Object.keys(info.Entitlements).length) {
    html += formHeader("Entitlements") + '<div class="group"><ul class="entitlements-list raw-lines">' +
      Object.keys(info.Entitlements).map((k) => "<li>" + esc(k) + "</li>").join("") + "</ul></div>";
  }
  let actions = "";
  if (!cert.is_default) actions += cellLink({ action: "cert-select", title: "Make Default", iconName: "check", attrs: { uuid: cert.uuid }, chevron: false });
  actions += cellLink({ action: "cert-status", title: "Refresh Status", iconName: "refresh", attrs: { uuid: cert.uuid }, chevron: false });
  actions += cellLink({ action: "cert-delete", title: "Delete", iconName: "trash", attrs: { uuid: cert.uuid }, chevron: false, danger: true });
  html += '<div style="height:18px"></div>' + group(actions);
  return html;
}

function nexcertsBodyHTML() {
  const catalog = state && state.cert_catalog || { items: [], sections: [] };
  const items = catalog.items || [];
  const running = state && state.task && /NexCerts/i.test(state.task.title || "");
  if (!items.length) {
    if (running) return '<div class="empty"><span class="spinner" style="margin:0 auto 12px"></span><p>Fetching NexCerts…</p></div>';
    return emptyHTML("xoct", "Couldn't Load NexCerts", catalog.note || "No certificates in the catalog yet.", "Retry", "cert-catalog-refresh");
  }
  const imported = catalog.imported_ids || [];
  let html = "";
  if (catalog.note) html += '<div class="group" style="margin-top:12px"><div class="note-cell warn">' + esc(catalog.note) + "</div></div>";
  html += '<div style="height:10px"></div><div class="group">';
  const sections = catalog.sections || [];
  if (!sections.length) html += '<div class="cell noicon"><div class="cell-body"><div class="cell-subtitle">No certificates in the catalog.</div></div></div>';
  for (const section of sections) {
    if (section.is_group) {
      const open = expandedGroups.has(section.id);
      html += '<button type="button" class="cell tappable disclosure-row" data-action="toggle-group" data-group="' + esc(section.id) + '">' +
        '<div class="cell-body"><div class="cell-title">' + esc(section.title) + "</div>" +
        (section.subtitle ? '<div class="cell-subtitle">' + esc(section.subtitle) + "</div>" : "") + "</div>" +
        catalogStatusBadge(section.status_title, section.status) + chevronIcon(open) + "</button>";
      if (open) {
        for (const item of section.certificates) html += catalogItemHTML(item, imported);
      }
    } else if (section.certificates && section.certificates[0]) {
      html += catalogItemHTML(section.certificates[0], imported);
    }
  }
  html += "</div>" + formFooter("Certificates are fetched from the NexCerts API and imported directly into NexStore. Tap a certificate to import it.");
  return html;
}
function catalogItemHTML(item, imported) {
  const isImported = (imported || []).includes(Number(item.id));
  const name = (item.nickname && item.nickname !== item.name) ? item.name + " (" + item.nickname + ")" : (item.name || "");
  return '<button type="button" class="cell tappable catalog-row" data-action="cert-import" data-id="' + esc(item.id) + '"' + busyAttr() + ">" +
    '<div class="cell-body"><div class="cell-title">#' + esc(item.id) + " • " + esc(name) + "</div>" +
    (item.subtitle ? '<div class="cell-subtitle line2">' + esc(item.subtitle) + "</div>" : "") + "</div>" +
    (isImported ? catalogStatusBadge("Installed", "signed") : catalogStatusBadge(item.status_title, item.status)) + "</button>";
}
function nexcertsSheetHTML() {
  return sheetHead("Official Certificates", cancelSheetBtn(), '<button type="button" class="s-btn" data-action="cert-catalog-refresh"' + busyAttr() + ' aria-label="Refresh">' + icon("refresh") + "</button>") +
    '<div id="nexcerts-body">' + nexcertsBodyHTML() + "</div>";
}
function updateNexcertsBody() {
  const el = $("nexcerts-body");
  if (el) el.innerHTML = nexcertsBodyHTML();
}
async function ensureCatalog() {
  const cat = state && state.cert_catalog || {};
  if (!(cat.items || []).length) await act("cert_catalog", {}, { sheet: true });
}

function newsSheetHTML(sourceUrl, newsId) {
  const src = sourceByUrl(sourceUrl);
  const item = src ? (src.news || []).find((n, i) => String(n.identifier || i) === String(newsId)) : null;
  if (!item) return "";
  return sheetHead("News", "", doneSheetBtn("Done")) +
    '<div style="padding:16px">' +
    (item.image_url ? '<img class="news-hero" src="' + esc(item.image_url) + '" alt="" onerror="this.remove()">' : "") +
    '<h2 style="margin:12px 0 4px;font-size:22px;font-weight:700;overflow-wrap:anywhere">' + esc(item.title || "") + "</h2>" +
    (item.date ? '<p style="margin:0 0 8px;color:var(--secondary);font-size:14px">' + esc(shortDate(item.date)) + "</p>" : "") +
    '<p class="detail-text" style="margin:0 0 14px">' + esc(item.caption || "") + "</p>" +
    (item.url ? '<a href="' + esc(item.url) + '" target="_blank" rel="noopener" style="display:block;text-align:center;font-size:17px;padding:12px;border-radius:12px;background:var(--fill);color:var(--accent);font-weight:500">Open Link</a>' : "") +
    "</div>";
}

function versionsSheetHTML(sourceUrl, key) {
  const src = sourceByUrl(sourceUrl);
  const app = src ? (src.apps || []).find((a) => a.key === key) : null;
  if (!app) return "";
  const versions = app.versions || [];
  let html = sheetHead("Version History", "", doneSheetBtn("Done")) + '<div style="height:6px"></div>' + formHeader(app.name || "Versions") + '<div class="group" style="padding:12px 14px">';
  if (!versions.length) html += '<div class="cell-subtitle">No versions listed.</div>';
  for (const v of versions) {
    html += '<div class="version-row"><div class="version-head">' + esc(v.version || "—") +
      (v.date ? "<small>" + esc(shortDate(v.date)) + "</small>" : "") +
      (v.size ? '<span class="tag-pill">' + esc(fmtSize(v.size)) + "</span>" : "") + "</div>" +
      (v.notes ? "<p>" + esc(v.notes) + "</p>" : "") + "</div>";
  }
  html += "</div>";
  return html;
}

// ------------------------------------------------------------------ option reading and saving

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

async function saveSettings() {
  const options = readOpts("set-");
  const ok = await act("save_options", { options: options });
  if (ok) {
    setNotice("Signing options saved.");
    renderBanners();
  }
}

// ------------------------------------------------------------------ file uploads

function uploadFile(file, kind) {
  return new Promise((resolve, reject) => {
    if (!file) { reject(new Error("Choose a file.")); return; }
    uploadJob = { name: file.name || "file", kind: kind, progress: 0 };
    renderBanners();
    const xhr = new XMLHttpRequest();
    xhr.open("POST", base + "api/upload?kind=" + encodeURIComponent(kind) + "&name=" + encodeURIComponent(file.name || ""));
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && uploadJob) {
        uploadJob.progress = Math.min(100, Math.round(event.loaded * 100 / event.total));
        renderBanners();
      }
    };
    const finish = () => { uploadJob = null; renderBanners(); };
    xhr.onload = () => {
      finish();
      let data = null;
      try { data = JSON.parse(xhr.responseText); } catch (e) {}
      if (xhr.status === 200 && data && data.ok && data.token) resolve(data.token);
      else reject(new Error((data && data.message) || ("Upload failed (HTTP " + xhr.status + ").")));
    };
    xhr.onerror = () => { finish(); reject(new Error("Could not upload the file to the local server.")); };
    xhr.onabort = () => { finish(); reject(new Error("Upload cancelled.")); };
    xhr.send(file);
  });
}

async function waitForIdle() {
  for (let i = 0; i < 3600; i++) {
    if (state && !state.task && !uploadJob) return;
    await sleep(500);
    await pollNow();
  }
}
async function waitForTaskFinish() {
  for (let i = 0; i < 3600; i++) {
    await pollNow();
    if (state && !state.task) return;
    await sleep(500);
  }
}
function enqueueFiles(files) {
  for (const file of Array.from(files)) uploadQueue.push(file);
  if (!queueRunning) runUploadQueue();
}
async function runUploadQueue() {
  queueRunning = true;
  while (uploadQueue.length) {
    const file = uploadQueue.shift();
    try {
      await waitForIdle();
      const token = await uploadFile(file, "ipa");
      const ok = await act("import_upload", { token: token });
      if (ok) await waitForTaskFinish();
    } catch (e) {
      actionError = (e && e.message) ? e.message : "The file could not be imported.";
      renderBanners();
    }
  }
  queueRunning = false;
  if (!uploadQueue.length) await pollNow();
}

// ------------------------------------------------------------------ submit handlers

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
async function submitImportUrl() {
  const input = $("import-url");
  if (!input) return;
  const url = input.value.trim();
  if (!url) { sheetError("Enter an IPA address."); return; }
  if (!/^https?:\/\//i.test(url)) { sheetError("The IPA address must start with http:// or https://."); return; }
  await act("import_url", { url: url }, { sheet: true, closeSheet: true });
}
async function submitSign(appUuid) {
  const options = readOpts("sign-");
  const certSelect = $("sign-cert");
  options.certificate = certSelect ? certSelect.value : "";
  const certificates = state && state.certificates || [];
  if (options.signing_option === "default" && !certificates.length) {
    const el = $("sign-error");
    if (el) { el.hidden = false; el.textContent = "No certificate is installed. Add one in Certificates, or choose Only Modify."; }
    return;
  }
  await act("sign", { uuid: appUuid, options: options }, { sheet: true, closeSheet: true });
}
function updateCertSave() {
  const btn = $("cert-save-btn");
  if (!btn) return;
  const urlSection = $("cert-url-section");
  const urlMode = urlSection && !urlSection.hidden;
  btn.disabled = !(urlMode || (certFiles.p12 && certFiles.prov));
}
async function submitAddCert() {
  const passwordEl = $("add-cert-password");
  const nicknameEl = $("add-cert-nickname");
  const password = passwordEl ? passwordEl.value : "";
  const nickname = nicknameEl ? nicknameEl.value.trim() : "";
  const urlSection = $("cert-url-section");
  const urlMode = urlSection && !urlSection.hidden;
  if (!urlMode) {
    if (!certFiles.p12 || !certFiles.prov) { sheetError("Choose the certificate and provisioning files."); return; }
    try {
      await waitForIdle();
      const p12Token = await uploadFile(certFiles.p12, "cert");
      const provToken = await uploadFile(certFiles.prov, "cert");
      await act("cert_add_uploads", { p12_token: p12Token, provision_token: provToken, password: password, nickname: nickname }, { sheet: true, closeSheet: true });
    } catch (e) {
      sheetError((e && e.message) || "The certificate could not be added.");
    }
    return;
  }
  const p12El = $("add-cert-p12");
  const provEl = $("add-cert-prov");
  const p12 = p12El ? p12El.value.trim() : "";
  const prov = provEl ? provEl.value.trim() : "";
  if (!p12) { sheetError("Enter the .p12 file path or URL."); return; }
  if (!prov) { sheetError("Enter the .mobileprovision file path or URL."); return; }
  if (/^https?:\/\//i.test(p12)) {
    await act("cert_add_urls", { p12_url: p12, provision_url: prov, password: password, nickname: nickname }, { sheet: true, closeSheet: true });
  } else {
    await act("cert_add_files", { p12_path: p12, provision_path: prov, password: password, nickname: nickname }, { sheet: true, closeSheet: true });
  }
}

// ------------------------------------------------------------------ context menus

function openContextMenu(target) {
  const ds = target.dataset;
  if (ds.context === "source") {
    openMenu(ds.name || "Repository", [
      { label: "Copy", action: "copy-source", attrs: { url: ds.url } },
      { label: "Delete", action: "remove-source", attrs: { url: ds.url }, destructive: true },
    ]);
  } else if (ds.context === "cert") {
    const cert = certByUuid(ds.uuid);
    openMenu((cert && cert.display_name) || "Certificate", [
      { label: "Get Info", action: "cert-info", attrs: { uuid: ds.uuid } },
      { label: "Refresh Status", action: "cert-status", attrs: { uuid: ds.uuid } },
      { label: "Delete", action: "cert-delete", attrs: { uuid: ds.uuid }, destructive: true },
    ]);
  } else if (ds.context === "signed-app" || ds.context === "imported-app") {
    const kind = ds.context === "signed-app" ? "signed" : "imported";
    const app = libraryApp(ds.uuid, kind);
    if (!app) return;
    const items = [{ label: "Get Info", action: "app-info", attrs: { uuid: ds.uuid, kind: kind } }];
    if (kind === "signed") {
      items.push({ label: "Install", action: "install-app", attrs: { uuid: ds.uuid } });
      items.push({ label: "Re-sign", action: "sign-app", attrs: { uuid: ds.uuid } });
    } else {
      items.push({ label: "Sign", action: "sign-app", attrs: { uuid: ds.uuid } });
    }
    items.push({ label: "Delete", action: "delete-app", attrs: { uuid: ds.uuid, kind: kind }, destructive: true });
    openMenu(app.name || "App", items);
  }
}

// ------------------------------------------------------------------ events

document.addEventListener("click", async (event) => {
  if (Date.now() < suppressClickUntil) {
    suppressClickUntil = 0;
    event.preventDefault();
    event.stopPropagation();
    return;
  }
  const tabBtn = event.target.closest && event.target.closest("#tabbar .tab");
  if (tabBtn) { switchTab(tabBtn.dataset.tab); return; }
  const target = event.target.closest && event.target.closest("[data-action]");
  if (!target) return;
  const ds = target.dataset;
  const action = ds.action;
  if (sheet && sheet.type === "menu" && action !== "close-sheet") {
    const current = sheet;
    closeSheet();
  }
  if (action === "close-sheet") { closeSheet(); return; }
  if (action === "dismiss-result") { await act("dismiss_result", {}); return; }
  if (action === "clear-error") { actionError = ""; renderBanners(); return; }
  if (action === "back") { back(); return; }

  // Sources
  if (action === "open-add-source") { openSheet("add-source"); return; }
  if (action === "add-source-submit") { await submitAddSource(); return; }
  if (action === "import-sources-submit") { await submitImportSources(); return; }
  if (action === "copy-sources") {
    const urls = (state.sources || []).map((s) => s.url).join("\n");
    copyText(urls);
    setNotice("Sources copied to clipboard.");
    closeSheet();
    renderBanners();
    return;
  }
  if (action === "load-featured") {
    featuredAsked = true;
    await act("featured", {}, { sheet: true, onOk: () => { const el = $("featured-list"); if (el) el.innerHTML = '<div class="cell noicon"><div class="cell-body"><div class="cell-subtitle">Loading featured sources…</div></div></div>'; } });
    updateFeaturedInSheet();
    return;
  }
  if (action === "featured-add") {
    await act("add_source", { url: ds.url }, { sheet: true });
    updateFeaturedInSheet();
    return;
  }
  if (action === "open-source") { pushSource({ type: "apps", url: ds.url }); return; }
  if (action === "source-menu") {
    const src = sourceByUrl(ds.url);
    const items = [];
    if (src && src.website) items.push({ label: "Visit Website", action: "visit-website", attrs: { url: src.website } });
    if (ds.url === "all") {
      items.push({ label: "Refresh All Sources", action: "refresh-source", attrs: { url: "" } });
    } else {
      items.push({ label: "Refresh", action: "refresh-source", attrs: { url: ds.url } });
      items.push({ label: "Copy URL", action: "copy-source", attrs: { url: ds.url } });
      items.push({ label: "Delete Source", action: "remove-source", attrs: { url: ds.url }, destructive: true });
    }
    openMenu((src && src.name) || "Repository", items);
    return;
  }
  if (action === "visit-website") { try { window.open(ds.url, "_blank", "noopener"); } catch (e) {} return; }
  if (action === "refresh-source") { closeSheet(); await act("refresh", ds.url ? { url: ds.url } : {}); return; }
  if (action === "copy-source") { copyText(ds.url || ""); closeSheet(); setNotice("Copied to clipboard."); renderBanners(); return; }
  if (action === "remove-source") {
    const url = ds.url;
    confirmAlert("Delete Source?", "Remove this repository from Sources?", "Delete", async () => {
      closeSheet();
      const ok = await act("remove_source", { url: url });
      if (ok) {
        sourceStack = sourceStack.filter((entry) => entry.url !== url && entry.source !== url);
        saveStacks();
        contentRenderedSig = "";
        headerRenderedSig = "";
        setNotice("Source removed.");
        render(true);
      }
    });
    return;
  }
  if (action === "open-app") { pushSource({ type: "detail", source: ds.source, key: ds.key }); return; }
  if (action === "get-app") { await act("source_download", { source: ds.source, key: ds.key }); return; }
  if (action === "open-news") { openSheet("news", { source: ds.source, id: ds.id }); return; }
  if (action === "open-versions") { openSheet("versions", { source: ds.source, key: ds.key }); return; }
  if (action === "share-app") {
    const src = sourceByUrl(ds.source);
    const app = src ? (src.apps || []).find((a) => a.key === ds.key) : null;
    if (app) copyText(app.name + " - " + ((app.versions || [])[0] || {}).version + "\n" + (app.description || "An awesome application") + "\n---\n" + (src.website || src.name || ""));
    setNotice("Copied to clipboard.");
    renderBanners();
    return;
  }

  // Library
  if (action === "open-import-menu") {
    openMenu(null, [
      { label: "Import from Files", action: "import-files" },
      { label: "Import from URL", action: "import-url" },
    ]);
    return;
  }
  if (action === "import-files") {
    closeSheet();
    const input = $("file-ipa");
    if (input) { input.value = ""; input.click(); }
    return;
  }
  if (action === "import-url") { closeSheet(); openSheet("import-url"); return; }
  if (action === "import-url-submit") { await submitImportUrl(); return; }
  if (action === "sign-app") { closeSheet(); openSheet("sign", { uuid: ds.uuid }); return; }
  if (action === "sign-submit") { await submitSign(ds.uuid); return; }
  if (action === "sign-reset") { openSheet("sign", { uuid: ds.uuid }); return; }
  if (action === "install-app") { closeSheet(); await act("install", { uuid: ds.uuid }); return; }
  if (action === "app-info") { openSheet("app-info", { uuid: ds.uuid, kind: ds.kind }); return; }
  if (action === "delete-app") {
    const uuid = ds.uuid;
    const kind = ds.kind;
    confirmAlert("Delete App?", "Delete this app from the Library?", "Delete", async () => {
      closeSheet();
      const ok = await act("delete_app", { uuid: uuid, kind: kind });
      if (ok) { setNotice("App deleted."); renderBanners(); }
    });
    return;
  }

  // Certificates
  if (action === "open-add-cert") {
    openMenu(null, [
      { label: "Official (NexCerts)", action: "open-nexcerts" },
      { label: "Certificate Files", action: "open-add-cert-files" },
    ]);
    return;
  }
  if (action === "cert-info" || action === "cert-status" || action === "cert-delete") {
    const cert = certByUuid(ds.uuid);
    if (action === "cert-info") { openSheet("cert-info", { uuid: ds.uuid }); return; }
    if (action === "cert-status") { closeSheet(); await act("cert_status", { uuid: ds.uuid }); return; }
    confirmAlert("Delete Certificate?", "Delete " + ((cert && cert.display_name) || "this certificate") + "? Signed apps keep their record but lose the certificate.", "Delete", async () => {
      closeSheet();
      const ok = await act("cert_delete", { uuid: ds.uuid });
      if (ok) { setNotice("Certificate deleted."); renderBanners(); }
    });
    return;
  }
  if (action === "cert-select") { closeSheet(); await act("cert_select", { uuid: ds.uuid }); return; }
  if (action === "open-nexcerts") { closeSheet(); openSheet("nexcerts"); return; }
  if (action === "open-add-cert-files") { closeSheet(); openSheet("add-cert"); return; }
  if (action === "pick-p12") { const input = $("file-p12"); if (input) { input.value = ""; input.click(); } return; }
  if (action === "pick-prov") { const input = $("file-prov"); if (input) { input.value = ""; input.click(); } return; }
  if (action === "toggle-cert-url") {
    const section = $("cert-url-section");
    if (section) {
      section.hidden = !section.hidden;
      target.querySelector(".cell-title").textContent = section.hidden ? "Enter a file path or URL instead" : "Use the file picker instead";
      updateCertSave();
    }
    return;
  }
  if (action === "add-cert-submit") { await submitAddCert(); return; }
  if (action === "cert-catalog-refresh") { await act("cert_catalog", {}, { sheet: true }); updateNexcertsBody(); return; }
  if (action === "cert-import") {
    const ok = await act("cert_import", { id: ds.id }, { sheet: true });
    if (ok) closeSheet();
    return;
  }
  if (action === "toggle-group") {
    const id = ds.group;
    if (expandedGroups.has(id)) expandedGroups.delete(id); else expandedGroups.add(id);
    updateNexcertsBody();
    return;
  }

  // Settings
  if (action === "open-page") { pushSettings(ds.page); return; }
  if (action === "save-options") { await saveSettings(); return; }
  if (action === "reset-options") {
    confirmAlert("Reset Signing Options?", "This action cannot be undone. Reset all signing options to their defaults?", "Reset", async () => {
      const ok = await act("reset_options", {});
      if (ok) {
        setNotice("Signing options reset.");
        contentRenderedSig = "";
        render(true);
      }
    });
    return;
  }
  if (action === "reset-appearance") {
    confirmAlert("Reset Appearance?", "This action cannot be undone. Reset the theme and tint color?", "Reset", async () => {
      theme = "system"; tint = "#1E4ED8";
      try { localStorage.removeItem("nexstore.theme"); localStorage.removeItem("nexstore.tint"); } catch (e) {}
      closeSheet();
      applyTheme();
      refreshView();
    });
    return;
  }
  if (action === "copy-text") { copyText(ds.text || ""); setNotice("Copied to clipboard."); renderBanners(); return; }
  if (action === "copy-logs") {
    const lines = (state && state.logs) || [];
    copyText(lines.join("\n"));
    closeSheet();
    setNotice(lines.length ? "Logs copied to clipboard." : "No logs to copy yet.");
    renderBanners();
    return;
  }
  if (action === "refresh-logs") {
    await pollNow();
    contentRenderedSig = "";
    render(true);
    return;
  }
  if (action === "quit-app") {
    confirmAlert("Quit NexStore?", "The page closes and a-Shell's terminal comes back.", "Quit", async () => {
      closeSheet();
      await bridgeCall("quit", {});
    });
    return;
  }
  if (action === "set-theme") {
    theme = ds.value || "system";
    try { localStorage.setItem("nexstore.theme", theme); } catch (e) {}
    applyTheme();
    bridgeCall("bridge_theme", { theme: theme });
    contentRenderedSig = "";
    render();
    return;
  }
  if (action === "set-tint") {
    tint = ds.color || "#1E4ED8";
    try { localStorage.setItem("nexstore.tint", tint); } catch (e) {}
    applyTheme();
    contentRenderedSig = "";
    render();
    return;
  }

  // Alerts
  if (action === "alert-cancel") { closeAlert(); return; }
  if (action === "alert-confirm") {
    const current = alertState;
    const input = $("alert-input");
    const value = input ? input.value : "";
    closeAlert();
    if (current && typeof current.onConfirm === "function") await current.onConfirm(value);
    return;
  }
});

document.addEventListener("input", (event) => {
  const el = event.target;
  if (!el) return;
  if (el.id === "tint-picker") {
    tint = el.value;
    try { localStorage.setItem("nexstore.tint", tint); } catch (e) {}
    applyTheme();
    return;
  }
  if (!el.dataset || !el.dataset.search) return;
  const key = el.dataset.search;
  if (key === "source") sourceQuery = el.value;
  else if (key === "lib") libQuery = el.value;
  const pos = el.selectionStart;
  contentRenderedSig = "";
  renderContent();
  contentRenderedSig = contentSig();
  const again = document.querySelector('[data-search="' + key + '"]');
  if (again) {
    again.focus();
    try { again.setSelectionRange(pos, pos); } catch (e) {}
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    if (alertState) { closeAlert(); return; }
    if (sheet) { closeSheet(); return; }
    if (tab === "sources" && sourceStack.length) { back(); return; }
    if (tab === "settings" && settingsStack.length) { back(); return; }
  }
  if (event.key === "Enter") {
    if (alertState && event.target && event.target.id === "alert-input") {
      event.preventDefault();
      const btn = document.querySelector('[data-action="alert-confirm"]');
      if (btn) btn.click();
      return;
    }
    if (event.target && event.target.dataset && event.target.dataset.enter) {
      event.preventDefault();
      const btn = document.querySelector('[data-action="' + event.target.dataset.enter + '"]');
      if (btn && !btn.disabled) btn.click();
    }
  }
});

if ($("sheet-backdrop")) $("sheet-backdrop").addEventListener("click", () => closeSheet());
if ($("alert-backdrop")) $("alert-backdrop").addEventListener("click", () => closeAlert());
if ($("file-ipa")) $("file-ipa").addEventListener("change", (event) => {
  const files = event.target.files;
  if (files && files.length) enqueueFiles(files);
  event.target.value = "";
});
if ($("file-p12")) $("file-p12").addEventListener("change", (event) => {
  const file = event.target.files && event.target.files[0];
  if (file) {
    certFiles.p12 = file;
    const nameEl = $("cert-p12-name");
    if (nameEl) nameEl.textContent = file.name;
    const row = $("cert-p12-row");
    if (row) row.classList.add("selected");
    updateCertSave();
  }
  event.target.value = "";
});
if ($("file-prov")) $("file-prov").addEventListener("change", (event) => {
  const file = event.target.files && event.target.files[0];
  if (file) {
    certFiles.prov = file;
    const nameEl = $("cert-prov-name");
    if (nameEl) nameEl.textContent = file.name;
    const row = $("cert-prov-row");
    if (row) row.classList.add("selected");
    updateCertSave();
  }
  event.target.value = "";
});

// Long press and right click context menus.
let pressTimer = null;
let pressEl = null;
let pressStart = null;
document.addEventListener("pointerdown", (event) => {
  if (event.pointerType === "mouse") return;
  const el = event.target.closest && event.target.closest("[data-context]");
  if (!el) return;
  pressEl = el;
  pressStart = { x: event.clientX, y: event.clientY };
  pressTimer = setTimeout(() => {
    pressTimer = null;
    if (pressEl === el) {
      suppressClickUntil = Date.now() + 700;
      openContextMenu(el);
      pressEl = null;
    }
  }, 520);
});
document.addEventListener("pointermove", (event) => {
  if (pressTimer && pressStart && (Math.abs(event.clientX - pressStart.x) > 8 || Math.abs(event.clientY - pressStart.y) > 8)) {
    clearTimeout(pressTimer); pressTimer = null; pressEl = null;
  }
});
for (const type of ["pointerup", "pointercancel"]) {
  document.addEventListener(type, () => {
    if (pressTimer) { clearTimeout(pressTimer); pressTimer = null; pressEl = null; }
  });
}
document.addEventListener("contextmenu", (event) => {
  const el = event.target.closest && event.target.closest("[data-context]");
  if (el) { event.preventDefault(); openContextMenu(el); }
});

document.addEventListener("visibilitychange", () => { if (!document.hidden) pollNow(); });
if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("scroll", () => {
    const nav = $("navbar");
    if (nav && nav.classList) nav.classList.toggle("scrolled", (window.scrollY || 0) > 36);
  }, { passive: true });
}

// ------------------------------------------------------------------ polling loop

async function pollNow() {
  try {
    const next = await api("api/state");
    if (!next || typeof next !== "object") throw new Error("bad state");
    netDown = false;
    state = next;
    render();
  } catch (e) {
    netDown = true;
    renderBanners();
    render();
  }
}

// Full screen view: asks the bridge for the own view's size and theme.
function bridgeCall(action, extra) {
  try {
    return api("api/action", Object.assign({ action: action }, extra || {})).catch(() => null);
  } catch (e) { return Promise.resolve(null); }
}

function bridgeSetup() {
  bridgeCall("bridge_theme", { theme: theme });
  bridgeCall("fit", { typing: false });
  bridgeCall("bridge_bar", {});
  bridgeCall("history", {});
}

async function loop() {
  await pollNow();
  setTimeout(loop, 1000);
}

applyTheme();
render();
loop();
bridgeSetup();

if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("resize", () => { bridgeCall("bridge_bar", {}); }, { passive: true });
}
document.addEventListener("focusin", (event) => {
  const el = event.target;
  const tag = el && el.tagName ? el.tagName.toLowerCase() : "";
  if (tag === "input" || tag === "textarea" || tag === "select") {
    if (document.body && document.body.classList) document.body.classList.add("typing");
    bridgeCall("fit", { typing: true });
  }
});
document.addEventListener("focusout", (event) => {
  const el = event.target;
  const tag = el && el.tagName ? el.tagName.toLowerCase() : "";
  if (tag === "input" || tag === "textarea" || tag === "select") {
    if (document.body && document.body.classList) document.body.classList.remove("typing");
    bridgeCall("fit", { typing: false });
  }
});
