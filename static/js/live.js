import { $, $$, esc, api, state, I, card, timeAgo, clock, setTitle, media, sectionHead } from "./core.js";

export async function liveView(el) {
  setTitle("Live coverage");
  const draw = async () => {
    const d = await api("/api/live");
    el.innerHTML = `<div class="wrap"><div class="page-head"><div><span class="badge-live">LIVE</span><h1 style="margin-top:10px">Live coverage</h1><p>Developing stories, detected when several publishers report the same event. Updates automatically.</p></div><span class="muted" style="font-size:.8rem" id="updated">Updated ${clock(Date.now() / 1000)}</span></div>
    <div class="live-grid"><div>
      ${d.stories.length ? d.stories.map((s) => `<div class="story-card" data-id="${s.id}" tabindex="0" role="link">${media({ image: s.image, source: s.sources[0], title: s.label }, "4x3", { credit: false })}<div><div class="meta"><span class="badge-live">${s.size} REPORTS</span><span>${s.sources.length} publishers</span><span class="dot"></span><span>Updated ${timeAgo(s.last_seen)}</span></div><h3>${esc(s.label)}</h3><div class="latest">${s.latest.map((a) => `<div><time class="muted" style="min-width:58px;font-size:.74rem">${clock(a.published_at)}</time><span><b>${esc(a.source)}:</b> ${esc(a.title)}</span></div>`).join("")}</div></div></div>`).join("") : `<div class="empty">No multi-publisher stories right now. Check back in a few minutes.</div>`}
      ${d.live_posts.length ? `<section style="margin-top:36px">${sectionHead("Publishers' live pages")}${d.live_posts.map((a) => card(a, "text")).join("")}</section>` : ""}
    </div>
    <aside><div class="sec-head"><h2>Latest, as it's published</h2></div><div id="feed">${d.feed.slice(0, 30).map((a) => `<div class="feed-item"><time>${clock(a.published_at)}</time><div><a href="#/article/${a.id}">${esc(a.title)}</a><div class="meta"><span class="pub">${esc(a.source)}</span></div></div></div>`).join("")}</div></aside></div>
    <p class="muted" style="font-size:.78rem;margin-top:24px">${esc(d.note)}</p></div>`;
    $$(".story-card", el).forEach((c) => { const go = () => (location.hash = `#/live/${c.dataset.id}`); c.addEventListener("click", go); c.addEventListener("keydown", (e) => e.key === "Enter" && go()); });
  };
  await draw();
  const t = setInterval(() => { if (!document.hidden) draw().catch(() => {}); }, 90000);
  return () => clearInterval(t);
}

export async function liveStory(el, id) {
  const d = await api(`/api/live/${id}`);
  setTitle(d.label);
  el.innerHTML = `<div class="wrap"><div style="max-width:820px;margin:0 auto;padding:32px 0 50px">
    <a href="#/live" class="kicker">← Live coverage</a>
    <div style="margin:14px 0 6px"><span class="badge-live">DEVELOPING</span></div>
    <h1 style="font-size:clamp(1.9rem,4vw,2.8rem);margin-bottom:10px">${esc(d.label)}</h1>
    <div class="meta">${d.timeline.length} reports from ${d.sources.length} publishers: ${d.sources.map(esc).join(", ")}</div>
    ${d.hero ? `<div style="margin:22px 0">${media(d.hero, "16x9", { eager: true })}</div>` : ""}
    <div class="story-ai" style="margin-top:20px"><h4>Catch up with WORLDVIEW AI</h4><p>Ask what has happened so far, what's disputed, and how publishers differ.</p><div class="chips"><button class="chip" id="la">Summarise this story</button></div></div>
    <div class="timeline">${d.timeline.map((a) => `<div class="tl-item"><time>${clock(a.published_at)} · ${timeAgo(a.published_at)}</time><h3><a href="#/article/${a.id}">${esc(a.title)}</a></h3>${a.summary ? `<p>${esc(a.summary)}</p>` : ""}<div class="meta"><span class="pub">${esc(a.source)}</span></div></div>`).join("")}</div>
    <p class="muted" style="font-size:.78rem">Timeline shows publication times of each publisher's report, in order. Grouping is automatic.</p></div></div>`;
  $("#la").addEventListener("click", async () => {
    const first = d.timeline[d.timeline.length - 1];
    (await import("./ai.js")).openDrawer({ article: first, action: "compare" });
  });
}
