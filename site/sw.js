// Service worker: giữ giao diện và bản tin gần nhất để mở được khi không có mạng.
const VERSION = 'v5';
const SHELL = `shell-${VERSION}`;
const DATA = 'data';
const SHELL_FILES = ['./', 'index.html', 'style.css', 'app.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(SHELL_FILES.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== SHELL && k !== DATA).map(k => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;

  // Dữ liệu (bản tin, danh sách máy): ưu tiên mạng, mất mạng thì dùng bản đã lưu.
  const dataFile = url.pathname.match(/\/data\/(\w+)\.json$/);
  if (dataFile) {
    const key = dataFile[1];
    e.respondWith((async () => {
      const cache = await caches.open(DATA);
      try {
        const res = await fetch(e.request);
        if (res.ok) await cache.put(key, res.clone());
        return res;
      } catch {
        const cached = await cache.match(key);
        if (!cached) throw new Error('offline');
        const headers = new Headers(cached.headers);
        headers.set('x-from-cache', '1');
        return new Response(cached.body, { status: 200, headers });
      }
    })());
    return;
  }

  // Giao diện: trả ngay bản lưu, đồng thời cập nhật ngầm.
  e.respondWith((async () => {
    const cache = await caches.open(SHELL);
    const cached = await cache.match(e.request, { ignoreSearch: true });
    const network = fetch(e.request).then(res => {
      if (res.ok) cache.put(e.request, res.clone());
      return res;
    }).catch(() => cached);
    return cached || network;
  })());
});
