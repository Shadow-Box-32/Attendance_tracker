// Pages always come from the server so figures are never stale.
self.addEventListener("install", e => e.waitUntil(caches.open("v1").then(c => c.add("/static/offline.html"))));
self.addEventListener("fetch", e => {
  if (e.request.mode === "navigate")
    e.respondWith(fetch(e.request).catch(() => caches.match("/static/offline.html")));
});
