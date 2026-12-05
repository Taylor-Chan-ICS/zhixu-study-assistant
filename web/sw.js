'use strict';

// FastAPI inserts the revision and the public assets from index.html.
const CACHE_PREFIX = 'zhixu-pwa-';
const CACHE = CACHE_PREFIX + '__PWA_REVISION__';
const OFFLINE = '/offline.html';
const ASSETS = new Set(__PWA_ASSETS__);

self.addEventListener('install', event => {
  const precache = [...ASSETS, OFFLINE].map(url => new Request(url, {
    cache: 'reload',
    credentials: 'omit',
    redirect: 'error',
  }));
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(precache)));
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(name => name.startsWith(CACHE_PREFIX) && name !== CACHE)
      .map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener('message', event => {
  if (event.data === 'activate-update') event.waitUntil(self.skipWaiting());
});

async function fetchPage(request) {
  try {
    const response = await fetch(request);
    if (![502, 503, 504].includes(response.status)) return response;
  } catch {
    // A cold start always uses a public offline page.
  }
  return (await caches.open(CACHE)).match(OFFLINE).then(response => response ||
    new Response('暂时无法连接。请检查网络后重试。', {
      status: 503, headers: {'Content-Type': 'text/plain; charset=utf-8'},
    }));
}

async function fetchAsset(request) {
  try {
    return await fetch(request);
  } catch {
    const response = await (await caches.open(CACHE)).match(request);
    return response || Response.error();
  }
}

self.addEventListener('fetch', event => {
  const {request} = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin || request.headers.has('range')) return;
  if (request.mode === 'navigate' && url.pathname === '/') {
    event.respondWith(fetchPage(request));
  } else if (!url.search && ASSETS.has(url.pathname)) {
    event.respondWith(fetchAsset(request));
  }
});
