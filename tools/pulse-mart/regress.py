import os, sys, json, types
os.environ["PULSE_DATABASE_URL"] = "postgresql://pulse_app:pulse_app@127.0.0.1:55441/pulse_ref"
os.environ["PULSE_DATABASE_OWNER_URL"] = "postgresql://pulse_owner:pulse_owner@127.0.0.1:55441/pulse_ref"
sys.path.insert(0, r"C:/Users/nikhil.chhokra/Projects/pulse-mart/staging")
sys.path.insert(0, r"C:/Users/NIKHIL~1.CHH/AppData/Local/Temp/claude/C--Users-nikhil-chhokra/fe38e774-8633-4992-bf05-f5979f62d139/scratchpad/livepkg")
from pulse import db
from pulse.db import Scope
from pulse.modules import bi as new
from pulse_live.modules import bi as old
with db.tx() as cur:
    cur.execute("select * from bi.dataset"); ds = {d["code"]: d for d in cur.fetchall()}
    cur.execute("select query_code, params from data.query_log where query_code like 'bi:%%' and error is null and ts > now() - interval '20 days' order by random() limit 20000")
    logs = cur.fetchall()
same = diff = skip = 0
codes = set()
for r in logs:
    code = r["query_code"][3:]; key = r["params"]["key"]; d = ds.get(code)
    if not d: skip += 1; continue
    sc = Scope(all=True) if key[3] in ("ALL", "-") else Scope(all=False, sites=list(key[3]))
    ctx = types.SimpleNamespace(scope=sc)
    try:
        a = old.build_query(d, old.Query(**key[2]), ctx)
    except Exception as e:
        a = ("ERR", type(e).__name__, str(e))
    try:
        b = new.build_query(d, new.Query(**key[2]), ctx)
    except Exception as e:
        b = ("ERR", type(e).__name__, str(e))
    if json.dumps(a, default=str) == json.dumps(b, default=str): same += 1; codes.add(code)
    else:
        diff += 1
        if diff < 4: print("DIFF", code, "\n old:", str(a)[:400], "\n new:", str(b)[:400])
print("identical:", same, "different:", diff, "skipped:", skip, "datasets covered:", len(codes))
