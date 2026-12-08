// "The full story" block on the article page: every publisher's account, a timeline,
// and (when an API key is set) a cited AI explainer built only from those reports.
import { $, $$, esc, api, I, md, timeAgo, fullDate } from "./core.js";

export async function loadStory(el, id) {
  const box = $("#story-full", el);
  if (!box) return;
  let s;
  try { s = await api(`/api/article/${id}/story`); } catch { box.remove(); return; }
  const cov = s.coverage;
  // --- the readable article text: paragraphs compiled from every publisher's own words
  const paras = (s.brief && s.brief.paragraphs) || [];
  const body = $(".reader .body", el);
  if (body && !s.base_full && paras.length >= 2) {
    body.innerHTML = paras.map((p) => `<p>${esc(p.text)}</p><p class="src-line">Reported by ${p.sources.map((x) => `<a href="#src-${x.n}" data-src="${x.n}">${esc(x.source)}</a>`).join(", ")}</p>`).join("");
    const note = body.nextElementSibling;
    if (note && note.classList.contains("muted")) note.textContent = `Compiled from the summaries ${s.publishers} publisher${s.publishers === 1 ? "" : "s"} supplied for this story, in their own words. Their complete articles are linked below.`;
    const words = paras.reduce((n, p) => n + p.text.split(/\s+/).length, 0);
    $$(".byline span", el).forEach((sp) => { if (/min summary/.test(sp.textContent)) sp.textContent = `${Math.max(1, Math.round(words / 200))} min read`; });
    $$("a[data-src]", body).forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); const r = $("#src-" + a.dataset.src, el); if (r) { r.scrollIntoView({ behavior: "smooth", block: "center" }); r.classList.add("flash"); setTimeout(() => r.classList.remove("flash"), 1600); } }));
  }
  if (cov.length <= 1) {
    const src = cov[0] ? cov[0].source : "the publisher";
    box.innerHTML = `<div class="sec-head"><h2>About this story</h2></div><p class="muted" style="margin:6px 0">So far only ${esc(src)} has reported this, and publishers share just a short summary of their stories. WORLDVIEW will add other publishers' reports here as they appear. For the complete article, use the button above.</p>`;
    return;
  }
  const spark = I.spark.replace("<svg", '<svg style="width:16px;height:16px;vertical-align:-2px;margin-right:6px"');
  const head = `<div class="sec-head"><h2>The full story</h2><span class="muted" style="font-size:.85rem">${cov.length} report${cov.length === 1 ? "" : "s"} from ${s.publishers} publisher${s.publishers === 1 ? "" : "s"}</span></div>`;
  const timeline = s.timeline.length > 1
    ? `<h3 class="sf-h">How it developed</h3><ol class="timeline">${s.timeline.map((c) => `<li><time>${esc(fullDate(c.published_at))}</time><b>${esc(c.source)}</b> ${esc(c.title)}</li>`).join("")}</ol>` : "";
  const reports = `<h3 class="sf-h">What each publisher reports</h3><div class="reports">${cov.map((c) => `<article class="rep${c.is_base ? " base" : ""}" id="src-${c.n}"><div class="rep-h"><span class="num">${c.n}</span><b>${esc(c.source)}</b><span class="muted">${timeAgo(c.published_at)}</span></div><a href="#/article/${c.id}"><h4>${esc(c.title)}</h4></a>${c.summary ? `<p>${esc(c.summary)}</p>` : ""}<a class="rep-link" href="${esc(c.url)}" target="_blank" rel="noopener noreferrer">Read at ${esc(c.source)} ${I.ext}</a></article>`).join("")}</div>`;
  const aiBox = s.ai_available
    ? `<div id="explainer" class="explainer"><h3 class="sf-h">${spark}Explainer</h3><p class="muted" id="ex-status">Writing an explainer from these reports…</p></div>`
    : `<div class="explainer off"><h3 class="sf-h">Explainer</h3><p class="muted">A longer AI-written explainer with citations appears here once an Anthropic API key is set on the server (<code>export ANTHROPIC_API_KEY=…</code> before <code>./run.sh</code>).</p></div>`;
  box.innerHTML = head + aiBox + timeline + reports +
    `<p class="muted" style="font-size:.78rem;margin-top:10px">Built from publishers' own headlines and summaries, grouped automatically by similarity. Always check the originals.</p>`;

  const show = (ex) => {
    const t = $("#explainer", el);
    if (!t) return;
    t.innerHTML = `<h3 class="sf-h">${spark}Explainer <span class="muted" style="font-size:.75rem;font-weight:400">AI-written from the ${ex.n} reports below · check the sources</span></h3><div class="body ex-body">${md(ex.text, ex.n)}</div>`;
    $$(".cite", t).forEach((c) => c.addEventListener("click", () => {
      const r = $("#src-" + c.dataset.n, el);
      if (r) { r.scrollIntoView({ behavior: "smooth", block: "center" }); r.classList.add("flash"); setTimeout(() => r.classList.remove("flash"), 1600); }
    }));
  };
  if (s.explainer) return show(s.explainer);
  if (s.ai_available) {
    try { show(await api(`/api/article/${id}/explainer`, { method: "POST" })); }
    catch { const st = $("#ex-status", el); if (st) st.textContent = "The explainer couldn't be generated just now. The reports below are still the full picture."; }
  }
}
