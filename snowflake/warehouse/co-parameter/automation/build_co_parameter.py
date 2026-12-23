"""CO PARAMETER REPORT: rebuild the CO-MAJOR-PARAMETER-SUMMARY xlsb (Desktop\\CO-PARAMETER) from Snowflake into
V2RETAIL.GOLD.CO_PARAM_ART (variant article level) and GOLD.CO_PARAM_REPORT (report line x product hierarchy node),
owned by PROGRAMMER_DEV_ROLE (SQL: co_parameter.sql). Report lines and their FIELD / CRITERIA live in the editable
master GOLD.CO_PARAM_DEF, monthly INT budgets in GOLD.CO_PARAM_BUDGET (seeded once with --seed).

Report date = latest day present in both BRONZE.DAY_WISE_ST_VAR_SALE and DAY_WISE_ST_VAR_STOCK (yesterday once the
morning load is in). Rebuilds only when that date is newer than the GOLD table; `--force` rebuilds anyway,
`--date YYYY-MM-DD` builds an older day, `--views` re-creates the PULSE views (co_parameter_pulse_views.sql)."""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT = "V2RETAIL.GOLD.CO_PARAM_REPORT"
# space plan the floor area density comes from (same table as SILVER.V_MRDC_TREND_30_DAYS_GRID_PSF)
SPACE_PLAN = "V2RETAIL.AKS_GOLD.SPACE_PLAN_OCT_20261007_142428"
LOG = os.path.join(HERE, "co_parameter_log.txt")


def log(msg):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run_sql(cur, sql):
    for stmt in sql.split(";\n"):
        body = "\n".join(l for l in stmt.splitlines() if not l.lstrip().startswith("--"))
        if body.strip():
            cur.execute(body)


def main():
    c = connect()
    cur = c.cursor()
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE SECONDARY ROLES ALL")
    if "--seed" in sys.argv:
        run_sql(cur, open(os.path.join(HERE, "co_param_seed.sql"), encoding="utf-8").read())
        log("masters CO_PARAM_DEF / CO_PARAM_BUDGET seeded (only if empty)")
    if "--date" in sys.argv:
        d = dt.date.fromisoformat(sys.argv[sys.argv.index("--date") + 1])
    else:
        cur.execute("SELECT LEAST((SELECT MAX(DT) FROM V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE WHERE DT <= CURRENT_DATE()),"
                    " (SELECT MAX(DT) FROM V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK WHERE DT <= CURRENT_DATE() AND KPI = '0001'))")
        d = cur.fetchone()[0]
    have = None
    if "--force" not in sys.argv and "--date" not in sys.argv:
        try:
            cur.execute(f"SELECT MAX(REPORT_DATE) FROM {REPORT}")
            have = cur.fetchone()[0]
        except Exception:
            have = None
    if have is not None and have >= d:
        log(f"up to date (report date {have})")
    else:
        t = dt.datetime.now()
        sql = open(os.path.join(HERE, "co_parameter.sql"), encoding="utf-8").read()
        run_sql(cur, sql.replace("{D}", d.isoformat()).replace("{SPACE_PLAN}", SPACE_PLAN))
        # 19-11-2026 month filter: keep every built day in GOLD.CO_PARAM_BI_HIST (Pulse snapshot_dim AS_OF, measures 'last')
        cur.execute("CREATE TABLE IF NOT EXISTS V2RETAIL.GOLD.CO_PARAM_BI_HIST LIKE V2RETAIL.GOLD.CO_PARAM_BI")
        cur.execute("DELETE FROM V2RETAIL.GOLD.CO_PARAM_BI_HIST WHERE REPORT_DATE = (SELECT MAX(REPORT_DATE) FROM V2RETAIL.GOLD.CO_PARAM_BI)")
        cur.execute("INSERT INTO V2RETAIL.GOLD.CO_PARAM_BI_HIST SELECT * FROM V2RETAIL.GOLD.CO_PARAM_BI")
        # one snapshot per month = month-end (current month: latest day), so the Pulse month picker lists one date per month
        cur.execute("DELETE FROM V2RETAIL.GOLD.CO_PARAM_BI_HIST WHERE REPORT_DATE NOT IN (SELECT MAX(REPORT_DATE) "
                    "FROM V2RETAIL.GOLD.CO_PARAM_BI_HIST GROUP BY DATE_TRUNC('MONTH', REPORT_DATE))")
        for tbl in ("CO_PARAM_ART", "CO_PARAM_REPORT", "CO_PARAM_BI", "CO_PARAM_BI_HIST", "CO_PARAM_DEF", "CO_PARAM_BUDGET"):
            cur.execute(f"GRANT SELECT ON TABLE V2RETAIL.GOLD.{tbl} TO ROLE DATA_PLATFORM_ADMIN")
        cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT SN), MAX(IFF(SN = 1 AND HIER_LEVEL = '1-COMPANY', TD_SALE_V, NULL)),"
                    f" (SELECT COUNT(*) FROM V2RETAIL.GOLD.CO_PARAM_ART) FROM {REPORT}")
        n, lines, td, arts = cur.fetchone()
        log(f"rebuilt for {d}: {n} report rows, {lines} lines, {arts} articles, CO TD sale {td} lakh, "
            f"{(dt.datetime.now() - t).seconds}s")
    if "--views" in sys.argv:
        run_sql(cur, open(os.path.join(HERE, "co_parameter_pulse_views.sql"), encoding="utf-8").read())
        log("PULSE views (re)created")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FAILED {e!r}")
        raise
