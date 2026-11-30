// Rebranch offline reopen. App files: network first, cached copy when offline.
// CDN libraries (Firebase SDK, MediaPipe code and models): cache first, kept after first use.
// Library icons ship with the app. The body illustration is cached first; YouTube playback needs internet.
// Never caches POST requests (AI calls, App Check), so nothing personal is stored here.
const VERSION = 'rb-2026-12-01w';
const BODY_IMAGE = './img/body-front.png';
const BODY_IMAGE_URL = new URL(BODY_IMAGE, self.registration.scope).href;
const EX_ART = ['./img/ex/0lA0na1RtlY.webp','./img/ex/0xd5KRCQP-s.webp','./img/ex/5sBymVOVS-A.webp','./img/ex/EP7-5RBSAjk.webp','./img/ex/Fsx21fbpV2o.webp','./img/ex/HTVVv4ESgms.webp','./img/ex/Ku5nQfhHDh8.webp','./img/ex/LjGn0FWI-8k.webp','./img/ex/Ta4Ht6iTEnE.webp','./img/ex/VB8doGLjRD8.webp','./img/ex/WLjOoQUgWs4.webp','./img/ex/WmOeBJ5j_A4.webp','./img/ex/X6Zo1v8YvGc.webp','./img/ex/YGasa-euqaA.webp','./img/ex/_vE4KzbYgBQ.webp','./img/ex/fmIrB-hZLSk.webp','./img/ex/h2-kEXSFPkU.webp','./img/ex/jV9wSXIBSB0.webp','./img/ex/k0CiPLyBHE4.webp','./img/ex/k2kjIE4BgcY.webp','./img/ex/mglfVFrK2ZI.webp','./img/ex/p11kGGFHfVY.webp','./img/ex/rAMPY8lAbfY.webp','./img/ex/snreku7MYSE.webp','./img/ex/tXQUxJH_BGI.webp','./img/ex/xIqtYqa1_Os.webp','./img/ex/xKfT6Tp843Q.webp','./img/ex/y5o3kTxn-aM.webp'];  // Library illustrations, small enough to keep offline
const APP = ['./', './index.html', './voice-orb.js', BODY_IMAGE, ...EX_ART, '../ai/rebranch-ai.js', '../ai/rebranch-ai.mock.js', '../ai/client.js', '../ai/schemas.js', '../ai/config.js'];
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
