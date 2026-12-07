// Everyday-use niceties: reading progress, back-to-top, keyboard shortcuts.
import { $, $$, toast, api, state } from "./core.js";

export function initExtras() {
  // ---- reading progress bar (only on article pages)
  const bar = document.createElement("div");
  bar.id = "read-progress";
  bar.setAttribute("aria-hidden", "true");
  document.body.appendChild(bar);

  // ---- back to top
  const top = document.createElement("button");
  top.id = "to-top";
  top.type = "button";
  top.setAttribute("aria-label", "Back to top");
  top.innerHTML = `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg>`;
  top.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
  document.body.appendChild(top);

  let ticking = false;
  const update = () => {
    ticking = false;
    const y = window.scrollY;
    top.classList.toggle("show", y > 900);
    const art = $(".reader");
    if (art) {
      const r = art.getBoundingClientRect();
      const total = r.height - window.innerHeight * 0.6;
      bar.style.transform = `scaleX(${Math.max(0, Math.min(1, (-r.top + 80) / Math.max(total, 1)))})`;
      bar.classList.add("on");
    } else {
      bar.classList.remove("on");
    }
  };
  addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } }, { passive: true });
  addEventListener("hashchange", () => setTimeout(update, 400));


  // ---- bottom tab bar (shown on phones only, via CSS)
  const ico = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
  const tabs = [
    ["#/", "Home", ico('<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>')],
    ["#/live", "Live", ico('<circle cx="12" cy="12" r="2.5"/><path d="M7.5 7.5a6.4 6.4 0 000 9M16.5 7.5a6.4 6.4 0 010 9M4.5 4.5a10.6 10.6 0 000 15M19.5 4.5a10.6 10.6 0 010 15"/>')],
    ["#/map", "Map", ico('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 4.5 6 4.5 9S15 18 12 21M12 3c-3 3-4.5 6-4.5 9S9 18 12 21"/>')],
    ["#/ai", "Ask AI", ico('<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z"/>')],
    ["#/saved", "Saved", ico('<path d="M6 3h12v18l-6-4-6 4z"/>')],
  ];
  const tb = document.createElement("nav");
  tb.id = "tabbar";
  tb.setAttribute("aria-label", "Main");
  tb.innerHTML = tabs.map(([h, l, i]) => `<a href="${h}">${i}<span>${l}</span></a>`).join("");
  document.body.appendChild(tb);
  const mark = () => { const cur = location.hash || "#/"; const jr = cur.startsWith("#/junior"); tb.hidden = jr; document.body.classList.toggle("no-tabbar", jr); $$("a", tb).forEach((a) => a.classList.toggle("on", a.getAttribute("href") === cur || (a.getAttribute("href") !== "#/" && cur.startsWith(a.getAttribute("href") + "/")))); };
  addEventListener("hashchange", mark); mark();


  // ---- live updates: when the server has ingested new stories, refresh the page you're on
  const LIVE_ROUTES = /^(#\/?|#\/c\/.+|#\/live|#\/country\/.+|#\/region\/.+|#\/full)$/;
  let seen = state.meta.last_ingest || 0;
  const pill = document.createElement("button");
  pill.id = "new-pill"; pill.type = "button"; pill.hidden = true;
  pill.innerHTML = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg> New stories`;
  document.body.appendChild(pill);
  const refreshNow = () => { seen = state.meta.last_ingest; pill.hidden = true; window.dispatchEvent(new Event("hashchange")); };
  pill.addEventListener("click", () => { window.scrollTo({ top: 0 }); refreshNow(); });
  addEventListener("hashchange", () => { seen = state.meta.last_ingest || seen; pill.hidden = true; });
  setInterval(async () => {
    if (document.hidden) return;
    try {
      const m = await api("/api/meta");
      state.meta.last_ingest = m.last_ingest;
      if (m.last_ingest > seen && LIVE_ROUTES.test(location.hash || "#/")) {
        if (window.scrollY < 120) refreshNow(); else pill.hidden = false;   // don't yank the page while someone is reading
      } else if (m.last_ingest > seen) { seen = m.last_ingest; }
    } catch {}
  }, 45000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) api("/api/meta").then((m) => { state.meta.last_ingest = m.last_ingest; }).catch(() => {}); });

  // ---- keyboard shortcuts
  const typing = (e) => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
  let g = 0;
  addEventListener("keydown", (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || typing(e)) return;
    if (e.key === "/") { e.preventDefault(); const s = $(".search input"); if (s) s.focus(); return; }
    if (e.key === "?") { e.preventDefault(); help(); return; }
    if (e.key === "Escape") { $$(".modal").forEach((m) => m.remove()); return; }
    if (e.key === "g") { g = Date.now(); return; }
    if (Date.now() - g < 900) {
      const go = { h: "#/", l: "#/live", m: "#/map", a: "#/ai", q: "#/quiz", s: "#/saved", f: "#/full", w: "#/c/world" }[e.key];
      if (go) { e.preventDefault(); location.hash = go; g = 0; }
    }
    if (e.key === "b") { $("#brief-btn")?.click(); }
  });

  function help() {
    if ($("#kbd-help")) return $("#kbd-help").remove();
    const d = document.createElement("div");
    d.id = "kbd-help";
    d.className = "modal";
    d.innerHTML = `<div class="box" role="dialog" aria-label="Keyboard shortcuts" style="max-width:420px">
      <h3 style="font-family:var(--serif);margin:0 0 12px">Keyboard shortcuts</h3>
      <dl class="kbd-list">
        <dt><kbd>/</kbd></dt><dd>Search</dd>
        <dt><kbd>b</kbd></dt><dd>Brief me</dd>
        <dt><kbd>g</kbd> <kbd>h</kbd></dt><dd>Home</dd>
        <dt><kbd>g</kbd> <kbd>l</kbd></dt><dd>Live</dd>
        <dt><kbd>g</kbd> <kbd>w</kbd></dt><dd>World news</dd>
        <dt><kbd>g</kbd> <kbd>f</kbd></dt><dd>Read in full</dd>
        <dt><kbd>g</kbd> <kbd>m</kbd></dt><dd>World map</dd>
        <dt><kbd>g</kbd> <kbd>a</kbd></dt><dd>Ask AI</dd>
        <dt><kbd>g</kbd> <kbd>q</kbd></dt><dd>News quiz</dd>
        <dt><kbd>g</kbd> <kbd>s</kbd></dt><dd>Saved</dd>
        <dt><kbd>?</kbd></dt><dd>This list</dd>
      </dl>
      <p style="text-align:right;margin:14px 0 0"><button class="btn" type="button" id="kbd-x">Close</button></p></div>`;
    d.addEventListener("click", (ev) => { if (ev.target === d || ev.target.id === "kbd-x") d.remove(); });
    document.body.appendChild(d);
    $("#kbd-x", d).focus();
  }
  setTimeout(() => { if (!localStorage.getItem("wv_kbd_hint")) { localStorage.setItem("wv_kbd_hint", "1"); toast("Tip: press ? for keyboard shortcuts"); } }, 6000);
}
