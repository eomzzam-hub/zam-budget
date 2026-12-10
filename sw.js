// ZAM — Service Worker
// 홈화면 앱 설치 조건을 채우고, 인터넷이 없어도 마지막 화면을 보여 준다.
// app-build(색인 HTML)가 바뀌면 CACHE 이름도 함께 바꿔 예전 화면이 남지 않게 한다.
var CACHE = 'zam-budget-v14';
var ASSETS = ['./', './index.html', './manifest.json', './icon-192.png', './icon-512.png', './twins-logo.png'];

self.addEventListener('install', function (e) {
  self.skipWaiting();
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      return c.addAll(ASSETS);
    }).catch(function () {})
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        return k === CACHE ? null : caches.delete(k);
      }));
    }).then(function () {
      return self.clients.claim();
    })
  );
});

// 네트워크 우선 — 새로 배포한 화면이 바로 보이게 한다. 끊기면 캐시로 대신한다.
self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  e.respondWith(
    fetch(req).then(function (res) {
      if (res && res.status === 200 && res.type === 'basic') {
        var copy = res.clone();
        caches.open(CACHE).then(function (c) { c.put(req, copy); }).catch(function () {});
      }
      return res;
    }).catch(function () {
      return caches.match(req).then(function (hit) {
        if (hit) return hit;
        if (req.mode === 'navigate') return caches.match('./index.html');
        return Response.error();
      });
    })
  );
});
