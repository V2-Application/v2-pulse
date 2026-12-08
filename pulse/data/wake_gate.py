"""Let a polling job skip its warehouse queries when nothing it reads has changed.

check() asks Snowflake for the change tokens (SYSTEM$LAST_CHANGE_COMMIT_TIME) of the objects a job reads, in a
session whose warehouse does not exist, so asking costs no warehouse time. The job skips when the tokens and
its `context` (for example "inside build hours") equal those of its last full run that found nothing to do,
and that run was less than max_age_min ago - so time-based rules in the job still run at least that often.
Any doubt (an error, an object without tokens) means "do not skip": the job then behaves exactly as before.
"""
import threading
import time

NO_WAREHOUSE = "PULSE_MART_NO_WAREHOUSE"   # does not exist on purpose: a metadata-only session
_state: dict = {}
_conn = {"profile": None, "c": None}
_lock = threading.Lock()


def tokens(objects: tuple, profile: str = "mis") -> tuple | None:
    from . import mart
    from . import snowflake as sf
    with _lock:
        try:
            c = _conn["c"]
            if c is None or c.is_closed() or _conn["profile"] != profile:
                c = sf.connect(profile, {"job": "wake_gate"}, warehouse=NO_WAREHOUSE)
                _conn.update(profile=profile, c=c)
            got = mart.lcct_many(c, list(objects))
        except Exception:  # noqa: BLE001
            _conn["c"] = None
            return None
    out = tuple(got.get(o, (None, None))[0] for o in objects)
    return None if any(t is None for t in out) else out


def check(job: str, objects: tuple, context, profile: str = "mis", max_age_min: int = 60) -> tuple[bool, tuple | None]:
    """(skip, tokens): pass tokens to idle() when the full run finds nothing to do."""
    toks = tokens(objects, profile)
    st = _state.get(job)
    if toks and st and st["tokens"] == toks and st["context"] == context and time.time() - st["at"] < max_age_min * 60:
        return True, toks
    return False, toks


def idle(job: str, toks: tuple | None, context):
    """Remember a full run that found nothing to do; until anything changes, the next ticks skip."""
    if toks:
        _state[job] = {"tokens": toks, "context": context, "at": time.time()}
    else:
        _state.pop(job, None)


def busy(job: str):
    _state.pop(job, None)
