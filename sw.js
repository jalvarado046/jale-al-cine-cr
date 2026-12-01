/* Service worker: app disponible sin conexión con la última cartelera descargada. */
const VERSION = "jale-v3";
const SHELL = ["./", "index.html", "styles.css", "app.js", "manifest.webmanifest", "icons/jab-logo-claro.svg", "icons/jale-logo-claro.png",
  "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png", "icons/favicon-32.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;

  // App y datos (mismo sitio): primero la red, así siempre ves lo último;
  // sin conexión, la copia guardada.
  if (url.origin === location.origin) {
    const clave = url.origin + url.pathname; // ignora ?t= del botón Refrescar
    e.respondWith(
      fetch(e.request).then((r) => {
        if (r.ok) { const copia = r.clone(); caches.open(VERSION).then((c) => c.put(clave, copia)); }
        return r;
      }).catch(() => caches.match(clave).then((g) => g || caches.match(e.request)))
    );
    return;
  }

  // Fuentes de Google: caché primero (casi nunca cambian).
  if (url.hostname.endsWith("gstatic.com") || url.hostname.endsWith("googleapis.com")) {
    e.respondWith(
      caches.match(e.request).then((guardada) => {
        const red = fetch(e.request).then((r) => {
          if (r.ok || r.type === "opaque") caches.open(VERSION).then((c) => c.put(e.request, r.clone()));
          return r;
        }).catch(() => guardada);
        return guardada || red;
      })
    );
  }
});
