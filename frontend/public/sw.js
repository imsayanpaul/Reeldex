// Only static reader assets. Never put a navigation URL, magic link or API reply in Cache Storage.
const VERSION = 'reeldex-reader-1';
const files = ['/offline.html', '/assets/reeldex-fold.svg'];
self.addEventListener('install', event => event.waitUntil(
  caches.open(VERSION).then(cache => cache.addAll(files)).then(() => self.skipWaiting())
));
self.addEventListener('activate', event => event.waitUntil((async () => {
  const names = await caches.keys();
  await Promise.all(names.filter(k => k.startsWith('reeldex-reader-') && k !== VERSION).map(k => caches.delete(k)));
  await self.clients.claim();
})()));
self.addEventListener('fetch', event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin || url.search) return;
  if (files.includes(url.pathname)) {
    event.respondWith(caches.match(url.pathname).then(hit => hit || fetch(req)));
  } else if (req.mode === 'navigate' && url.pathname === '/') {
    event.respondWith(fetch(req).catch(() => caches.match('/offline.html')));
  }
});
