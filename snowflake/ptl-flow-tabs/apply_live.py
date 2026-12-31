"""Puts ptl_flow_layout.py on the live PTL picking dashboard (31-Dec-2026, V64150; approved by Anupam, whose dashboard it is).
Needs V_WM_PTL_WAVE_STATUS_FLOW.sql first. One transaction; stops when the dashboard or its dataset is not as in backup/.
Undo: python apply_live.py undo (puts both back from backup/)."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, HERE]
for k, v in re.findall(r"^set (PULSE_\w+)=(.*?)\s*$", open(os.path.join(ROOT, "env.bat"), encoding="utf-8").read(), re.M):
    os.environ.setdefault(k, v)
import psycopg
from psycopg.rows import dict_row

import ptl_flow_layout as L
from pulse import db
from pulse.modules import bi

NEW = "V2RETAIL.PULSE.V_WM_PTL_WAVE_STATUS_FLOW"
load = lambda n: json.load(open(os.path.join(HERE, "backup", n), encoding="utf-8"))
ds0, rp0 = load("dataset_wm_ptl_wave_status_20261231.json"), load("dashboard_f38db886_20261231.json")
undo = sys.argv[1:] == ["undo"]
with psycopg.connect(db.settings().database_url, row_factory=dict_row, connect_timeout=8) as c:
    cur = c.cursor()
    cur.execute("select * from bi.dataset where code = %s for update", (L.DATASET,))
    ds = cur.fetchone()
    cur.execute("select * from bi.report where id = %s for update", (L.DASH,))
    rp = cur.fetchone()
    new = {"src": NEW, "meas": L.measures(ds0["measures"]), "def": L.layout(rp0["definition"])}
    old = {"src": ds0["source_object"], "meas": ds0["measures"], "def": rp0["definition"]}
    a, b = (new, old) if undo else (old, new)
    if (ds["source_object"], ds["measures"], rp["definition"]) != (a["src"], a["meas"], a["def"]):
        sys.exit("STOP: the live dashboard is not as expected, nothing changed")
    bi._validate_dataset(bi.DatasetIn(**{k: ds[k] for k in bi.DatasetIn.model_fields} | {"source_object": b["src"], "measures": b["meas"]}))
    bi.validate_definition(b["def"], {**ds, "measures": b["meas"]})
    cur.execute("select id from iam.users where emp_code = 'V64150'")
    uid = cur.fetchone()["id"]
    cur.execute("update bi.dataset set source_object = %s, measures = %s, updated_at = now(), updated_by = %s where code = %s",
                (b["src"], json.dumps(b["meas"]), uid, L.DATASET))
    cur.execute("update bi.report set definition = %s, updated_at = now(), updated_by = %s where id = %s", (json.dumps(b["def"]), uid, L.DASH))
    note = {"why": "PTL GRT: next action texts, qty split in two boxes; PTL BIN TO BIN: only V05 / V06 / V07", "approved_by": "Anupam (dashboard owner), as told by V64150",
            "source": [a["src"], b["src"]], "undo": undo}
    for act, typ, oid in (("bi.dataset.save", "bi_dataset", L.DATASET), ("bi.report.update", "bi_report", L.DASH)):
        cur.execute("insert into audit.event (actor_id, actor_emp_code, action, outcome, object_type, object_id, details) values (%s, 'V64150', %s, 'ok', %s, %s, %s)",
                    (uid, act, typ, oid, json.dumps(note)))
print("done", "undo" if undo else "live", b["src"])
