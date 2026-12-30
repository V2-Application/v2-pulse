"""ARTICLE MASTER PHOTOS (23-Dec-2026, Nikhil): which generic x colour has a photo on articlemaster.v2retail.net.

Photos are <generic>-<old colour code>.jpg (else the new code) and <generic>.jpg. Two parts:
  1. pic_states()  - asks the photo site for a few pairs, live (DC Generic's /pic-status route: rows not in the table yet)
  2. PULSE.MIS_PIC_STATUS - the answer for every generic x colour of DC Generic and the added tables with a PIC URL column
     (T_ST_MJ_GEN_CLR ...), so the reports can filter / sort / export by it: GREEN = a photo of the colour, YELLOW = only
     other photos of the article, RED = none. Kept by the worker job pic_status_refresh (nightly, background thread):
     new pairs first, then the pairs without their own photo, then GREEN ones older than 30 days, for JOB_BUDGET_S at most;
     what is left waits for the next night. By hand: python -m pulse.modules.mis_article_photo
"""
import json
import logging
import threading
import time

from .mis_explorer_engine import make_reader

log = logging.getLogger("pulse.mis_article_photo")
_read, _connect = make_reader("mis-article-photo")

# 23-Dec-2026 (Nikhil: "no image in viewer - hyperlink red; no image of the colour but other images - yellow; else default"): what
# the photo popup will show for a page of generic x new-colour pairs, by the popup's own rule - "mine" = a photo of the row's
# colour (old code(s), then new), "other" = only other colours' / the generic's photo, "none" = no photo at all, null = the photo
# site did not answer (the page keeps the default colour). HEAD requests only (no image is downloaded), PIC_WORKERS at a time
# for the whole process, answers kept: found PIC_YES_S, not found PIC_NO_S (a photo uploaded later shows within the hour).
PIC_HOST = "https://articlemaster.v2retail.net/"
PIC_WORKERS, PIC_YES_S, PIC_NO_S, PIC_CLR_S, PIC_MAX = 12, 7 * 86400, 3600, 6 * 3600, 60
_PIC_HAS: dict = {}    # photo file -> (exists, checked at)
_PIC_CLR: dict = {}    # generic -> ([(old, new), ...], read at)
_PIC_LOCK = threading.Lock()
_PIC_RT: dict = {}


def _pic_rt(workers=PIC_WORKERS):
    """The shared HTTP client and worker threads (one set per size), made on first use."""
    with _PIC_LOCK:
        if workers not in _PIC_RT:
            import httpx
            from concurrent.futures import ThreadPoolExecutor
            _PIC_RT[workers] = (httpx.Client(timeout=8, headers={"User-Agent": "V2Pulse"}, follow_redirects=False,
                                             limits=httpx.Limits(max_connections=workers, max_keepalive_connections=workers)),
                                ThreadPoolExecutor(workers, thread_name_prefix="pic-head"))
        return _PIC_RT[workers]


def _pic_file(gen, clr=None):
    from urllib.parse import quote
    return gen + ("-" + quote(clr, safe="!~*'()") if clr else "") + ".jpg"


def _pic_has(http, f):
    """True / False = the photo exists / does not; None = no clear answer (not remembered)."""
    hit = _PIC_HAS.get(f)
    if hit and time.time() - hit[1] < (PIC_YES_S if hit[0] else PIC_NO_S):
        return hit[0]
    try:
        r = http.head(PIC_HOST + f)
    except Exception:  # noqa: BLE001 - timeout / connection: unknown, not "no photo"
        return None
    ok = True if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") else False if r.status_code == 404 else None
    if ok is not None:
        if len(_PIC_HAS) > 200000:
            _PIC_HAS.clear()
        _PIC_HAS[f] = (ok, time.time())
    return ok


def _pic_any(http, files):
    """True at the first photo found, False when none exists, None when that is not certain."""
    sure = True
    for f in files:
        ok = _pic_has(http, f)
        if ok:
            return True
        sure = sure and ok is False
    return False if sure else None


def _pic_state(http, gen, clr, colours, own=None):
    """own = the row's own old code (DC Generic knows it, in PIC_URL); without it every old code of the new one is the row's."""
    olds = [own] if own else [o for o, n in colours if n == clr and o]
    mine = list(dict.fromkeys([_pic_file(gen, c) for c in olds + [clr]]))
    a = _pic_any(http, mine)
    if a is not False:
        return "mine" if a else None
    rest = [_pic_file(gen)] + [_pic_file(gen, c) for o, n in colours for c in (o, n) if c]
    b = _pic_any(http, [f for f in dict.fromkeys(rest) if f not in mine])
    return None if b is None else "other" if b else "none"


def pic_states(items, workers=PIC_WORKERS):
    """[(generic, new colour, the row's old colour or None), ...] -> the popup's state of each, in the same order."""
    now = time.time()
    need = sorted({g for g, _c, _o in items if g not in _PIC_CLR or now - _PIC_CLR[g][1] > PIC_CLR_S})
    if need:
        got = {g: [] for g in need}
        _n, rows = _read("SELECT DISTINCT GEN_ART_NUMBER_TXT, TRIM(OLD_COLOR_CODE), TRIM(NEW_COLOR_CODE) FROM V2RETAIL.GOLD.DIM_PRODUCT_V2"
                         f" WHERE GEN_ART_NUMBER_TXT IN ({', '.join(['%s'] * len(need))})", need)
        for g, o, n in rows:
            if o or n:
                got[str(g)].append((o or None, n or None))
        if len(_PIC_CLR) > 100000:
            _PIC_CLR.clear()
        _PIC_CLR.update({g: (v, now) for g, v in got.items()})
    clrs = {g: _PIC_CLR.get(g, ([], 0))[0] for g, _c, _o in items}
    http, pool = _pic_rt(workers)
    return list(pool.map(lambda x: _pic_state(http, x[0], x[1], clrs[x[0]], x[2]), items))


# ══ THE STATUS TABLE ══════════════════════════════════════════════════════════════════════════════════════════════════
T_STATUS = "V2RETAIL.PULSE.MIS_PIC_STATUS"
COLOUR = {"mine": "GREEN", "other": "YELLOW", "none": "RED"}
JOB_WORKERS, JOB_CHUNK, JOB_BUDGET_S = 32, 2000, 3 * 3600
_READY = {"ok": False, "at": 0.0}
_RUN = threading.Lock()


def status_sql(gen, clr, own="''"):
    """(select term, join) that adds PIC_STATUS to a source, by the SQL of its generic, new colour and own old colour ('' = every
    old code of the new one counts). Before the table exists the column is there, blank."""
    if not _READY["ok"] and time.time() - _READY["at"] > 60:
        _READY["at"] = time.time()
        try:
            _read(f"SELECT 1 FROM {T_STATUS} LIMIT 0", [])
            _READY["ok"] = True
        except Exception:  # noqa: BLE001 - first fill still to come
            pass
    if not _READY["ok"]:
        return "NULL::VARCHAR AS PIC_STATUS", ""
    return "xps.COLOUR AS PIC_STATUS", f" LEFT JOIN {T_STATUS} xps ON xps.GEN = {gen} AND xps.CLR = {clr} AND xps.OWN = {own}"


def _pairs_sql():
    """Every generic x new colour x own old colour the reports show, A = 1 for articles with 0001 stock or sale this month."""
    from . import mis_dc_rpt as dc
    from . import mis_sf_table as sft
    parts = [f"SELECT TO_VARCHAR(TRY_TO_NUMBER(g.GEN_ART)) AS G, COALESCE(NULLIF(TRIM(g.NEW_COLOR_CODE), ''), {dc._PCLR}) AS C, {dc._PCLR} AS O, 0 AS A"
             f" FROM {dc.T_GEN} g WHERE TRY_TO_NUMBER(g.GEN_ART) IS NOT NULL AND {dc._PCLR} IS NOT NULL"]
    for name in list(sft.registered()):
        try:
            cols = {c for c, _t, _s in sft._columns(name)}
        except Exception:  # noqa: BLE001 - a dropped table
            continue
        if {"GEN_ART_NUMBER", "NEW_COLOR_CODE"} <= cols:
            act = ("IFF(NVL(K_0001__STOCK_Q, 0) <> 0 OR NVL(S_MTD__SALE_V, 0) <> 0, 1, 0)" if {"K_0001__STOCK_Q", "S_MTD__SALE_V"} <= cols else "0")
            parts.append(f"SELECT TO_VARCHAR(GEN_ART_NUMBER), TRIM(NEW_COLOR_CODE), '', {act} FROM {name}"
                         f" WHERE GEN_ART_NUMBER IS NOT NULL AND NULLIF(TRIM(NEW_COLOR_CODE), '') IS NOT NULL")
    return " UNION ALL ".join(parts)


def refresh(budget_s=JOB_BUDGET_S, say=log.info):
    """Check what is due and write it, JOB_CHUNK pairs at a time (stopping loses at most one chunk)."""
    if not _RUN.acquire(blocking=False):
        return {"running": True}
    try:
        t0 = time.time()
        conn = _connect()
        try:
            conn.cursor().execute(f"CREATE TABLE IF NOT EXISTS {T_STATUS} (GEN VARCHAR, CLR VARCHAR, OWN VARCHAR, COLOUR VARCHAR, CHECKED_AT TIMESTAMP_NTZ)")
        finally:
            conn.close()
        _n, due = _read(f"""WITH w AS (SELECT G, C, O, MAX(MAX(A)) OVER (PARTITION BY G) AS A FROM ({_pairs_sql()}) GROUP BY G, C, O)
            SELECT w.G, w.C, w.O FROM w LEFT JOIN {T_STATUS} s ON s.GEN = w.G AND s.CLR = w.C AND s.OWN = w.O
            WHERE s.GEN IS NULL OR s.CHECKED_AT < DATEADD(hour, IFF(s.COLOUR = 'GREEN', -720, -20), SYSDATE())
            ORDER BY IFF(s.GEN IS NULL, 0, IFF(s.COLOUR = 'GREEN', 2, 1)), w.A DESC, w.G, w.C, w.O""", [])
        done = unknown = 0
        for i in range(0, len(due), JOB_CHUNK):
            if time.time() - t0 > budget_s:
                break
            part = [(str(g), str(c), str(o or "") or None) for g, c, o in due[i:i + JOB_CHUNK]]
            st = pic_states(part, JOB_WORKERS)
            rows = [[g, c, o or "", COLOUR[x]] for (g, c, o), x in zip(part, st) if x]
            unknown += len(part) - len(rows)
            if not rows and len(part) >= 100:
                raise RuntimeError("The photo site is not answering - stopped, the next run goes on from here.")
            if rows:
                conn = _connect()
                try:
                    conn.cursor().execute(
                        f"MERGE INTO {T_STATUS} t USING (SELECT value[0]::VARCHAR AS GEN, value[1]::VARCHAR AS CLR, value[2]::VARCHAR AS OWN,"
                        f" value[3]::VARCHAR AS COLOUR FROM TABLE(FLATTEN(PARSE_JSON(%s)))) n ON t.GEN = n.GEN AND t.CLR = n.CLR AND t.OWN = n.OWN"
                        f" WHEN MATCHED THEN UPDATE SET COLOUR = n.COLOUR, CHECKED_AT = SYSDATE()"
                        f" WHEN NOT MATCHED THEN INSERT (GEN, CLR, OWN, COLOUR, CHECKED_AT) VALUES (n.GEN, n.CLR, n.OWN, n.COLOUR, SYSDATE())",
                        (json.dumps(rows),))
                finally:
                    conn.close()
            done += len(rows)
            say(f"photo status: {done:,} of {len(due):,} done, {unknown:,} no answer, {time.time() - t0:.0f}s")
        return {"due": len(due), "done": done, "no_answer": unknown, "seconds": round(time.time() - t0)}
    finally:
        _RUN.release()


def tick():
    """The worker job: starts the refresh in a background thread and returns at once."""
    if _RUN.locked():
        return {"running": True}

    def go():
        try:
            log.info("photo status refresh: %s", refresh())
        except Exception:  # noqa: BLE001 - the reports work on with the last status
            log.exception("photo status refresh failed")
    threading.Thread(target=go, name="pic-status", daemon=True).start()
    return {"started": True}


if __name__ == "__main__":
    print(refresh(budget_s=12 * 3600, say=lambda m: print(m, flush=True)))
