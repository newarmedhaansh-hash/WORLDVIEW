// About / Privacy / Terms / Sources: the pages a public site needs.
import { esc, api, state } from "./core.js";

const NAV = [["about", "About"], ["sources", "Sources & licensing"], ["privacy", "Privacy"], ["terms", "Terms"]];
const TITLES = Object.fromEntries(NAV);

const BODY = {
  about: () => `
    <p>WORLDVIEW is a free news reader that gathers reporting from hundreds of publishers around the world into one place. Every ten minutes or so it checks their public feeds, groups reports about the same event, and shows you each publisher's account side by side.</p>
    <h3>What it does</h3>
    <ul><li>Shows headlines, short summaries and images that publishers supply in their public feeds, and always links to the original article.</li>
    <li>Groups reports of the same story, so you can compare how different outlets cover it.</li>
    <li>Offers an AI assistant that answers from the articles it has collected and cites them. It can make mistakes, so check the sources.</li>
    <li>Includes WORLDVIEW Junior, a simpler, age-appropriate reading mode.</li></ul>
    <h3>What it is not</h3>
    <p>WORLDVIEW does not write original reporting and does not republish full articles from publishers. Country tags, categories and story groupings are produced automatically and can be wrong.</p>`,
  privacy: () => `
    <p><b>Short version:</b> no account, no ads, no tracking scripts, no selling of data.</p>
    <h3>What is stored</h3>
    <ul><li><b>On your device:</b> a random anonymous ID, your theme and text-size choices, and saved items. These live in your browser's local storage. Clearing your browser data removes them.</li>
    <li><b>On our server:</b> that anonymous ID with the topics you follow, saved items and reading history, so they work across visits. It is not linked to your name, email or anything that identifies you.</li>
    <li><b>AI questions:</b> text you type into the AI assistant is sent to Anthropic's Claude to produce an answer. Do not type personal information into it.</li>
    <li><b>Server logs:</b> the hosting provider may keep standard request logs (such as IP address) for security and operations.</li></ul>
    <h3>Third parties</h3>
    <p>Images load from the publishers' own sites. Videos use YouTube's privacy-enhanced player and load only when you press play. Map tiles load from a public map provider. These services may see your IP address when you use those features.</p>
    <h3>Children</h3>
    <p>WORLDVIEW Junior stores only an anonymous profile (a nickname and age band you choose) and does not ask for names, emails or photos.</p>
    <h3>Your choices</h3>
    <p>Use <a href="#/settings">Settings</a> to unfollow topics and clear history, or clear this site's data in your browser to remove everything tied to your device.</p>`,
  terms: () => `
    <p>By using WORLDVIEW you agree to these simple terms.</p>
    <ul><li><b>Information only.</b> Content is provided as is, for general information. It is not legal, medical, financial or professional advice.</li>
    <li><b>No guarantee.</b> Stories are collected automatically from third parties. They may be incomplete, delayed or wrong, and AI answers can contain errors. Check the original sources.</li>
    <li><b>Publishers' rights.</b> Headlines, summaries, images and articles belong to their publishers and are shown through their public feeds with a link back. Do not copy them in ways their own terms forbid.</li>
    <li><b>Fair use of the service.</b> Do not try to overload, scrape in bulk, or break the site or its AI features. Requests may be rate-limited.</li>
    <li><b>Changes.</b> The service may change or stop at any time.</li></ul>
    <p>If you are a publisher and want your feed removed, contact the site operator and it will be taken out.</p>`,
};

export async function pages(el, which) {
  document.title = `${TITLES[which]} · WORLDVIEW`;
  const tabs = NAV.map(([k, l]) => `<a class="chip ${k === which ? "on" : ""}" href="#/${k}">${l}</a>`).join("");
  let body = "";
  if (which === "sources") {
    let list = [];
    try { list = await api("/api/publishers"); } catch {}
    body = `<p>WORLDVIEW reads the public RSS and Atom feeds that publishers provide for exactly this purpose. It shows their headline, summary and thumbnail and sends you to their site for the full article. Nothing is copied beyond what the feed offers, and complete articles are never republished unless the publisher's own licence allows it (for example Creative Commons sources such as The Conversation, Global Voices and NASA).</p>
      <h3>${list.length ? list.length + " publishers" : "Publishers"}</h3>
      ${list.length ? `<p class="pubs">${list.map((p) => esc(p)).join(" · ")}</p>` : `<p class="muted">The publisher list is loading from the server.</p>`}`;
  } else body = BODY[which]();
  el.innerHTML = `<div class="wrap" style="max-width:780px"><div class="page-head"><div><span class="kicker">WORLDVIEW</span><h1>${TITLES[which]}</h1></div></div>
    <div class="chips" style="margin-bottom:18px">${tabs}</div>
    <article class="legal reader"><div class="body">${body}</div></article></div>`;
}
