const CACHE_NAME = "az-wine-diary-v20261227b";
const PRECACHE_URLS = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./terroir_atlas_geojson.js?v=20261227b",
  "./vendor/leaflet/leaflet.css",
  "./vendor/leaflet/leaflet.js",
  "./vendor/jsQR.min.js",
  "./vendor/zxing.min.js",
  "./vendor/tesseract.min.js",
  "./img/pwa-icon-192.png",
  "./img/pwa-icon-512.png",
  "./img/apple-touch-icon.png"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // Never intercept cross-origin live APIs (GitHub API, Vivino Algolia, Jina, OpenFoodFacts, map tiles)
  if (url.origin !== self.location.origin) return;

  // Network-first for wines_data.json and HTML navigation so online sessions always get fresh data
  if (url.pathname.endsWith("/wines_data.json") || req.mode === "navigate" || url.pathname.endsWith("/index.html")) {
    event.respondWith(
      fetch(req)
        .then(resp => {
          if (resp && resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(url.pathname.endsWith("/wines_data.json") ? "./wines_data.json" : req, copy));
          }
          return resp;
        })
        .catch(() => caches.match(url.pathname.endsWith("/wines_data.json") ? "./wines_data.json" : "./index.html"))
    );
    return;
  }

  // Stale-while-revalidate for static local assets (GeoJSON cadastre, vendor libs, fonts, bottle photos)
  event.respondWith(
    caches.match(req).then(cached => {
      const netFetch = fetch(req)
        .then(resp => {
          if (resp && resp.ok) {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(req, copy));
          }
          return resp;
        })
        .catch(() => cached);
      return cached || netFetch;
    })
  );
});
