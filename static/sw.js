// Service worker for the installable web app. Served at /sw.js so it controls the whole site.
//
// Pages: network first, so a new deploy shows up at once; the cached copy is used offline.
// Styles, scripts, icons: cache first (their URLs carry a ?v= version, so updates get new URLs).
// Never cached: the API (live answers), the demo video (large, streamed in ranges) and the
// extension zip (always the latest).
const CACHE = "bhashify-v23";
const SHELL = [
  "/",
  "/static/style.css?v=26",
  "/static/app.js?v=21",
  "/static/demo-poster.jpg",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/manifest.webmanifest",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

const NEVER = [/^\/api\//, /^\/download\//, /\.mp4$/, /^\/docs/];

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || NEVER.some((re) => re.test(url.pathname))) return;

  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put("/", copy));
          return res;
        })
        .catch(() => caches.match("/")),
    );
    return;
  }

  event.respondWith(
    caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok && url.pathname.startsWith("/static/")) {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy));
      }
      return res;
    })),
  );
});
