/* StockAgent service worker
 * Goals: make the app installable (PWA/TWA) and work offline as a shell,
 * WITHOUT ever serving stale live market data.
 *   - API / streaming paths  -> network only (not intercepted, never cached)
 *   - navigations            -> network-first, fall back to cached shell
 *   - same-origin static GET -> stale-while-revalidate
 *   - cross-origin CDN libs  -> cache-first
 */
// v7: home.jsx now passes the session token as a WebSocket subprotocol, so the
// cached shell must refresh or /ws/stream is rejected until revalidation.
// v8 (SA-001): chat Markdown is sanitized by chat-markdown.js; drop the cached
// pre-fix sphere.jsx and the unpinned marked@12 CDN entry.
// v9 (PR-001): data.jsx no longer carries sample market data (demo-fixtures.js
// does, for ?demo=1 only); drop the cached screens that still show it.
// v11 (PR-040): members see Today, Portfolio and Ask. The operator screens'
// files are the owner's only and are not listed here (index.html requests
// them for the owner); demo-fixtures.js is requested only with ?demo=1.
// v12 (PR-045, PR-046): the portfolio screen's trade history and last-review card,
// and the chat's "Ask why" question; drop the cached screens that lack them.
// v13 (PR-007): the plain words of each trade, holding and review; drop the
// cached screens that show the audit text alone.
// v14 (PR-008): the brief opens with "Your stocks" and follows the text and
// HTML briefs' order; drop the cached brief view without it.
// v15 (PR-010): the Ideas screen, plain words in member copy and each holding's written
// case; drop the cached screens without them.
// v16 (FIX-054): room under each page on a phone, so the chat orb does not cover
// its last button; drop the cached stylesheet without it.
// v17 (Portfolio-load FIX): the screen's five reads go out together; drop the cached
// Portfolio screen that waited on them one by one.
// v18 (PORT-UI-1): holdings as compact rows that open, other sections folded; drop the
// cached stylesheet and screen without them.
const VERSION = 'v19';
const SHELL_CACHE = `sa-shell-${VERSION}`;
const RUNTIME_CACHE = `sa-runtime-${VERSION}`;

const SHELL = [
  '/', '/index.html', '/styles.css', '/manifest.json',
  '/chat-markdown.js',
  '/data.jsx', '/hooks.jsx', '/icons.jsx', '/sphere.jsx', '/auth.jsx', '/home.jsx',
  '/portfolio.jsx', '/ideas.jsx', '/brief-view.jsx', '/digest-view.jsx', '/weekly-view.jsx',
  '/inbox.jsx', '/settings.jsx',
  '/icons/pwa-192x192.png', '/icons/pwa-512x512.png', '/icons/pwa-maskable-512x512.png',
  '/icons/apple-touch-icon.png', '/icons/favicon-32x32.png',
];

// Always hit the network for these (live data / docs) — never cache.
const API_PREFIXES = [
  '/api', '/ui', '/analyse', '/history', '/health', '/tickers',
  '/scheduler', '/analytics', '/ws', '/docs', '/redoc', '/openapi.json',
  '/delivery', '/portfolio', '/discovery',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE)
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting()) // don't block install if an asset 404s
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== SHELL_CACHE && k !== RUNTIME_CACHE).map((k) => caches.delete(k))
      ))
      .catch(() => {}) // a broken CacheStorage must never block activation
      .then(() => self.clients.claim())
  );
});

// CacheStorage can fail wholesale at runtime (Android storage corruption /
// eviction: "UnknownError: Unexpected internal error"). Every cache op below
// therefore degrades to plain network instead of rejecting respondWith() —
// otherwise ONE broken cache blanks the whole app even when the network is
// fine (reproduced 2026-07-24: notification tap → blank page).
function safeOpen(name) {
  return caches.open(name).catch(() => null);
}

function isApi(pathname) {
  return API_PREFIXES.some((p) => pathname === p || pathname.startsWith(p + '/'));
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return; // POST etc. (API) -> default network
  const url = new URL(req.url);

  if (url.origin !== self.location.origin) {
    event.respondWith(cacheFirst(req));
    return;
  }
  if (isApi(url.pathname)) return; // live data -> default network, never cached

  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req).catch(() =>
        caches.match('/index.html')
          .catch(() => undefined)
          .then((cached) => cached || Response.error())
      )
    );
    return;
  }
  event.respondWith(staleWhileRevalidate(req));
});

function cacheFirst(req) {
  return safeOpen(RUNTIME_CACHE).then((cache) => {
    if (!cache) return fetch(req);
    return cache.match(req)
      .catch(() => undefined)
      .then((cached) =>
        cached || fetch(req).then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            cache.put(req, copy).catch(() => {});
          }
          return res;
        })
      );
  });
}

function staleWhileRevalidate(req) {
  return safeOpen(RUNTIME_CACHE).then((cache) => {
    if (!cache) return fetch(req);
    return cache.match(req)
      .catch(() => undefined)
      .then((cached) => {
        const network = fetch(req)
          .then((res) => {
            if (res && res.status === 200) {
              const copy = res.clone();
              cache.put(req, copy).catch(() => {});
            }
            return res;
          })
          .catch(() => cached);
        return cached || network;
      });
  });
}

/* Compass Phase C — web-push (M4 proactive delivery).
 * Payload: {"title": ..., "body": ..., "url": ...} from core/delivery/channels.py */
self.addEventListener('push', (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; }
  catch (e) { data = { body: event.data ? event.data.text() : '' }; }
  event.waitUntil(self.registration.showNotification(data.title || 'StockAgent', {
    body: data.body || '',
    icon: '/icons/pwa-192x192.png',
    badge: '/icons/pwa-192x192.png',
    data: { url: data.url || '/' },
  }));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || '/';
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((wins) => {
      for (const w of wins) {
        if ('focus' in w) {
          // Warm tap: tell the open app where to go, then bring it forward.
          w.postMessage({ type: 'sa-open', url });
          return w.focus();
        }
      }
      return clients.openWindow(url);
    })
  );
});
