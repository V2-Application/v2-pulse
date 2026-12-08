"""Move V2Pulse's 44 short tasks (PULSE schema, median run < 60 s) from warehouses to serverless (2026-11-25, user approved).

Why: each run on a warehouse that was asleep bills >= 60 s + a 30 s tail; serverless bills per second, no idle.
Undo: python convert_pulse.py --undo  (re-sets each task's original warehouse from undo_pulse_tasks.json).
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sfconn

HERE = os.path.dirname(os.path.abspath(__file__))
cands = json.load(open(os.path.join(HERE, "pulse_candidates.json")))
UNDO = os.path.join(HERE, "undo_pulse_tasks.json")
undo = "--undo" in sys.argv

conn = sfconn.connect(warehouse="WH_SAP_ADMIN", database="V2RETAIL")
cur = conn.cursor()
cur.execute("show tasks in schema V2RETAIL.PULSE")
cur.execute('select "name", "owner", "warehouse", "state", "predecessors" from table(result_scan(last_query_id()))')
live = {r[0]: r for r in cur.fetchall()}


def q(sql, role):
    cur.execute("use role %s" % role)
    cur.execute(sql)


def fq(n):
    return "V2RETAIL.PULSE.%s" % n


if undo:
    saved = json.load(open(UNDO))
else:
    saved = {c["name"]: c["wh"] for c in cands}
    json.dump(saved, open(UNDO, "w"), indent=1)
    cur.execute("use role ACCOUNTADMIN")
    cur.execute("grant execute managed task on account to role DATA_PLATFORM_ADMIN")
    print("granted EXECUTE MANAGED TASK to DATA_PLATFORM_ADMIN")

names = list(saved)
# group each task with the root it runs after (one level deep here); roots are paused while members change
roots = {}
for n in names:
    preds = json.loads(live[n][4] or "[]")
    roots[n] = preds[0].split(".")[-1] if preds else None

names.sort(key=lambda n: roots[n] is None)   # children first, so no root is resumed before its children change
done, failed = [], []
for root in sorted({r for r in roots.values() if r}):
    q("alter task %s suspend" % fq(root), live[root][1])
for n in names:
    owner = live[n][1]
    try:
        q("alter task %s suspend" % fq(n), owner)
        if undo:
            q("alter task %s set warehouse = %s" % (fq(n), saved[n]), owner)
        else:
            q("alter task %s unset warehouse" % fq(n), owner)
            q("alter task %s set user_task_managed_initial_warehouse_size = 'XSMALL'" % fq(n), owner)
        if live[n][3] == "started":
            q("alter task %s resume" % fq(n), owner)
        done.append(n)
    except Exception as e:  # noqa: BLE001
        failed.append((n, str(e)[:200]))
        try:
            if live[n][3] == "started":
                q("alter task %s resume" % fq(n), owner)
        except Exception:  # noqa: BLE001
            pass
for root in sorted({r for r in roots.values() if r}):
    if live[root][3] == "started":
        q("alter task %s resume" % fq(root), live[root][1])

cur.execute("use role ACCOUNTADMIN")
cur.execute("show tasks in schema V2RETAIL.PULSE")
cur.execute('select "name", "warehouse", "state" from table(result_scan(last_query_id()))')
after = {r[0]: r for r in cur.fetchall()}
bad = [n for n in names if after[n][2] != live[n][3] or ((after[n][1] is not None) != undo)]
print("changed: %d, failed: %d, state/warehouse mismatches: %s" % (len(done), len(failed), bad))
for f in failed:
    print("FAILED", f)
for root in sorted({r for r in roots.values() if r}):
    print("root", root, "state now", after[root][2], "(was %s)" % live[root][3])
conn.close()
