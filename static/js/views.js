import { $, $$, esc, api, state, LS, I, card, videoCard, sectionHead, empty, toast, timeAgo, setTitle, toggleFollow, isFollowing, refreshMe, labelFor, setPref, openModal, closeModal, media } from "./core.js";

const followBtn = (kind, value) => `<button class="btn sm ${isFollowing(kind, value) ? "primary" : ""}" data-follow="${kind}:${value}">${isFollowing(kind, value) ? I.check + " Following" : I.plus + " Follow"}</button>`;
function wireFollow(root) {
  $$("[data-follow]", root).forEach((b) => b.addEventListener("click", async () => {
    const [k, v] = b.dataset.follow.split(":");
    const on = await toggleFollow(k, v);
    b.className = `btn sm ${on ? "primary" : ""}`; b.innerHTML = on ? I.check + " Following" : I.plus + " Follow";
  }));
}

// ---------------------------------------------------------------- category
export async function category(el, slug) {
  if (slug === "live") { location.hash = "#/live"; return; }
  const d = await api(`/api/category/${slug}`);
  setTitle(d.label);
  const more = async (btn) => {
    const off = +btn.dataset.off; btn.disabled = true; btn.textContent = "Loading…";
    const items = await api(`/api/articles?category=${slug}&limit=12&offset=${off}`);
    $("#more-list").insertAdjacentHTML("beforeend", items.map((a) => card(a, "row", { big: true })).join(""));
    btn.dataset.off = off + 12; btn.disabled = false; btn.textContent = "Load more stories";
    if (items.length < 12) btn.remove();
  };
  el.innerHTML = `<div class="wrap">
    <div class="page-head"><div><span class="kicker">Section</span><h1>${esc(d.label)}</h1><p>${esc(d.description)}</p></div>${followBtn("category", slug)}</div>
    ${d.trending_topics.length ? `<div class="topic-row"><span class="kicker">Trending topics</span>${d.trending_topics.map((t) => `<a class="chip" href="#/search/${encodeURIComponent(t)}">${esc(t)}</a>`).join("")}</div>` : ""}
    ${!d.hero ? `<div style="padding:30px 0">${empty("No recent stories in this section yet.")}</div>` : `
    <section class="hero" style="padding-top:24px">
      <a class="feat" href="#/article/${d.hero.id}">${media(d.hero, "16x9", { eager: true })}<div style="margin-top:14px"><span class="kicker red">Top story</span></div><h1>${esc(d.hero.title)}</h1>${d.hero.summary ? `<p class="dek">${esc(d.hero.summary)}</p>` : ""}<div class="meta" style="margin-top:10px"><span class="pub">${esc(d.hero.source)}</span><span class="dot"></span>${timeAgo(d.hero.published_at)}</div></a>
      <aside class="rail">${d.top.slice(0, 3).map((a) => card(a, "row")).join("")}</aside>
    </section>
    ${d.top.length > 3 ? `<section class="section">${sectionHead("Top stories")}<div class="grid g3">${d.top.slice(3).map((a) => card(a, "md")).join("")}</div></section>` : ""}
    <section class="section"><div class="split">
      <div>${sectionHead("Latest")}<div id="more-list">${d.latest.map((a) => card(a, "row", { big: true })).join("")}</div>${d.latest.length >= 12 ? `<p style="margin-top:20px"><button class="btn" id="more-btn" data-off="${d.latest.length + 12}">Load more stories</button></p>` : ""}</div>
      <div class="side">
        ${d.videos.length ? `${sectionHead("Related videos")}<div class="grid" style="gap:20px">${d.videos.slice(0, 3).map((v) => videoCard(v)).join("")}</div>` : ""}
        ${d.recommended.length ? `<div style="margin-top:30px">${sectionHead("Recommended reading")}${d.recommended.map((a) => card(a, "text")).join("")}</div>` : ""}
      </div></div></section>
    ${d.featured.length ? `<section class="section">${sectionHead("Featured reports", "", "Covered by multiple publishers")}<div class="grid g4">${d.featured.map((a) => card(a, "sm")).join("")}</div></section>` : ""}`}
  </div>`;
  wireFollow(el);
  // "load more" offset skips what's already shown
  const mb = $("#more-btn"); if (mb) { mb.dataset.off = 0; mb.addEventListener("click", async () => {
    const shown = $$("#more-list .card").length; mb.dataset.off = shown; await more(mb); }); }
}

// ---------------------------------------------------------------- regions & countries
export async function regions(el) {
  setTitle("Regions");
  const data = await Promise.all(state.meta.regions.map((r) => api(`/api/region/${r.slug}`)));
  el.innerHTML = `<div class="wrap"><div class="page-head"><div><span class="kicker">Explore</span><h1>News by region</h1><p>Choose a region, then a country. Follow the ones you care about to personalise your homepage.</p></div><a class="btn" href="#/map">${I.globe} Open the world map</a></div>
    ${data.map((r) => `<section class="section">${sectionHead(r.label, `#/region/${r.slug}`)}<div class="region-grid">${r.countries.slice(0, 18).map((c) => `<a class="country-pill" href="#/country/${c.code}"><span>${esc(c.name)}</span>${c.count ? `<b>${c.count}</b>` : ""}</a>`).join("")}</div></section>`).join("")}</div>`;
}
export async function region(el, slug) {
  const d = await api(`/api/region/${slug}`);
  setTitle(d.label);
  el.innerHTML = `<div class="wrap"><div class="page-head"><div><span class="kicker">Region</span><h1>${esc(d.label)}</h1></div><a class="btn" href="#/map">${I.globe} See on the map</a></div>
    <div class="topic-row">${d.countries.map((c) => `<a class="chip" href="#/country/${c.code}">${esc(c.name)}${c.count ? ` · ${c.count}` : ""}</a>`).join("")}</div>
    ${d.hero ? `<section class="hero"><a class="feat" href="#/article/${d.hero.id}">${media(d.hero, "16x9", { eager: true })}<div style="margin-top:14px"><span class="kicker red">Top story</span></div><h1>${esc(d.hero.title)}</h1>${d.hero.summary ? `<p class="dek">${esc(d.hero.summary)}</p>` : ""}<div class="meta" style="margin-top:10px"><span class="pub">${esc(d.hero.source)}</span><span class="dot"></span>${timeAgo(d.hero.published_at)}</div></a>
    <aside class="rail">${d.latest.filter((a) => a.id !== d.hero.id).slice(0, 4).map((a) => card(a, "row")).join("")}</aside></section>` : ""}
    <section class="section">${sectionHead("Latest from " + d.label)}<div class="grid g3">${d.latest.filter((a) => a.id !== d.hero?.id).slice(4).map((a) => card(a, "md")).join("") || empty("No stories tagged to this region right now.")}</div></section></div>`;
}
export async function country(el, code) {
  const d = await api(`/api/country/${code}`);
  const c = d.country;
  setTitle(c.name);
  const sec = (title, list) => list.length ? `<section class="section">${sectionHead(title)}<div class="grid g4">${list.map((a) => card(a, "sm")).join("")}</div></section>` : "";
  el.innerHTML = `<div class="wrap"><div class="page-head"><div><span class="kicker">${c.regions.map((r) => state.meta.regions.find((x) => x.slug === r)?.label).filter(Boolean).join(" · ")}</span><h1>${esc(c.name)}</h1><p>Latest reporting that mentions ${esc(c.name)}. Country tags are automatic.</p></div>
    <div style="display:flex;gap:8px;flex-wrap:wrap">${followBtn("country", code)}<a class="btn sm" href="#/map">${I.globe} Map</a><button class="btn sm ai" data-ask>${I.spark} Ask about ${esc(c.name)}</button></div></div>
    ${d.latest.length ? `<section class="hero">${d.hero ? `<a class="feat" href="#/article/${d.hero.id}">${media(d.hero, "16x9", { eager: true })}<div style="margin-top:14px"><span class="kicker red">Top story</span></div><h1>${esc(d.hero.title)}</h1>${d.hero.summary ? `<p class="dek">${esc(d.hero.summary)}</p>` : ""}<div class="meta" style="margin-top:10px"><span class="pub">${esc(d.hero.source)}</span><span class="dot"></span>${timeAgo(d.hero.published_at)}</div></a>` : `<div>${card(d.latest[0], "lg")}</div>`}
    <aside class="rail">${d.latest.filter((a) => a.id !== d.hero?.id).slice(0, 4).map((a) => card(a, "row")).join("")}</aside></section>` : empty("No recent stories mention this country.")}
    ${sec("Politics", d.sections.politics)}${sec("Economy & business", d.sections.economy)}${sec("Technology & science", d.sections.technology)}${sec("Sports", d.sections.sports)}${sec("Culture & entertainment", d.sections.culture)}
    ${d.videos.length ? `<section class="section">${sectionHead("Videos")}<div class="grid g3">${d.videos.map((v) => videoCard(v)).join("")}</div></section>` : ""}
    ${d.latest.length > 5 ? `<section class="section">${sectionHead("More from " + c.name)}<div class="split"><div>${d.latest.slice(5, 14).map((a) => card(a, "row", { big: true })).join("")}</div><div class="side">${d.latest.slice(14).map((a) => card(a, "text")).join("")}</div></div></section>` : ""}</div>`;
  wireFollow(el);
  $("[data-ask]", el)?.addEventListener("click", async () => (await import("./ai.js")).openDrawer({ prefill: `What is the latest news from ${c.name}?`, send: true }));
}

// ---------------------------------------------------------------- search
export async function search(el, q) {
  setTitle(`Search: ${q}`);
  const d = await api(`/api/search?q=${encodeURIComponent(q)}`);
  el.innerHTML = `<div class="wrap"><div class="page-head"><div><span class="kicker">Search</span><h1>“${esc(q)}”</h1><p>${d.articles.length} stories${d.videos.length ? ` and ${d.videos.length} videos` : ""} in the last few weeks.</p></div><button class="btn ai" id="ask-q">${I.spark} Ask WORLDVIEW AI about this</button></div>
    ${d.videos.length ? `<section class="section">${sectionHead("Videos")}<div class="grid g4">${d.videos.slice(0, 4).map((v) => videoCard(v)).join("")}</div></section>` : ""}
    <section class="section"><div class="split"><div>${d.articles.length ? d.articles.map((a) => card(a, "row", { big: true })).join("") : empty("No matching stories. Try fewer or different words, or ask the AI.")}</div></div></section></div>`;
  $("#ask-q").addEventListener("click", async () => (await import("./ai.js")).openDrawer({ prefill: q, send: true }));
}

// ---------------------------------------------------------------- saved & history
export async function saved(el) {
  setTitle("Saved");
  const [b, h] = await Promise.all([api("/api/bookmarks"), api("/api/history")]);
  const offline = LS.get("wv_offline", {});
  el.innerHTML = `<div class="wrap"><div class="page-head"><div><span class="kicker">Your library</span><h1>Saved stories</h1></div></div>
    <section class="section">${b.length ? `<div class="grid g3">${b.map((a) => card(a, "md")).join("")}</div>` : empty("Nothing saved yet. Use the bookmark button on any article.")}</section>
    ${Object.keys(offline).length ? `<section class="section">${sectionHead("Available offline", "", "Stored on this device")}<div class="grid g3">${Object.values(offline).map((o) => card(o.article, "sm")).join("")}</div></section>` : ""}
    <section class="section">${sectionHead("Reading history")}${h.length ? `<div class="split"><div>${h.slice(0, 12).map((a) => card(a, "text")).join("")}</div><div class="side"><button class="btn sm" id="clear-hist">${I.trash} Clear reading history</button></div></div>` : empty("Your reading history will appear here.")}</section></div>`;
  $("#clear-hist")?.addEventListener("click", async () => { await api("/api/history", { method: "DELETE" }); toast("History cleared"); saved(el); });
}

// ---------------------------------------------------------------- settings
export async function settings(el) {
  setTitle("Settings");
  await refreshMe();
  const f = state.me.follows;
  const cs = f.filter((x) => x.kind === "country"), cats = f.filter((x) => x.kind === "category"), tps = f.filter((x) => x.kind === "topic");
  const render = () => {
    el.innerHTML = `<div class="wrap" style="max-width:860px"><div class="page-head"><div><span class="kicker">Personalise</span><h1>Following & privacy</h1><p>WORLDVIEW doesn't need an account. Everything below is tied to an anonymous ID stored in this browser.</p></div></div>
    <section class="section">${sectionHead("Countries you follow")}<div class="chips">${cs.map((x) => `<button class="chip on" data-un="country:${x.value}">${esc(labelFor("country", x.value))} ✕</button>`).join("") || '<span class="muted">None yet.</span>'}</div>
      <div class="field" style="margin-top:14px;max-width:320px"><label for="add-c">Add a country</label><select id="add-c"><option value="">Choose…</option>${state.meta.countries.filter((c) => !cs.some((x) => x.value === c.code)).map((c) => `<option value="${c.code}">${esc(c.name)}</option>`).join("")}</select></div></section>
    <section class="section">${sectionHead("Sections you follow")}<div class="chips">${state.meta.categories.map((c) => `<button class="chip ${cats.some((x) => x.value === c.slug) ? "on" : ""}" data-cat="${c.slug}">${esc(c.label)}</button>`).join("")}</div></section>
    <section class="section">${sectionHead("Topics you follow", "", "Keywords like “semiconductors” or “Premier League”")}<div class="chips">${tps.map((x) => `<button class="chip on" data-un="topic:${esc(x.value)}">${esc(x.value)} ✕</button>`).join("")}</div>
      <form id="add-t" class="field" style="margin-top:14px;max-width:320px;display:flex;gap:8px;flex-direction:row"><input id="topic" placeholder="Add a topic" maxlength="40" style="flex:1"><button class="btn primary" type="submit">Add</button></form></section>
    <section class="section">${sectionHead("Reading")}
      <div class="toggle"><div><strong>Dark mode</strong><small>Easier on the eyes at night</small></div><label class="switch"><input type="checkbox" id="dark" ${document.documentElement.dataset.theme === "dark" ? "checked" : ""}><i></i></label></div>
      <div class="toggle"><div><strong>Text size for articles</strong><small>Currently ${state.prefs.textSize || 18}px</small></div><div><button class="btn sm" data-ts="-1">A−</button> <button class="btn sm" data-ts="1">A+</button></div></div></section>
    <section class="section">${sectionHead("Your data")}<p class="muted" style="margin-bottom:12px">WORLDVIEW stores what you follow, saved stories, reading history and AI conversations so it can personalise your feed. You can download or erase all of it.</p>
      <button class="btn" id="export">${I.download} Download my data</button> <button class="btn" id="del" style="color:var(--red)">${I.trash} Delete all my data</button></section></div>`;
    $$("[data-un]", el).forEach((b) => b.addEventListener("click", async () => { const [k, ...v] = b.dataset.un.split(":"); await toggleFollow(k, v.join(":")); await settings(el); }));
    $$("[data-cat]", el).forEach((b) => b.addEventListener("click", async () => { await toggleFollow("category", b.dataset.cat); await settings(el); }));
    $("#add-c").addEventListener("change", async (e) => { if (e.target.value) { await toggleFollow("country", e.target.value); await settings(el); } });
    $("#add-t").addEventListener("submit", async (e) => { e.preventDefault(); const v = $("#topic").value.trim(); if (v) { await toggleFollow("topic", v); await settings(el); } });
    $("#dark").addEventListener("change", (e) => setPref("theme", e.target.checked ? "dark" : "light"));
    $$("[data-ts]", el).forEach((b) => b.addEventListener("click", () => { setPref("textSize", Math.min(26, Math.max(14, (state.prefs.textSize || 18) + 2 * +b.dataset.ts))); render(); }));
    $("#export").addEventListener("click", async () => {
      const d = await api("/api/export"); const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: "application/json" })); a.download = "worldview-my-data.json"; a.click();
    });
    $("#del").addEventListener("click", () => {
      const m = openModal(`<h3>Delete all your data?</h3><p class="muted" style="margin:10px 0 18px">This permanently deletes your follows, saved stories, reading history, AI conversations and any Junior profiles on this browser. It can't be undone.</p><div style="display:flex;gap:10px"><button class="btn" id="no">Cancel</button><button class="btn primary" id="yes" style="background:var(--red);border-color:var(--red)">Delete everything</button></div>`);
      $("#no", m).onclick = closeModal;
      $("#yes", m).onclick = async () => { await api("/api/me", { method: "DELETE" }); localStorage.clear(); closeModal(); location.hash = "#/"; location.reload(); };
    });
  };
  render();
}

export async function fullReads(el) {
  setTitle("Read in full");
  const items = await api("/api/articles?full=true&limit=60&hours=336");
  el.innerHTML = `<div class="wrap"><div class="page-head"><div><span class="kicker">Complete articles</span><h1>Read in full</h1><p>Whole articles you can read here, from publishers that license their work for republishing (The Conversation, Global Voices, NASA). Other publishers' stories link out to the original.</p></div></div>
    <section class="section"><div class="grid g3">${items.map((a) => card(a, "md")).join("") || empty("No full articles right now.")}</div></section></div>`;
}
