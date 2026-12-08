"""Move the other teams' 109 short tasks (median run < 60 s, p95 < 300 s) to serverless (2026-11-27, user approved:
"Other teams' tasks to serverless", $300/day target). Same method as convert_pulse.py, across all schemas.
Undo: python convert_others.py --undo  (original warehouses in undo_other_tasks.json).
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sfconn

HERE = os.path.dirname(os.path.abspath(__file__))
UNDO = os.path.join(HERE, "undo_other_tasks.json")
undo = "--undo" in sys.argv

conn = sfconn.connect(warehouse="WH_SAP_ADMIN", database="V2RETAIL")
cur = conn.cursor()
cur.execute("show tasks in account")
cur.execute('select "database_name", "schema_name", "name", "warehouse", "owner", "state", "predecessors"'
            ' from table(result_scan(last_query_id()))')
live = {"%s.%s.%s" % (r[0], r[1], r[2]): r for r in cur.fetchall()}

if undo:
    saved = json.load(open(UNDO))
else:
    pulse_done = set(json.load(open(os.path.join(HERE, "undo_pulse_tasks.json"))))
    saved = {}
    for x in csv.DictReader(open(os.path.join(HERE, "tasks.csv"), encoding="utf-8")):
        if x["verdict"] == "SERVERLESS" and x["task"].split(".")[2] not in pulse_done and x["task"] in live:
            saved[x["task"]] = live[x["task"]][3]
    json.dump(saved, open(UNDO, "w"), indent=1)
    cur.execute("use role ACCOUNTADMIN")
    for role in sorted({live[t][4] for t in saved} - {"ACCOUNTADMIN", "DATA_PLATFORM_ADMIN"}):
        cur.execute("grant execute managed task on account to role %s" % role)
        print("granted EXECUTE MANAGED TASK to", role)


def q(sql, role):
    cur.execute("use role %s" % role)
    cur.execute("use secondary roles none")
    cur.execute(sql)


def root_of(t):
    """The top task of t's graph (Snowflake only lets members change while the TOP root is suspended)."""
    preds = json.loads(live[t][6] or "[]")
    if not preds:
        return None
    cur_t, seen = preds[0].strip('"'), set()
    while cur_t in live and cur_t not in seen:
        seen.add(cur_t)
        up = json.loads(live[cur_t][6] or "[]")
        if not up:
            return cur_t
        cur_t = up[0].strip('"')
    return cur_t


names = list(saved)
roots = {n: root_of(n) for n in names}
names.sort(key=lambda n: roots[n] is None)          # children first
root_set = sorted({r for r in roots.values() if r and r in live})
for r in root_set:
    q("alter task %s suspend" % r, live[r][4])

done, failed = [], []
for n in names:
    owner, state = live[n][4], live[n][5]
    try:
        q("alter task %s suspend" % n, owner)
        if undo:
            q("alter task %s set warehouse = %s" % (n, saved[n]), owner)
        else:
            q("alter task %s unset warehouse" % n, owner)
            q("alter task %s set user_task_managed_initial_warehouse_size = 'XSMALL'" % n, owner)
        if state == "started":
            q("alter task %s resume" % n, owner)
        done.append(n)
    except Exception as e:  # noqa: BLE001
        failed.append((n, str(e)[:200]))
        try:
            if state == "started":
                q("alter task %s resume" % n, owner)
        except Exception:  # noqa: BLE001
            pass
for r in root_set:
    if live[r][5] == "started":
        q("alter task %s resume" % r, live[r][4])

cur.execute("use role ACCOUNTADMIN")
cur.execute("show tasks in account")
cur.execute('select "database_name", "schema_name", "name", "warehouse", "state" from table(result_scan(last_query_id()))')
after = {"%s.%s.%s" % (r[0], r[1], r[2]): r for r in cur.fetchall()}
bad = [n for n in names if after[n][4] != live[n][5] or ((after[n][3] is not None) != undo)]
roots_bad = [r for r in root_set if after[r][4] != live[r][5]]
print("changed %d, failed %d, mismatches %s, roots not restored %s" % (len(done), len(failed), bad, roots_bad))
for f in failed:
    print("FAILED", f)
conn.close()
