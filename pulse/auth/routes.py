"""Sign-in, sign-out and the page-view beacon. Every attempt, success or failure, is logged."""
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel

from .. import audit, db
from ..audit import access_log
from ..config import settings
from ..iam.resolve import load_ctx
from ..web import problem
from . import entra, parivar, passwords, sessions

router = APIRouter()


def _start_session(cur, request: Request, user_id: str, provider: str):
    ctx = load_ctx(cur, user_id, None, provider)
    channel = sessions.login_channel(request)   # 23-Nov-2026: 'app' (installed app window) or 'browser'
    request.state.login_channel = channel
    # 08-Dec-2026 security: a new sign-in ends the session this channel's cookie held before (no stale / planted
    # session left alive behind the new one); the other channel's sign-in is untouched
    sessions.revoke(cur, request.cookies.get(sessions.cookie_name(channel)))
    token = sessions.create(cur, user_id, provider, request.state.client_ip, request.headers.get("user-agent"),
                            elevated=ctx.elevated, channel=channel)
    audit.action(cur, ctx, "auth.login", "user", user_id, {"provider": provider, "channel": channel}, req=request)
    return token


def _set(resp, request: Request, token: str):
    """Session cookie of the channel this sign-in came from; the CSRF cookie keeps its value if there is one."""
    sessions.set_cookies(resp, token, getattr(request.state, "login_channel", "browser"),
                         request.cookies.get(sessions.CSRF_COOKIE))


@router.get("/auth/providers")
def providers():
    s = settings()
    out = []
    if entra.enabled():
        out.append({"id": "entra", "label": "Sign in with Microsoft", "url": "/auth/entra/login"})
    if parivar.enabled():
        out.append({"id": "parivar", "label": "Sign in with V2 Parivar"})
    if s.local_login_enabled:
        out.append({"id": "local", "label": "Employee code and password"})
    if s.is_dev:
        out.append({"id": "dev", "label": "Developer sign-in (local only)"})
    return {"providers": out}


class LocalLogin(BaseModel):
    emp_code: str
    password: str


@router.post("/auth/local/login")
def local_login(body: LocalLogin, request: Request):
    s = settings()
    if not s.local_login_enabled:
        raise HTTPException(404, "Not available.")
    code = body.emp_code.strip().upper()
    request.state.actor_emp_code = code
    with db.tx() as cur:
        cur.execute("select count(*) n from audit.event where action = 'auth.login' and outcome = 'failed'"
                    " and ip = %s and ts > now() - interval '15 minutes'", (request.state.client_ip,))
        if cur.fetchone()["n"] >= 20:
            return problem(429, "Too many attempts", "Too many failed sign-ins from this computer. Wait 15 minutes.", request)
        cur.execute("select u.id, u.status, c.password_hash, c.failed_count, c.locked_until from iam.users u"
                    " left join iam.local_credential c on c.user_id = u.id where u.emp_code = %s", (code,))
        row = cur.fetchone()
    now = datetime.now(timezone.utc)
    if row and row["locked_until"] and row["locked_until"] > now:
        audit.action_now(None, "auth.login", "user", row["id"], {"provider": "local", "reason": "locked"},
                         outcome="failed", req=request, actor_emp_code=code)
        return problem(429, "Account locked", "Too many wrong passwords. Try again after %s IST." %
                       (row["locked_until"] + timedelta(hours=5, minutes=30)).strftime("%H:%M"), request)
    # 08-Dec-2026 security: unknown code / no password still costs one PBKDF2 check (no timing user enumeration)
    if row and row["password_hash"]:
        ok = passwords.verify_password(body.password, row["password_hash"]) and row["status"] == "active"
    else:
        ok = passwords.burn(body.password)
    if not ok:
        with db.tx() as cur:
            if row and row["password_hash"]:
                cur.execute("update iam.local_credential set failed_count = failed_count + 1,"
                            " locked_until = case when failed_count + 1 >= %s then now() + make_interval(mins => %s) end"
                            " where user_id = %s", (s.local_max_failures, s.local_lock_minutes, row["id"]))
        audit.action_now(None, "auth.login", "user", row["id"] if row else None,
                         {"provider": "local", "reason": "bad credentials" if row else "unknown employee code"},
                         outcome="failed", req=request, actor_emp_code=code)
        return problem(401, "Sign-in failed", "Employee code or password is wrong.", request)
    with db.tx() as cur:
        cur.execute("update iam.local_credential set failed_count = 0, locked_until = null where user_id = %s", (row["id"],))
        token = _start_session(cur, request, str(row["id"]), "local")
    resp = JSONResponse({"ok": True})
    _set(resp, request, token)
    return resp


class ParivarLogin(BaseModel):
    emp_code: str
    password: str


@router.post("/auth/parivar/login")
def parivar_login(body: ParivarLogin, request: Request):
    if not parivar.enabled():
        raise HTTPException(404, "Not available.")
    code = body.emp_code.strip().upper()
    request.state.actor_emp_code = code
    with db.tx() as cur:
        cur.execute("select count(*) n from audit.event where action = 'auth.login' and outcome = 'failed'"
                    " and ip = %s and ts > now() - interval '15 minutes'", (request.state.client_ip,))
        if cur.fetchone()["n"] >= 20:
            return problem(429, "Too many attempts", "Too many failed sign-ins from this computer. Wait 15 minutes.", request)
        # 02-Dec-2026 security: also limit guesses per employee code (the per-computer limit alone can be spread
        # across many computers); 10 failures in 15 minutes pause that code's Parivar sign-in for 15 minutes
        cur.execute("select count(*) n from audit.event where action = 'auth.login' and outcome = 'failed'"
                    " and actor_emp_code = %s and ts > now() - interval '15 minutes'", (code,))
        if cur.fetchone()["n"] >= 10:
            return problem(429, "Too many attempts", "Too many wrong passwords for this employee code. Wait 15 minutes.", request)
        cur.execute("select id, status from iam.users where emp_code = %s", (code,))
        row = cur.fetchone()
    # Must be a known, active V2Pulse employee first: Parivar may have accounts we do not (left staff, service IDs).
    if not row or row["status"] != "active":
        audit.action_now(None, "auth.login", "user", row["id"] if row else None,
                         {"provider": "parivar", "reason": "not an active V2Pulse employee"},
                         outcome="failed", req=request, actor_emp_code=code)
        return problem(401, "Sign-in failed", "Employee code or password is wrong.", request)
    try:
        ok = parivar.verify(code, body.password)
    except parivar.ParivarUnavailable as e:
        audit.action_now(None, "auth.login", "user", row["id"], {"provider": "parivar", "reason": "parivar unavailable", "detail": str(e)[:200]},
                         outcome="failed", req=request, actor_emp_code=code)
        return problem(503, "V2 Parivar is not responding", "Could not reach V2 Parivar to check your password. Try again shortly.", request)
    if not ok:
        audit.action_now(None, "auth.login", "user", row["id"], {"provider": "parivar", "reason": "bad credentials"},
                         outcome="failed", req=request, actor_emp_code=code)
        return problem(401, "Sign-in failed", "Employee code or password is wrong.", request)
    with db.tx() as cur:
        token = _start_session(cur, request, str(row["id"]), "parivar")
    resp = JSONResponse({"ok": True})
    _set(resp, request, token)
    return resp


@router.get("/auth/entra/login")
def entra_login(next: str = "/"):
    if not entra.enabled():
        raise HTTPException(404, "Microsoft sign-in is not configured yet.")
    with db.tx() as cur:
        url, state = entra.begin(cur, next)
    resp = RedirectResponse(url, status_code=302)
    # 08-Dec-2026 security: pin the sign-in to the browser that started it, so a callback link carrying someone else's
    # code + state cannot sign this browser in as them (login CSRF). Lax: sent on Microsoft's top-level redirect back.
    resp.set_cookie(OIDC_COOKIE, state, max_age=900, httponly=True, secure=settings().cookie_secure, samesite="lax",
                    path="/auth/entra")
    return resp


OIDC_COOKIE = "pulse_oidc"


@router.get("/auth/entra/callback")
def entra_callback(request: Request, code: str = "", state: str = "", error: str = "", error_description: str = ""):
    if error:
        audit.action_now(None, "auth.login", details={"provider": "entra", "reason": error, "detail": error_description[:300]},
                         outcome="failed", req=request)
        return RedirectResponse("/login?error=" + quote(error[:60]), status_code=302)
    try:
        # 08-Dec-2026 security: the state must be the one this browser was given at /auth/entra/login
        if not sessions.csrf_ok(request.cookies.get(OIDC_COOKIE), state):
            raise ValueError("Sign-in was started in another browser or has expired. Please try again.")
        with db.tx() as cur:
            claims, next_url = entra.finish(cur, code, state)
    except Exception as e:  # noqa: BLE001
        audit.action_now(None, "auth.login", details={"provider": "entra", "reason": str(e)[:300]}, outcome="failed", req=request)
        # 08-Dec-2026 security: the reason stays in the action log; the address bar gets a fixed code, not internal text
        return RedirectResponse("/login?error=signin_failed", status_code=302)
    emails = entra.claim_emails(claims)
    with db.tx() as cur:
        cur.execute("select id, emp_code from iam.users where status = 'active' and lower(email) = any(%s) limit 2", (emails,))
        found = cur.fetchall()
        if len(found) != 1:
            audit.action(cur, None, "auth.login", "user", None,
                         {"provider": "entra", "emails": emails, "reason": "no matching active employee" if not found else "email matches two employees"},
                         outcome="denied", req=request)
            return RedirectResponse("/login?error=not_linked&email=" + quote(emails[0] if emails else ""), status_code=302)
        request.state.actor_emp_code = found[0]["emp_code"]
        token = _start_session(cur, request, str(found[0]["id"]), "entra")
    resp = RedirectResponse(entra.safe_next(next_url), status_code=302)   # 08-Dec-2026 security: re-checked on the way out
    _set(resp, request, token)
    resp.delete_cookie(OIDC_COOKIE, path="/auth/entra", secure=settings().cookie_secure, httponly=True, samesite="lax")
    return resp


@router.get("/auth/dev/users")
def dev_users(request: Request):
    _dev_only(request)
    with db.tx() as cur:
        cur.execute("select u.emp_code, u.display_name, u.location_code as location,"
                    " array(select role_code from iam.user_role r where r.user_id = u.id order by 1) roles"
                    " from iam.users u where u.status = 'active'"
                    " order by (select count(*) from iam.user_role r where r.user_id = u.id) desc, u.emp_code limit 60")
        return {"users": cur.fetchall()}


class DevLogin(BaseModel):
    emp_code: str


@router.post("/auth/dev/login")
def dev_login(body: DevLogin, request: Request):
    _dev_only(request)
    with db.tx() as cur:
        cur.execute("select id from iam.users where emp_code = %s and status = 'active'", (body.emp_code.strip().upper(),))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, "No such active user.")
        token = _start_session(cur, request, str(row["id"]), "dev")
    resp = JSONResponse({"ok": True})
    _set(resp, request, token)
    return resp


def _dev_only(request: Request):
    if not settings().is_dev or request.state.client_ip not in ("127.0.0.1", "::1"):
        raise HTTPException(404, "Not found.")


@router.post("/auth/logout")
def logout(request: Request):
    # 23-Nov-2026: signs out only the channel the click came from (the app window or the browser), not both
    channel = sessions.request_channel(request) or "browser"
    # 08-Dec-2026 security: sign-out is a state change too - same CSRF header check as every other POST (the web app
    # sends X-CSRF-Token on all its POSTs), so another site cannot sign people out
    if not sessions.csrf_ok(request.cookies.get(sessions.CSRF_COOKIE), request.headers.get("x-csrf-token")):
        raise HTTPException(403, "Security token missing or expired. Reload the page and try again.")
    token = request.cookies.get(sessions.cookie_name(channel))
    with db.tx() as cur:
        sess = sessions.lookup(cur, token, channel)
        if sess:
            ctx = load_ctx(cur, sess["user_id"], str(sess["id"]), sess["provider"])
            request.state.ctx = ctx
            sessions.revoke(cur, token)
            audit.action(cur, ctx, "auth.logout", "user", sess["user_id"], {"channel": channel}, req=request)
    resp = JSONResponse({"ok": True})
    sessions.clear_cookies(resp, channel)
    request.state.cookie_refresh = None
    return resp


class PageView(BaseModel):
    path: str
    title: str | None = None
    csrf: str | None = None


@router.post("/api/v1/log/view")
def page_view(body: PageView, request: Request):
    """SPA page-view beacon. sendBeacon cannot set headers, so the CSRF token rides in the body."""
    from ..web import current
    header = request.headers.get("x-csrf-token") or body.csrf
    if not sessions.csrf_ok(request.cookies.get(sessions.CSRF_COOKIE), header):
        raise HTTPException(403, "Security token missing.")
    ctx = current(request)
    access_log.record(kind="page", method="VIEW", path=body.path[:500], query=(body.title or "")[:200] or None,
                      status=200, ms=None, request_id=request.state.request_id, actor_id=ctx.user_id,
                      actor_emp_code=ctx.emp_code, ip=request.state.client_ip,
                      user_agent=request.headers.get("user-agent"), session_id=ctx.session_id)
    return {"ok": True}
