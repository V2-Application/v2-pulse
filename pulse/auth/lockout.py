"""Sign-in locks, in one place (21-Dec-2026, Nikhil: "user locked ... but in Locked not showing").

Two locks stop an employee code from signing in:
  * V2Pulse password ("local"): iam.local_credential.failed_count / locked_until (5 wrong -> 15 minutes).
  * V2 Parivar password (what most people use): no table - 10 failed sign-ins of that code in the last 15 minutes,
    counted from audit.event. It is a rolling window: it ends 15 minutes after the 10th-latest failure.
The Access console's Locked filter and Unlock button use this module, so they cover both.

Unlock writes audit event admin.login.unlock (object user/<emp code>); failures before it no longer count.
'parivar unavailable' (Parivar itself down) is not the user's fault and does not count towards any lock.
"""
import ipaddress
from datetime import timedelta

from ..config import settings

CODE_MAX = 10          # failed sign-ins of one employee code ...
IP_MAX = 20            # ... or from one computer ...
WINDOW_MIN = 15        # ... in this many minutes

# failed sign-ins that count: in the window, not 'Parivar down', and after this code's last admin unlock
_COUNTED = ("e.action = 'auth.login' and e.outcome = 'failed' and e.ts > now() - make_interval(mins => %(w)s)"
            " and coalesce(e.details->>'reason', '') <> 'parivar unavailable'")
_AFTER_UNLOCK = (" and e.ts > coalesce((select max(x.ts) from audit.event x where x.action = 'admin.login.unlock'"
                 " and x.object_type = 'user' and x.object_id = e.actor_emp_code"
                 " and x.ts > now() - make_interval(mins => %(w)s)), '-infinity')")


def code_failures(cur, code: str) -> int:
    cur.execute("select count(*) n from audit.event e where " + _COUNTED + _AFTER_UNLOCK + " and e.actor_emp_code = %(c)s",
                {"w": WINDOW_MIN, "c": code})
    return cur.fetchone()["n"]


def is_shared(ip: str) -> bool:
    """True for an address many people sign in from (settings.shared_ips): counted per person only."""
    try:
        a = ipaddress.ip_address(ip)
        return any(a in ipaddress.ip_network(n.strip(), strict=False) for n in settings().shared_ips.split(",") if n.strip())
    except ValueError:
        return False


def ip_blocked(cur, ip: str) -> bool:
    """Too many failed sign-ins from this computer. Never for a shared address (each person is counted alone)."""
    return not is_shared(ip) and ip_failures(cur, ip) >= IP_MAX


def ip_failures(cur, ip: str) -> int:
    cur.execute("select count(*) n from audit.event e where " + _COUNTED + " and e.ip = %(ip)s", {"w": WINDOW_MIN, "ip": ip})
    return cur.fetchone()["n"]


def parivar_locks(cur, codes=None) -> dict:
    """{emp_code: {"failed_count": n, "locked_until": ts}} for codes whose Parivar sign-in is locked now."""
    cur.execute("select e.actor_emp_code code, array_agg(e.ts order by e.ts desc) ts from audit.event e where "
                + _COUNTED + _AFTER_UNLOCK + " and e.actor_emp_code is not null"
                + (" and e.actor_emp_code = any(%(codes)s)" if codes is not None else "")
                + " group by 1 having count(*) >= %(m)s",
                {"w": WINDOW_MIN, "m": CODE_MAX, "codes": list(codes or [])})
    # rolling window: the lock lifts when the CODE_MAX-th latest failure is WINDOW_MIN minutes old
    return {r["code"]: {"failed_count": len(r["ts"]), "locked_until": r["ts"][CODE_MAX - 1] + timedelta(minutes=WINDOW_MIN)}
            for r in cur.fetchall()}


def lock_of(cur, user_id, emp_code: str) -> dict:
    """Both locks of one user: {"locked", "locked_until", "failed_count", "kind": "parivar"|"local"|None}."""
    out = {"locked": False, "locked_until": None, "failed_count": 0, "kind": None}
    cur.execute("select failed_count, locked_until, (locked_until > now()) locked from iam.local_credential"
                " where user_id = %s", (user_id,))
    cr = cur.fetchone()
    if cr:
        out["failed_count"] = cr["failed_count"] or 0
        if cr["locked"]:
            out.update(locked=True, locked_until=cr["locked_until"], kind="local")
    pv = parivar_locks(cur, [emp_code]).get(emp_code)
    if pv:
        if not out["locked"] or pv["locked_until"] > out["locked_until"]:
            out.update(locked=True, locked_until=pv["locked_until"], kind="parivar")
        out["failed_count"] = max(out["failed_count"], pv["failed_count"])
    elif not out["locked"]:
        out["failed_count"] = max(out["failed_count"], code_failures(cur, emp_code))
    return out
