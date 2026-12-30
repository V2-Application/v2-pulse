"""BRS (bank reconciliation statement) -> Snowflake for V2Pulse (28-Dec-2026, Dhyanu).

The FinanceHUB BRS worker (BRS_RECO fh_worker.py on VM-CRM) saves every BRS's lines in FinanceHUB
public.bank_reco_lines (sections STATEMENT, S1-S4, MEMO_IN, MEMO_OUT). Per bank account and as-on date this takes the
latest *done* PROD run (the "after posting to main" re-run replaces the first run), reads its lines, checks the section
counts / totals and the statement figures against the run's own result, and replaces that as-on date in
GOLD.FIN_BRS_RUN / GOLD.FIN_BRS_LINE. Runs already copied are skipped.

Read-only on FinanceHUB (REST select). Writes only our two GOLD tables.
Credentials: SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY from .env (this folder, else ..\\GST_INPUT_REPORT\\.env);
Snowflake DHYANU_SVC key through sf_admin.py. Nothing secret is printed.

  python fin_brs_pulse.py            copy what is new
  python fin_brs_pulse.py --dry      read + check only, no Snowflake writes
  python fin_brs_pulse.py --reload   copy every as-on date again
"""
import datetime as dt
import os
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
BANKS = ("BOM-7601", "PNB-0252")   # PNB added 28-Dec-2026 (user: "add the pnb brs too")
# Runs never to use (same list as BRS_RECO backfill_lines.py EXCLUDE_RUNS); dropped before the latest-per-date choice.
EXCLUDE_RUNS = {"1c23daba-a521-41e9-b3c3-b18d99137479":
                "BOM statement uploaded under PNB-0252 on 16-Dec-2026 (wrong account; difference Rs 30.34 Cr)"}
FROM_AS_ON = dt.date(2026, 11, 1)   # PROD only: the July runs were QA tests, 23/27-Nov set-up tests (no SAP env)
BANK_NAME = {"BOM-7601": "BANK OF MAHARASHTRA - A/C- 60532657601", "PNB-0252": "PUNJAB NATIONAL BANK - A/C- 4615008700000252"}
LINE_COLS = ["RUN_ID", "BANK_ACCOUNT", "AS_ON", "SECTION", "LINE_NO", "NAME", "TXN_DATE", "REF_NO", "AMOUNT", "REMARKS",
             "CLEARING_DATE", "DOC_NO", "BANK_LINE", "CLEARING_DOC", "BANK_DATE", "POST_TO_MAIN", "BANK_REF_NO"]


def env():
    out = {}
    for p in (os.path.join(HERE, ".env"), os.path.join(HERE, "..", "GST_INPUT_REPORT", ".env")):
        if os.path.exists(p):
            for line in open(p, encoding="utf-8-sig"):
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    out.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return out["SUPABASE_URL"].rstrip("/"), out["SUPABASE_SERVICE_ROLE_KEY"]


URL, KEY = env()
HDR = {"apikey": KEY, "Authorization": "Bearer " + KEY}


def runs():
    rows = requests.get(URL + "/rest/v1/bank_reco_runs", headers=HDR, timeout=60, params={
        "select": "id,bank_account,created_at,finished_at,requested_by_name,sap_env,brs_key,brs_name,result",
        "status": "eq.done", "brs_key": "not.is.null", "bank_account": "in.(%s)" % ",".join(BANKS),
        "order": "created_at.asc"}).json()
    latest = {}
    for r in rows:
        res = r.get("result") or {}
        if (r.get("sap_env") or res.get("sap_env")) != "PROD" or not res.get("as_on"):
            continue
        if r["id"] in EXCLUDE_RUNS:
            print("SKIP", r["bank_account"], r["id"][:8], EXCLUDE_RUNS[r["id"]])
            continue
        as_on = dt.datetime.strptime(res["as_on"], "%d-%b-%Y").date()
        if as_on < FROM_AS_ON:
            continue
        r["as_on_d"] = as_on
        latest[(r["bank_account"], as_on)] = r     # ascending order -> the last one wins
    return latest


STMT = {1: "BANK_BAL", 6: "BOOKS_BAL", 8: "SAP_IN", 9: "SAP_OUT", 10: "SAP_MAIN", 11: "SAP_NET", 12: "DIFFERENCE"}


def fetch_lines(run):
    """The run's lines as the BRS worker saved them in FinanceHUB public.bank_reco_lines (read-only, paged)."""
    out, off = [], 0
    while True:
        part = requests.get(URL + "/rest/v1/bank_reco_lines", headers=HDR, timeout=120, params={
            "select": "section,line_no,name,txn_date,ref_no,amount,remarks,clearing_date,doc_no,bank_line,clearing_doc,"
                      "bank_date,post_to_main,bank_ref_no",
            "run_id": "eq." + run["id"], "order": "section,line_no", "limit": "1000", "offset": str(off)})
        part.raise_for_status()
        part = part.json()
        out += part
        if len(part) < 1000:
            break
        off += 1000
    S = {"BANK_NAME": BANK_NAME.get(run["bank_account"])}
    lines = []
    for x in out:
        amt = round(float(x["amount"]), 2)
        if x["section"] == "STATEMENT":
            if x["line_no"] in STMT:
                S[STMT[x["line_no"]]] = amt
        d = {k.upper(): v for k, v in x.items()}
        d["AMOUNT"] = amt
        lines.append(d)
    return S, lines, len(out)


def check(run, S, lines):
    res = run["result"]
    errs = []
    for k in ("S1", "S2", "S3", "S4"):
        got = [x["AMOUNT"] for x in lines if x["SECTION"] == k]
        want_n, want_t = res.get(k.lower() + "_count"), res.get(k.lower() + "_total")
        tot = round(abs(sum(got)), 2)
        S[k + "_CNT"], S[k + "_AMT"] = len(got), round(sum(got), 2) if k != "S4" else round(-sum(got), 2)
        if want_n is not None and (len(got) != want_n or abs(tot - round(abs(want_t), 2)) > 0.01):
            errs.append("%s %d / %.2f vs run %s / %s" % (k, len(got), tot, want_n, want_t))
    for k in ("MEMO_IN", "MEMO_OUT"):
        got = [x["AMOUNT"] for x in lines if x["SECTION"] == k]
        S[k + "_CNT"], S[k + "_AMT"] = len(got), round(sum(got), 2)
    for k, rk in (("BANK_BAL", "bank_balance"), ("BOOKS_BAL", "books"), ("SAP_NET", "sap_net"),
                  ("DIFFERENCE", "difference"), ("SAP_MAIN", "main_balance")):
        if res.get(rk) is not None and (S.get(k) is None or abs(S[k] - res[rk]) > 0.01):
            errs.append("%s %s vs run %s" % (k, S.get(k), res[rk]))
    return errs


def sf():
    sys.path.insert(0, os.environ.get("SF_ADMIN_DIR",
        r"C:\Users\Administrator\Desktop\New folder\POS_SYNC_POSTING\VM_RUNNING_CODE\MIS_GAP_REPORTS\deploy"))
    from sf_admin import connect
    conn = connect("DHYANU_SVC", "PROGRAMMER_DEV_ROLE")
    cur = conn.cursor()
    cur.execute("use secondary roles none")
    cur.execute("use warehouse COMPUTE_WH")
    return conn, cur


def main():
    dry, reload_all = "--dry" in sys.argv, "--reload" in sys.argv
    want = runs()
    conn = cur = None
    loaded = set()
    if not dry:
        conn, cur = sf()
        cur.execute("select RUN_ID from V2RETAIL.GOLD.FIN_BRS_RUN")
        loaded = {r[0] for r in cur.fetchall()}
    todo = [r for r in want.values() if reload_all or r["id"] not in loaded]
    print("BRS: %d as-on dates, %d to load" % (len(want), len(todo)))
    bad = wait = 0
    for run in sorted(todo, key=lambda r: (r["bank_account"], r["as_on_d"])):
        S, lines, n = fetch_lines(run)
        tag = "%s %s run %s" % (run["bank_account"], run["as_on_d"], run["id"][:8])
        if not n:
            print("WAIT", tag, "no lines in bank_reco_lines yet")
            wait += 1
            continue
        errs = check(run, S, lines)
        if errs:
            bad += 1
            print("SKIP", tag, "; ".join(errs))
            continue
        print("OK  ", tag, " ".join("%s %d/%.2f" % (k, S[k + "_CNT"], S[k + "_AMT"]) for k in ("S1", "S2", "S3", "S4")),
              "diff", S["DIFFERENCE"])
        if dry:
            continue
        ist = dt.datetime.fromisoformat(run["finished_at"] or run["created_at"]).astimezone(
            dt.timezone(dt.timedelta(hours=5, minutes=30))).replace(tzinfo=None)
        cur.execute("begin")
        cur.execute("delete from V2RETAIL.GOLD.FIN_BRS_LINE where BANK_ACCOUNT = %s and AS_ON = %s",
                    (run["bank_account"], run["as_on_d"]))
        cur.execute("delete from V2RETAIL.GOLD.FIN_BRS_RUN where BANK_ACCOUNT = %s and AS_ON = %s",
                    (run["bank_account"], run["as_on_d"]))
        cur.execute(
            "insert into V2RETAIL.GOLD.FIN_BRS_RUN (RUN_ID, BANK_ACCOUNT, BANK_NAME, AS_ON, RUN_AT, REQUESTED_BY, SAP_ENV,"
            " BRS_NAME, BANK_BAL, S1_CNT, S1_AMT, S2_CNT, S2_AMT, S3_CNT, S3_AMT, S4_CNT, S4_AMT, BOOKS_BAL, SAP_IN,"
            " SAP_OUT, SAP_MAIN, SAP_NET, DIFFERENCE, MEMO_IN_CNT, MEMO_IN_AMT, MEMO_OUT_CNT, MEMO_OUT_AMT, LOADED_AT)"
            " select %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,"
            " convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz",
            (run["id"], run["bank_account"], S["BANK_NAME"], run["as_on_d"], ist, run.get("requested_by_name"), "PROD",
             run.get("brs_name"), S.get("BANK_BAL"), S["S1_CNT"], S["S1_AMT"], S["S2_CNT"], S["S2_AMT"], S["S3_CNT"],
             S["S3_AMT"], S["S4_CNT"], S["S4_AMT"], S.get("BOOKS_BAL"), S.get("SAP_IN"), S.get("SAP_OUT"),
             S.get("SAP_MAIN"), S.get("SAP_NET"), S.get("DIFFERENCE"), S["MEMO_IN_CNT"], S["MEMO_IN_AMT"],
             S["MEMO_OUT_CNT"], S["MEMO_OUT_AMT"]))
        if lines:
            rows = [tuple([run["id"], run["bank_account"], run["as_on_d"]] + [x.get(c) for c in LINE_COLS[3:]])
                    for x in lines]
            cur.executemany("insert into V2RETAIL.GOLD.FIN_BRS_LINE (%s, LOADED_AT) values (%s, convert_timezone("
                            "'Asia/Kolkata', current_timestamp())::timestamp_ntz)"
                            % (", ".join(LINE_COLS), ", ".join(["%s"] * len(LINE_COLS))), rows)
        cur.execute("commit")
    if conn:
        conn.close()
    print("BRS done: %d loaded, %d skipped on check, %d waiting for lines" % (len(todo) - bad - wait, bad, wait))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
