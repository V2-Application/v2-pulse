"""Server-side sessions. The browser holds only a random token (HTTP-only cookie); the
database stores its SHA-256, so a leaked database cannot be replayed as sessions.

Lifetimes (23-Nov-2026, user: "never get expired until click on logout button, but admin gets rights to forcefully
log out a particular user or all users"): with session_never_expire (default) a session lives until the user signs out
or an administrator ends it (Access console). The cookie is re-sent on use, so the browser's own cap (Chrome: 400 days
from the last time it was set) never runs out for anyone who opens V2Pulse at least once a year.
With session_never_expire off, the old rules apply: sliding idle timeout (10 h; 4 h for elevated roles), 7-day cap.

Channels (23-Nov-2026, user: "login from which app, browser, both - admin will forcefully log out from app or browser,
its admin choice, but do not log out from all"): the installed app (PWA / app window) and a normal browser tab share one
cookie jar, so each channel has its own cookie and its own session row:
    browser -> pulse_sid        app -> pulse_sid_app
Every page loads /theme/channel.js first; it tells the server which one it is (X-Pulse-Channel header on same-origin
fetch / XHR). Ending the App session leaves the Browser one signed in, and the other way round.

CSRF: double-submit token. `pulse_csrf` cookie (readable by JS) must equal the
X-CSRF-Token header on every mutating request. One token serves both channels and is never rotated by a sign-in or
removed by a sign-out, so signing in or out in one channel cannot break a page open in the other."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from ..config import settings

COOKIE = "pulse_sid"             # browser channel (name kept: existing sign-ins stay valid)
COOKIE_APP = "pulse_sid_app"     # app channel
CSRF_COOKIE = "pulse_csrf"
LOGIN_HINT_COOKIE = "pulse_login_ch"   # set by channel.js; read when a Microsoft sign-in comes back (a redirect, no header)
CHANNEL_HEADER = "x-pulse-channel"
CHANNELS = ("browser", "app")
NEVER = timedelta(days=365 * 50)       # "never": 50 years (fits iam.session.idle_seconds, an integer)
COOKIE_MAX_AGE_NEVER = 400 * 86400      # Chrome caps cookie lifetime at 400 days; re-sent on use


def _hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def cookie_name(channel: str) -> str:
    return COOKIE_APP if channel == "app" else COOKIE


def request_channel(request) -> str | None:
    """'app' / 'browser' from the page's header, or None (a plain link, download or form post)."""
    v = (request.headers.get(CHANNEL_HEADER) or "").strip().lower()
    return v if v in CHANNELS else None


def login_channel(request) -> str:
    """Channel a new sign-in belongs to: the header (local / Parivar sign-in posts), else the hint cookie (Microsoft
    sign-in returns by redirect), else browser."""
    ch = request_channel(request)
    if ch:
        return ch
    v = (request.cookies.get(LOGIN_HINT_COOKIE) or "").strip().lower()
    return v if v in CHANNELS else "browser"


def create(cur, user_id: str, provider: str, ip: str | None, ua: str | None, elevated: bool = False,
           channel: str = "browser") -> str:
    s = settings()
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    if s.session_never_expire:
        idle = absolute = NEVER
    else:
        idle = timedelta(hours=s.admin_session_hours if elevated else s.session_idle_hours)
        absolute = timedelta(days=s.session_absolute_days)
    cur.execute(
        "insert into iam.session (token_hash, user_id, provider, expires_at, absolute_expires_at, ip, user_agent, idle_seconds, channel)"
        " values (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (_hash(token), user_id, provider, now + idle, now + absolute, ip, (ua or "")[:400],
         int(idle.total_seconds()), channel if channel in CHANNELS else "browser"))
    cur.execute("update iam.users set last_login_at = now() where id = %s", (user_id,))
    return token


def lookup(cur, token: str | None, channel: str | None = None):
    """Return the live session row (and slide its expiry), or None. With `channel`, the row must belong to it.
    row["_slid"] is True when this call touched the row (at most once a minute) - the caller then re-sends the cookie."""
    if not token:
        return None
    sql = ("select s.*, u.status from iam.session s join iam.users u on u.id = s.user_id"
           " where s.token_hash = %s and s.revoked_at is null and s.expires_at > now() and s.absolute_expires_at > now()")
    args = [_hash(token)]
    s = settings()
    if not s.session_never_expire:
        # 02-Dec-2026 security (user: 12 h idle, 30 days max): applies to sessions created before the change as well,
        # whose stored expiry was 50 years
        sql += (" and s.last_seen_at > now() - make_interval(secs => least(s.idle_seconds, %s))"
                " and s.created_at > now() - make_interval(secs => %s)")
        args += [int(s.session_idle_hours * 3600), int(s.session_absolute_days * 86400)]
    if channel:
        sql += " and s.channel = %s"
        args.append(channel)
    cur.execute(sql, args)
    row = cur.fetchone()
    if not row or row["status"] != "active":
        return None
    row["_slid"] = False
    # Only write when the last touch is over a minute old: one session update per minute, not per request.
    if (datetime.now(timezone.utc) - row["last_seen_at"]).total_seconds() > 60:
        # 23-Nov-2026: SKIP LOCKED - a page fires several requests at once and each wanted this same row; they queued
        # on its lock (up to the 120 s statement timeout) holding pool connections, and the pool ran dry for everyone
        # (PoolTimeout). If another request is already touching the row, this one simply leaves it to that one.
        cur.execute("update iam.session set last_seen_at = now(),"
                    " expires_at = least(now() + make_interval(secs => idle_seconds), absolute_expires_at)"
                    " where id = (select id from iam.session where id = %s for update skip locked)",
                    (row["id"],))
        row["_slid"] = (cur.rowcount or 0) > 0
    return row


def revoke(cur, token: str | None):
    if token:
        cur.execute("update iam.session set revoked_at = now() where token_hash = %s and revoked_at is null", (_hash(token),))


def revoke_user(cur, user_id: str, channel: str | None = None) -> int:
    """End a user's live sessions: one channel ('app' / 'browser') or, with None, every channel."""
    sql = "update iam.session set revoked_at = now() where user_id = %s and revoked_at is null"
    args = [user_id]
    if channel:
        sql += " and channel = %s"
        args.append(channel)
    cur.execute(sql, args)
    return cur.rowcount or 0


def _max_age() -> int:
    s = settings()
    return COOKIE_MAX_AGE_NEVER if s.session_never_expire else int(s.session_absolute_days * 86400)


def set_cookies(resp, token: str, channel: str = "browser", csrf: str | None = None):
    """Session cookie for `channel`, plus the CSRF cookie. Pass the caller's current CSRF value to keep it (pages open
    in the other channel keep working)."""
    s = settings()
    max_age = _max_age()
    resp.set_cookie(cookie_name(channel), token, max_age=max_age, httponly=True, secure=s.cookie_secure, samesite="lax", path="/")
    resp.set_cookie(CSRF_COOKIE, csrf or secrets.token_urlsafe(24), max_age=max_age, httponly=False, secure=s.cookie_secure,
                    samesite="lax", path="/")


def clear_cookies(resp, channel: str = "browser"):
    """Sign-out: only this channel's session cookie. The CSRF cookie stays (shared with the other channel)."""
    # 08-Dec-2026 security: the removal carries the same flags as the cookie (Secure / HttpOnly / SameSite)
    resp.delete_cookie(cookie_name(channel), path="/", secure=settings().cookie_secure, httponly=True, samesite="lax")


def csrf_ok(cookie_val: str | None, header_val: str | None) -> bool:
    return bool(cookie_val) and bool(header_val) and hmac.compare_digest(cookie_val, header_val)
