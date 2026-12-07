// The interactive layer: endless feed, swipeable "Brief me" stories, news quiz, reactions, confetti.
import { $, $$, esc, api, state, LS, I, card, media, timeAgo, toast, setTitle, sectionHead } from "./core.js";

// ---------------------------------------------------------------- confetti
export function confetti(x = innerWidth / 2, y = innerHeight / 3, n = 90) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const c = document.createElement("canvas"); c.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:300"; c.width = innerWidth; c.height = innerHeight; document.body.append(c);
  const g = c.getContext("2d"), colors = ["#c4262e", "#2b5fb0", "#f2b705", "#1d7a4d", "#8e5bd9", "#ff7ab0"];
  const ps = Array.from({ length: n }, () => ({ x, y, vx: (Math.random() - 0.5) * 14, vy: -Math.random() * 13 - 3, s: 4 + Math.random() * 6, r: Math.random() * 6, vr: (Math.random() - 0.5) * 0.4, c: colors[(Math.random() * colors.length) | 0] }));
  let f = 0;
  (function tick() {
    g.clearRect(0, 0, c.width, c.height);
    ps.forEach((p) => { p.vy += 0.45; p.x += p.vx; p.y += p.vy; p.r += p.vr; g.save(); g.translate(p.x, p.y); g.rotate(p.r); g.fillStyle = p.c; g.fillRect(-p.s / 2, -p.s / 3, p.s, p.s * 0.6); g.restore(); });
    if (++f < 110) requestAnimationFrame(tick); else c.remove();
  })();
}

// ---------------------------------------------------------------- endless, filterable feed
const FEED_CHIPS = [["", "Everything"], ["world", "World"], ["politics", "Politics"], ["business", "Business"], ["technology", "Tech"], ["ai", "AI"], ["science", "Science"], ["space", "Space"], ["climate", "Climate"], ["health", "Health"], ["sports", "Sports"], ["entertainment", "Entertainment"], ["culture", "Culture"], ["explainers", "Explainers"]];
export function mountFeed(host) {
  host.innerHTML = `<div class="sec-head"><h2>Your feed<span class="sub">Always fresh. Scroll for more.</span></h2></div>
    <div class="chips feed-chips" role="tablist" aria-label="Feed filter">${FEED_CHIPS.map(([k, l], i) => `<button class="chip ${i === 0 ? "on" : ""}" role="tab" data-k="${k}">${l}</button>`).join("")}<button class="chip" data-k="__full">📖 Full articles</button></div>
    <div class="feed-list" id="feed-list" style="margin-top:22px"></div><div id="feed-end" class="muted" style="text-align:center;padding:28px;font-size:.85rem"></div>`;
  const list = $("#feed-list", host), end = $("#feed-end", host);
  let key = "", off = 0, loading = false, done = false, gen = 0;
  async function more() {
    if (loading || done) return; loading = true; const my = gen;
    end.textContent = "Loading…";
    const q = key === "__full" ? "full=true&hours=336" : `${key ? "category=" + key + "&" : ""}hours=96`;
    const items = await api(`/api/articles?${q}&limit=12&offset=${off}`).catch(() => []);
    if (my !== gen) return;
    items.forEach((a, i) => {
      const wrap = document.createElement("div"); wrap.className = "reveal"; wrap.style.transitionDelay = `${i * 40}ms`;
      wrap.innerHTML = card(a, "row", { big: true }); list.append(wrap); requestAnimationFrame(() => requestAnimationFrame(() => wrap.classList.add("in")));
    });
    off += items.length; loading = false; done = items.length < 12;
    end.textContent = done ? (off ? "You're all caught up. 🎉" : "Nothing here yet.") : "";
  }
  $$(".chip", host).forEach((b) => b.addEventListener("click", () => {
    $$(".chip", host).forEach((x) => x.classList.toggle("on", x === b)); key = b.dataset.k; off = 0; done = false; gen++; loading = false; list.innerHTML = ""; more();
  }));
  const io = new IntersectionObserver((e) => e[0].isIntersecting && more(), { rootMargin: "700px" }); io.observe(end);
  more();
  return () => io.disconnect();
}

// ---------------------------------------------------------------- Brief me: swipeable story mode
export async function openBrief() {
  const items = (await api("/api/articles?hours=30&limit=14&order=story&image=true")).filter((a) => a.image);
  if (!items.length) return toast("No stories to brief yet.");
  const root = document.createElement("div"); root.className = "brief"; root.setAttribute("role", "dialog"); root.setAttribute("aria-label", "Story briefing");
  document.body.append(root); document.body.style.overflow = "hidden";
  let i = 0, timer = null, held = false;
  const DUR = 9000;
  const close = () => { clearTimeout(timer); root.remove(); document.body.style.overflow = ""; document.removeEventListener("keydown", key); };
  function show() {
    const a = items[i]; clearTimeout(timer);
    root.innerHTML = `<div class="brief-bars">${items.map((_, k) => `<i class="${k < i ? "done" : k === i ? "now" : ""}" style="--d:${DUR}ms"></i>`).join("")}</div>
      <button class="brief-x" aria-label="Close briefing">${I.x}</button>
      <div class="brief-card" style="background-image:linear-gradient(180deg,rgba(5,12,24,.25),rgba(5,12,24,.92) 70%),url('${esc(a.image)}')">
        <div class="brief-meta"><span class="badge-src" style="background:rgba(255,255,255,.18);color:#fff">${esc(a.source)}</span><span>${timeAgo(a.published_at)}</span>${a.cluster_size > 1 ? `<span>· ${a.cluster_size} reports</span>` : ""}<span style="margin-left:auto">${i + 1} / ${items.length}</span></div>
        <h2>${esc(a.title)}</h2><p>${esc((a.summary || "").slice(0, 260))}</p>
        <div class="brief-actions"><a class="btn primary" href="#/article/${a.id}" data-close>Read ${a.has_full ? "full article" : "story"}</a><button class="btn" data-ask>${I.spark} Explain this</button><button class="btn" data-save>${I.bookmark}</button></div>
      </div>
      <button class="brief-nav prev" aria-label="Previous story" ${i === 0 ? "disabled" : ""}>‹</button><button class="brief-nav next" aria-label="Next story">›</button>
      <div class="brief-hint">Tap the sides, swipe, or use ← → · Hold to pause · Esc to close</div>`;
    $(".brief-x", root).onclick = close; $(".prev", root).onclick = (e) => { e.stopPropagation(); go(-1); }; $(".next", root).onclick = (e) => { e.stopPropagation(); go(1); };
    $("[data-close]", root).onclick = close;
    $("[data-ask]", root).onclick = async () => { close(); (await import("./ai.js")).openDrawer({ article: a, action: "simple" }); };
    $("[data-save]", root).onclick = async (e) => { await api(`/api/bookmark/${a.id}`, { method: "POST", body: { on: true } }); e.currentTarget.innerHTML = I.check; toast("Saved"); };
    if (!held) timer = setTimeout(() => go(1), DUR);
  }
  function go(d) { const n = i + d; if (n < 0) return; if (n >= items.length) { close(); confetti(); toast("That's your briefing. You're up to date! 🎉"); return; } i = n; show(); }
  const key = (e) => { if (e.key === "ArrowRight") go(1); else if (e.key === "ArrowLeft") go(-1); else if (e.key === "Escape") close(); };
  document.addEventListener("keydown", key);
  let sx = 0;
  root.addEventListener("pointerdown", (e) => { sx = e.clientX; held = true; clearTimeout(timer); $(".brief-bars .now", root)?.style.setProperty("animation-play-state", "paused"); });
  root.addEventListener("pointerup", (e) => {
    held = false; const dx = e.clientX - sx;
    if (Math.abs(dx) > 60) go(dx < 0 ? 1 : -1); else if (!e.target.closest("a,button")) go(e.clientX < innerWidth / 3 ? -1 : 1); else { $(".brief-bars .now", root)?.style.setProperty("animation-play-state", "running"); timer = setTimeout(() => go(1), DUR / 2); }
  });
  show();
}

// ---------------------------------------------------------------- news quiz
export async function quizPage(el) {
  setTitle("News quiz");
  const d = await api("/api/quiz");
  const best = LS.get("wv_quiz_best", 0), streak = LS.get("wv_quiz_streak", { days: 0, last: "" });
  el.innerHTML = `<div class="wrap" style="max-width:820px"><div class="page-head"><div><span class="kicker">Play</span><h1>The News Quiz</h1><p>${d.questions.length} questions from real stories published this week. A fresh quiz every hour.</p></div><div class="muted" style="text-align:right;font-size:.85rem">Best score <strong style="color:var(--ink)">${best}/${d.questions.length}</strong><br>🔥 ${streak.days}-day streak</div></div><div id="qz" style="padding:26px 0 50px"></div></div>`;
  const box = $("#qz", el);
  let i = 0, score = 0, run = 0, bestRun = 0;
  function finish() {
    const t = new Date().toDateString(); const y = new Date(Date.now() - 864e5).toDateString();
    if (streak.last !== t) { streak.days = streak.last === y ? streak.days + 1 : 1; streak.last = t; LS.set("wv_quiz_streak", streak); }
    if (score > best) LS.set("wv_quiz_best", score);
    const pct = score / d.questions.length;
    if (pct >= 0.6) confetti();
    box.innerHTML = `<div class="quiz-done"><div style="font-size:4rem">${pct === 1 ? "🏆" : pct >= 0.6 ? "🎉" : "📰"}</div><h2>${score} out of ${d.questions.length}</h2><p class="muted">${pct === 1 ? "Perfect. You're plugged in." : pct >= 0.6 ? "Well informed!" : "Read more, play again. The news changes every hour."} Longest streak this round: ${bestRun}.</p><p style="font-size:.78rem" class="muted">${esc(d.note)}</p>
      <div style="display:flex;gap:10px;justify-content:center;margin-top:20px;flex-wrap:wrap"><button class="btn primary" id="again">Play again</button><button class="btn" id="share">Share my score</button><a class="btn" href="#/">Back to the news</a></div></div>`;
    $("#again").onclick = () => quizPage(el);
    $("#share").onclick = async () => { const t = `I scored ${score}/${d.questions.length} on the WORLDVIEW News Quiz`; try { navigator.share ? await navigator.share({ text: t }) : (await navigator.clipboard.writeText(t), toast("Score copied")); } catch {} };
  }
  function ask() {
    if (i >= d.questions.length) return finish();
    const q = d.questions[i];
    box.innerHTML = `<div class="quiz-progress"><i style="width:${(i / d.questions.length) * 100}%"></i></div>
      <div class="meta" style="margin:10px 0 18px"><span>Question ${i + 1} of ${d.questions.length}</span><span class="dot"></span><span>Score ${score}</span>${run > 1 ? `<span class="dot"></span><span>🔥 ${run} in a row</span>` : ""}</div>
      <h2 style="font-size:1.5rem;margin-bottom:16px">${esc(q.prompt)}</h2>
      ${q.type === "order" ? `<div class="grid g2">${q.options.map((o, k) => `<button class="quiz-opt big" data-k="${k}">${q.images[k] ? media({ image: q.images[k], source: "" }, "3x2", { credit: false }) : ""}<span>${esc(o)}</span></button>`).join("")}</div>`
      : `${q.image ? `<div style="margin-bottom:14px">${media({ image: q.image, source: "" }, "21x9", { credit: false })}</div>` : ""}<blockquote class="quiz-q">${esc(q.headline)}</blockquote><div class="quiz-opts">${q.options.map((o, k) => `<button class="quiz-opt" data-k="${k}">${esc(o)}</button>`).join("")}</div>`}
      <div id="qfb"></div>`;
    $$(".quiz-opt", box).forEach((b) => b.addEventListener("click", (e) => {
      const k = +b.dataset.k, ok = k === q.answer; $$(".quiz-opt", box).forEach((x) => { x.disabled = true; if (+x.dataset.k === q.answer) x.classList.add("right"); });
      if (ok) { score++; run++; bestRun = Math.max(bestRun, run); b.classList.add("pop"); const r = b.getBoundingClientRect(); confetti(r.left + r.width / 2, r.top, 28); } else { run = 0; b.classList.add("wrong", "shake"); }
      $("#qfb", box).innerHTML = `<div class="quiz-fb ${ok ? "ok" : "no"}"><strong>${ok ? "Correct!" : "Not quite."}</strong> ${esc(q.why)} ${q.article_id ? `<a href="#/article/${q.article_id}" style="text-decoration:underline">Read the story</a>` : ""}</div><button class="btn primary" id="nx" style="margin-top:14px">${i + 1 < d.questions.length ? "Next question →" : "See my score"}</button>`;
      $("#nx", box).onclick = () => { i++; ask(); }; $("#nx", box).focus();
    }));
  }
  ask();
}

// ---------------------------------------------------------------- reactions
const LABELS = { "💡": "Insightful", "😮": "Surprising", "😢": "Sad", "🔥": "Important", "🤔": "Questionable" };
export function reactionsBar(id, data) {
  const html = () => `<div class="reactions" role="group" aria-label="How did this story make you feel?"><span class="kicker" style="margin-right:6px">React</span>${Object.entries(LABELS).map(([e, l]) => `<button class="react ${data.mine === e ? "on" : ""}" data-e="${e}" aria-pressed="${data.mine === e}" title="${l}"><span class="em">${e}</span><b>${data.counts[e] || ""}</b></button>`).join("")}</div>`;
  const mount = (host) => {
    host.innerHTML = html();
    $$(".react", host).forEach((b) => b.addEventListener("click", async () => {
      const e = b.dataset.e, off = data.mine === e;
      const r = await api(`/api/react/${id}`, { method: "POST", body: { emoji: off ? null : e } });
      data.counts = r.counts; data.mine = off ? null : e; mount(host);
      if (!off) { const n = $(`.react[data-e="${e}"] .em`, host); n?.classList.add("bounce"); const rect = n?.getBoundingClientRect(); rect && confetti(rect.left + 10, rect.top, 14); }
    }));
  };
  return mount;
}
