/* CONVOY offline tile cache — cache-first for map tiles, manual retention policy (>=15h, with user prompt) */
const CACHE = 'convoy-tiles-v1';
const TILE_HOSTS = [
  'server.arcgisonline.com',
  'services.arcgisonline.com',
  'tile.openstreetmap.de'
];
const META = 'convoy_cache_meta_v1';  // localStorage in clients; SW only holds a mirror for prompt flows

self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => {
  e.waitUntil(clients.claim());
});

function isTile(url) {
  return TILE_HOSTS.some(h => url.includes(h)) && /\/tile\/|\.png$|\.jpg$/.test(url);
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = req.url;
  if (!isTile(url)) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const hit = await cache.match(req);
    if (hit) {
      // refresh in background (stale-while-revalidate) when network is available
      e.waitUntil(fetch(req).then(r => { if (r.ok) cache.put(req, r.clone()); }).catch(() => {}));
      return hit;
    }
    try {
      const r = await fetch(req);
      if (r.ok) cache.put(req, r.clone());
      return r;
    } catch (err) {
      return new Response(new Blob([TILE_FALLBACK]), {status: 200, headers: {'Content-Type': 'image/png'}});
    }
  })());
});

// 1x1 grey PNG placeholder for offline misses
const TILE_FALLBACK_B64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mPcuHFjPQAFkgLbu9CvogAAAABJRU5ErkJggg==';
const TILE_FALLBACK = Uint8Array.from(atob(TILE_FALLBACK_B64), c => c.charCodeAt(0));

// Message API: prefetch list of tile URLs; delete cache
self.addEventListener('message', e => {
  const d = e.data || {};
  if (d.type === 'PREFETCH') {
    e.waitUntil((async () => {
      const cache = await caches.open(CACHE);
      let done = 0;
      for (const u of d.urls) {
        try {
          const r = await fetch(u);
          if (r.ok) { await cache.put(u, r); done++; }
        } catch (err) { /* offline — skip */ }
        if (d.batch && done >= d.batch) break;
      }
      const cs = await self.clients.matchAll();
      cs.forEach(c => c.postMessage({type: 'PREFETCH_DONE', done, total: d.urls.length}));
    })());
  }
  if (d.type === 'CLEAR_CACHE') {
    e.waitUntil(caches.delete(CACHE));
  }
  if (d.type === 'CACHE_STATS') {
    e.waitUntil((async () => {
      const cache = await caches.open(CACHE);
      const keys = await cache.keys();
      const cs = await self.clients.matchAll();
      cs.forEach(c => c.postMessage({type: 'CACHE_STATS', count: keys.length}));
    })());
  }
});
