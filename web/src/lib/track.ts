import { readCookie, request } from "../api/client";

const URL_ = "/api/v1/log/view";
let lastPath = "";
let lastAt = 0;

/**
 * Record a page view. Fire-and-forget: sendBeacon when available (cannot set headers, so the
 * CSRF token travels in the body as `csrf`), else fetch with keepalive. Repeats of the same
 * path within 2 s are dropped (StrictMode double effects, quick back/forward).
 */
export function logView(path: string, title: string) {
  const now = Date.now();
  if (path === lastPath && now - lastAt < 2000) return;
  lastPath = path;
  lastAt = now;

  if (import.meta.env.VITE_MOCK === "1") {
    void request("POST", URL_, { path, title }).catch(() => undefined);
    return;
  }

  const csrf = readCookie("pulse_csrf") ?? "";
  const body = JSON.stringify({ path, title, csrf });
  try {
    if (navigator.sendBeacon) {
      const ok = navigator.sendBeacon(URL_, new Blob([body], { type: "application/json" }));
      if (ok) return;
    }
  } catch {
    /* fall through to fetch */
  }
  try {
    void fetch(URL_, {
      method: "POST",
      credentials: "same-origin",
      keepalive: true,
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body,
    }).catch(() => undefined);
  } catch {
    /* never let logging break navigation */
  }
}
