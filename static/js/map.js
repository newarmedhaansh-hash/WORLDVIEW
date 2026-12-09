import { $, $$, esc, api, state, I, card, timeAgo, setTitle, toggleFollow, isFollowing, media } from "./core.js";

const FILTERS = [["", "All"], ["world", "World"], ["politics", "Politics"], ["business", "Business"], ["economics", "Economy"], ["climate", "Environment"], ["health", "Health"], ["science", "Science"], ["technology", "Technology"], ["sports", "Sports"]];

let geo;
async function boundaries() { return (geo ||= await (await fetch((window.WV_BASE || "") + "/vendor/countries.json")).json()); }

// A self-contained basemap drawn from Natural Earth country boundaries (public domain).
// No tile server, no API key, and it follows the light/dark theme.
export async function baseMap(id, { onCountry, center = [22, 12], zoom = 2, junior = false } = {}) {
  const dark = document.documentElement.dataset.theme === "dark" && !junior;
  const pal = junior ? { sea: "#bfe6ff", land: "#fff6d6", line: "#f0c35a", hover: "#ffd45e" } : dark ? { sea: "#0b141f", land: "#1b2a3d", line: "#2c4160", hover: "#35547f" } : { sea: "#c9d9ec", land: "#fbf8f0", line: "#aaa38c", hover: "#d6e4fa" };
  const map = L.map(id, { worldCopyJump: true, minZoom: 2, maxZoom: 7, zoomSnap: 0.5, maxBounds: [[-80, -220], [84, 220]], attributionControl: true }).setView(center, zoom);
  document.getElementById(id).style.background = pal.sea;
  map.attributionControl.addAttribution('Boundaries: <a href="https://www.naturalearthdata.com/">Natural Earth</a> (public domain)');
  const layerByCode = {};
  const base = { color: pal.line, weight: 0.8, fillColor: pal.land, fillOpacity: 1 };
  const polys = L.geoJSON(await boundaries(), {
    style: () => base,
    onEachFeature: (f, layer) => {
      layerByCode[f.properties.c] = layer;
      layer.on({ mouseover: () => layer.setStyle({ fillColor: pal.hover, weight: 1.4 }), mouseout: () => polys.resetStyle(layer), click: () => onCountry?.(f.properties.c, f.properties.n) });
      layer.bindTooltip(f.properties.n, { sticky: true, direction: "top", opacity: 0.95 });
    },
  }).addTo(map);
  return { map, polys, layerByCode };
}

export async function mapView(el) {
  setTitle("World map");
  el.innerHTML = `<div class="map-layout"><div style="position:relative"><div class="map-filters" role="group" aria-label="Filter by category">${FILTERS.map(([k, l]) => `<button class="chip ${k === "" ? "on" : ""}" data-f="${k}">${l}</button>`).join("")}</div><div id="map" role="application" aria-label="Interactive world news map"></div></div>
    <aside class="map-panel" id="panel"><div class="inner"><span class="kicker">Global news explorer</span><h2 style="margin:6px 0 8px">Pick a country</h2><p class="muted" style="font-size:.9rem">Click a country, or a numbered marker, to read what's being reported. Use the filters to focus on a category.</p><div id="legend" style="margin-top:18px"></div></div><div class="map-note" id="note"></div></aside></div>`;
  const { map, polys, layerByCode } = await baseMap("map", { onCountry: (c, n) => selectCountry(c, n) });
  let markers = L.layerGroup().addTo(map), data = null, cat = "", byCountry = {};

  function popup(m) {
    const s = m.stories[0];
    return `<div class="pop">${s.image ? `<img src="${esc(s.image)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}<div class="pb"><div class="loc">📍 ${esc(m.name)} · approximate (country level)</div><h4>${esc(s.title)}</h4><div class="meta"><span class="pub">${esc(s.source)}</span><span class="dot"></span>${timeAgo(s.published_at)}</div>
      <p style="margin-top:8px"><a class="btn sm primary" href="#/article/${s.id}">Read story</a> <a class="btn sm" href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">Original ↗</a></p>
      ${m.stories.length > 1 ? `<div class="more">${m.stories.slice(1, 3).map((x) => `<div><a href="#/article/${x.id}">${esc(x.title)}</a></div>`).join("")}<div style="margin-top:6px"><a href="#/country/${m.country}" style="color:var(--accent-ink);font-weight:600">All ${m.count} stories from ${esc(m.name)} →</a></div></div>` : ""}</div></div>`;
  }
  function draw() {
    markers.clearLayers(); byCountry = {};
    data.markers.forEach((m) => {
      byCountry[m.country] = m;
      const hot = m.count >= 8;
      const icon = L.divIcon({ className: "", html: `<div class="mk ${hot ? "hot" : ""}">${m.count}</div>`, iconSize: [30, 30], iconAnchor: [15, 15] });
      L.marker([m.lat, m.lng], { icon, title: `${m.name}: ${m.count} stories` }).addTo(markers).bindPopup(popup(m), { maxWidth: 300, minWidth: 280 }).on("click", () => panelFor(m.country, m.name));
    });
    $("#note").textContent = data.note;
    $("#legend").innerHTML = `<div class="kicker" style="margin-bottom:8px">Most covered right now</div>` + data.markers.slice(0, 10).map((m) => `<button class="menu-item" data-c="${m.country}" style="padding:7px 4px"><span class="mk ${m.count >= 8 ? "hot" : ""}" style="width:26px;height:26px;line-height:26px;font-size:.68rem;flex:none">${m.count}</span><span>${esc(m.name)}<small>${esc(m.stories[0].title.slice(0, 70))}${m.stories[0].title.length > 70 ? "…" : ""}</small></span></button>`).join("");
    $$("[data-c]", $("#legend")).forEach((b) => b.addEventListener("click", () => { const m = byCountry[b.dataset.c]; map.flyTo([m.lat, m.lng], 4, { duration: 0.8 }); panelFor(m.country, m.name); }));
  }
  async function panelFor(code, name) {
    const d = await api(`/api/country/${code}`);
    const stories = (cat ? (await api(`/api/articles?country=${code}&category=${cat}&limit=10&hours=96`)) : d.latest.slice(0, 10));
    $("#panel .inner").innerHTML = `<span class="kicker">Country</span><h2 style="margin:6px 0 4px">${esc(name)}</h2>
      <div style="display:flex;gap:8px;margin:10px 0 16px"><button class="btn sm ${isFollowing("country", code) ? "primary" : ""}" id="mf">${isFollowing("country", code) ? "Following" : "Follow"}</button><a class="btn sm" href="#/country/${code}">Country page</a><button class="btn sm ai" id="ma">${I.spark} Ask AI</button></div>
      ${stories.length ? stories.map((a) => card(a, "row")).join("") : `<p class="muted">No ${cat ? "matching " : ""}stories tagged to ${esc(name)} right now.</p>`}
      <p style="margin-top:16px"><a href="#" id="back" style="color:var(--accent-ink);font-size:.85rem;font-weight:600">← Back to overview</a></p>`;
    $("#mf").onclick = async (e) => { const on = await toggleFollow("country", code); e.target.className = "btn sm " + (on ? "primary" : ""); e.target.textContent = on ? "Following" : "Follow"; };
    $("#ma").onclick = async () => (await import("./ai.js")).openDrawer({ prefill: `What is the latest news from ${name}?`, send: true });
    $("#back").onclick = (e) => { e.preventDefault(); draw(); $("#panel .inner").innerHTML = `<span class="kicker">Global news explorer</span><h2 style="margin:6px 0 8px">Pick a country</h2><div id="legend"></div>`; load(); };
  }
  function selectCountry(code, name) {
    const l = layerByCode[code]; if (l) map.fitBounds(l.getBounds(), { maxZoom: 5, padding: [40, 40] });
    panelFor(code, name);
  }
  async function load() {
    data = await api(`/api/map?${cat ? "category=" + cat : ""}`);
    draw();
  }
  $$("[data-f]", el).forEach((b) => b.addEventListener("click", () => { cat = b.dataset.f; $$("[data-f]", el).forEach((x) => x.classList.toggle("on", x === b)); $("#panel .inner").innerHTML = `<span class="kicker">Global news explorer</span><h2 style="margin:6px 0 8px">${cat ? FILTERS.find((f) => f[0] === cat)[1] : "All news"}</h2><div id="legend"></div>`; load(); }));
  await load();
  setTimeout(() => map.invalidateSize(), 200);
  return () => map.remove();
}
