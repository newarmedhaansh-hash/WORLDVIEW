// "The full story" block on the article page: every publisher's account, a timeline,
// and (when an AI model is connected) a cited AI explainer built only from those reports.
import { $, $$, esc, api, I, md, timeAgo, fullDate } from "./core.js";

// ---- Background: short explanations of the people, places and organisations in the headline, from Wikipedia (CC BY-SA, linked).
const NOT_ENTITY = new Set("The A An In On At For From With After Before Over Under As Is Are Was Were Why How What When Where Who Will Would Could Says Say Said New Live Watch Video Photos Podcast Opinion Analysis Breaking Update Explained Here Our Your This That These Those And But Not More Than Top Best First Last One Two Three Four Five Six Seven Eight Nine Ten Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November December".split(" "));
function entities(title) {
  const words = title.replace(/[“”"]/g, "").split(/\s+/); const out = []; let cur = [];
  const flush = () => { if (cur.length) { out.push(cur.join(" ")); cur = []; } };
  words.forEach((w, i) => {
    const bare = w.replace(/[^A-Za-z.'’-]/g, "").replace(/['’]s$/, "");
    const norm1 = bare.charAt(0) + bare.slice(1).toLowerCase();
    const cap = /^[A-Z][a-zA-Z.'’-]+$/.test(bare) && !NOT_ENTITY.has(norm1);
    if (cap && bare.length > 2) cur.push(bare); else flush();
    if (/[,:;]$/.test(w)) flush();
  });
  flush();
  return [...new Set(out)].filter((e) => e.split(" ").length >= 2 || e.length > 4).slice(0, 4);
}
async function loadBackground(el, a) {
  const host = $("#bg-wiki", el); if (!host || !a?.title) return;
  const found = [];
  for (const e of entities(a.title)) {
    if (found.length >= 3) break;
    try {
      const sport = (a.categories || []).includes("sports") || /\b(football|soccer|la liga|premier league|champions league|midfielder|striker|goalkeeper|manager|transfer|coach|fixture|derby)\b/i.test(a.title + " " + (a.summary || ""));
      const norm = (x) => (x || "").toLowerCase().replace(/[^a-z0-9 ]/g, "").trim();
      const ctx = new Set((a.title + " " + (a.summary || "")).toLowerCase().match(/[a-z]{4,}/g) || []);
      let pg = null;
      for (const q of sport ? [`${e} football club`, e] : [e]) {
        const sr = await (await fetch(`https://en.wikipedia.org/w/rest.php/v1/search/title?q=${encodeURIComponent(q)}&limit=5`)).json();
        const ok = (sr.pages || []).filter((p) => { const t = norm(p.title); const w = norm(e); return t === w || (/^(fc|cf|afc|sc|as|ac) /.test(t) && t.endsWith(" " + w)) || t.startsWith(w + " ") && /^(fc|cf|afc|sc|united|city|club)\b|\b(politician|footballer|boxer|actor|singer|company|party)\b/.test(t.slice(w.length + 1) + " " + norm(p.description)); });
        pg = ok.sort((x, y) => (norm(y.description).split(" ").filter((w) => ctx.has(w)).length) - (norm(x.description).split(" ").filter((w) => ctx.has(w)).length))[0] || (q === e ? (sr.pages || []).find((p) => norm(p.title) === norm(e)) : null);
        if (pg) break;
      }
      if (!pg) continue;
      const d = await (await fetch(`https://en.wikipedia.org/api/rest_v1/page/summary/${encodeURIComponent(pg.key)}`)).json();
      if (d.type !== "standard" || !d.extract || d.extract.length < 80) continue;
      if (found.some((f) => f.title === d.title)) continue;
      found.push(d);
    } catch {}
  }
  if (!found.length) return;
  host.innerHTML = `<div class="sec-head"><h2>Background</h2><span class="muted" style="font-size:.85rem">Who and what is in this story</span></div><div class="bg-cards">${found.map((d) => `<article class="bg-card">${d.thumbnail ? `<img src="${esc(d.thumbnail.source)}" alt="" loading="lazy">` : ""}<div><h4>${esc(d.title)}</h4>${d.description ? `<span class="muted">${esc(d.description)}</span>` : ""}<p>${esc(d.extract.length > 520 ? d.extract.slice(0, 520).replace(/\s+\S*$/, "") + "…" : d.extract)}</p><a href="${esc(d.content_urls?.desktop?.page || "#")}" target="_blank" rel="noopener noreferrer">Read more on Wikipedia ${I.ext}</a></div></article>`).join("")}</div><p class="muted" style="font-size:.78rem;margin-top:8px">Background text from Wikipedia, available under CC BY-SA 4.0. It describes the topic in general and may not reflect this week's events.</p>`;
}

export async function loadStory(el, id) {
  const box = $("#story-full", el);
  if (!box) return;
  let s;
  if (!$("#bg-wiki", el)) box.insertAdjacentHTML("afterend", '<section id="bg-wiki" class="story-full" style="margin-top:28px"></section>');
  api(`/api/article/${id}`).then((d) => loadBackground(el, d.article)).catch(() => {});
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
    : `<div class="explainer off"><h3 class="sf-h">Explainer</h3><p class="muted">A longer AI-written explainer is not switched on for this site right now. The reports below tell the full story in each publisher's own words.</p></div>`;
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
