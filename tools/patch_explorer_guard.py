"""25-Nov-2026: add rebuild_guard to the four MIS explorers (credit review). Byte-level, keeps each file's line endings."""
import ast
import sys

ROOT = r"//192.168.151.27/D/Mahesh/Python/v2pulse/pulse/modules/"

HELPER = '''

# 25-Nov-2026 (credit review: one morning had 4 ST-ARTICLE + 5 ST-MJ + 2 each of the others, ~3 h of AKS_WH_L for
# one day of data). Holds a scheduled same-day rebuild while it would only redo work:
#   - the new day is not loaded yet (05:00 pass): a reload of yesterday's data waits for today's load, which
#     rebuilds anyway (it used to rebuild the old day at 05:00 and again at 05:25);
#   - a same-day trigger (reload, DFS view republish, window-average rebuild) less than SETTLE_MIN old: DFS
#     republishes its views twice within minutes and two jobs rebuild the window averages, so wait until quiet
#     and build once. A new day, a first build and a manual Rebuild are never held.
SETTLE_MIN = 15


def rebuild_guard(requested, ok, ready, finish_ist, src_changed=None):
    """None to build now, else the tick outcome to return instead."""
    if requested or ok is None or ready is None or ready > ok[0]:
        return None
    now = datetime.now(IST)
    if ready < now.date() - timedelta(days=1):
        return {"waiting_for_load": True, "held": "new day not loaded yet"}
    trig = [t for t in (finish_ist, src_changed) if t is not None and t > ok[1]]
    if trig and (now.replace(tzinfo=None) - max(trig)).total_seconds() < SETTLE_MIN * 60:
        return {"settling": max(trig).isoformat()}
    return None
'''

ANCHOR_RULE = "        # 17-Nov-2026 (user: \"already decided the schedule time - why is a rebuild going on?\""

GUARD_SRC = '''        if need:
            _hold = rebuild_guard(requested, ok, ready, finish_ist, src_changed)
            if _hold:
                return _hold
'''
GUARD_NOSRC = GUARD_SRC.replace(", src_changed)", ")")

STMJ_WAIT = '''        # 25-Nov-2026: ST-ARTICLE joins the ST-MJ table, so build after ST-MJ has the same day and has been quiet
        # for 10 min - every ST-MJ rebuild used to start another 15-50 min ST-ARTICLE build. Not after 07:00.
        if need and not requested and ok is not None and datetime.now(IST).hour < 7:
            cur.execute(f"SELECT STATUS, AS_OF, DATEDIFF(minute, COALESCE(FINISHED_AT, STARTED_AT), {NOW_IST})"
                        f" FROM {STMJ_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
            sm = cur.fetchone()
            if sm is not None and (sm[0] in ("BUILDING", "REQUESTED") or (sm[0] == "OK" and sm[1] is not None
                                   and sm[1] < ready) or (sm[2] is not None and sm[2] < 10)):
                return {"waiting_for_stmj": True}
'''


def patch(name, edits):
    p = ROOT + name
    raw = open(p, "rb").read()
    nl = b"\r\n" if b"\r\n" in raw else b"\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new, count in edits:
        n = text.count(old)
        if n != count:
            sys.exit("%s: expected %d of %r, found %d" % (name, count, old[:60], n))
        text = text.replace(old, new)
    ast.parse(text)
    out = text.replace("\n", nl.decode()).encode("utf-8")
    open(p, "wb").write(out)
    print("patched %s (%s endings, %d -> %d bytes)" % (name, "CRLF" if nl == b"\r\n" else "LF", len(raw), len(out)))


# 1) helper in mis_var_explorer (after LOAD_STATE_SQL), and its own guard
var_anchor = '\n WHERE STARTED_AT > DATEADD(day, -30, CURRENT_TIMESTAMP())"""\n'
patch("mis_var_explorer.py", [
    (var_anchor, var_anchor + HELPER, 1),
    (ANCHOR_RULE, GUARD_NOSRC.replace("src_changed", "") + ANCHOR_RULE, 1),
])
# 2) day-trend: same (no view trigger)
patch("mis_day_trend_explorer.py", [
    ("from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST",
     "from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST, rebuild_guard", 1),
    (ANCHOR_RULE, GUARD_NOSRC + ANCHOR_RULE, 1),
])
# 3) ST-MJ: with the view / window-average trigger
patch("mis_stmj_explorer.py", [
    ("from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST",
     "from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST, rebuild_guard", 1),
    (ANCHOR_RULE, GUARD_SRC + ANCHOR_RULE, 1),
])
# 4) ST-ARTICLE: guard + wait for ST-MJ
patch("mis_st_art_explorer.py", [
    ("from .mis_stmj_explorer import T_DATA as STMJ_TABLE",
     "from .mis_stmj_explorer import T_DATA as STMJ_TABLE, T_META as STMJ_META", 1),
    ("from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST",
     "from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST, rebuild_guard", 1),
    (ANCHOR_RULE, GUARD_SRC + STMJ_WAIT + ANCHOR_RULE, 1),
])
