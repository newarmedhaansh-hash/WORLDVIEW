import { reactionsBar } from "./fun.js";
import { loadStory } from "./story.js";
import { md, $, $$, esc, api, state, LS, I, card, videoCard, sectionHead, toast, timeAgo, fullDate, setTitle, setPref, refreshMe, media, toggleFollow, isFollowing, labelFor } from "./core.js";

export async function article(el, id) {
  let d, offline = false;
  try { d = await api(`/api/article/${id}`); }
  catch (e) {
    const o = LS.get("wv_offline", {})[id];
    if (!o) throw e;
    d = { article: o.article, same_story: [], related: [], videos: [], what_to_know: o.what_to_know || [], reading_minutes: 1, gallery: [], bookmarked: true }; offline = true;
  }
  const a = d.article;
  setTitle(a.title);
  const catLabel = (s) => state.meta.categories.find((c) => c.slug === s)?.label;
  const speaking = () => speechSynthesis?.speaking;
  const countries = (a.countries || []).slice(0, 3);
  el.innerHTML = `<div class="wrap"><article class="reader" id="reader">
    <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">${a.categories.slice(0, 2).map((c) => `<a class="kicker" href="#/c/${c}">${esc(catLabel(c) || "")}</a>`).join('<span class="muted">·</span>')}${a.cluster_size > 1 ? `<span class="badge-multi">${I.layers}${a.cluster_size} publishers reporting</span>` : ""}${offline ? '<span class="badge-src">Offline copy</span>' : ""}${a.is_video ? '<span class="badge-live" style="background:#2b5fb0">▶ VIDEO REPORT</span>' : ""}</div>
    <h1>${esc(a.title)}</h1>
    ${a.summary ? `<p class="dek">${esc(a.full_text ? a.summary : a.summary.split(/(?<=[.!?])\s/)[0] || "")}</p>` : ""}
    <div class="byline"><span>By <b>${esc(a.author || a.source)}</b>${a.author ? ` · <b>${esc(a.source)}</b>` : ""}</span><span>Published <time datetime="${new Date(a.published_at * 1000).toISOString()}">${esc(fullDate(a.published_at))}</time></span>${a.updated_at ? `<span>Updated ${esc(fullDate(a.updated_at))}</span>` : ""}<span>${d.reading_minutes} min ${a.full_text ? "read" : "summary"}</span></div>

    <div class="read-tools" role="toolbar" aria-label="Reading tools">
      <button id="t-save" class="${d.bookmarked ? "on" : ""}" aria-pressed="${d.bookmarked}">${I.bookmark}<span>${d.bookmarked ? "Saved" : "Save"}</span></button>
      <button id="t-ai">${I.spark}<span>AI</span></button>
      <button id="t-listen">${I.speaker}<span>Listen</span></button>
      <button id="t-smaller" aria-label="Smaller text">A−</button><button id="t-bigger" aria-label="Larger text">A+</button>
      <button id="t-read">${I.book}<span>Reading mode</span></button>
      <button id="t-offline">${I.download}<span>Offline</span></button>
      <button id="t-share">${I.share}<span>Share</span></button>
    </div>

    ${a.image ? `<figure>${media(a, "16x9", { eager: true })}<figcaption>Image: ${esc(a.source)}, as supplied with the original report.</figcaption></figure>` : ""}

    ${d.what_to_know.length ? `<div class="know"><h4>What you need to know</h4><ul>${d.what_to_know.map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div>` : ""}

    <div class="body">${a.full_text ? a.full_text : a.summary ? `<p>${esc(a.summary)}</p>` : "<p>The publisher didn't supply a summary for this story.</p>"}</div>
    ${a.full_text ? `<p class="muted" style="font-size:.8rem;margin:-6px 0 18px">Full article republished under <a style="text-decoration:underline" href="${esc(a.license_url)}" target="_blank" rel="noopener noreferrer">${esc(a.license)}</a>. Written by ${esc(a.author || a.source)} for ${esc(a.source)}, unchanged apart from formatting.</p>` : `<p class="muted" style="font-size:.8rem;margin:-6px 0 18px">${esc(a.source)} doesn't license its full articles for republishing, so this is the publisher's own summary. The complete article is one click away below.</p>`}

    ${offline ? "" : `<section id="story-full" class="story-full"><div class="sec-head"><h2>The full story</h2></div><p class="muted">Gathering everything publishers have reported on this…</p></section>`}

    <div id="reactions" style="margin:6px 0 22px"></div>

    <div class="attrib">
      <div class="kicker">Original reporting</div>
      <p style="margin-top:6px"><strong>${esc(a.source)}</strong> published this story${a.author ? ` (${esc(a.author)})` : ""}. WORLDVIEW shows the headline and the summary the publisher provides. The full article, including any photographs, video and corrections, is at the original source.</p>
      <a class="btn primary" href="${esc(a.url)}" target="_blank" rel="noopener noreferrer">${a.is_video ? "Watch the video at" : a.full_text ? "See the original at" : "Read the full article at"} ${esc(a.source)} ${I.ext}</a>
    </div>

    <div class="story-ai"><h4>${I.spark.replace("<svg", '<svg style="width:16px;height:16px;vertical-align:-2px;margin-right:6px"')}Understand this story with WORLDVIEW AI</h4><p>Answers cite the reporting WORLDVIEW has indexed. They are based on headlines and summaries, not full articles.</p>
      <div class="chips">${[["summarise", "Summarise"], ["simple", "Explain simply"], ["background", "Background"], ["people", "Key people & organisations"], ["consequences", "Consequences"], ["unanswered", "Unanswered questions"], ["compare", "Compare other reporting"], ["misleading", "Is the headline misleading?"]].map(([k, l]) => `<button class="chip" data-act="${k}">${l}</button>`).join("")}<button class="chip" data-act="ask">Ask your own question…</button></div></div>

    ${countries.length ? `<div class="topic-row" style="margin:18px 0"><span class="kicker">Places in this story</span>${countries.map((c) => `<a class="chip" href="#/country/${c}">${esc(labelFor("country", c))}</a>`).join("")}</div>` : ""}

    ${d.same_story.length ? `<section style="margin:36px 0"><div class="sec-head"><h2>How other publishers are covering it</h2></div><div class="mini-list">${d.same_story.map((s) => `<a class="card row" href="#/article/${s.id}">${media(s, "1x1", { credit: false })}<div><span class="kicker">${esc(s.source)}</span><h3>${esc(s.title)}</h3><div class="meta">${timeAgo(s.published_at)}</div></div></a>`).join("")}</div><p class="muted" style="font-size:.78rem;margin-top:8px">Stories are grouped automatically by similarity. Open the AI and choose “Compare other reporting” for a comparison.</p></section>` : ""}

    ${d.videos.length ? `<section style="margin:36px 0"><div class="sec-head"><h2>Related video</h2></div><div class="grid g3">${d.videos.map((v) => videoCard(v)).join("")}</div></section>` : ""}
    ${d.gallery.length > 1 ? `<section style="margin:36px 0"><div class="sec-head"><h2>Related photographs</h2></div><div class="grid g3">${d.gallery.map((g) => `<figure style="margin:0">${media({ image: g, source: a.source, title: "" }, "3x2")}<figcaption>Image: via related reports</figcaption></figure>`).join("")}</div></section>` : ""}
  </article>
  ${d.related.length ? `<section class="section" style="max-width:1000px;margin:0 auto">${sectionHead("Related stories")}<div class="grid g3">${d.related.slice(0, 6).map((r) => card(r, "md")).join("")}</div></section>` : ""}</div>`;

  if (!offline) { reactionsBar(id, d.reactions)($("#reactions", el)); loadStory(el, id); }
  const aiOpen = async (action) => (await import("./ai.js")).openDrawer({ article: a, action });
  $$("[data-act]", el).forEach((b) => b.addEventListener("click", () => aiOpen(b.dataset.act === "ask" ? null : b.dataset.act)));
  $("#t-ai").addEventListener("click", () => aiOpen(null));

  $("#t-save").addEventListener("click", async (e) => {
    const b = e.currentTarget; const on = !b.classList.contains("on");
    await api(`/api/bookmark/${id}`, { method: "POST", body: { on } });
    b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); $("span", b).textContent = on ? "Saved" : "Save"; await refreshMe(); toast(on ? "Saved to your library" : "Removed from saved");
  });
  const resize = (dlt) => { setPref("textSize", Math.min(26, Math.max(14, (state.prefs.textSize || 18) + dlt))); };
  $("#t-bigger").addEventListener("click", () => resize(2)); $("#t-smaller").addEventListener("click", () => resize(-2));
  $("#t-read").addEventListener("click", (e) => { const on = document.body.classList.toggle("reading"); e.currentTarget.classList.toggle("on", on); $("span", e.currentTarget).textContent = on ? "Exit reading mode" : "Reading mode"; });
  $("#t-share").addEventListener("click", async () => {
    const url = a.url; const data = { title: a.title, text: `${a.title} (${a.source})`, url };
    try { if (navigator.share) await navigator.share(data); else { await navigator.clipboard.writeText(url); toast("Link to the original article copied"); } } catch {}
  });
  $("#t-listen").addEventListener("click", (e) => {
    if (!("speechSynthesis" in window)) return toast("Text-to-speech isn't supported in this browser");
    const b = e.currentTarget;
    if (speaking()) { speechSynthesis.cancel(); b.classList.remove("on"); $("span", b).textContent = "Listen"; return; }
    const u = new SpeechSynthesisUtterance(`${a.title}. ${a.summary || ""} Source: ${a.source}.`);
    u.onend = u.onerror = () => { b.classList.remove("on"); $("span", b).textContent = "Listen"; };
    speechSynthesis.speak(u); b.classList.add("on"); $("span", b).textContent = "Stop";
  });
  $("#t-offline").addEventListener("click", () => {
    const o = LS.get("wv_offline", {}); o[id] = { article: a, what_to_know: d.what_to_know, saved_at: Date.now() };
    const keys = Object.keys(o); if (keys.length > 40) delete o[keys.sort((x, y) => o[x].saved_at - o[y].saved_at)[0]];
    LS.set("wv_offline", o); toast("Saved on this device. The headline and summary will open without a connection.");
  });
  return () => { speechSynthesis?.cancel(); document.body.classList.remove("reading"); };
}
