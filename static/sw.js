// WORLDVIEW service worker: always try the network first (so you never see stale code or news),
// and fall back to the last good copy when you're offline.
const V = "wv-v1";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== V).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET") return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;                       // never touch third-party requests
  if (u.pathname.startsWith("/api/ai") || u.pathname.startsWith("/api/me") || u.pathname.startsWith("/api/junior/parent")) return;
  e.respondWith(
    fetch(r)
      .then((res) => { if (res.ok) { const c = res.clone(); caches.open(V).then((x) => x.put(r, c)); } return res; })
      .catch(() => caches.match(r).then((m) => m || (r.mode === "navigate" ? caches.match(self.registration.scope) : Response.error())))
  );
});
