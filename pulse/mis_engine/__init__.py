"""MIS engine: a copy of the DFS (sale-plan) ml-engine MIS routes, mounted in V2Pulse by pulse.modules.mis.

The signed-in V2Pulse user (employee code) is the report owner: pulse.modules.mis sets CURRENT_USER for
each request, and _who() in the copied routes reads it instead of the `user` value the browser sends."""
import contextvars

CURRENT_USER: contextvars.ContextVar = contextvars.ContextVar("mis_current_user", default=None)
# True when the signed-in user has mis.admin: they may edit / delete saved reports they did not create
# (reports saved in DFS have CREATED_BY 'unknown', so nobody else could ever change them).
CURRENT_ADMIN: contextvars.ContextVar = contextvars.ContextVar("mis_current_admin", default=False)


def who(u=None):
    me = CURRENT_USER.get()
    return (str(me or u or "").strip() or "unknown")[:120]


def may_change(owner, me):
    """The creator, or a V2Pulse MIS admin, may change a saved report definition."""
    return owner == me or bool(CURRENT_ADMIN.get())
