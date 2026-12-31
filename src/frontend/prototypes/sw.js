/* StockAgent service worker
 * Goals: make the app installable (PWA/TWA) and work offline as a shell,
 * WITHOUT ever serving stale live market data.
 *   - the app's own files    -> network-first, fall back to the newest copy had
 *   - built files (/assets/) -> the kept copy: a file's name is its bytes
 *   - navigations            -> network-first, fall back to the newest page had
 *   - every other same-origin GET (API, account, streaming) -> not intercepted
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
// v20 (FIX-062): a deploy reaches the phone on the first open. The app's files come
// from the network first; they were served from this cache, which a new version
// refilled with the browser's own old copies. Only the app's files are cached now:
// /auth/me and /auth/invites no longer are (B-179). A server error (a deploy under
// way) is answered from the cache too.
// v21 (PORT-UI-3): the Portfolio screen opens with "are we beating the Nifty?" (its own
// portfolio-compare.jsx); drop the cached screen and stylesheet without it.
// v22 (PORT-UI-4): the Portfolio screen's "are the newer picks better than the Nifty?"; drop the
// cached screen and stylesheet without it.
// v23 (FIX-066): Settings' "Change password" and the sign-in screen's own reason for a refused
// code or a sign-in wait; drop the cached screens without them.
// v24 (PR-020): the Portfolio screen's "The record, on one page" (its own record-view.jsx); drop
// the cached screen and stylesheet without it.
// v25 (FIX-101): the screens open from stored prices, each with its date; drop the cached
// screens that show none.
// v26 (SA-028): the client is compiled ahead. The build (scripts/frontend/build.mjs) names each
// script by a hash of its bytes under /assets/, lists those names below and adds a hash of the
// whole build to VERSION. A page and its files are then of one build: an /assets/ file never
// changes, so it is answered from the cache, and the page kept for offline is the one installed
// with its files.
// v27 (FIX-097): the last review's card names top-ups, and no rule code is shown; drop the
// cached screens that said "Bought nothing".
const VERSION = 'v27';
const SHELL_CACHE = `sa-shell-${VERSION}`;
const RUNTIME_CACHE = `sa-runtime-${VERSION}`;
const ASSETS = '/assets/'; // the build's files, each named by its own bytes

const SHELL = [
  '/', '/index.html', '/styles.css', '/manifest.json',
  '/chat-markdown.js',
  '/data.jsx', '/hooks.jsx', '/icons.jsx', '/sphere.jsx', '/auth.jsx', '/home.jsx',
  '/portfolio-compare.jsx', '/portfolio.jsx', '/record-view.jsx', '/ideas.jsx', '/brief-view.jsx', '/digest-view.jsx', '/weekly-view.jsx',
  '/inbox.jsx', '/settings.jsx',
  '/icons/pwa-192x192.png', '/icons/pwa-512x512.png', '/icons/pwa-maskable-512x512.png',
  '/icons/apple-touch-icon.png', '/icons/favicon-32x32.png',
];

// Always hit the network for these (live data / docs) — never cache.
const API_PREFIXES = [
  '/api', '/ui', '/analyse', '/history', '/health', '/ready', '/tickers',
  '/scheduler', '/analytics', '/ws', '/docs', '/redoc', '/openapi.json',
  '/delivery', '/portfolio', '/discovery',
];

// The app's own files, by name: everything else same-origin is data.
// A built worker lists files under /assets/; the source one, the .jsx files.
const BUILT = SHELL.some((u) => u.startsWith(ASSETS));

const APP_FILE = /\.(?:jsx?|css|png|svg|ico|woff2?|webmanifest)$|^\/manifest\.json$/;
const NETWORK_WAIT_MS = 4000; // a slow network: the cached copy after this long

const cachedCopy = (key) => caches.match(key).catch(() => undefined);

// Whether an answer under /assets/ is the file it is named for. The image before SA-028 has no such
// files and answers their names with its page and status 200. A kept copy is never asked for again,
// so that page, once kept as a script, would leave the app blank until the next build.
const isBuiltFile = (res) => res.status === 200
  && /javascript|css/.test(res.headers.get('content-type') || '');
const isAsset = (key) => new URL(key.url || key, self.location).pathname.startsWith(ASSETS);

// Keep the newest copy of an app file in the one cache they live in, for when the network
// gives none.
function keep(key, res) {
  if (isAsset(key) ? isBuiltFile(res) : res.status === 200) {
    const copy = res.clone();
    safeOpen(SHELL_CACHE).then((cache) => cache && cache.put(key, copy)).catch(() => {});
  }
  return res;
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE)
      // 'reload': past the browser's own HTTP cache, which may hold the old files. A file under
      // /assets/ cannot be an old one under its name, so the copy the page just fetched will do.
      .then((cache) => cache.addAll(SHELL.map((u) => new Request(u, u.startsWith(ASSETS) ? {} : { cache: 'reload' })))
        .then(() => Promise.all(SHELL.filter(isAsset).map((u) => cache.match(u))))
        .then((kept) => (kept.every(isBuiltFile) ? undefined : caches.delete(SHELL_CACHE))))
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting()) // don't block install if an asset 404s
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    wholeOrSource()
      .then((whole) => (whole ? caches.keys() : []))
      .then((keys) => {
        const old = keys.filter((k) => k !== SHELL_CACHE && k !== RUNTIME_CACHE);
        return Promise.all(old.map((k) => caches.delete(k)))
          .then(() => old.some((k) => k.startsWith('sa-shell-')));
      })
      .catch(() => false) // a broken CacheStorage must never block activation
      .then((upgraded) => self.clients.claim().then(() => (upgraded ? reopen() : undefined)))
  );
});

// Whether the older caches may go. A built version whose files did not all arrive (a deploy
// under way, the network lost) has no page of its own: the last whole one stays for offline.
function wholeOrSource() {
  if (!BUILT) return Promise.resolve(true);
  return safeOpen(SHELL_CACHE)
    .then((cache) => cache && cache.match('/index.html'))
    .then((hit) => !!hit)
    .catch(() => false);
}

// An open app that an older version started runs the old files: open it again, once, on
// the new ones. The query makes it a real load (the same address with a #/inbox link would
// only scroll), and index.html ignores it.
function reopen() {
  return self.clients.matchAll({ type: 'window' }).then((wins) => {
    wins.forEach((w) => {
      const url = new URL(w.url);
      if (url.searchParams.get('app') === VERSION) return;
      url.searchParams.set('app', VERSION);
      w.navigate(url.href).catch(() => {}); // not waited for: the load waits for this activation
    });
  });
}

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
    event.respondWith(openPage(req, url.pathname));
    return;
  }
  if (url.pathname.startsWith(ASSETS)) {
    event.respondWith(keptFirst(req));
    return;
  }
  if (APP_FILE.test(url.pathname)) event.respondWith(networkFirst(req));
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

// A file named by its bytes: the kept copy is the file. An older version's cache is looked in too,
// and its worker kept any answer.
function keptFirst(req) {
  return caches.match(req, { ignoreVary: true }).catch(() => undefined)
    .then((hit) => (hit && isBuiltFile(hit) ? hit : fetch(req).then((res) => keep(req, res))));
}

// The app's page: from the network, else the newest one had. By address, not `req`: Chromium
// answers a navigation's own request from its HTTP cache even with 'no-cache'. 'manual' hands
// a redirect back to the browser, which a navigation needs.
function openPage(req, pathname) {
  return fetch(req.url, { cache: 'no-cache', redirect: 'manual' }).then(
    (res) => {
      if (res.status >= 500) return cachedCopy('/index.html').then((hit) => hit || res);
      // A built page is not kept here: the kept one is the one installed with all its files, and a
      // newer page brings a newer worker, which installs the pair.
      return !BUILT && (pathname === '/' || pathname === '/index.html') ? keep('/index.html', res) : res;
    },
    () => cachedCopy('/index.html').then((hit) => hit || Response.error())
  );
}

// The newest file when the network answers in time, else the cached copy; with neither, the
// network's own answer, however late. 'no-cache' asks the server even when the browser holds
// a copy it thinks is fresh: an unchanged file costs a 304.
function networkFirst(req) {
  const cached = cachedCopy(req);
  const network = fetch(req, { cache: 'no-cache' }).then((res) => (
    res.status >= 500 ? cached.then((hit) => hit || res) : keep(req, res)
  ));
  const late = new Promise((resolve) => setTimeout(resolve, NETWORK_WAIT_MS))
    .then(() => cached).then((hit) => hit || network);
  return Promise.race([network, late]).catch(() => cached.then((hit) => hit || network));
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
