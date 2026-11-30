// Rebranch offline reopen. App files: network first, cached copy when offline.
// CDN libraries (Firebase SDK, MediaPipe code and models): cache first, kept after first use.
// Library icons ship with the app. The body illustration is cached first; YouTube playback needs internet.
// Never caches POST requests (AI calls, App Check), so nothing personal is stored here.
const VERSION = 'rb-2026-11-30f';
const BODY_IMAGE = './img/body-front.png';
const BODY_IMAGE_URL = new URL(BODY_IMAGE, self.registration.scope).href;
const APP = ['./', './index.html', './voice-orb.js', BODY_IMAGE, './test-sheets/example-plan.svg', '../ai/rebranch-ai.js', '../ai/rebranch-ai.mock.js', '../ai/client.js', '../ai/schemas.js', '../ai/config.js'];
const CDN = ['www.gstatic.com', 'cdn.jsdelivr.net', 'storage.googleapis.com'];

self.addEventListener('install', e => {
  self.skipWaiting();
  e.waitUntil(caches.open(VERSION).then(c => Promise.all(APP.map(u => c.add(u).catch(() => {})))));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET') return;
  if (url.href === BODY_IMAGE_URL) {
    e.respondWith(caches.open(VERSION).then(async cache => {
      const hit = await cache.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok) await cache.put(req, res.clone()).catch(() => {});
      return res;
    }));
    return;
  }
  if (url.origin === location.origin) {
    e.respondWith(fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(VERSION).then(c => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req, { ignoreSearch: true }).then(r => r || (req.mode === 'navigate' ? caches.match('./index.html') : Response.error()))));
    return;
  }
  if (CDN.includes(url.hostname)) {
    e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
      if (res.ok || res.type === 'opaque') { const copy = res.clone(); caches.open(VERSION).then(c => c.put(req, copy)); }
      return res;
    })));
  }
});
