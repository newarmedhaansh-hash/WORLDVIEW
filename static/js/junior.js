import { $, $$, esc, api, state, LS, I, toast, timeAgo, setTitle, openModal, closeModal, media, md } from "./core.js";
import { createChat } from "./ai.js";

const AVATARS = ["🦊", "🐼", "🦁", "🐸", "🦄", "🐙", "🐯", "🦉", "🐬", "🐢"];
let J = null; // cached /api/junior/home
let status = null;
let timer = null;

const activeProfile = () => status?.profiles.find((p) => p.id === LS.get("wv_jr_profile", null)) || null;
const catInfo = (slug) => state.meta.junior_categories.find((c) => c.slug === slug);

// ---------------------------------------------------------------- entry
export async function junior(el, sub) {
  setTitle("WORLDVIEW Junior");
  status = await api("/api/junior/status");
  const p = activeProfile();
  if (!status.parent_setup) return welcome(el);
  if (sub === "parent") return parentArea(el);
  if (!p) return pickProfile(el);
  if (locked(p)) return lockScreen(el, p);
  J = J || (await api(`/api/junior/home?age=${p.age_band}`));
  startTimer(el, p);
  const [route, arg] = sub.split("/");
  const cleanupFn = () => { clearInterval(timer); timer = null; };
  if (route === "story") await storyPage(el, +arg, p);
  else if (route === "c") await categoryPage(el, arg, p);
  else if (route === "map") await mapPage(el, p);
  else if (route === "quiz") await weeklyQuiz(el, p);
  else await homePage(el, p);
  mountHelper(el, p);
  return cleanupFn;
}

const top = (p, extra = "") => `<div class="jr-top"><div class="wrap"><div class="row"><a class="jr-logo" href="#/junior">🌍 WORLDVIEW <small>JUNIOR</small></a>
  <div style="display:flex;gap:8px;flex-wrap:wrap"><a class="btn sm" href="#/junior/map">🗺️ Map</a><a class="btn sm" href="#/junior/quiz">🏆 Challenge</a><button class="btn sm" id="sw">${esc(p.avatar || "🦊")} ${esc(p.nickname)}</button><a class="btn sm" href="#/">Grown-up news</a></div></div>${extra}</div></div>`;
const parentBar = `<div class="parent-bar"><div class="wrap"><span>🔒 Kid-safe space: no comments, no messages, no ads, no sign-up.</span><a href="#/junior/parent">Parents</a></div></div>`;

function wireTop(el) {
  $("#sw", el)?.addEventListener("click", () => { LS.set("wv_jr_profile", null); location.hash = "#/junior"; });
}

// ---------------------------------------------------------------- onboarding (parent)
function welcome(el) {
  el.innerHTML = `<div class="jr-top"><div class="wrap"><div class="row"><a class="jr-logo" href="#/junior">🌍 WORLDVIEW <small>JUNIOR</small></a><a class="btn sm" href="#/">Grown-up news</a></div>
    <h1 class="jr-hello">News that's made for curious kids!</h1><p>Friendly stories, fun facts, quizzes and a safe helper for ages 6 to 14.</p></div></div>
    <div class="wrap" style="max-width:760px;padding:10px 0 60px"><div class="jr-quiz" style="margin-top:-20px;position:relative;z-index:3">
      <h2 style="font-size:1.5rem">First, a grown-up needs to set things up 👋</h2>
      <p class="muted" style="margin:10px 0 18px">Parents and guardians stay in control. Here's how WORLDVIEW Junior protects children:</p>
      <ul style="line-height:1.8;padding-left:20px"><li><strong>No personal details.</strong> Children use a nickname and an emoji. No real names, emails, photos or locations.</li><li><strong>No chat, comments or social features.</strong></li><li><strong>Parent controls</strong> for screen time, quiet hours and profiles.</li><li>The kids' helper only answers with age-appropriate language and doesn't store children's questions in a history.</li><li>Progress tracking is <strong>off</strong> unless you switch it on.</li></ul>
      <form id="pf" style="margin-top:20px">
      <label style="display:flex;gap:10px;align-items:flex-start;font-size:.9rem;margin:14px 0"><input type="checkbox" id="consent" required style="margin-top:4px"><span>I am a parent or legal guardian, and I consent to my child using WORLDVIEW Junior as described above. I understand I can review, export or delete everything at any time.</span></label>
      <button class="btn primary" type="submit" style="width:100%;justify-content:center;height:48px;font-size:1rem">Continue</button></form></div></div>`;
  $("#pf").addEventListener("submit", async (e) => {
    e.preventDefault();
    try { await api("/api/junior/parent", { method: "POST", body: { consent: $("#consent").checked } }); LS.set("wv_jr_pin", null); await junior(el, "parent"); }
    catch (err) { toast(err.message); }
  });
}

function addProfileModal(pin, done) {
  const m = openModal(`<h3>Add a child profile</h3><p class="muted" style="margin:6px 0 16px;font-size:.88rem">Use a nickname, not a real name.</p>
    <div class="field"><label for="nn">Nickname</label><input id="nn" maxlength="20" placeholder="e.g. Space Fox"></div>
    <div class="field"><label>Pick an avatar</label><div class="chips" id="av">${AVATARS.map((a, i) => `<button class="chip ${i === 0 ? "on" : ""}" data-a="${a}" style="font-size:1.4rem">${a}</button>`).join("")}</div></div>
    <div class="field"><label for="ag">Age group</label><select id="ag"><option value="6-8">6 to 8</option><option value="9-11" selected>9 to 11</option><option value="12-14">12 to 14</option></select></div>
    <div class="field"><label for="dm">Daily screen time (minutes, 0 = no limit)</label><input id="dm" type="number" min="0" max="240" value="30"></div>
    <div class="toggle"><div><strong>Kids' AI helper</strong><small>A friendly assistant for questions. Answers are age-appropriate.</small></div><label class="switch"><input type="checkbox" id="ai" checked><i></i></label></div>
    <div class="toggle"><div><strong>Track reading progress</strong><small>Optional counts of stories read and quizzes done, visible only to you.</small></div><label class="switch"><input type="checkbox" id="tp"><i></i></label></div>
    <button class="btn primary" id="sv" style="margin-top:14px;width:100%;justify-content:center">Create profile</button>`);
  let av = AVATARS[0];
  $$("#av .chip", m).forEach((b) => b.addEventListener("click", () => { av = b.dataset.a; $$("#av .chip", m).forEach((x) => x.classList.toggle("on", x === b)); }));
  $("#sv", m).addEventListener("click", async () => {
    try { await api("/api/junior/profiles", { method: "POST", body: { pin, nickname: $("#nn", m).value, avatar: av, age_band: $("#ag", m).value, daily_minutes: +$("#dm", m).value, ai_helper: $("#ai", m).checked, track_progress: $("#tp", m).checked } }); closeModal(); done(); }
    catch (e) { toast(e.message); }
  });
}

async function pinGate(el, then) {
  return then("");   // no PIN any more
}

async function parentArea(el) {
  await pinGate(el, async (pin) => {
    status = await api("/api/junior/status");
    el.innerHTML = `<div class="wrap" style="max-width:860px"><div class="page-head"><div><span class="kicker">Parents & guardians</span><h1>Junior controls</h1><p>Consent recorded ${status.consent_at ? new Date(status.consent_at * 1000).toLocaleDateString() : ""}. Children's profiles contain only a nickname, an emoji, an age group and your settings.</p></div><div style="display:flex;gap:8px"><a class="btn" href="#/junior">← Back to Junior</a><button class="btn primary" id="addp">${I.plus} Add child</button></div></div>
      ${status.profiles.length ? status.profiles.map((p) => `<section class="section"><div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><h2>${esc(p.avatar)} ${esc(p.nickname)} <span class="muted" style="font-family:var(--sans);font-size:.9rem;font-weight:400">· ages ${p.age_band}</span></h2><button class="btn sm" data-del="${p.id}" style="color:var(--red)">${I.trash} Delete profile</button></div>
        <div class="field" style="margin-top:14px;max-width:240px"><label>Daily screen time (min, 0 = unlimited)</label><input type="number" min="0" max="240" value="${p.settings.daily_minutes}" data-dm="${p.id}"></div>
        <div class="field" style="max-width:240px"><label>Age group</label><select data-ag="${p.id}">${["6-8", "9-11", "12-14"].map((a) => `<option ${a === p.age_band ? "selected" : ""}>${a}</option>`).join("")}</select></div>
        <div class="field" style="max-width:300px"><label>Quiet hours (no access)</label><div style="display:flex;gap:8px"><input type="time" value="${p.settings.bedtime_from || "20:00"}" data-bf="${p.id}"><input type="time" value="${p.settings.bedtime_to || "07:00"}" data-bt="${p.id}"></div></div>
        <div class="toggle"><div><strong>Kids' AI helper</strong></div><label class="switch"><input type="checkbox" data-ai="${p.id}" ${p.settings.ai_helper ? "checked" : ""}><i></i></label></div>
        <div class="toggle"><div><strong>Track reading progress</strong><small>Turning this off also erases saved progress.</small></div><label class="switch"><input type="checkbox" data-tp="${p.id}" ${p.settings.track_progress ? "checked" : ""}><i></i></label></div>
        ${p.settings.track_progress ? `<p class="muted" style="margin-top:10px">Progress: ${p.progress.stories_read || 0} stories read · ${p.progress.quizzes_done || 0} quizzes (${p.progress.quiz_correct || 0} correct answers) · ${p.progress.cards_seen || 0} knowledge cards</p>` : ""}
        <p style="margin-top:12px"><button class="btn primary sm" data-save="${p.id}">Save changes</button></p></section>`).join("") : `<div class="empty" style="margin-top:20px">No child profiles yet. Add one to get started.</div>`}</div>`;
    $("#addp").onclick = () => addProfileModal(pin, () => parentArea(el));
    $$("[data-save]", el).forEach((b) => b.addEventListener("click", async () => { const id = b.dataset.save; try { await api(`/api/junior/profiles/${id}`, { method: "PUT", body: { pin, daily_minutes: +$(`[data-dm="${id}"]`).value, age_band: $(`[data-ag="${id}"]`).value, bedtime_from: $(`[data-bf="${id}"]`).value, bedtime_to: $(`[data-bt="${id}"]`).value, ai_helper: $(`[data-ai="${id}"]`).checked, track_progress: $(`[data-tp="${id}"]`).checked } }); toast("Saved"); J = null; } catch (e) { toast(e.message); } }));
    $$("[data-del]", el).forEach((b) => b.addEventListener("click", async () => { if (confirm("Delete this profile and its progress? This can't be undone.")) { await api(`/api/junior/profiles/${b.dataset.del}?pin=${encodeURIComponent(pin)}`, { method: "DELETE" }); LS.set("wv_jr_profile", null); parentArea(el); } }));
  });
}

function pickProfile(el) {
  el.innerHTML = `${top({ nickname: "Who's reading?", avatar: "👋" })}<div class="wrap" style="padding:20px 0 60px;text-align:center"><h2 style="font-size:1.8rem;margin-bottom:24px">Who's reading today?</h2>
    <div class="jr-cats" style="margin-top:0;max-width:760px;margin-inline:auto">${status.profiles.map((p) => `<button class="jr-cat" style="--c:#6c4cf1" data-p="${p.id}"><b>${esc(p.avatar)}</b>${esc(p.nickname)}</button>`).join("")}</div>
    ${status.profiles.length ? "" : `<p class="muted">No profiles yet. A parent can add one.</p>`}
    <p style="margin-top:36px"><a class="btn" href="#/junior/parent">🔒 Parents: add or manage profiles</a></p></div>${parentBar}`;
  $("#sw", el)?.remove();
  $$("[data-p]", el).forEach((b) => b.addEventListener("click", () => { LS.set("wv_jr_profile", +b.dataset.p); J = null; junior(el, ""); }));
}

// ---------------------------------------------------------------- screen time
function usedToday() { const d = LS.get("wv_jr_time", {}); return d[new Date().toDateString()] || 0; }
function inQuietHours(s) {
  const [fh, fm] = (s.bedtime_from || "20:00").split(":").map(Number), [th, tm] = (s.bedtime_to || "07:00").split(":").map(Number);
  const n = new Date(), now = n.getHours() * 60 + n.getMinutes(), f = fh * 60 + fm, t = th * 60 + tm;
  if (f === t) return false; return f < t ? now >= f && now < t : now >= f || now < t;
}
function locked(p) { const s = p.settings; return (s.daily_minutes > 0 && usedToday() >= s.daily_minutes) || inQuietHours(s); }
function startTimer(el, p) {
  clearInterval(timer);
  timer = setInterval(() => {
    if (document.hidden) return;
    const d = LS.get("wv_jr_time", {}); const k = new Date().toDateString(); d[k] = (d[k] || 0) + 0.5; LS.set("wv_jr_time", { [k]: d[k] });
    if (locked(p)) { clearInterval(timer); lockScreen(el, p); }
  }, 30000);
}
function lockScreen(el, p) {
  const quiet = inQuietHours(p.settings);
  el.innerHTML = `<div class="jr-top"><div class="wrap"><div class="row"><a class="jr-logo" href="#/">🌍 WORLDVIEW JUNIOR</a></div></div></div><div class="wrap" style="text-align:center;padding:30px 0 80px;max-width:560px"><div style="font-size:5rem">${quiet ? "🌙" : "⏰"}</div><h1 style="margin:10px 0">${quiet ? "It's quiet time" : "That's all for today!"}</h1><p class="muted" style="font-size:1.1rem">${quiet ? "WORLDVIEW Junior is resting right now. Come back later!" : `You've used your ${p.settings.daily_minutes} minutes. Great reading, ${esc(p.nickname)}! 🎉`}</p><p style="margin-top:28px"><button class="btn" id="pu">🔒 Grown-up: ask for more time</button></p></div>`;
  $("#pu").onclick = () => pinGate(el, async (pin) => { const d = LS.get("wv_jr_time", {}); d[new Date().toDateString()] = Math.max(0, (d[new Date().toDateString()] || 0) - 15); LS.set("wv_jr_time", d); if (quiet) toast("Quiet hours are set in Parent controls"); else toast("Added 15 minutes"); junior(el, ""); });
}

// ---------------------------------------------------------------- pages
const storyCard = (s) => `<a class="jr-card" href="#/junior/story/${s.id}">${media(s, "3x2", { credit: false })}<div class="b"><h3>${esc(s.title)}</h3><div class="meta" style="margin-top:6px">${esc(s.source)}</div></div></a>`;

async function homePage(el, p) {
  const cats = state.meta.junior_categories;
  const knowColors = ["#ece7ff", "#ffe5ef", "#dff6ff", "#e3f9e8", "#fff0d0"];
  el.innerHTML = `${top(p, `<h1 class="jr-hello">Hello, ${esc(p.nickname)}! ${esc(p.avatar || "")}</h1><p>What do you want to discover today?</p>`)}
  <div class="wrap"><div class="jr-cats">${cats.map((c) => `<a class="jr-cat" style="--c:${c.color}" href="#/junior/c/${c.slug}"><b>${c.emoji}</b>${esc(c.label)}</a>`).join("")}</div>

    <section class="jr-section"><h2>💡 Today's knowledge cards</h2><div class="grid g3">${J.cards.map((c, i) => `<div class="know-card" style="--c:${knowColors[i % 5]}"><b class="e">${c.emoji}</b><h4>${esc(c.title)}</h4><p>${esc(c.text)}</p></div>`).join("")}</div></section>

    <section class="jr-section"><h2>📰 Top stories for you</h2><div class="grid g3">${[...J.stories["world-around-us"].slice(0, 2), ...J.stories["good-news"].slice(0, 1), ...J.stories.science.slice(0, 3)].filter(Boolean).slice(0, 6).map(storyCard).join("")}</div></section>

    <section class="jr-section"><div class="jr-quiz" style="background:linear-gradient(135deg,#fff,#f3efff)"><div style="display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap"><div><h2 style="margin:0">🏆 This week's knowledge challenge</h2><p class="muted" style="margin-top:6px">Five quick questions. How many can you get right?</p></div><a class="btn primary" href="#/junior/quiz" style="height:46px">Play now</a></div></div></section>

    ${J.videos.length ? `<section class="jr-section"><h2>🎬 Watch & learn</h2><div class="grid g4">${J.videos.slice(0, 4).map((v) => `<a class="video-card jr-card" href="https://www.youtube.com/watch?v=${esc(v.video_id)}" data-video="${esc(v.video_id)}" data-title="${esc(v.title)}" data-src="${esc(v.source)}">${media({ image: v.image || `https://i.ytimg.com/vi/${v.video_id}/hqdefault.jpg`, source: v.source }, "16x9", { credit: false })}<div class="play"><i>${I.play}</i></div><div class="b"><h3 style="font-size:.95rem">${esc(v.title)}</h3><div class="meta">${esc(v.source)}</div></div></a>`).join("")}</div><p class="muted" style="font-size:.78rem;margin-top:10px">Videos come from NASA and SciShow Kids and play in YouTube's player.</p></section>` : ""}

    ${cats.slice(0, 4).map((c) => J.stories[c.slug]?.length ? `<section class="jr-section"><h2>${c.emoji} ${esc(c.label)} <a href="#/junior/c/${c.slug}" style="font-size:.85rem;margin-left:auto;color:var(--accent-ink)">See all →</a></h2><div class="grid g3">${J.stories[c.slug].slice(0, 3).map(storyCard).join("")}</div></section>` : "").join("")}
  </div>${parentBar}`;
  wireTop(el);
  api(`/api/junior/progress/${p.id}`, { method: "POST", body: { cards_seen: J.cards.length } }).catch(() => {});
}

async function categoryPage(el, slug, p) {
  const c = catInfo(slug); if (!c) return homePage(el, p);
  const list = J.stories[slug] || [];
  el.innerHTML = `${top(p, `<h1 class="jr-hello">${c.emoji} ${esc(c.label)}</h1>`)}<div class="wrap"><div class="jr-section" style="padding-top:10px">${list.length ? `<div class="grid g3">${list.map(storyCard).join("")}</div>` : `<div class="empty">No stories here right now. Try another category!</div>`}<p style="margin-top:24px"><a class="btn" href="#/junior">← Back</a></p></div></div>${parentBar}`;
  wireTop(el);
}

function vocabify(text, words) {
  let h = esc(text);
  (words || []).forEach((w) => { if (!w.word) return; const re = new RegExp(`\\b(${w.word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})\\b`, "i"); h = h.replace(re, `<span class="vocab" title="${esc(w.meaning)}" tabindex="0">$1</span>`); });
  return h;
}

async function storyPage(el, id, p) {
  let s;
  try { s = await api(`/api/junior/story/${id}?age=${p.age_band}`); } catch { el.innerHTML = `${top(p)}<div class="wrap"><div class="empty" style="margin:40px 0">This story isn't available in Junior. <a href="#/junior">Go back</a></div></div>${parentBar}`; wireTop(el); return; }
  el.innerHTML = `${top(p)}<div class="wrap"><article class="jr-story">
    <a href="#/junior" class="kicker">← Back to Junior</a><h1>${esc(s.headline)}</h1>
    ${s.image ? `<div style="margin-bottom:22px">${media({ image: s.image, source: s.source }, "16x9", { eager: true })}<p class="muted" style="font-size:.76rem;margin-top:6px">Photo: ${esc(s.image_credit)}</p></div>` : ""}
    <div class="body">${s.story.map((t) => `<p>${vocabify(t, s.words)}</p>`).join("") || `<p>Ask a grown-up to read this one with you!</p>`}</div>
    ${s.why_it_matters ? `<div class="know-card" style="--c:#fff0d0;margin:20px 0"><h4>🌟 Why it matters</h4><p>${esc(s.why_it_matters)}</p></div>` : ""}
    ${s.fun_fact ? `<div class="know-card" style="--c:#dff6ff;margin:20px 0"><b class="e">${s.fun_fact.emoji}</b><h4>Fun fact: ${esc(s.fun_fact.title)}</h4><p>${esc(s.fun_fact.text)}</p></div>` : ""}
    ${s.words?.length ? `<div class="jr-quiz" style="margin:20px 0"><h3 style="margin-bottom:10px">📖 Word helper</h3>${s.words.map((w) => `<p style="margin:6px 0"><span class="vocab">${esc(w.word)}</span> means ${esc(w.meaning)}.</p>`).join("")}</div>` : ""}
    ${s.quiz?.length ? `<div class="jr-quiz" id="quiz"><h3 style="margin-bottom:6px">🧩 Quick quiz</h3><div id="qbody"></div></div>` : ""}
    <p class="muted" style="font-size:.8rem;margin-top:26px">${s.simplified ? "Rewritten in simpler words by WORLDVIEW's AI from the publisher's summary. " : "This is the publisher's own summary. "}Original story from <strong>${esc(s.source)}</strong>. <a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer" style="text-decoration:underline">Ask a grown-up to read the full story</a>.</p>
  </article></div>${parentBar}`;
  wireTop(el);
  api(`/api/junior/progress/${p.id}`, { method: "POST", body: { stories_read: 1 } }).catch(() => {});
  if (s.quiz?.length) runQuiz($("#qbody", el), s.quiz, p);
}

function runQuiz(box, qs, p, onDone) {
  let i = 0, right = 0;
  const show = () => {
    if (i >= qs.length) {
      box.innerHTML = `<div style="text-align:center;padding:10px"><div style="font-size:3.4rem">${right === qs.length ? "🏆" : right >= qs.length / 2 ? "🎉" : "💪"}</div><h3>You got ${right} out of ${qs.length}!</h3><p class="muted">${right === qs.length ? "Perfect score!" : "Great trying. Every question helps you learn."}</p></div>`;
      api(`/api/junior/progress/${p.id}`, { method: "POST", body: { quizzes_done: 1, quiz_correct: right } }).catch(() => {}); onDone?.(); return;
    }
    const q = qs[i];
    box.innerHTML = `<p class="muted" style="margin-bottom:4px">Question ${i + 1} of ${qs.length}</p><p style="font-size:1.2rem;font-weight:800;margin-bottom:8px">${esc(q.q)}</p>${q.options.map((o, k) => `<button class="jr-opt" data-k="${k}">${esc(o)}</button>`).join("")}<div id="fb"></div>`;
    $$(".jr-opt", box).forEach((b) => b.addEventListener("click", () => {
      const k = +b.dataset.k; const ok = k === q.answer; if (ok) right++;
      $$(".jr-opt", box).forEach((x) => { x.disabled = true; if (+x.dataset.k === q.answer) x.classList.add("right"); });
      if (!ok) b.classList.add("wrong");
      $("#fb", box).innerHTML = `<p style="margin:12px 0;font-weight:700">${ok ? "🎉 Yes!" : "Not quite."} ${esc(q.why || "")}</p><button class="btn primary" id="nx">${i + 1 < qs.length ? "Next question →" : "See my score"}</button>`;
      $("#nx", box).onclick = () => { i++; show(); };
    }));
  };
  show();
}

async function weeklyQuiz(el, p) {
  const c = J.challenge;
  el.innerHTML = `${top(p, `<h1 class="jr-hello">🏆 ${esc(c.title)}</h1><p>Answer all five to finish the challenge.</p>`)}<div class="wrap" style="max-width:720px"><div class="jr-quiz" style="margin:20px 0 60px" id="cq"></div></div>${parentBar}`;
  wireTop(el);
  runQuiz($("#cq", el), c.questions, p);
}

async function mapPage(el, p) {
  el.innerHTML = `${top(p, `<h1 class="jr-hello">🗺️ Stories around the world</h1><p>Tap a marker to see a story from that country.</p>`)}<div class="wrap" style="padding-bottom:60px"><div id="jmap" style="height:60vh;min-height:380px;border-radius:26px;overflow:hidden;border:4px solid #fff;box-shadow:var(--shadow)"></div><p class="muted" style="font-size:.78rem;margin-top:8px">Markers show which country a story is about, not exactly where it happened.</p></div>${parentBar}`;
  wireTop(el);
  const { map } = await (await import("./map.js")).baseMap("jmap", { junior: true, center: [20, 10] });
  const seen = new Set();
  J.map_stories.forEach((s) => {
    const c = state.meta.countries.find((x) => x.code === s.country); if (!c || seen.has(c.code)) return; seen.add(c.code);
    const icon = L.divIcon({ className: "", html: `<div style="font-size:30px;filter:drop-shadow(0 2px 3px rgba(0,0,0,.4))">📍</div>`, iconSize: [30, 30], iconAnchor: [15, 28] });
    L.marker([c.lat, c.lng], { icon }).addTo(map).bindPopup(`<div class="pop" style="font-family:var(--sans)">${s.image ? `<img src="${esc(s.image)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}<div class="pb"><div class="loc">${esc(c.name)}</div><h4>${esc(s.title)}</h4><a class="btn sm primary" href="#/junior/story/${s.id}">Read it</a></div></div>`, { maxWidth: 300 });
  });
  setTimeout(() => map.invalidateSize(), 150);
}

// ---------------------------------------------------------------- Junior AI helper
function mountHelper(el, p) {
  if (!p.settings.ai_helper) return;
  el.insertAdjacentHTML("beforeend", `<button class="jr-chat" id="jr-chat" aria-label="Ask the helper">🦉</button>
    <aside class="drawer" id="jr-drawer" aria-label="Kids' helper"><header><h3>🦉 Ask the helper</h3><button class="icon-btn" id="jr-x" aria-label="Close">${I.x}</button></header><div class="ai-scroll"></div><div class="ai-input"><form><textarea rows="1" maxlength="500" placeholder="Ask me anything! Please don't share your name or where you live." aria-label="Question"></textarea><button class="send" type="submit" aria-label="Send">${I.send}</button></form></div></aside>`);
  const d = $("#jr-drawer", el);
  const chat = createChat(d, { junior: true, mode: "junior", disclaimer: false, endpoint: (t, x) => ({ url: "/api/ai/junior", body: { message: t, age_band: p.age_band, conversation_id: x.conversation_id } }) });
  $(".ai-scroll", d).innerHTML = `<div class="ai-intro" style="text-align:left;margin-top:2vh"><h3 style="font-size:1.3rem">Hi ${esc(p.nickname)}! 🦉</h3><p class="muted">Ask me about animals, space, science, history or the news. If I'm not sure, I'll tell you. 😊</p><div class="chips" style="margin-top:12px">${["Why is the sky blue?", "How do volcanoes work?", "What is a black hole?", "Tell me something amazing about animals"].map((q) => `<button class="chip" data-s="${esc(q)}">${esc(q)}</button>`).join("")}</div></div>`;
  $$("[data-s]", d).forEach((b) => b.addEventListener("click", () => chat.send(b.dataset.s)));
  $("#jr-chat", el).onclick = () => d.classList.add("open");
  $("#jr-x", el).onclick = () => d.classList.remove("open");
}
