/* 09-Dec-2026 pulse-defcache.js: one fetch of a dashboard's definition per page open.
   Opening a dashboard asked for the same GET /api/v1/bi/reports/<id> up to 8 times, one after another: the app,
   then the add-ons (gridkeys, misxl, bmxl, grcclr, srmgrc, drill, onescroll, savelayout) each look at its category or
   layout. That held the first chart back ~2.5 s and wrote 8 "opened" audit rows per view.
   Now the first request is shared: every other GET of the same definition within a few seconds gets a copy of the
   same answer. Saving/deleting the dashboard (any non-GET to it) drops the shared copy, so an edit is never hidden.
   Loaded as a plain script before the app, so the app's own fetch goes through it too. Undo: remove its script tag. */
(function () {
  "use strict";
  var orig = window.fetch;
  if (!orig || window.__pulseDefCache) return;
  var TTL = 8000;                       // a dashboard's add-ons finish asking well within this
  var RX = /^(?:https?:\/\/[^/]+)?\/api\/v1\/bi\/reports\/([0-9a-f-]{36})(?:\?.*)?$/i;
  var cache = {};                       // url -> {at, p: Promise<Response>}
  window.__pulseDefCache = cache;

  function urlOf(input) {
    if (typeof input === "string") return input;
    if (input && typeof input.url === "string") return input.url;
    return String(input || "");
  }

  window.fetch = function (input, init) {
    var url = urlOf(input);
    var method = ((init && init.method) || (input && input.method) || "GET").toUpperCase();
    var m = RX.exec(url);
    if (!m) return orig.apply(this, arguments);
    var key = "/api/v1/bi/reports/" + m[1].toLowerCase();
    if (method !== "GET") {             // save / delete / copy: never serve an old copy afterwards
      delete cache[key];
      return orig.apply(this, arguments);
    }
    var now = Date.now(), hit = cache[key];
    if (hit && now - hit.at < TTL) {
      return hit.p.then(function (r) { return r.clone(); });
    }
    var p = orig.apply(this, arguments);
    var entry = { at: now, p: p };
    cache[key] = entry;
    p.then(function (r) {
      if (!r || !r.ok) { if (cache[key] === entry) delete cache[key]; }
    }, function () { if (cache[key] === entry) delete cache[key]; });
    // the first caller also gets a copy, so the kept response stays unread for the others
    return p.then(function (r) { return r.clone(); });
  };
})();
