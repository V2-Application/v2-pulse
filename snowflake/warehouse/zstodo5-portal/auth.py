"""Local user store for the portal: hashed passwords, roles, forced password change, lockout."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import secrets
import threading
import time

from werkzeug.security import check_password_hash, generate_password_hash

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "config")
USERS = os.path.join(CFG, "users.json")
SECRET = os.path.join(CFG, "secret.key")
ROLES = ("admin", "user", "viewer", "scm", "v01")   # v01 (16-11-2026) = Store V01 picklist only   # viewer = look and download only; scm = picklist builder only
_LOCK = threading.Lock()
_FAILS: dict[str, list] = {}          # username -> [count, locked_until]
MAX_FAILS, LOCK_SECS = 5, 300


def secret_key() -> bytes:
    os.makedirs(CFG, exist_ok=True)
    if not os.path.exists(SECRET):
        with open(SECRET, "wb") as fh:
            fh.write(secrets.token_bytes(32))
    return open(SECRET, "rb").read()


def _load() -> dict:
    if not os.path.exists(USERS):
        return {}
    with open(USERS, encoding="utf-8") as fh:
        return json.load(fh)


def _save(users: dict):
    os.makedirs(CFG, exist_ok=True)
    tmp = USERS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(users, fh, indent=1)
    os.replace(tmp, USERS)


def norm(u: str) -> str:
    return (u or "").strip().lower()


def valid_username(u: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9._-]{3,40}", u))


def password_problem(p: str) -> str:
    if len(p or "") < 8:
        return "Password must be at least 8 characters"
    if not re.search(r"[A-Za-z]", p) or not re.search(r"\d", p):
        return "Password must contain letters and numbers"
    return ""


def temp_password() -> str:
    return secrets.token_urlsafe(7)[:8] + str(secrets.randbelow(90) + 10)


def ensure_admin(username: str, display: str) -> str | None:
    """Create the first admin if there are no users yet. Returns its temporary password, else None."""
    with _LOCK:
        users = _load()
        if users:
            return None
        pw = temp_password()
        users[norm(username)] = dict(name=display, role="admin", hash=generate_password_hash(pw),
                                     must_change=True, active=True,
                                     created=dt.datetime.now().isoformat(timespec="seconds"), last_login="")
        _save(users)
        return pw


def verify(username: str, password: str):
    """Returns (user_dict | None, error_message)."""
    u = norm(username)
    f = _FAILS.get(u)
    if f and f[1] > time.time():
        return None, f"Too many wrong attempts - try again in {int((f[1] - time.time()) // 60) + 1} min"
    users = _load()
    rec = users.get(u)
    if not rec or not rec.get("active", True) or not check_password_hash(rec["hash"], password or ""):
        cnt = (f[0] if f else 0) + 1
        _FAILS[u] = [cnt, time.time() + LOCK_SECS if cnt >= MAX_FAILS else 0]
        if rec and not rec.get("active", True):
            return None, "This user is disabled - contact the admin"
        return None, "Wrong username or password"
    _FAILS.pop(u, None)
    with _LOCK:
        users = _load()
        users[u]["last_login"] = dt.datetime.now().isoformat(timespec="seconds")
        _save(users)
    return dict(username=u, **{k: v for k, v in users[u].items() if k != "hash"}), ""


def get(username: str):
    rec = _load().get(norm(username))
    return None if not rec else dict(username=norm(username), **{k: v for k, v in rec.items() if k != "hash"})


def change_password(username: str, old: str, new: str) -> str:
    u = norm(username)
    users = _load()
    rec = users.get(u)
    if not rec or not check_password_hash(rec["hash"], old or ""):
        return "Current password is wrong"
    if old == new:
        return "New password must be different"
    prob = password_problem(new)
    if prob:
        return prob
    with _LOCK:
        users = _load()
        users[u]["hash"] = generate_password_hash(new)
        users[u]["must_change"] = False
        _save(users)
    return ""


def list_users():
    return [dict(username=u, **{k: v for k, v in r.items() if k != "hash"}) for u, r in sorted(_load().items())]


def add_user(username: str, name: str, role: str):
    u = norm(username)
    if not valid_username(u):
        return None, "Username: 3-40 characters, letters, numbers, . _ -"
    if role not in ROLES:
        return None, "Role must be admin, user, scm, v01 or viewer"
    with _LOCK:
        users = _load()
        if u in users:
            return None, "User already exists"
        pw = temp_password()
        users[u] = dict(name=(name or u).strip(), role=role, hash=generate_password_hash(pw), must_change=True,
                        active=True, created=dt.datetime.now().isoformat(timespec="seconds"), last_login="")
        _save(users)
    return pw, ""


def update_user(username: str, by: str, role=None, active=None, reset=False, sap_post=None):
    u = norm(username)
    with _LOCK:
        users = _load()
        if u not in users:
            return None, "User not found"
        admins = [k for k, r in users.items() if r["role"] == "admin" and r.get("active", True)]
        if u == norm(by) and (active is False or (role and role != "admin")):
            return None, "You cannot disable or demote yourself"
        if u in admins and len(admins) == 1 and (active is False or (role and role != "admin")):
            return None, "At least one active admin is needed"
        pw = None
        if role in ROLES:
            users[u]["role"] = role
        if active is not None:
            users[u]["active"] = bool(active)
        if sap_post is not None:
            users[u]["sap_post"] = bool(sap_post)
        if reset:
            pw = temp_password()
            users[u]["hash"] = generate_password_hash(pw)
            users[u]["must_change"] = True
            _FAILS.pop(u, None)
        _save(users)
    return pw, ""


def can_post(user: dict) -> bool:
    """Posting real STO/DO/TO in SAP: admins, or users the admin enabled."""
    return bool(user) and (user.get("role") == "admin" or (user.get("role") in ("user", "scm") and bool(user.get("sap_post"))))
