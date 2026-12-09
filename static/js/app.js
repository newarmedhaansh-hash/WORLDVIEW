import { $, $$, esc, api, state, LS, initUser, refreshMe, setPref, I, LOGO, card, videoCard, sectionHead, skeleton, empty, toast, timeAgo, setTitle, pageEnter, openModal, closeModal, debounce, media } from "./core.js";
import * as V from "./views.js";
import * as A from "./article.js";
import * as AI from "./ai.js";
import * as M from "./map.js";
import * as L from "./live.js";
import * as J from "./junior.js";
import * as F from "./fun.js";
import { initExtras } from "./extras.js";
import { pages } from "./pages.js";
import * as OD from "./ondevice.js";

const routes = [
  [/^$/, home],
  [/^c\/([\w-]+)$/, (el, m) => V.category(el, m[1])],
  [/^region\/([\w-]+)$/, (el, m) => V.region(el, m[1])],
  [/^country\/(\w{2})$/, (el, m) => V.country(el, m[1])],
  [/^regions$/, V.regions],
  [/^search\/(.*)$/, (el, m) => V.search(el, decodeURIComponent(m[1]))],
  [/^article\/(\d+)$/, (el, m) => A.article(el, +m[1])],
  [/^saved$/, V.saved],
  [/^quiz$/, F.quizPage],
  [/^full$/, V.fullReads],
  [/^settings$/, V.settings],
  [/^map$/, M.mapView],
  [/^ai(?:\/(\d+))?$/, (el, m) => AI.aiPage(el, m[1])],
  [/^live$/, L.liveView],
  [/^live\/(\d+)$/, (el, m) => L.liveStory(el, +m[1])],
  [/^(about|privacy|terms|sources)$/, (el, m) => pages(el, m[1])],
  [/^junior(?:\/(.*))?$/, (el, m) => J.junior(el, m[1] || "")],
];

let cleanup = null;
export async function render() {
  const path = location.hash.replace(/^#\/?/, "");
  const el = $("#view");
  if (cleanup) { try { cleanup(); } catch {} cleanup = null; }
  const inJunior = path.startsWith("junior");
  document.body.classList.toggle("junior", inJunior);
  document.body.classList.remove("reading");
  $$(".site-chrome").forEach((c) => (c.hidden = inJunior));
  $(".progress").style.width = "0";
  $$("nav.cats a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#/" + path || (path === "" && a.dataset.home !== undefined)));
  for (const [rx, fn] of routes) {
    const m = path.match(rx);
    if (m) {
      el.innerHTML = skeleton();
      try { const r = await fn(el, m); if (typeof r === "function") cleanup = r; }
      catch (e) { console.error(e); el.innerHTML = `<div class="wrap" style="padding:60px 0">${empty("Something went wrong loading this page. " + (e.message || ""))}</div>`; }
      pageEnter(el);
      return;
    }
  }
  el.innerHTML = `<div class="wrap" style="padding:60px 0">${empty("Page not found.")} <p style="text-align:center;margin-top:16px"><a class="btn" href="#/">Back to the homepage</a></p></div>`;
}

// ---------------------------------------------------------------- homepage
async function home(el) {
  setTitle("");
  const h = await api("/api/home");
  const f = h.featured;
  if (!f) { el.innerHTML = `<div class="wrap">${empty("The newsroom is warming up. Stories will appear in a moment.")}</div>`; return; }
  state.ticker = h.ticker;
  renderTicker(h.ticker);
  setTimeout(() => $("#qa-brief")?.addEventListener("click", F.openBrief), 0);
  el.innerHTML = `
  <div class="wrap">
    <section class="hero" aria-label="Top story">
      <a class="feat" href="#/article/${f.id}">
        ${media(f, "16x9", { eager: true })}
        <div style="margin-top:16px"><span class="kicker red">${f.cluster_size > 1 ? "Top story · " + f.cluster_size + " reports" : "Top story"}</span></div>
        <h1>${esc(f.title)}</h1>
        ${f.summary ? `<p class="dek">${esc(f.summary)}</p>` : ""}
        <div class="meta" style="margin-top:12px"><span class="pub">${esc(f.source)}</span><span class="dot"></span>${timeAgo(f.published_at)}</div>
      </a>
      <aside class="rail" aria-label="More top stories">${h.side.map((a) => card(a, "row")).join("")}</aside>
    </section>

    <div class="quick-actions"><button class="qa" id="qa-brief"><b>▶</b><span>Brief me<small>Swipe through today's top stories</small></span></button><a class="qa" href="#/quiz"><b>🧠</b><span>News quiz<small>Test what you know</small></span></a><a class="qa" href="#/map"><b>🌍</b><span>World map<small>Explore by country</small></span></a><a class="qa" href="#/ai"><b>✨</b><span>Ask AI<small>Explain any story</small></span></a></div>
    ${h.personal.length ? `<section class="section">${sectionHead("For you", "#/settings", "Based on what you follow and read")}<div class="grid g3">${h.personal.slice(0, 3).map((a) => card(a, "md")).join("")}</div></section>` : `
    <section class="section"><div class="banner" style="max-width:none;display:flex;justify-content:space-between;gap:16px;align-items:center;flex-wrap:wrap"><span><strong>Make WORLDVIEW yours.</strong> Follow countries and topics to get a personalised feed and notifications.</span><a class="btn sm primary" href="#/regions">Choose what to follow</a></div></section>`}

    <section class="section">
      ${sectionHead("Top international headlines", "#/c/world")}
      <div class="split">
        <div class="grid g2" style="gap:30px">${h.top.slice(0, 4).map((a, i) => card(a, i === 0 ? "lg" : "md")).join("")}</div>
        <div class="side"><div class="kicker" style="margin-bottom:6px">Latest</div>${h.top.slice(4).map((a) => card(a, "text")).join("")}</div>
      </div>
    </section>

    <section class="section">
      ${sectionHead("Trending now", "#/live", "Stories many publishers are covering")}
      <div class="grid g4">${h.trending.slice(0, 4).map((a) => `<a class="card sm" href="#/article/${a.id}">${media(a, "4x3")}<div class="kicker red" style="margin-top:10px">${a.cluster_size} reports · ${a.sources.length} publishers</div><h3>${esc(a.title)}</h3>${`<div class="meta"><span class="pub">${esc(a.source)}</span><span class="dot"></span>${timeAgo(a.published_at)}</div>`}</a>`).join("")}</div>
      <div class="chips" style="margin-top:18px">${h.trending.slice(4).map((a) => `<a class="chip" href="#/article/${a.id}">${esc(a.title.length > 58 ? a.title.slice(0, 56) + "…" : a.title)}</a>`).join("")}</div>
    </section>

    ${h.full_reads?.length ? `<section class="section">${sectionHead("Read in full", "#/full", "Complete articles from openly licensed publishers")}<div class="grid g3">${h.full_reads.slice(0, 3).map((a) => card(a, "lg")).join("")}</div></section>` : ""}

    <section class="section">
      ${sectionHead("Business & markets", "#/c/business")}
      <div class="split">
        <div class="grid g2">${h.business.slice(0, 2).map((a) => card(a, "lg")).join("")}</div>
        <div class="side">${h.business.slice(2).map((a) => card(a, "text")).join("")}</div>
      </div>
    </section>
  </div>

  <div class="dark-band" style="margin-top:40px"><div class="wrap">
    ${sectionHead("Technology & science", "#/c/technology")}
    <div class="grid g4">${h.tech.slice(0, 4).map((a) => card(a, "sm")).join("")}</div>
    <div class="grid g3" style="margin-top:26px">${h.tech.slice(4).map((a) => card(a, "row")).join("")}</div>
  </div></div>

  <div class="wrap">
    <section class="section" style="padding-top:44px">
      ${sectionHead("The world in pictures", "#/map", "Photography from around the globe")}
      <div class="mosaic">${h.visual.slice(0, 7).map((a, i) => `<a class="tile ${i === 0 ? "w2 h2" : i === 3 ? "w2" : ""}" href="#/article/${a.id}">${media(a, "1x1", { credit: false })}<div class="cap"><span class="kicker">${esc(a.source)}</span><h3>${esc(a.title)}</h3></div></a>`).join("")}</div>
    </section>

    ${h.videos.length ? `<section class="section">${sectionHead("Latest videos", "", "From publishers' official channels")}<div class="grid g4">${h.videos.slice(0, 4).map((v) => videoCard(v)).join("")}</div></section>` : ""}

    <section class="section">
      <div class="split">
        <div>${sectionHead("Editorial & long reads")}
          <div class="editorial" style="grid-template-columns:1.3fr 1fr">${h.editorial.length ? `<div class="lead">${card(h.editorial[0], "lg")}</div><div>${h.editorial.slice(1).map((a) => card(a, "text")).join("")}</div>` : empty("Long-form reporting will appear here.")}</div>
        </div>
        <div class="side">${sectionHead("Most read")}${h.most_read.map((a, i) => card(a, "rank", { n: i + 1 })).join("")}</div>
      </div>
    </section>

    ${h.good.length ? `<section class="section">${sectionHead("Good news", "#/c/good-news", "Progress worth noticing")}<div class="grid g3">${h.good.map((a) => card(a, "md")).join("")}</div></section>` : ""}

    <section class="section" id="home-feed" style="max-width:860px"></section>
  </div>`;
  const stopFeed = F.mountFeed($("#home-feed", el));
  return stopFeed;
}

window.WV_renderTicker = renderTicker;
function renderTicker(items) {
  const t = $("#ticker"); if (!t) return;
  if (!items?.length) { t.hidden = true; return; }
  t.hidden = false;
  const html = items.map((a) => a.id ? `<a href="#/article/${a.id}"><b>${timeAgo(a.published_at)}</b>${esc(a.title)}</a>` : `<a href="${esc(a.url)}" target="_blank" rel="noopener noreferrer"><b>${timeAgo(a.published_at)}</b>${esc(a.title)}</a>`).join("");
  $(".run", t).innerHTML = html + html;
}

// ---------------------------------------------------------------- shell
function shell() {
  const cats = state.meta.categories;
  document.body.insertAdjacentHTML("afterbegin", `
  <div class="progress" aria-hidden="true"></div>
  <div class="site-chrome">
    <div class="topbar"><div class="wrap"><span>${new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}</span><span class="hide-s"><span id="fresh" title="When WORLDVIEW last checked every publisher">● Updated ${timeAgo(state.meta.last_ingest)}</span> · Independent aggregation of publishers' own reporting · <a href="#/junior">WORLDVIEW Junior</a></span></div></div>
    <header class="site"><div class="wrap">
      <a class="logo" href="#/" aria-label="WORLDVIEW home">${LOGO}<span>WORLDVIEW<small>THE WORLD, EXPLAINED</small></span></a>
      <form class="search" role="search" id="search-form">${I.search}<input type="search" id="q" placeholder="Search stories, countries, topics" aria-label="Search" autocomplete="off"></form>
      <div class="hdr-actions">
        <button class="btn" id="brief-btn" title="Swipe through today's top stories">▶ <span>Brief me</span></button>
        <a class="btn ai" href="#/ai" id="ai-btn">${I.spark}<span>Ask AI</span></a>
        <a class="icon-btn" href="#/map" aria-label="World map" title="World map">${I.globe}</a>
        <div style="position:relative"><button class="icon-btn" id="bell" aria-label="Notifications" aria-haspopup="true">${I.bell}<span class="badge" id="bell-n" hidden></span></button></div>
        <div style="position:relative"><button class="icon-btn" id="profile" aria-label="Profile and settings" aria-haspopup="true">${I.user}</button></div>
      </div></div></header>
    <nav class="cats" aria-label="Categories"><div class="wrap">
      <a href="#/" data-home>Home</a>
      <a href="#/live" class="live">Live</a>
      ${cats.filter((c) => c.slug !== "live").map((c) => `<a href="#/c/${c.slug}">${esc(c.label)}</a>`).join("")}
      <span class="sep"></span><a href="#/full">Read in full</a><a href="#/quiz">Quiz</a><a href="#/regions">Regions</a><a href="#/map">Map</a><a href="#/junior" class="special">Junior</a>
    </div></nav>
    <div class="ticker" id="ticker" hidden aria-label="Breaking news"><div class="wrap"><span class="tag">BREAKING</span><div class="track"><div class="run"></div></div></div></div>
  </div>
  <main id="view" tabindex="-1"></main>
  <div class="site-chrome"><footer class="site"><div class="wrap">
    <div class="cols">
      <div><div class="logo">${LOGO}<span>WORLDVIEW</span></div><p style="max-width:34ch">News from publishers around the world, in one place, with an AI assistant that shows its sources.</p></div>
      <div><h5>Explore</h5><a href="#/c/world">World</a><a href="#/c/politics">Politics</a><a href="#/c/business">Business</a><a href="#/c/technology">Technology</a><a href="#/c/science">Science</a></div>
      <div><h5>Tools</h5><a href="#/ai">WORLDVIEW AI</a><a href="#/map">Global news map</a><a href="#/live">Live coverage</a><a href="#/regions">Regions & countries</a></div>
      <div><h5>For families</h5><a href="#/junior">WORLDVIEW Junior</a><a href="#/settings">Settings & privacy</a></div>
      <div><h5>WORLDVIEW</h5><a href="#/about">About</a><a href="#/sources">Sources & licensing</a><a href="#/privacy">Privacy</a><a href="#/terms">Terms</a></div>
    </div>
    <div class="fine">WORLDVIEW shows headlines, short summaries and images supplied by publishers in their public feeds, and always links to the original article. Full articles remain on the publishers' sites. Country tags and story groupings are automatic and may be imperfect. AI answers can contain errors; check the cited sources.</div>
  </div></footer></div>
  <div class="scrim" id="scrim"></div>`);

  $("#brief-btn").addEventListener("click", F.openBrief);
  $("#search-form").addEventListener("submit", (e) => { e.preventDefault(); const q = $("#q").value.trim(); if (q) location.hash = "#/search/" + encodeURIComponent(q); });
  $("#bell").addEventListener("click", (e) => { e.stopPropagation(); togglePop("bell"); });
  $("#profile").addEventListener("click", (e) => { e.stopPropagation(); togglePop("profile"); });
  document.addEventListener("click", () => $$(".menu-pop").forEach((p) => p.remove()));
  addEventListener("scroll", () => {
    const r = $(".reader"); if (!r) return;
    const b = r.getBoundingClientRect(); const p = Math.min(1, Math.max(0, (-b.top + innerHeight * 0.3) / Math.max(1, b.height)));
    $(".progress").style.width = p * 100 + "%";
  }, { passive: true });
  document.addEventListener("keydown", (e) => { if (e.key === "/" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); $("#q").focus(); } });
}

async function togglePop(which) {
  const host = $("#" + which).parentElement;
  const existing = $(".menu-pop", host);
  $$(".menu-pop").forEach((p) => p.remove());
  if (existing) return;
  const pop = document.createElement("div"); pop.className = "menu-pop"; pop.addEventListener("click", (e) => e.stopPropagation());
  host.append(pop);
  if (which === "bell") {
    pop.innerHTML = `<h4>Notifications</h4><div class="muted" style="padding:10px">Loading…</div>`;
    const n = await api("/api/notifications?mark_seen=true");
    $("#bell-n").hidden = true;
    pop.innerHTML = `<h4>Breaking</h4>${n.breaking.length ? n.breaking.map((b) => `<a class="menu-item" href="#/live/${b.id}"><span class="badge-live">LIVE</span><span>${esc(b.label)}<small>${b.size} reports</small></span></a>`).join("") : `<div class="muted" style="padding:6px 10px;font-size:.85rem">Nothing breaking right now.</div>`}
      <h4>From what you follow</h4>${n.items.length ? n.items.slice(0, 8).map((i) => `<a class="menu-item" href="#/article/${i.article_id}"><span>${esc(i.body)}<small>${esc(i.title)} · ${timeAgo(i.created_at)}</small></span></a>`).join("") : `<div class="muted" style="padding:6px 10px;font-size:.85rem">Follow a country or topic and new stories will show up here.</div>`}`;
  } else {
    const dark = document.documentElement.dataset.theme === "dark";
    pop.innerHTML = `<h4>Reading</h4>
      <button class="menu-item" data-a="theme">${dark ? I.sun : I.moon}<span>${dark ? "Switch to light mode" : "Switch to dark mode"}</span></button>
      <h4>Library</h4>
      <a class="menu-item" href="#/saved">${I.bookmark}<span>Saved & reading history</span></a>
      <a class="menu-item" href="#/ai">${I.spark}<span>AI conversations</span></a>
      <h4>Account</h4>
      <a class="menu-item" href="#/settings">${I.user}<span>Following & privacy<small>No sign-up needed. Your data stays tied to this browser.</small></span></a>
      <a class="menu-item" href="#/junior">🧒<span>WORLDVIEW Junior<small>News for kids, with parental controls</small></span></a>`;
    pop.querySelector('[data-a="theme"]').addEventListener("click", () => { setPref("theme", dark ? "light" : "dark"); pop.remove(); });
  }
}

// ---------------------------------------------------------------- boot
async function boot() {
  initUser();
  try { state.meta = await api("/api/meta"); } catch { document.body.innerHTML = "<p style='padding:40px'>WORLDVIEW can't reach its server.</p>"; return; }
  await refreshMe();
  if (state.me.prefs && Object.keys(state.me.prefs).length && !Object.keys(state.prefs).length) { state.prefs = state.me.prefs; LS.set("wv_prefs", state.prefs); }
  shell();
  AI.initDrawer();
  initExtras();
  OD.install();
  api("/api/articles?hours=8&limit=14&category=world").then(renderTicker).catch(() => {});
  if (state.me.unseen_notifications) { const b = $("#bell-n"); b.hidden = false; b.textContent = state.me.unseen_notifications; }
  addEventListener("hashchange", render);
  render();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register((window.WV_BASE || "") + "/sw.js").catch(() => {});
  setInterval(async () => { try { const m = await api("/api/meta"); state.meta.last_ingest = m.last_ingest; const f = $("#fresh"); if (f) f.textContent = "● Updated " + timeAgo(m.last_ingest); } catch {} }, 60000);
  // Keep the ticker and badges fresh.
  setInterval(async () => { if (!document.hidden && (location.hash === "" || location.hash === "#/")) { try { const h = await api("/api/home"); renderTicker(h.ticker); } catch {} } }, 120000);
}
boot();
