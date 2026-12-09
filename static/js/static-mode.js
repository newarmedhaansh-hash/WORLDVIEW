const B = (window.WV_BASE || "");
// WORLDVIEW static edition: there is no server. This script answers every /api/* request from JSON files built by
// tools/export_static.py (news data) and from this browser's own storage (saved items, follows, chats, Junior profiles).
// It replaces window.fetch for /api/ only, so the rest of the app runs unchanged.
(() => {
  const realFetch = window.fetch.bind(window);
  window.WV_STATIC = true;
  const jr = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "Content-Type": "application/json" } });
  const fail = (s, d) => jr({ detail: d }, s);

  function staticKey(url) {   // must match key() in tools/export_static.py
    const u = new URL(url, location.origin);
    const path = u.pathname.replace(/^\/api\//, "");
    const q = [...u.searchParams.entries()].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] < b[1] ? -1 : 1));
    const s = path + (q.length ? "?" + q.map(([k, v]) => `${k}=${v}`).join("&") : "");
    return s.replace(/[^A-Za-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 120);
  }

  // ------------------------------------------------------------ local state
  const KEY = "wvs1";
  let S = null;
  const load = () => (S ||= (() => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } })());
  const st = () => { const s = load(); s.prefs ||= {}; s.follows ||= []; s.bookmarks ||= []; s.reads ||= []; s.react ||= {}; s.convs ||= []; s.nid ||= 1; s.jr ||= { consent: null, profiles: [] }; return s; };
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {} };

  // ------------------------------------------------------------ data files
  const cache = {};
  async function file(name) {
    if (!cache[name]) cache[name] = realFetch(`${B}/data/${name}.json`, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    return cache[name];
  }
  let cardsP;
  const cards = () => (cardsP ||= file("articles").then((a) => a || []));
  let metaP;
  const meta = () => (metaP ||= file("meta"));

  const STOP = new Set("a an the and or but of to in on at for from by with as is are was were be been has have had it its this that these those after before over into about says say said new will would could may might can not no more than who what why how when where which while his her their our your they them he she we you also just one two three news live latest update updates report reports today".split(" "));
  const tokens = (t) => new Set((String(t || "").toLowerCase().match(/[a-z0-9][a-z0-9'-]+/g) || []).filter((w) => w.length >= 3 && !STOP.has(w)));
  const hot = (size, ts) => Math.max(size || 1, 1) * Math.pow(0.5, Math.max(0, Date.now() / 1000 - ts) / 3600 / 5);

  async function listArticles(p) {
    let a = await cards();
    const kind = p.get("kind") || "article";
    a = a.filter((x) => x.kind === kind && (kind !== "article" || !x.is_video));
    const cat = p.get("category"), country = p.get("country"), region = p.get("region"), q = p.get("q"), hours = +p.get("hours") || 0;
    if (cat) a = a.filter((x) => x.categories.includes(cat));
    if (country) a = a.filter((x) => x.countries.includes(country));
    if (region) { const m = await meta(); const codes = new Set((m?.countries || []).filter((c) => (c.regions || []).includes(region)).map((c) => c.code)); a = a.filter((x) => codes.has(x.primary_country)); }
    if (hours) { const t = Date.now() / 1000 - hours * 3600; a = a.filter((x) => x.published_at > t); }
    if (p.get("image") === "true") a = a.filter((x) => x.image);
    if (q) { const qt = tokens(q); a = a.filter((x) => { const tt = tokens(x.title + " " + x.summary); return [...qt].some((w) => tt.has(w)); }); }
    if (p.get("full") === "true") a = [];
    if (p.get("order") === "story") a = [...a].sort((x, y) => hot(y.cluster_size, y.published_at) - hot(x.cluster_size, x.published_at));
    const seen = new Set(); a = a.filter((x) => { if (!x.cluster_id) return true; if (seen.has(x.cluster_id)) return false; seen.add(x.cluster_id); return true; });
    const off = +p.get("offset") || 0, lim = Math.min(+p.get("limit") || 24, 100);
    return a.slice(off, off + lim);
  }

  async function searchCards(q, kind = "article", n = 30) {
    const qt = [...tokens(q)];
    if (!qt.length) return [];
    const now = Date.now() / 1000;
    const df = {}; const all = (await cards()).filter((x) => x.kind === kind && (kind !== "article" || !x.is_video));
    const prep = all.map((x) => { const tt = tokens(x.title), ts = tokens(x.summary); qt.forEach((w) => { if (tt.has(w) || ts.has(w)) df[w] = (df[w] || 0) + 1; }); return [x, tt, ts]; });
    const out = [];
    for (const [x, tt, ts] of prep) {
      let s = 0, hit = 0;
      for (const w of qt) { if (tt.has(w) || ts.has(w)) { hit++; s += (1 + Math.log((all.length + 1) / (1 + (df[w] || 0)))) * (tt.has(w) ? 2 : 0.8); } }
      if (!hit) continue;
      out.push([s + Math.log1p(x.cluster_size || 1) + 2 / (1 + (now - x.published_at) / 86400), x, hit]);
    }
    out.sort((a, b) => b[0] - a[0]);
    return out.slice(0, n).map((r) => r[1]);
  }

  // ------------------------------------------------------------ built-in quick answers (no AI service needed)
  const SENT = /(?<!\bU\.S\.)(?<!\bU\.K\.)(?<!\bDec\.)(?<!\bJan\.)(?<!\bFeb\.)(?<!\bMar\.)(?<!\bApr\.)(?<!\bAug\.)(?<!\bSep\.)(?<!\bOct\.)(?<!\bNov\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(?<=[.!?])\s+(?=[A-Z0-9"'“])/;
  const clean = (t) => String(t || "").trim().replace(/^[A-Z][A-Za-z .,'-]{2,30}\s*\((?:AP|Reuters|AFP|CNN)\)\s*[—–-]\s*/, "").replace(/([a-z0-9][.!?])([A-Z])/g, "$1 $2");
  const endp = (x) => (/[.!?"”']$/.test(x) ? x : x + ".");
  const sentences = (r, n = 4) => { const s = clean(r.summary).split(SENT).map((x) => x.trim()).filter((x) => x.length > 35 && !/(\[…\]|…$|\.\.\.$|read more|subscribe|click here)/i.test(x)).slice(0, n); return (s.length ? s : [r.title.trim()]).map(endp); };
  const jac = (a, b) => { let i = 0; a.forEach((x) => b.has(x) && i++); return i / Math.max(1, a.size + b.size - i); };
  function answer(mode, question, rows) {
    rows = rows.slice(0, 8);
    if (!rows.length) return "I couldn't find recent reporting in WORLDVIEW that matches this. Try different words, a country name, or a broader topic.";
    const qt = tokens(question), generic = /\b(today|news|latest|happening|headlines)\b/i.test(question);
    const pool = []; rows.forEach((r, i) => sentences(r).forEach((sn, j) => pool.push({ i, j, sn, tk: tokens(sn) })));
    const df = {}; qt.forEach((w) => (df[w] = pool.filter((p) => p.tk.has(w)).length));
    const need = qt.size >= 3 ? 2 : 1; let cands = [];
    for (const p of pool) { const common = [...qt].filter((w) => p.tk.has(w)); const hit = common.reduce((s, w) => s + 1 + Math.log((pool.length + 1) / (1 + df[w])), 0);
      if (qt.size && common.length < need && !(generic && p.j === 0 && p.i < 4)) continue; cands.push({ ...p, sc: hit * 2 + 1 / (1 + p.i * 0.35) + (p.j === 0 ? 0.4 : 0) }); }
    if (!cands.length && need === 2) for (const p of pool) { const hit = [...qt].filter((w) => p.tk.has(w)).length; if (hit) cands.push({ ...p, sc: hit * 2 + 1 / (1 + p.i * 0.35) }); }
    if (!cands.length) return "I couldn't find reporting in WORLDVIEW that directly answers this. Try different words, a country name, or a broader topic.";
    cands.sort((a, b) => b.sc - a.sc); const chosen = [];
    for (const c of cands) { if (chosen.some((x) => jac(c.tk, x.tk) > 0.55)) continue; chosen.push(c); if (chosen.length >= (mode === "junior" ? 2 : 5)) break; }
    chosen.sort((a, b) => a.i - b.i || a.j - b.j);
    if (mode === "junior") return "Here is what I found: " + chosen.map((c) => c.sn).join(" ");
    const body = chosen.map((c) => `${c.sn} [${c.i + 1}]`);
    const head = mode === "factcheck" ? "**I can't judge whether a claim is true by myself.** Here is what the reporting in WORLDVIEW says about it, so you can compare:" : mode === "research" ? "**Here is what publishers are reporting on this**, assembled from the most relevant stories:" : "**Here is what publishers are reporting on this:**";
    const pubs = [...new Set(chosen.map((c) => rows[c.i].source))];
    return `${head}\n\n${body.slice(0, 2).join(" ")}${body.length > 2 ? "\n\n" + body.slice(2).join(" ") : ""}\n\n*Built from ${pubs.length} publisher${pubs.length === 1 ? "" : "s"}' own summaries (${pubs.slice(0, 4).join(", ")}${pubs.length > 4 ? "…" : ""}). Open the numbered sources for the full reports.*`;
  }
  function sse(events) {
    const enc = new TextEncoder();
    const stream = new ReadableStream({ async start(c) { for (const [ev, data] of events) { c.enqueue(enc.encode(`event: ${ev}\ndata: ${JSON.stringify(data)}\n\n`)); if (ev === "delta") await new Promise((r) => setTimeout(r, 12)); } c.close(); } });
    return new Response(stream, { status: 200, headers: { "Content-Type": "text/event-stream" } });
  }
  const QUICK = { summarise: 1, simple: 1, compare: 1 };
  async function ai(mode, body, articleId) {
    const s = st(); const q = (body.message || "").trim();
    if (!q) return fail(400, "Message is required");
    let rows;
    if (articleId) { const all = await cards(); const base = all.find((x) => x.id === articleId); rows = base ? [base, ...all.filter((x) => x.cluster_id && x.cluster_id === base.cluster_id && x.id !== base.id)].slice(0, 8) : []; if (body.action && !QUICK[body.action] || !body.action) rows = rows.concat((await searchCards(base ? base.title : q, "article", 6)).filter((x) => !rows.includes(x))).slice(0, 8); }
    else rows = await searchCards(q, "article", mode === "research" ? 12 : 8);
    if (mode === "junior") rows = rows.filter((x) => !x.grim).slice(0, 3);
    let text;
    if (articleId && body.action) {
      const pts = rows.slice(0, 6).map((r, i) => `${sentences(r, 1)[0]} [${i + 1}]`);
      if (body.action === "summarise") text = "**Key points from the reporting:**\n\n" + pts.map((p) => "- " + p).join("\n");
      else if (body.action === "simple") text = "**In plain terms:** " + pts.join(" ");
      else if (body.action === "compare") { const by = new Map(); rows.forEach((r, i) => !by.has(r.source) && by.set(r.source, [i, r])); text = by.size < 2 ? "Only one publisher's report is available for this story so far, so there is nothing to compare yet." : "**How each publisher reports it:**\n\n" + [...by].slice(0, 6).map(([src, [i, r]]) => `**${src}** [${i + 1}]: ${sentences(r, 2).join(" ")}`).join("\n\n"); }
      else text = "This question needs a connected AI model, and this free edition has none. Here is what the reporting itself says:\n\n" + rows.slice(0, 3).map((r, i) => `${sentences(r, 2).join(" ")} [${i + 1}]`).join("\n\n");
    } else text = answer(mode, q, rows);
    const srcs = rows.map((r, i) => ({ n: i + 1, id: r.id, title: r.title, source: r.source, url: r.url, published_at: r.published_at, image: r.image || null }));
    let cid = body.conversation_id;
    if (mode !== "junior") {
      let c = s.convs.find((x) => x.id === cid);
      if (!c) { c = { id: s.nid++, title: q.slice(0, 60), mode, topic: body.topic || null, created_at: Math.floor(Date.now() / 1000), updated_at: 0, messages: [] }; s.convs.unshift(c); cid = c.id; }
      c.updated_at = Math.floor(Date.now() / 1000);
      c.messages.push({ id: s.nid++, role: "user", content: q, sources: [] }, { id: s.nid++, role: "assistant", content: text, sources: srcs }); save();
    }
    const ev = [["sources", srcs]]; for (let k = 0; k < text.length; k += 40) ev.push(["delta", { text: text.slice(k, k + 40) }]);
    if (cid) ev.push(["conversation", { id: cid }]);
    ev.push(["done", { model: "WORLDVIEW quick answers", fallback: true }]);
    return sse(ev);
  }

  // ------------------------------------------------------------ handlers
  async function handle(url, opts) {
    const u = new URL(url, location.origin); const path = u.pathname; const method = (opts.method || "GET").toUpperCase();
    let body = {}; try { body = opts.body ? JSON.parse(opts.body) : {}; } catch {}
    const s = st(); let m;
    if (path === "/api/me" && method === "GET") return jr({ id: "local", display_name: s.display_name || null, prefs: s.prefs, follows: s.follows, bookmarks: s.bookmarks.map((b) => b.id), unseen_notifications: 0 });
    if (path === "/api/me" && method === "PUT") { if (body.prefs) s.prefs = body.prefs; if ("display_name" in body) s.display_name = body.display_name; save(); return jr({ ok: true }); }
    if (path === "/api/me" && method === "DELETE") { localStorage.removeItem(KEY); S = null; return jr({ ok: true }); }
    if (path === "/api/follow") { const { kind, value, on = true } = body; s.follows = s.follows.filter((f) => !(f.kind === kind && f.value === value)); if (on) s.follows.push({ kind, value }); save(); return jr({ ok: true }); }
    if ((m = path.match(/^\/api\/bookmark\/(\d+)$/))) { const id = +m[1]; s.bookmarks = s.bookmarks.filter((b) => b.id !== id); if (body.on !== false) { const c = (await cards()).find((x) => x.id === id) || (await file("article_" + id))?.article; s.bookmarks.unshift({ id, at: Date.now(), card: c || null, offline: !!body.offline }); } save(); return jr({ ok: true }); }
    if (path === "/api/bookmarks") return jr(s.bookmarks.map((b) => b.card).filter(Boolean));
    if (path === "/api/history" && method === "GET") return jr(s.reads.slice(0, 40).map((r) => r.card).filter(Boolean));
    if (path === "/api/history" && method === "DELETE") { s.reads = []; save(); return jr({ ok: true }); }
    if ((m = path.match(/^\/api\/react\/(\d+)$/))) { const id = m[1]; if (body.emoji == null) delete s.react[id]; else s.react[id] = body.emoji; save(); return jr({ counts: s.react[id] ? { [s.react[id]]: 1 } : {} }); }
    if (path === "/api/notifications") return jr({ items: [], breaking: [] });
    if (path === "/api/export") return jr({ user: { id: "local", prefs: s.prefs }, follows: s.follows, bookmarks: s.bookmarks.map((b) => ({ article_id: b.id })), conversations: s.convs });
    if (path === "/api/conversations" && method === "GET") return jr(s.convs.filter((c) => c.mode !== "junior").map(({ messages, ...c }) => c));
    if ((m = path.match(/^\/api\/conversations\/(\d+)$/))) {
      const id = +m[1]; const c = s.convs.find((x) => x.id === id);
      if (method === "DELETE") { s.convs = s.convs.filter((x) => x.id !== id); save(); return jr({ ok: true }); }
      if (method === "PATCH") { if (c) { if (body.title) c.title = body.title; if (body.topic !== undefined) c.topic = body.topic; save(); } return jr({ ok: true }); }
      if (!c) return fail(404, "Not found"); const { messages, ...conv } = c; return jr({ conversation: conv, messages });
    }
    if (path === "/api/ai/chat") return ai(["research", "factcheck"].includes(body.mode) ? body.mode : "chat", body);
    if ((m = path.match(/^\/api\/ai\/article\/(\d+)$/))) { const Q = { summarise: "Summarise this article", simple: "Explain this story simply", compare: "Compare publishers" }; return ai("article", { ...body, message: body.message || Q[body.action] || body.action || "" }, +m[1]); }
    if (path === "/api/ai/junior") return ai("junior", body);
    if (path.endsWith("/explainer")) return fail(503, "AI is not configured");
    if (path === "/api/refresh") return fail(403, "Not available");
    // Junior (kept on this device; there is no server to store profiles)
    if (path === "/api/junior/status") return jr({ parent_setup: !!s.jr.consent, consent_at: s.jr.consent, profiles: s.jr.profiles });
    if (path === "/api/junior/parent") { s.jr.consent = Math.floor(Date.now() / 1000); save(); return jr({ ok: true }); }
    if (path === "/api/junior/verify") return jr({ ok: !!s.jr.consent });
    if (path === "/api/junior/profiles" && method === "POST") {
      const id = s.nid++; s.jr.profiles.push({ id, nickname: (body.nickname || "").slice(0, 20), avatar: body.avatar || "🦊", age_band: body.age_band || "9-11", progress: {},
        settings: { daily_minutes: +body.daily_minutes || 30, ai_helper: body.ai_helper !== false, track_progress: !!body.track_progress, bedtime_from: body.bedtime_from || "20:00", bedtime_to: body.bedtime_to || "07:00" } }); save(); return jr({ id });
    }
    if ((m = path.match(/^\/api\/junior\/profiles\/(\d+)$/))) {
      const id = +m[1];
      if (method === "DELETE") { s.jr.profiles = s.jr.profiles.filter((p) => p.id !== id); save(); return jr({ ok: true }); }
      const p = s.jr.profiles.find((x) => x.id === id); if (!p) return fail(404, "Profile not found");
      if (body.age_band) p.age_band = body.age_band;
      for (const k of ["daily_minutes", "ai_helper", "track_progress", "bedtime_from", "bedtime_to"]) if (k in body) p.settings[k] = body[k]; save(); return jr({ ok: true });
    }
    if ((m = path.match(/^\/api\/junior\/progress\/(\d+)$/))) {
      const p = s.jr.profiles.find((x) => x.id === +m[1]); if (!p || !p.settings.track_progress) return jr({ ok: false });
      for (const k of ["stories_read", "quizzes_done", "quiz_correct", "cards_seen"]) p.progress[k] = (p.progress[k] || 0) + (+body[k] || 0); save(); return jr({ ok: true });
    }
    // ---- read-only data
    if (method === "GET") {
      const key = staticKey(url); let d = path === "/api/articles" || path === "/api/search" ? null : await file(key);
      if (d) {
        if (path === "/api/meta") d = { ...d, ai_available: false, model: null, now: Math.floor(Date.now() / 1000) };
        if (m = path.match(/^\/api\/article\/(\d+)$/)) { const id = +m[1]; const a = d.article; if (a) { s.reads = s.reads.filter((r) => r.card?.id !== id); s.reads.unshift({ at: Date.now(), card: a }); s.reads = s.reads.slice(0, 60); save(); } d = { ...d, bookmarked: s.bookmarks.some((b) => b.id === id), reactions: { counts: s.react[id] ? { [s.react[id]]: 1 } : {}, mine: s.react[id] || null } }; }
        return jr(d);
      }
      if (path === "/api/articles") return jr(await listArticles(u.searchParams));
      if (path === "/api/search") { const q = u.searchParams.get("q") || ""; return jr({ articles: await searchCards(q, "article", 30), videos: await searchCards(q, "video", 6) }); }
      if ((m = path.match(/^\/api\/article\/(\d+)$/))) {
        const all = await cards(); const a = all.find((x) => x.id === +m[1]); if (!a) return fail(404, "This story is no longer in the latest edition.");
        const same = a.cluster_id ? all.filter((x) => x.cluster_id === a.cluster_id && x.id !== a.id).slice(0, 8) : [];
        return jr({ reactions: { counts: {}, mine: s.react[a.id] || null }, article: { ...a, has_full: false, full_text: null }, same_story: same, related: (await searchCards(a.title, "article", 7)).filter((x) => x.id !== a.id).slice(0, 6), videos: [], bookmarked: s.bookmarks.some((b) => b.id === a.id), what_to_know: [], reading_minutes: 1, gallery: [] });
      }
      if ((m = path.match(/^\/api\/article\/(\d+)\/story$/))) {
        const all = await cards(); const a = all.find((x) => x.id === +m[1]); if (!a) return fail(404, "Not found");
        const grp = [a, ...(a.cluster_id ? all.filter((x) => x.cluster_id === a.cluster_id && x.id !== a.id) : [])].slice(0, 12);
        const coverage = grp.map((x, i) => ({ n: i + 1, id: x.id, source: x.source, title: x.title, summary: x.summary, url: x.url, published_at: x.published_at, is_base: x.id === a.id }));
        return jr({ coverage, timeline: [...coverage].sort((x, y) => x.published_at - y.published_at), publishers: new Set(coverage.map((c) => c.source)).size, brief: null, base_full: false, ai_available: false, explainer: null });
      }
      if ((m = path.match(/^\/api\/junior\/story\/(\d+)$/))) {
        const a = (await cards()).find((x) => x.id === +m[1]); if (!a) return fail(404, "Story not found");
        return jr({ id: a.id, image: a.image, source: a.source, url: a.url, published_at: a.published_at, image_credit: a.source, simplified: false, fun_fact: null, headline: a.title, story: a.summary ? [a.summary] : [], why_it_matters: null, words: [], quiz: [] });
      }
      return fail(404, "Not available in the free edition");
    }
    return fail(405, "Not available in the free edition");
  }

  window.fetch = function (input, opts = {}) {
    const url = typeof input === "string" ? input : input.url;
    if (/^\/api\//.test(url) || /^https?:\/\/[^/]+\/api\//.test(url) && new URL(url).origin === location.origin) return handle(url, opts).catch((e) => fail(500, String(e)));
    return realFetch(input, opts);
  };

  // ------------------------------------------------------------ live top-up (optional): the visitor's own browser checks fast feeds
  // through the free forwarder every minute and refreshes the breaking ticker. Off until config.json has a "proxy" address.
  (async () => {
    let cfg; try { cfg = await (await realFetch(B + "/config.json")).json(); } catch { return; }
    if (!cfg?.proxy) return;
    const feeds = await (await realFetch(B + "/fast.json")).json().catch(() => []);
    let rot = 0;
    async function tick() {
      if (document.hidden || !window.WV_renderTicker) return;
      const batch = feeds.slice(rot, rot + 8); rot = (rot + 8) % Math.max(feeds.length, 1);
      const got = [];
      await Promise.all(batch.map(async (f) => {
        try {
          const xml = new DOMParser().parseFromString(await (await realFetch(`${cfg.proxy}?u=${encodeURIComponent(f.url)}`)).text(), "text/xml");
          for (const it of [...xml.querySelectorAll("item, entry")].slice(0, 4)) {
            const title = it.querySelector("title")?.textContent?.trim(); const link = it.querySelector("link")?.textContent?.trim() || it.querySelector("link")?.getAttribute("href");
            const d = it.querySelector("pubDate, published, updated")?.textContent; const ts = d ? Math.floor(new Date(d).getTime() / 1000) : 0;
            if (title && link && ts && Date.now() / 1000 - ts < 3 * 3600) got.push({ title, url: link, published_at: ts, source: f.source });
          }
        } catch {}
      }));
      if (!got.length) return;
      const base = (await realFetch(B + "/data/home.json", { cache: "no-cache" }).then((r) => r.json()).catch(() => ({}))).ticker || [];
      const merged = [...got, ...base].sort((a, b) => b.published_at - a.published_at);
      const seen = new Set(); window.WV_renderTicker(merged.filter((x) => { const k = (x.title || "").slice(0, 40).toLowerCase(); if (seen.has(k)) return false; seen.add(k); return true; }).slice(0, 14));
    }
    setInterval(tick, 60000); setTimeout(tick, 4000);
  })();
})();
