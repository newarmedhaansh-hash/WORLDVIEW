// Optional on-device AI: a small open model (via WebLLM + WebGPU) that runs inside the visitor's own browser.
// Free, private, no key and no server cost. The visitor opts in (one-time download), and if anything fails the site
// falls back to the built-in quick answers. Only /api/ai/* chat requests are intercepted.
const FLAG = "wv_ondevice";
const MODEL_PATTERN = /Llama-3\.2-1B-Instruct-q4f16_1/;
const QUICK = {
  summarise: "Summarise this article in 4 to 6 bullet points, then give a one-sentence bottom line.",
  simple: "Explain this story in simple language for someone with no background, in 3 short paragraphs. Define any jargon.",
  background: "Explain the background: what led to this? Cover key earlier events and context a reader needs.",
  people: "Identify the key people, organisations and countries involved, and what role each plays.",
  consequences: "Explain the likely consequences and who is affected. Distinguish what reporting says has happened from what might follow.",
  unanswered: "List the important unanswered questions about this story and what would help resolve each.",
  compare: "Compare how the different publishers in the numbered reporting cover this story. Attribute each point to its publisher.",
  misleading: "Assess whether the headline fairly reflects the summary and other reporting. Say if there is not enough information.",
};
let enginePromise = null, pill = null;

export const supported = () => !!navigator.gpu;
export const enabled = () => supported() && localStorage.getItem(FLAG) === "1";

function say(text, done) {
  if (!pill) { pill = document.createElement("div"); pill.style.cssText = "position:fixed;left:50%;bottom:78px;transform:translateX(-50%);background:#0b1f3a;color:#fff;padding:9px 16px;border-radius:999px;font:600 .82rem system-ui;z-index:9999;box-shadow:0 8px 24px rgba(0,0,0,.3)"; document.body.appendChild(pill); }
  pill.textContent = text; pill.hidden = false;
  if (done) setTimeout(() => (pill.hidden = true), 2500);
}

function engine() {
  return (enginePromise ||= (async () => {
    const webllm = await import("https://esm.run/@mlc-ai/web-llm");
    const rec = webllm.prebuiltAppConfig.model_list.find((m) => MODEL_PATTERN.test(m.model_id));
    if (!rec) throw new Error("model unavailable");
    const e = await webllm.CreateMLCEngine(rec.model_id, { initProgressCallback: (p) => say(`Downloading on-device AI… ${Math.round((p.progress || 0) * 100)}%  (one time only)`) });
    say("On-device AI ready", true);
    return e;
  })().catch((err) => { enginePromise = null; throw err; }));
}

const fmt = (ts) => new Date(ts * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short" });
const ctxBlock = (rows) => rows.map((r, i) => `[${i + 1}] ${r.title} (${r.source}, ${fmt(r.published_at)})${r.summary ? ": " + r.summary.slice(0, 300) : ""}`).join("\n");

async function gather(realFetch, mode, body, articleId) {
  const get = async (u) => { const r = await realFetch(u); return r.ok ? r.json() : null; };
  if (articleId) {
    const d = await get(`/api/article/${articleId}`); if (!d) return [];
    const rows = [d.article, ...(d.same_story || []), ...(d.related || [])];
    const seen = new Set(); return rows.filter((r) => r && !seen.has(r.id) && seen.add(r.id)).slice(0, 8);
  }
  const q = (body.message || "").trim();
  const s = await get(`/api/search?q=${encodeURIComponent(q)}&limit=${mode === "research" ? 12 : 8}`);
  return ((s && s.articles) || []).slice(0, mode === "research" ? 12 : 8);
}

function systemFor(mode, age) {
  if (mode === "junior") return `You are a friendly helper for children aged ${age || "9-11"} on a news site. Use short, simple, kind sentences. Never describe anything frightening in detail. If the numbered REPORTING covers the question, use only it; otherwise answer from general knowledge simply, and say you are not sure if you are not.`;
  const base = "You are WORLDVIEW AI, a careful news assistant. For current events use ONLY the numbered REPORTING provided. Cite claims with their number like [1]. Never cite a number that is not listed. If the reporting does not answer the question, say so plainly. Never invent quotes, numbers, names or dates. Use short clear paragraphs.";
  if (mode === "factcheck") return base + " Assess the user's claim against the reporting: start with one of Supported / Contradicted / Mixed / Cannot be verified, then one or two sentences of why, with citations.";
  return base;
}

const enc = new TextEncoder();
const sse = (stream) => new Response(stream, { status: 200, headers: { "Content-Type": "text/event-stream" } });
const ev = (name, data) => enc.encode(`event: ${name}\ndata: ${JSON.stringify(data)}\n\n`);

export function install() {
  const realFetch = window.fetch.bind(window);
  window.fetch = async function (input, opts = {}) {
    const url = typeof input === "string" ? input : input.url;
    const m = /^\/api\/ai\/(chat|article\/(\d+)|junior)$/.exec(new URL(url, location.origin).pathname);
    if (!m || (opts.method || "GET").toUpperCase() !== "POST" || !enabled()) return realFetch(input, opts);
    let body = {}; try { body = JSON.parse(opts.body || "{}"); } catch {}
    const articleId = m[2] ? +m[2] : null;
    const mode = m[1] === "junior" ? "junior" : articleId ? "article" : ["research", "factcheck"].includes(body.mode) ? body.mode : "chat";
    let eng;
    try { eng = await engine(); } catch { say("On-device AI isn't available here, using quick answers", true); return realFetch(input, opts); }
    const question = body.message || QUICK[body.action] || "";
    if (!question) return realFetch(input, opts);
    let rows = await gather(realFetch, mode, body, articleId);
    if (mode === "junior") rows = rows.filter((r) => !r.grim).slice(0, 3);
    const stream = new ReadableStream({
      async start(c) {
        c.enqueue(ev("sources", rows.map((r, i) => ({ n: i + 1, id: r.id, title: r.title, source: r.source, url: r.url, published_at: r.published_at, image: r.image || null }))));
        try {
          const user = `REPORTING (the only current-events material you may rely on):\n\n${rows.length ? ctxBlock(rows) : "(none found)"}\n\n---\nUser request: ${question}`;
          const it = await eng.chat.completions.create({ messages: [{ role: "system", content: systemFor(mode, body.age_band) }, { role: "user", content: user }], stream: true, temperature: 0.3, max_tokens: 700 });
          for await (const chunk of it) { const t = chunk.choices[0]?.delta?.content; if (t) c.enqueue(ev("delta", { text: t })); }
          c.enqueue(ev("done", { model: "on-device AI" }));
        } catch (e) { c.enqueue(ev("error", { message: "The on-device AI had a problem. Try again, or turn it off." })); c.enqueue(ev("done", { error: true })); }
        c.close();
      },
    });
    return sse(stream);
  };
  // the opt-in button (rendered by ai.js) and its off switch
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-ondevice]"); if (!b) return;
    if (b.dataset.ondevice === "off") { localStorage.removeItem(FLAG); say("On-device AI turned off", true); setTimeout(() => location.reload(), 600); return; }
    localStorage.setItem(FLAG, "1"); b.disabled = true; b.textContent = "Downloading…";
    try { await engine(); say("On-device AI is on. Ask away!", true); setTimeout(() => location.reload(), 900); }
    catch { localStorage.removeItem(FLAG); b.disabled = false; b.textContent = "Couldn't start on this device"; }
  });
}
