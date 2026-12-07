// Shared utilities, state, API client and card components.
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------------------------------------------------------------- state
export const state = { meta: null, me: null, uid: null, prefs: {} };
const LS = {
  get: (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} },
};
export { LS };

export function initUser() {
  let id = LS.get("wv_uid", null);
  if (!id) { id = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2)); LS.set("wv_uid", id); }
  state.uid = id;
  state.prefs = LS.get("wv_prefs", {});
  applyPrefs();
}
export function applyPrefs() {
  const p = state.prefs;
  const theme = p.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.setProperty("--read-size", (p.textSize || 18) / 16 + "rem");
}
export function setPref(k, v) {
  state.prefs[k] = v; LS.set("wv_prefs", state.prefs); applyPrefs();
  api("/api/me", { method: "PUT", body: { prefs: state.prefs } }).catch(() => {});
}

// ---------------------------------------------------------------- api
export async function api(path, { method = "GET", body, signal } = {}) {
  const r = await fetch(path, {
    method, signal,
    headers: { "X-User-Id": state.uid, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch {}
    const e = new Error(msg); e.status = r.status; throw e;
  }
  return r.json();
}
export async function refreshMe() {
  try { state.me = await api("/api/me"); } catch { state.me = { follows: [], bookmarks: [], unseen_notifications: 0 }; }
  return state.me;
}
export const isFollowing = (kind, value) => !!state.me?.follows.some((f) => f.kind === kind && f.value === value);
export async function toggleFollow(kind, value) {
  const on = !isFollowing(kind, value);
  await api("/api/follow", { method: "POST", body: { kind, value, on } });
  await refreshMe();
  toast(on ? `Following ${labelFor(kind, value)}` : `Unfollowed ${labelFor(kind, value)}`);
  return on;
}
export function labelFor(kind, value) {
  if (kind === "country") return state.meta.countries.find((c) => c.code === value)?.name || value;
  if (kind === "category") return state.meta.categories.find((c) => c.slug === value)?.label || value;
  return value;
}

// ---------------------------------------------------------------- formatting
export function timeAgo(ts) {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 90) return "Just now";
  if (s < 3600) return Math.round(s / 60) + " min ago";
  if (s < 86400) return Math.round(s / 3600) + " hr ago";
  if (s < 86400 * 7) return Math.round(s / 86400) + " d ago";
  return new Date(ts * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}
export const fullDate = (ts) => new Date(ts * 1000).toLocaleString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });
export const clock = (ts) => new Date(ts * 1000).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });

// ---------------------------------------------------------------- icons
const ic = (d, extra = "") => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" ${extra}>${d}</svg>`;
export const I = {
  search: ic('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>'),
  bell: ic('<path d="M6 9a6 6 0 1 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9z"/><path d="M10 20a2 2 0 0 0 4 0"/>'),
  user: ic('<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.5-6 8-6s8 2 8 6"/>'),
  spark: ic('<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 16l.7 1.8L21.5 18.5l-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7z"/>'),
  bookmark: ic('<path d="M6 3h12v18l-6-4-6 4z"/>'),
  share: ic('<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>'),
  speaker: ic('<path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/>'),
  download: ic('<path d="M12 3v12m0 0-4-4m4 4 4-4M4 21h16"/>'),
  text: ic('<path d="M4 20 10 5l6 15M6.5 14h7M17 20l3-8 3 8M18 18h4" transform="scale(.9) translate(1 1)"/>'),
  book: ic('<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5"/>'),
  sun: ic('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
  moon: ic('<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/>'),
  send: ic('<path d="M5 12h14M13 6l6 6-6 6"/>'),
  play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4v16l13-8z"/></svg>',
  layers: ic('<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>'),
  ext: ic('<path d="M14 4h6v6M20 4 10 14M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'),
  x: ic('<path d="M6 6l12 12M18 6 6 18"/>'),
  trash: ic('<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>'),
  plus: ic('<path d="M12 5v14M5 12h14"/>'),
  check: ic('<path d="m5 12 5 5 9-10"/>'),
  globe: ic('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>'),
};
export const LOGO = `<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="14" fill="none" stroke="currentColor" stroke-width="2"/><path d="M2 16h28M16 2c4.5 4 6.5 8.6 6.5 14S20.5 26 16 30M16 2c-4.5 4-6.5 8.6-6.5 14S11.5 26 16 30" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="23" cy="9" r="3.4" fill="#c4262e"/></svg>`;

// ---------------------------------------------------------------- media + cards
const PH = [["#1d3b6b", "#0b1f3a"], ["#2b4a7a", "#122640"], ["#33415c", "#111a2c"], ["#3b3f6b", "#14172e"], ["#1f4a5a", "#0b2430"], ["#4a3550", "#1d1226"]];
const hash = (s) => [...String(s)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);

export function media(a, ratio = "16x9", { credit = true, eager = false, cls = "" } = {}) {
  const [c1, c2] = PH[hash(a.source || a.title || "x") % PH.length];
  const src = a.image ? esc(a.image) : "";
  return `<div class="media r-${ratio} ${cls}"><div class="ph" style="--ph1:${c1};--ph2:${c2}"><span>${esc(a.source || "WORLDVIEW")}</span></div>${
    src ? `<img data-img src="${src}" alt="" ${eager ? 'fetchpriority="high"' : 'loading="lazy"'} decoding="async" referrerpolicy="no-referrer">` : ""}${
    src && credit ? `<span class="credit">Image: ${esc(a.source)}</span>` : ""}</div>`;
}
// Image load/error handling for every <img data-img> on the page.
document.addEventListener("load", (e) => { const t = e.target; if (t.tagName === "IMG" && t.hasAttribute("data-img")) { t.classList.add("ok"); t.closest(".media")?.classList.add("has-img"); } }, true);
document.addEventListener("error", (e) => { const t = e.target; if (t.tagName === "IMG" && t.hasAttribute("data-img")) { t.remove(); } }, true);

const href = (a) => `#/article/${a.id}`;
export function metaLine(a, { multi = true, cat = false } = {}) {
  const parts = [`<span class="pub">${esc(a.source)}</span>`, `<time datetime="${new Date(a.published_at * 1000).toISOString()}">${timeAgo(a.published_at)}</time>`];
  if (cat && a.categories?.[0]) parts.push(esc(state.meta.categories.find((c) => c.slug === a.categories[0])?.label || ""));
  let s = parts.join('<span class="dot"></span>');
  if (multi && a.cluster_size > 1) s += `<span class="dot"></span><span class="badge-multi">${I.layers}${a.cluster_size} reports</span>`;
  return `<div class="meta">${s}</div>`;
}
const kick = (a) => {
  const c = a.categories?.find((x) => x !== "live") || "world";
  const lbl = state.meta.categories.find((x) => x.slug === c)?.label || "";
  const full = a.has_full ? ` <span class="badge-src" title="Read the whole article on WORLDVIEW">Full article</span>` : "";
  return (a.categories?.includes("live") ? `<span class="badge-live">LIVE</span>` : `<span class="kicker">${esc(lbl)}</span>`) + full;
};
export function card(a, v = "md", opts = {}) {
  if (!a) return "";
  if (a.kind === "video") return videoCard(a);
  const dek = a.summary && !["sm", "row", "text", "rank"].includes(v) ? `<p class="dek">${esc(a.summary)}</p>` : "";
  const why = a.why ? `<div class="why">${esc(a.why)}</div>` : "";
  switch (v) {
    case "xl": return `<a class="card xl" href="${href(a)}">${media(a, "16x9", { eager: true })}<div>${kick(a)}<h3>${esc(a.title)}</h3>${dek}${metaLine(a)}</div></a>`;
    case "lg": return `<a class="card lg" href="${href(a)}">${media(a, "3x2")}${kick(a)}<h3>${esc(a.title)}</h3>${dek}${metaLine(a)}${why}</a>`;
    case "sm": return `<a class="card sm" href="${href(a)}">${media(a, "3x2")}<h3>${esc(a.title)}</h3>${metaLine(a, { multi: false })}</a>`;
    case "row": return `<a class="card row ${opts.big ? "big" : ""}" href="${href(a)}">${media(a, "1x1", { credit: false })}<div>${kick(a)}<h3>${esc(a.title)}</h3>${opts.big && a.summary ? `<p class="dek">${esc(a.summary)}</p>` : ""}${metaLine(a, { multi: false })}${why}</div></a>`;
    case "text": return `<a class="card text" href="${href(a)}">${kick(a)}<h3>${esc(a.title)}</h3>${metaLine(a)}</a>`;
    case "rank": return `<a class="card rank-row" href="${href(a)}"><span class="rank">${opts.n}</span><div><h3>${esc(a.title)}</h3>${metaLine(a, { multi: false })}</div></a>`;
    default: return `<a class="card md" href="${href(a)}">${media(a, "3x2")}${kick(a)}<h3>${esc(a.title)}</h3>${dek}${metaLine(a)}${why}</a>`;
  }
}
export function videoCard(v, dark = false) {
  return `<a class="video-card" href="${esc(v.url || "#")}" target="_blank" rel="noopener" data-video="${esc(v.video_id)}" data-title="${esc(v.title)}" data-src="${esc(v.source)}" data-url="${esc(v.url || "")}">
    ${media({ ...v, image: v.image || `https://i.ytimg.com/vi/${v.video_id}/hqdefault.jpg` }, "16x9", { credit: false })}
    <div class="play"><i>${I.play}</i></div><h3>${esc(v.title)}</h3><div class="meta"><span class="pub">${esc(v.source)}</span><span class="dot"></span>${v.published_at ? timeAgo(v.published_at) : ""}</div></a>`;
}
// Videos open in a modal with YouTube's own embedded player (privacy-enhanced domain).
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-video]");
  if (!a) return;
  e.preventDefault();
  const id = a.dataset.video;
  openModal(`<div class="r-16x9" style="aspect-ratio:16/9;border-radius:12px;overflow:hidden;background:#000"><iframe style="width:100%;height:100%;border:0" src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(id)}?autoplay=1&rel=0" title="${esc(a.dataset.title)}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>
    <h3 style="margin:16px 0 4px">${esc(a.dataset.title)}</h3><p class="muted" style="font-size:.85rem">${esc(a.dataset.src)} · played with YouTube's embedded player. <a style="text-decoration:underline" target="_blank" rel="noopener" href="https://www.youtube.com/watch?v=${encodeURIComponent(id)}">Watch on YouTube</a></p>`, { wide: true });
});

export const sectionHead = (title, link, sub = "") => `<div class="sec-head"><h2>${esc(title)}${sub ? `<span class="sub">${esc(sub)}</span>` : ""}</h2>${link ? `<a href="${link}">See all →</a>` : ""}</div>`;
export const skeleton = (n = 6) => `<div class="wrap view-enter" aria-busy="true" aria-label="Loading"><div style="padding:28px 0"><div class="sk sk-h" style="width:30%"></div><div class="grid g3">${Array.from({ length: n }, () => `<div><div class="sk" style="aspect-ratio:3/2"></div><div class="sk sk-h" style="width:90%"></div><div class="sk sk-line" style="width:70%"></div></div>`).join("")}</div></div></div>`;
export const empty = (msg) => `<div class="empty">${esc(msg)}</div>`;

// ---------------------------------------------------------------- toast / modal
let toastT;
export function toast(msg) {
  let t = $(".toast"); if (!t) { t = document.createElement("div"); t.className = "toast"; t.setAttribute("role", "status"); document.body.append(t); }
  t.textContent = msg; requestAnimationFrame(() => t.classList.add("on")); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("on"), 2600);
}
export function openModal(html, { wide = false } = {}) {
  closeModal();
  const m = document.createElement("div"); m.className = "modal"; m.setAttribute("role", "dialog"); m.setAttribute("aria-modal", "true");
  m.innerHTML = `<div class="box" style="${wide ? "max-width:860px" : ""}">${html}</div>`;
  m.addEventListener("click", (e) => { if (e.target === m) closeModal(); });
  document.body.append(m);
  const onKey = (e) => { if (e.key === "Escape") { closeModal(); document.removeEventListener("keydown", onKey); } };
  document.addEventListener("keydown", onKey);
  return m;
}
export function closeModal() { $$(".modal").forEach((m) => m.remove()); }

// ---------------------------------------------------------------- markdown (safe, minimal) with citations
export function md(text, nSources = 0) {
  const lines = esc(text).split("\n");
  let out = "", list = null;
  const close = () => { if (list) { out += `</${list}>`; list = null; } };
  const inline = (s) => s
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>")
    .replace(/((?:\[\d{1,2}\]\s?)+)/g, (m) => m.match(/\d+/g).map((n) => +n <= nSources ? `<span class="cite" data-n="${n}" role="button" tabindex="0">${n}</span>` : "").join(""));
  for (const raw of lines) {
    const l = raw.trimEnd();
    let m;
    if ((m = l.match(/^#{1,3}\s+(.*)/))) { close(); out += `<h2>${inline(m[1])}</h2>`; }
    else if ((m = l.match(/^\s*[-*•]\s+(.*)/))) { if (list !== "ul") { close(); out += "<ul>"; list = "ul"; } out += `<li>${inline(m[1])}</li>`; }
    else if ((m = l.match(/^\s*\d+[.)]\s+(.*)/))) { if (list !== "ol") { close(); out += "<ol>"; list = "ol"; } out += `<li>${inline(m[1])}</li>`; }
    else if (!l.trim()) close();
    else { close(); out += `<p>${inline(l)}</p>`; }
  }
  close();
  return out;
}

// ---------------------------------------------------------------- misc
export const debounce = (fn, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
export function setTitle(t) { document.title = t ? `${t} · WORLDVIEW` : "WORLDVIEW · The world, explained"; }
export function pageEnter(el) { el.classList.remove("view-enter"); void el.offsetWidth; el.classList.add("view-enter"); window.scrollTo({ top: 0 }); }
