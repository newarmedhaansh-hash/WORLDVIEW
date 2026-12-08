import { $, $$, esc, api, state, I, md, toast, timeAgo, setTitle, openModal, closeModal } from "./core.js";

// ---------------------------------------------------------------- streaming chat component
export function createChat(root, { endpoint, mode = "chat", intro = "", onConversation, disclaimer = true, junior = false }) {
  const scroll = $(".ai-scroll", root);
  let convId = null, busy = false, ctl = null;
  const sendBtn = $(".send", root), ta = $("textarea", root);

  const bottom = () => { scroll.scrollTop = scroll.scrollHeight; };
  const addUser = (t) => { scroll.insertAdjacentHTML("beforeend", `<div class="msg user"><div class="bubble">${esc(t)}</div></div>`); };
  function renderSources(box, sources) {
    if (!sources?.length) return "";
    return `<div class="sources" aria-label="Sources">${sources.map((s) => `<a class="src" data-n="${s.n}" href="#/article/${s.id}"><b>${s.n}</b><span>${esc(s.title)}<small>${esc(s.source)} · ${timeAgo(s.published_at)}</small></span></a>`).join("")}</div>`;
  }
  function wireCites(box) {
    $$(".cite", box).forEach((c) => {
      const go = () => { const t = $(`.src[data-n="${c.dataset.n}"]`, box); if (t) { t.scrollIntoView({ block: "nearest", behavior: "smooth" }); t.classList.add("flash"); setTimeout(() => t.classList.remove("flash"), 1400); } };
      c.onclick = go; c.onkeydown = (e) => { if (e.key === "Enter") go(); };
    });
  }
  function aiBubble() {
    scroll.insertAdjacentHTML("beforeend", `<div class="msg ai"><div class="who">${junior ? "🦉 HELPER" : I.spark.replace("<svg", '<svg style="width:14px;height:14px"') + " WORLDVIEW AI"}</div><div class="prose"><span class="typing" aria-label="Thinking"><i></i><i></i><i></i></span></div><div class="src-wrap"></div></div>`);
    const box = scroll.lastElementChild; bottom(); return box;
  }
  async function send(text, extra = {}) {
    if (busy || !text.trim()) return;
    busy = true; sendBtn.disabled = true;
    $(".ai-intro", scroll)?.remove();
    addUser(extra.display || text);
    const box = aiBubble(); const prose = $(".prose", box);
    let acc = "", sources = [], errored = false, fallback = false, errMsg = "";
    ctl = new AbortController();
    try {
      const { url, body } = endpoint(text, { ...extra, conversation_id: convId });
      const r = await fetch(url, { method: "POST", signal: ctl.signal, headers: { "Content-Type": "application/json", "X-User-Id": state.uid }, body: JSON.stringify(body) });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
      const reader = r.body.getReader(); const dec = new TextDecoder(); let buf = "";
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let i;
        while ((i = buf.indexOf("\n\n")) >= 0) {
          const chunk = buf.slice(0, i); buf = buf.slice(i + 2);
          const ev = /event: (\w+)/.exec(chunk)?.[1]; const data = JSON.parse(chunk.split("data: ").slice(1).join("data: ") || "null");
          if (ev === "sources") { sources = data; $(".src-wrap", box).innerHTML = ""; }
          else if (ev === "delta") { acc += data.text; prose.innerHTML = md(acc, sources.length); bottom(); }
          else if (ev === "conversation") { convId = data.id; onConversation?.(convId); }
          else if (ev === "error") { errored = true; errMsg = data.message; }
          else if (ev === "done") { fallback = !!data.fallback; }
        }
      }
      prose.innerHTML = (acc ? md(acc, sources.length) : errored ? "" : "<p>No answer was returned.</p>") + (errMsg ? `<p style="color:var(--red)">${esc(errMsg)}</p>` : "");
      $(".src-wrap", box).innerHTML = renderSources(box, sources);
      if (disclaimer && !errored) $(".src-wrap", box).insertAdjacentHTML("beforeend", `<div class="disclaimer">${(typeof mode === "function" ? mode() : mode) === "factcheck" ? "<strong>AI-generated assessment, not an official fact-check.</strong> " : ""}${fallback ? "Quick-answer mode: this restates what publishers reported and is not an AI analysis. " : "AI can make mistakes. "}Based on headlines and summaries WORLDVIEW has indexed; open the sources to read the original reporting.</div>`);
      wireCites(box);
    } catch (e) {
      if (e.name !== "AbortError") prose.innerHTML = `<p style="color:var(--red)">${esc(e.message || "Something went wrong.")}</p>`;
    } finally { busy = false; sendBtn.disabled = false; bottom(); }
  }
  $("form", root).addEventListener("submit", (e) => { e.preventDefault(); const t = ta.value.trim(); if (!t) return; ta.value = ""; ta.style.height = ""; send(t); });
  ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("form", root).requestSubmit(); } });
  ta.addEventListener("input", () => { ta.style.height = "auto"; ta.style.height = Math.min(140, ta.scrollHeight) + "px"; });
  return {
    send,
    reset() { ctl?.abort(); convId = null; scroll.innerHTML = intro; busy = false; sendBtn.disabled = false; },
    load(conv, messages) {
      convId = conv.id; scroll.innerHTML = "";
      for (const m of messages) {
        if (m.role === "user") addUser(m.content);
        else { scroll.insertAdjacentHTML("beforeend", `<div class="msg ai"><div class="who">${I.spark.replace("<svg", '<svg style="width:14px;height:14px"') + " WORLDVIEW AI"}</div><div class="prose">${md(m.content, m.sources.length)}</div><div class="src-wrap">${renderSources(null, m.sources)}</div></div>`); wireCites(scroll.lastElementChild); }
      }
      bottom();
    },
    get id() { return convId; },
  };
}
const inputBar = (ph) => `<div class="ai-input"><form><textarea rows="1" placeholder="${esc(ph)}" aria-label="Message"></textarea><button class="send" type="submit" aria-label="Send">${I.send}</button></form></div>`;
const offlineBanner = () => {
  const od = localStorage.getItem("wv_ondevice") === "1" && !!navigator.gpu;
  if (od) return `<div class="banner"><strong>On-device AI is on.</strong> Answers are written by a small AI model running privately in your browser, from the numbered reporting. It can make mistakes. <button class="btn sm" data-ondevice="off" style="margin-left:6px">Turn off</button></div>`;
  if (state.meta.ai_available) return "";
  return `<div class="banner warn"><strong>Quick-answer mode.</strong> Answers are assembled directly from publishers' own summaries, with numbered sources. They only restate what was reported.${navigator.gpu ? ` <button class="btn sm primary" data-ondevice="on" style="margin-left:6px">Turn on free on-device AI</button><small style="display:block;margin-top:4px">Runs privately in your browser. One-time download of several hundred MB; needs a recent desktop browser. Nothing is sent to any AI company.</small>` : ""}</div>`;
};

// ---------------------------------------------------------------- drawer (article-aware)
let drawerChat = null, drawerCtx = null;
export function initDrawer() {
  document.body.insertAdjacentHTML("beforeend", `<aside class="drawer" id="drawer" aria-label="WORLDVIEW AI" aria-hidden="true">
    <header><h3 id="dr-title">WORLDVIEW AI</h3><div><a class="btn sm ghost" href="#/ai" id="dr-full">Full view</a><button class="icon-btn" id="dr-close" aria-label="Close">${I.x}</button></div></header>
    <div class="ai-scroll"></div>${inputBar("Ask a follow-up…")}</aside>`);
  $("#dr-close").addEventListener("click", closeDrawer); $("#scrim").addEventListener("click", closeDrawer);
  $("#dr-full").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });
  drawerChat = createChat($("#drawer"), {
    endpoint: (text, extra) => drawerCtx?.article
      ? { url: `/api/ai/article/${drawerCtx.article.id}`, body: { action: extra.action, message: extra.action ? undefined : text, conversation_id: extra.conversation_id } }
      : { url: "/api/ai/chat", body: { message: text, conversation_id: extra.conversation_id, mode: "chat" } },
  });
}
export function closeDrawer() { $("#drawer").classList.remove("open"); $("#scrim").classList.remove("on"); $("#drawer").setAttribute("aria-hidden", "true"); }
export function openDrawer({ article, action, prefill, send } = {}) {
  const d = $("#drawer");
  const newCtx = article ? article.id : null;
  if ((drawerCtx?.article?.id ?? null) !== newCtx || !$(".msg", d)) {
    drawerCtx = { article };
    const quick = [["summarise", "Summarise"], ["simple", "Explain simply"], ["background", "Background"], ["people", "Who's involved"], ["consequences", "Consequences"], ["unanswered", "Open questions"], ["compare", "Compare reporting"], ["misleading", "Headline check"]];
    drawerChat.reset();
    $(".ai-scroll", d).innerHTML = `<div class="ai-intro" style="margin-top:2vh;text-align:left">${offlineBanner()}${article ? `<div class="kicker">About this article</div><h3 style="margin:6px 0 4px;font-size:1.1rem">${esc(article.title)}</h3><p class="muted" style="font-size:.85rem">${esc(article.source)}</p><div class="chips" style="margin-top:14px">${quick.map(([k, l]) => `<button class="chip" data-q="${k}">${l}</button>`).join("")}</div><p class="muted" style="font-size:.78rem;margin-top:14px">Or type your own question below.</p>` : `<h3 style="font-size:1.2rem">Ask anything about the news</h3><p class="muted" style="font-size:.88rem;margin-top:6px">Answers draw on the reporting WORLDVIEW has indexed and cite their sources.</p>`}</div>`;
    $$("[data-q]", d).forEach((b) => b.addEventListener("click", () => drawerChat.send(b.textContent, { action: b.dataset.q, display: b.textContent })));
    $("#dr-title").textContent = article ? "Ask about this article" : "WORLDVIEW AI";
  }
  d.classList.add("open"); $("#scrim").classList.add("on"); d.setAttribute("aria-hidden", "false");
  if (action) drawerChat.send(action, { action, display: $(`[data-q="${action}"]`, d)?.textContent || action });
  else if (prefill && send) drawerChat.send(prefill);
  else $("textarea", d).focus();
}

// ---------------------------------------------------------------- full page
const SUGGEST = {
  chat: ["What happened in the world today?", "Explain the latest developments in the Middle East", "Why are oil prices moving?", "What is happening between India and China?", "Explain the biggest political story in simple language", "What are the economic consequences of this week's top story?"],
  research: ["Analyse the economic relationship between India and the United States", "How is the AI industry being regulated around the world?", "What are the main drivers of the current energy-market volatility?", "Compare how major economies are responding to inflation"],
  factcheck: ["Paste a headline, statement or claim to check it against the reporting WORLDVIEW has indexed."],
};
const MODES = { chat: ["Ask", "Quick answers with sources"], research: ["Research", "Detailed structured briefing"], factcheck: ["Fact-check", "Test a claim against reporting"] };

export async function aiPage(el, convId) {
  setTitle("WORLDVIEW AI");
  let mode = "chat";
  el.innerHTML = `<div class="wrap" style="padding:0"><div class="ai-shell">
    <aside class="ai-side"><button class="btn primary" id="new-chat" style="width:100%;justify-content:center">${I.plus} New conversation</button><div id="conv-list"></div></aside>
    <section class="ai-main" id="ai-main"><div class="ai-modes" role="tablist">${Object.entries(MODES).map(([k, [l, t]]) => `<button class="mode ${k === mode ? "on" : ""}" role="tab" data-mode="${k}" title="${esc(t)}">${l}</button>`).join("")}</div>
      <div class="ai-scroll"></div>${inputBar("Ask about any story, country or topic…")}</section></div></div>`;
  const main = $("#ai-main");
  const intro = () => `<div class="ai-intro">${offlineBanner()}<h2>${mode === "chat" ? "What would you like to understand?" : mode === "research" ? "Research mode" : "Fact-check a claim"}</h2><p>${mode === "chat" ? "Ask about today's news, a country, a decision or its consequences. Answers cite the reporting they're based on." : mode === "research" ? "Ask a bigger question and get an organised briefing: background, key developments, perspectives, implications and what the reporting doesn't tell us." : "Submit a statement or headline. WORLDVIEW AI looks for supporting and contradicting reporting and separates established facts from disputed or unverifiable claims. It is an AI assessment, not an official fact-check."}</p>
    <div class="suggest">${SUGGEST[mode].map((s) => (mode === "factcheck" ? "" : `<button data-s="${esc(s)}">${esc(s)}</button>`)).join("")}</div></div>`;
  const chat = createChat(main, {
    mode: () => mode, intro: intro(),
    endpoint: (text, extra) => ({ url: "/api/ai/chat", body: { message: text, mode, conversation_id: extra.conversation_id } }),
    onConversation: () => loadList(),
  });
  const reset = () => { chat.reset(); $(".ai-scroll", main).innerHTML = intro(); wireSuggest(); };
  const wireSuggest = () => $$("[data-s]", main).forEach((b) => b.addEventListener("click", () => chat.send(b.dataset.s)));
  const ta = $("textarea", main);
  const setMode = (m) => {
    mode = m; $$(".mode", main).forEach((b) => b.classList.toggle("on", b.dataset.mode === m));
    ta.placeholder = m === "factcheck" ? "Paste a headline, statement or claim to check…" : m === "research" ? "Ask a detailed question, e.g. “Analyse the economic relationship between…”" : "Ask about any story, country or topic…";
    if (!chat.id) reset();
  };
  $$(".mode", main).forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
  // mode is captured by closure above through the variable, so endpoint reads the current value.

  async function loadList() {
    const list = await api("/api/conversations");
    const groups = {};
    list.forEach((c) => (groups[c.topic || "Conversations"] ||= []).push(c));
    $("#conv-list").innerHTML = Object.entries(groups).map(([t, cs]) => `<h4>${esc(t)}</h4>${cs.map((c) => `<div class="conv ${chat.id === c.id ? "on" : ""}" data-id="${c.id}"><span class="t" title="${esc(c.title)}">${c.mode === "research" ? "🔎 " : c.mode === "factcheck" ? "✔︎ " : ""}${esc(c.title || "Untitled")}</span><button class="x" data-topic="${c.id}" title="Set topic" aria-label="Set topic">#</button><button class="x" data-del="${c.id}" title="Delete" aria-label="Delete conversation">${I.trash.replace("<svg", '<svg style="width:15px;height:15px"')}</button></div>`).join("")}`).join("") || `<p class="muted" style="font-size:.82rem;padding:14px 6px">Your conversations are saved here so you can return to them.</p>`;
    $$(".conv", $("#conv-list")).forEach((n) => n.addEventListener("click", async (e) => {
      if (e.target.closest("[data-del],[data-topic]")) return;
      const d = await api(`/api/conversations/${n.dataset.id}`); mode = d.conversation.mode === "article" ? "chat" : d.conversation.mode; setMode(mode); chat.load(d.conversation, d.messages); loadList(); history.replaceState(null, "", `#/ai/${n.dataset.id}`);
    }));
    $$("[data-del]", $("#conv-list")).forEach((b) => b.addEventListener("click", async () => { await api(`/api/conversations/${b.dataset.del}`, { method: "DELETE" }); if (chat.id == b.dataset.del) reset(); loadList(); toast("Conversation deleted"); }));
    $$("[data-topic]", $("#conv-list")).forEach((b) => b.addEventListener("click", () => {
      const m = openModal(`<h3>Organise into a topic</h3><div class="field" style="margin-top:14px"><label for="tp">Topic name</label><input id="tp" maxlength="40" placeholder="e.g. Middle East, Markets"></div><button class="btn primary" id="sv">Save</button>`);
      $("#sv", m).onclick = async () => { await api(`/api/conversations/${b.dataset.topic}`, { method: "PATCH", body: { topic: $("#tp", m).value } }); closeModal(); loadList(); };
    }));
  }
  $("#new-chat").addEventListener("click", () => { reset(); history.replaceState(null, "", "#/ai"); loadList(); });
  reset(); await loadList();
  if (convId) { const d = await api(`/api/conversations/${convId}`); mode = d.conversation.mode === "article" ? "chat" : d.conversation.mode; setMode(mode); chat.load(d.conversation, d.messages); loadList(); }
}
