/* Eerst het netwerk, en zonder verbinding de laatst bekende versie. */
const NAAM = 'radar-1';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(NAAM).then(c => c.addAll(['./', 'style.css', 'app.js', 'font/montserrat-latin-wght-normal.woff2', 'icon-192.png']))) });
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== NAAM).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const sleutel = u.origin + u.pathname;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const k = r.clone(); caches.open(NAAM).then(c => c.put(sleutel, k)) } return r }).catch(async () => (await caches.match(sleutel)) || Response.error()));
});
