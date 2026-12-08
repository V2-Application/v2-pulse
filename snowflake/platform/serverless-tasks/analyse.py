"""Task idle analysis (2026-11-25): which warehouse tasks wake a warehouse, what they cost, and which can go serverless.

For every started task that runs on a warehouse (last 7 days):
  runs/day, median / p95 run seconds, compute credits attributed to its runs (incl. child statements of procedures),
  wakes/day = runs that started within 3 s after that warehouse resumed (the task itself woke it),
  idle cost of those wakes ~ (60 s minimum + 30 s auto-suspend tail - run seconds) at the warehouse's credit rate.
Verdict: SERVERLESS (median < 60 s and p95 < 300 s), ALIGN (longer, but on its own minute), KEEP.
Writes tasks.csv next to this file and prints summaries.
"""
import csv
import os
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sfconn

HERE = os.path.dirname(os.path.abspath(__file__))
RATE = {"X-Small": 1, "Small": 2, "Medium": 4, "Large": 8}

conn = sfconn.connect(warehouse="WH_SAP_ADMIN", database="V2RETAIL")
cur = conn.cursor()

cur.execute("show tasks in account")
cur.execute('select "database_name", "schema_name", "name", "warehouse", "schedule", "owner", "comment", "predecessors"'
            ' from table(result_scan(last_query_id())) where "state" = \'started\' and "warehouse" is not null')
tasks = {(r[0], r[1], r[2]): r for r in cur.fetchall()}
print("started warehouse tasks:", len(tasks))

cur.execute("show warehouses")
cur.execute('select "name", "size" from table(result_scan(last_query_id()))')
size = dict(cur.fetchall())

cur.execute("""
select database_name, schema_name, name, query_id, query_start_time, completed_time,
       datediff('millisecond', query_start_time, completed_time) / 1000 secs
  from snowflake.account_usage.task_history
 where scheduled_time >= dateadd('day', -7, current_date()) and scheduled_time < current_date()
   and state = 'SUCCEEDED' and query_start_time is not null""")
runs = defaultdict(list)
for db, sch, n, qid, st, en, secs in cur.fetchall():
    if (db, sch, n) in tasks:
        runs[(db, sch, n)].append((qid, st, float(secs or 0)))

cur.execute("""
select coalesce(root_query_id, query_id) q, sum(credits_attributed_compute) c
  from snowflake.account_usage.query_attribution_history
 where start_time >= dateadd('day', -8, current_date()) group by 1""")
credits = dict(cur.fetchall())

cur.execute("""
select warehouse_name, timestamp from snowflake.account_usage.warehouse_events_history
 where timestamp >= dateadd('day', -7, current_date()) and timestamp < current_date()
   and event_name = 'RESUME_WAREHOUSE' and event_state = 'STARTED' order by 1, 2""")
resumes = defaultdict(list)
for wh, ts in cur.fetchall():
    resumes[wh].append(ts)
conn.close()

import bisect
from datetime import timedelta


def woke(wh, st):
    # the run is stamped when submitted; the warehouse finishes resuming a few seconds later
    lst = resumes.get(wh, [])
    i = bisect.bisect_left(lst, st - timedelta(seconds=5))
    return i < len(lst) and (lst[i] - st).total_seconds() <= 60


def wake_idx(wh, st):
    lst = resumes.get(wh, [])
    i = bisect.bisect_left(lst, st - timedelta(seconds=5))
    return i if i < len(lst) and (lst[i] - st).total_seconds() <= 60 else None


# a wake shared by tasks that start together is split between them, so totals count each resume once
sharers = defaultdict(set)
for key, t in tasks.items():
    for _, st, _ in runs.get(key, []):
        i = wake_idx(t[3], st)
        if i is not None:
            sharers[(t[3], i)].add(key)


def wake_share(key, wh, rs):
    tot_share = 0.0
    for _, st, _ in rs:
        i = wake_idx(wh, st)
        if i is not None:
            tot_share += 1.0 / len(sharers[(wh, i)])
    return tot_share


rows = []
for key, t in tasks.items():
    db, sch, n, wh, sched, owner, comment, preds = t
    rs = runs.get(key, [])
    if not rs:
        continue
    secs = sorted(s for _, _, s in rs)
    med = statistics.median(secs)
    p95 = secs[min(len(secs) - 1, int(0.95 * len(secs)))]
    cr = sum(float(credits.get(q, 0) or 0) for q, _, _ in rs) / 7
    wakes = wake_share(key, wh, rs) / 7
    rate = RATE.get(size.get(wh, "X-Small"), 1)
    idle = wakes * max(0.0, 90 - med) / 3600 * rate
    if med < 60 and p95 < 300:
        verdict = "SERVERLESS"
    elif wakes >= 1:
        verdict = "ALIGN"
    else:
        verdict = "KEEP"
    rows.append({"task": "%s.%s.%s" % (db, sch, n), "warehouse": wh, "owner_role": owner, "schedule": sched or "after: " + (preds or ""),
                 "runs_day": round(len(rs) / 7, 1), "median_s": round(med, 1), "p95_s": round(p95, 1),
                 "credits_day": round(cr, 3), "wakes_day": round(wakes, 1), "idle_cr_day": round(idle, 3),
                 "verdict": verdict, "comment": (comment or "")[:120]})

rows.sort(key=lambda r: -(r["idle_cr_day"] + r["credits_day"]))
with open(os.path.join(HERE, "tasks.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

tot = defaultdict(lambda: defaultdict(float))
for r in rows:
    for k in ("all", r["warehouse"], "role:" + r["owner_role"], "verdict:" + r["verdict"]):
        a = tot[k]
        a["tasks"] += 1
        a["runs"] += r["runs_day"]
        a["wakes"] += r["wakes_day"]
        a["idle"] += r["idle_cr_day"]
        a["cr"] += r["credits_day"]
print("group | tasks | runs/day | wakes/day | idle cr/day | work cr/day")
for k, a in sorted(tot.items(), key=lambda x: -x[1]["idle"]):
    print("%s | %d | %.0f | %.0f | %.2f | %.2f" % (k, a["tasks"], a["runs"], a["wakes"], a["idle"], a["cr"]))
print("\nTOP 25")
for r in rows[:25]:
    print(" | ".join(str(r[c]) for c in ("task", "warehouse", "owner_role", "schedule", "runs_day", "median_s", "wakes_day", "idle_cr_day", "credits_day", "verdict")))
