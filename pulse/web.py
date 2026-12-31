"""Request plumbing shared by every module: request id, client IP, LAN allowlist, CSRF,
the signed-in caller, permission checks, problem responses and access logging."""
import ipaddress
import re
import time
import uuid
from functools import lru_cache

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from . import db
from .audit import access_log
from .auth import sessions
from .config import settings
from .iam.context import Ctx
from .iam.resolve import load_ctx

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_EXEMPT = {"/auth/local/login", "/auth/dev/login", "/api/v1/log/view"}   # no session yet / beacon carries token in body
LOGGED_PREFIXES = ("/api/", "/auth/")


@lru_cache
def _nets(spec: str):
    return [ipaddress.ip_network(n.strip(), strict=False) for n in spec.split(",") if n.strip()]


def client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "0.0.0.0"   # nosec B104 - placeholder address, not a bind; fails ip_allowed
    s = settings()
    try:
        if s.trusted_proxies and any(ipaddress.ip_address(peer) in n for n in _nets(s.trusted_proxies)):
            xff = request.headers.get("x-forwarded-for", "")
            if xff:
                # 02-Dec-2026 security: take the LAST entry - IIS ARR appends the real client address to whatever
                # X-Forwarded-For the caller sent, so the first entry could be forged (login throttle, audit IPs)
                return _strip_port(xff.split(",")[-1].strip())
    except ValueError:
        pass
    return peer


def _strip_port(addr: str) -> str:
    """IIS ARR forwards 'ip:port' ('[v6]:port' for IPv6); keep the address only."""
    if addr.startswith("[") and "]" in addr:
        return addr[1:addr.index("]")]
    if addr.count(":") == 1:
        return addr.split(":")[0]
    return addr


def ip_allowed(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(a in n for n in _nets(settings().allowed_nets))


def problem(status: int, title: str, detail: str = "", request: Request | None = None, **extra):
    body = {"type": "about:blank", "title": title, "status": status, "detail": detail,
            "trace_id": getattr(getattr(request, "state", None), "request_id", None)}
    body.update(extra)
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


# 19-Nov-2026: V2Pulse is served only on v2pulse.v2retail.com. Any other address (http://DataCenter.v2rd.com:8875,
# http://192.168.151.27:8875, ...) is refused. localhost / 127.0.0.1 stay open for the server itself only.
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "[::1]"}


def _host_blocked(request: Request, path: str) -> bool:
    s = settings()
    allowed = {h.strip().lower() for h in s.allowed_hosts.split(",") if h.strip()}
    if not allowed or path == "/healthz":
        return False
    raw = (request.headers.get("host") or "").strip().lower()
    host = raw[:raw.index("]") + 1] if raw.startswith("[") and "]" in raw else raw.split(":")[0]
    if host in allowed:
        return False
    return not (host in _LOOPBACK_HOSTS and request.state.client_ip in ("127.0.0.1", "::1"))


def _direct_http_page(request: Request, path: str) -> bool:
    """02-Dec-2026 security: once V2Pulse is HTTPS-only (cookie_secure), a page opened straight on the app port (plain
    http, not through IIS) is sent to the https address - its secure cookies would not work there. API calls and
    scripts on the port are left alone; requests from the server itself too."""
    s = settings()
    if not s.cookie_secure or path == "/healthz" or request.method not in ("GET", "HEAD"):
        return False
    peer = request.client.host if request.client else ""
    try:
        if peer in ("127.0.0.1", "::1") or (s.trusted_proxies and any(ipaddress.ip_address(peer) in n for n in _nets(s.trusted_proxies))):
            return False
    except ValueError:
        return False
    navigate = (request.headers.get("sec-fetch-mode") or "").lower() == "navigate"
    return not path.startswith("/api/") or navigate


def _blocked_response(request: Request, path: str):
    url = settings().canonical_url.rstrip("/")
    # 19-Nov-2026: page links (reports, bookmarks, emails, export downloads) on an old address are redirected to the
    # same page on v2pulse.v2retail.com; API calls and POSTs on an old address are still refused.
    # Any /api/ link the browser opens itself (report file, dump, export download) also redirects; background data calls
    # and scripts on an old address stay refused.
    navigate = (request.headers.get("sec-fetch-mode") or "").lower() == "navigate"
    if request.method in ("GET", "HEAD") and (not path.startswith("/api/") or path.endswith("/export") or navigate):
        q = request.url.query
        return RedirectResponse(url + path + ("?" + q if q else ""), status_code=302)
    if path.startswith(("/api/", "/auth/")):
        return problem(403, "Use the V2Pulse address", "V2Pulse is available only at %s." % url, request)
    html = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<title>V2Pulse</title><body style='font-family:system-ui,sans-serif;max-width:32rem;margin:15vh auto;padding:0 16px'>"
            "<h2>This address is no longer used</h2><p>V2Pulse is available only at "
            "<a href='{0}/'>{0}</a>. Please update your bookmark.</p>").format(url)
    return HTMLResponse(html, status_code=403)


async def middleware(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex[:16]
    request.state.client_ip = client_ip(request)
    request.state.ctx = None
    request.state.cookie_refresh = None
    t0 = time.perf_counter()
    path = request.url.path
    page = request.method == "GET" and "text/html" in (request.headers.get("accept") or "")
    if page:   # a cached page (304) would come back without the channel script: always send the page itself
        request.scope["headers"] = [(k, v) for k, v in request.scope["headers"] if k not in (b"if-none-match", b"if-modified-since")]
    if not ip_allowed(request.state.client_ip):
        resp = problem(403, "Not on the company network", "V2Pulse is available on the V2 Retail network only.", request)
    elif _host_blocked(request, path):
        resp = _blocked_response(request, path)
    elif _direct_http_page(request, path):
        q = request.url.query
        resp = RedirectResponse(settings().canonical_url.rstrip("/") + path + ("?" + q if q else ""), status_code=302)
    else:
        resp = await call_next(request)
        if page and resp.status_code == 200 and (resp.headers.get("content-type") or "").startswith("text/html"):
            resp = await _with_channel_script(resp)
    ref = request.state.cookie_refresh
    if ref:   # 23-Nov-2026: re-send the session cookie on use, so it never reaches the browser's cookie age cap
        sessions.set_cookies(resp, ref[1], ref[0], request.cookies.get(sessions.CSRF_COOKIE))
    resp.headers["X-Request-Id"] = request.state.request_id
    _security_headers(resp, path)
    if path.startswith(LOGGED_PREFIXES) and path != "/api/v1/log/view":
        ctx = request.state.ctx
        access_log.record(kind="api", method=request.method, path=path, query=str(request.url.query or ""),
                          status=resp.status_code, ms=int((time.perf_counter() - t0) * 1000),
                          request_id=request.state.request_id, actor_id=ctx.user_id if ctx else None,
                          actor_emp_code=ctx.emp_code if ctx else getattr(request.state, "actor_emp_code", None),
                          ip=request.state.client_ip, user_agent=request.headers.get("user-agent"),
                          session_id=ctx.session_id if ctx else None)
    return resp


CHANNEL_TAG = b'<script src="/theme/channel.js"></script>'
_HEAD = re.compile(rb"<head[^>]*>", re.I)


async def _with_channel_script(resp):
    """23-Nov-2026: every V2Pulse page loads /theme/channel.js before its own scripts - it marks each request as coming
    from the installed app or the browser, so the two keep separate sign-ins (auth/sessions.py)."""
    body = b"".join([chunk async for chunk in resp.body_iterator])
    if CHANNEL_TAG not in body and len(body) < 5_000_000:
        m = _HEAD.search(body)
        body = body[:m.end()] + CHANNEL_TAG + body[m.end():] if m else CHANNEL_TAG + body
    out = Response(content=body, status_code=resp.status_code)
    out.raw_headers = [(k, v) for k, v in resp.raw_headers if k.lower() not in (b"content-length", b"etag", b"last-modified")] + \
        [(b"content-length", str(len(body)).encode())]
    return out


def _security_headers(resp, path):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    # 13-Nov-2026 (V41797): the Allocation Explorer page may be shown inside V2Pulse's own report page (same origin only);
    # every other page keeps DENY / frame-ancestors 'none'
    # 18-Nov-2026: + every MIS explorer - a CENTRAL-REPORTS preset opens, view only, on its V2 workspace page
    own = path.startswith(("/mis/alc-explorer", "/mis/pln-explorer", "/mis/stk-plan-explorer", "/mis/stk-plan-dc", "/mis/stk-plan-mrst-gap", "/mis/stk-plan-mrdc-gap", "/mis/preset-library", "/mis/sf-explorer", "/mis/stmj-explorer", "/mis/st-art-explorer",
                           "/mis/day-trend-explorer", "/mis/inv-vert-explorer", "/mis/inv-grid-explorer", "/mis/po-var-explorer",
                           "/mis/tna-rtng-explorer", "/mis/tna-grc-explorer", "/mis/tna-gap-explorer", "/mis/dfs-explorer", "/mis/stmj-gap", "/mis/display-gap", "/mis/sales-gap",
                           "/mis/dc-mj", "/mis/dc-gen", "/mis/srm-grc-tracker", "/mis/tna-po-deletion", "/mis/audit-scrap-sale", "/mis/plng-nat-model", "/mis/plng-st-bom", "/mis/plng-st-bom-summary", "/mis/plng-co-bom-summary", "/mis/pln-prj-tracker", "/mis/audit-scrap-summary", "/mis/hr-retail", "/mis/hr-gap", "/mis/hr-manpower-plan", "/mis/hr-attrition-gap", "/mis/ppt-report", "/mis/ppt-summary", "/mis/ppt-dashboard", "/mis/vgrt-report", "/mis/grt-report", "/mis/vmeet-summary", "/mis/vmeet-report", "/mis/vgrt-summary", "/mis/vgrt-dashboard", "/mis/hr-seat-gap", "/mis/vnd-mj-cap", "/mis/asn-report", "/mis/asn-dashboard", "/mis/asn-summary", "/mis/pp-report", "/mis/pp-dashboard", "/mis/pp-summary", "/mis/sampling-oneliner", "/mis/sampling-report", "/mis/vendor-perf", "/mis/hr-gender-ratio", "/mis/fbcj-entry-gap", "/mis/gnd-gap", "/mis/hr-smasm-gap", "/mis/hr-bgv-gap", "/mis/hr-local-bgv", "/mis/inv-stk-summary", "/mis/hr-salary-gap", "/mis/hr-recruit", "/mis/space-sale-gap", "/retail-ops-dashboard", "/mis/scm-summary", "/mis/bd-routing", "/mis/bd-gap"))   # 11-Dec-2026: + SEAT BGT VS ACT MANPOWER grid   # 11-Dec-2026: + GAP-GENDER RATIO, FBCJ ENTRY GAP, SM-ASM E-CODE RELEASE GAP grids   # 10-Dec-2026: + Retail Support GAP REPORT Excel grids (/mis/hr-gap)   # 10-Dec-2026: + CENTRAL SCM SUMMARY RPT Excel layout (report scm-central-summary-all-rpt)   # 10-Dec-2026: + HIGH ATTRITION STORE GAP REPORT grid   # 09-Dec-2026: + HR RETAIL grid   # 08-Dec-2026: + STK PLAN explorer   # 04-Dec-2026: + Retail Ops Dashboard (shown in the Retail Operations tab, pulse-rodash.js)   # 02-Dec-2026: + Audit scrap sale grid (report a60d93aa)   # 30-Nov-2026: + T&A PO deletion grid (report 2f09b76a)   # 30-Nov-2026: + SRM Live GRC Tracker (report f7cb2540 EXCEL VIEW tab)   # 23-Nov-2026: + DC Maj-cat / DC Generic; 26-Nov-2026: + T&A GRC explorer (report d6911d0e GRC PEND CLR tab)   # 17-Nov-2026: + Planning Explorer; 18-Nov-2026: + CENTRAL-REPORTS (V2 workspace viewer)
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN" if own else "DENY")
    # 04-Dec-2026: + article photo host (PD nominated fabric FG_PHOTO_HYP) - FG photo viewer on /mis/nomfab-weave
    # 08-Dec-2026: + pub-6d446... = Article Creation WEAVE WISE photo bucket (weave-wise-mc/), shown on /mis/pd-weave-wise
    # 08-Dec-2026: + SRM PPT photo hosts (storage, R2 pub-01a3c..., api.v2retail.com) - PPT photos on the VENDOR PPT TO PRESENTATION sheet
    # 23-Dec-2026: + articlemaster.v2retail.net = article master photos (<generic>-<colour>.jpg) - the DC Generic PIC-URL / T_ST_MJ_GEN_CLR
    # CLR photo popup; without it the browser blocked every photo and the popup said "Photo not found"
    # 23-Dec-2026: + retailapi.v2kart.in = retail app files (Staff Dress receipt photos) - the STAFF DRESS photo gallery
    resp.headers.setdefault("Content-Security-Policy",
                            "default-src 'self'; img-src 'self' data: https://files.v2retail.net https://pub-fef1ebc0d586419e95e342b7b73a655d.r2.dev https://pub-6d446c8877b540c49d306be2eedbf3b4.r2.dev https://pymdqnnwwxrgeolvgvgv.supabase.co https://pub-01a3c658c14f45ba8bf91adee0e497b0.r2.dev https://api.v2retail.com https://retailapi.v2kart.in https://articlemaster.v2retail.net; style-src 'self' 'unsafe-inline'; "
                            "script-src 'self'; connect-src 'self'; frame-ancestors " + ("'self'" if own else "'none'") + "; base-uri 'self'")
    if settings().cookie_secure:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=%d" % settings().hsts_max_age_s)
    if path.startswith(("/api/", "/auth/")):
        resp.headers.setdefault("Cache-Control", "no-store")
    # 08-Dec-2026 security (VAPT): headers the scan reported missing. Clipboard stays allowed (copy buttons on reports);
    # popups keep window.opener (channel.js reads it); other v2retail.com sites may still link our files.
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
    resp.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin-allow-popups")
    resp.headers.setdefault("Cross-Origin-Resource-Policy", "same-site")
    resp.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    if (resp.headers.get("content-type") or "").startswith("text/html"):
        resp.headers.setdefault("Cache-Control", "no-cache")   # pages are always revalidated (most already say so)


def current(request: Request) -> Ctx:
    """The signed-in caller, or 401. Also enforces CSRF on mutating requests."""
    if request.state.ctx is not None:
        return request.state.ctx
    # 23-Nov-2026: the app window and the browser have separate sign-ins (auth/sessions.py). A page's own requests say
    # which one they are; a plain link or download (no header) may use either.
    ch = sessions.request_channel(request)
    sess, used = None, None
    with db.tx() as cur:
        for c in ((ch,) if ch else sessions.CHANNELS):
            tok = request.cookies.get(sessions.cookie_name(c))
            sess = sessions.lookup(cur, tok, c)
            if sess:
                used = (c, tok)
                break
        ctx = load_ctx(cur, sess["user_id"], str(sess["id"]), sess["provider"]) if sess else None
    if sess and sess.get("_slid"):
        request.state.cookie_refresh = used
    if ctx is None:
        raise HTTPException(401, "Please sign in.")
    if request.method in MUTATING and request.url.path not in CSRF_EXEMPT:
        if not sessions.csrf_ok(request.cookies.get(sessions.CSRF_COOKIE), request.headers.get("x-csrf-token")):
            raise HTTPException(403, "Security token missing or expired. Reload the page and try again.")
    request.state.ctx = ctx
    return ctx


def require(*perms: str):
    """Dependency: the caller must hold at least one of `perms`."""
    def dep(request: Request, ctx: Ctx = Depends(current)) -> Ctx:
        if not any(ctx.can(p) for p in perms):
            # 18-Dec-2026: an MIS preset published in a Static reports folder opens VIEW ONLY for people without MIS
            # access - only that explorer's read endpoints (modules/report_presets.py grant_ok)
            if "mis.view" in perms:
                from .modules.report_presets import grant_ok
                if grant_ok(ctx, request, perms):
                    return ctx
            from .audit import action_now
            action_now(ctx, "access.denied", "permission", "|".join(perms),
                       {"path": request.url.path, "method": request.method}, outcome="denied", req=request)
            raise HTTPException(403, "You do not have access to this. Ask your V2Pulse administrator.")
        return ctx
    return dep


def envelope(data, *, as_of=None, freshness=None, dataset=None, scope=None, next_cursor=None, **meta):
    m = {k: v for k, v in {"as_of": as_of, "freshness": freshness, "dataset": dataset, "scope": scope, **meta}.items()
         if v is not None}
    return {"data": data, "meta": m, "next_cursor": next_cursor}
