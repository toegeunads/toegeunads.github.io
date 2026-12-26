/* 덴티체크 환자용 서비스 워커: 앱 파일은 캐시(오프라인), DB 요청은 항상 네트워크 */
const CACHE = 'denticheck-patient-v28';
const ASSETS = ['./', './index.html', './manifest.json', './icons/icon-192.png', './icons/icon-512.png', './img/mascot.png', './img/logo-mark.png', './img/logo-mark-white.png', './vendor/jsQR.js'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request; const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return; // Firebase 등 외부 요청은 건드리지 않음
  // 네트워크 우선 → 새 버전이 올라가면 바로 반영, 오프라인이면 캐시
  // 항상 서버에 새 버전이 있는지 확인(브라우저 캐시 10분 무시)
  e.respondWith(fetch(req.url, { cache: 'no-cache', credentials: 'same-origin' }).then(res => {
    if (res && res.ok) { const cp = res.clone(); caches.open(CACHE).then(c => c.put(url.pathname, cp)); }
    return res;
  }).catch(() => caches.match(req, { ignoreSearch: true }).then(r => r || caches.match('./index.html'))));
});
