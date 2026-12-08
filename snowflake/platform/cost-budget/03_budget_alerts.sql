-- Daily Snowflake budget alerts at the $200/day target (~68 credits). Prepared 2026-11-20 at the user's request.
-- Alerts only: nothing here suspends or resizes a warehouse.
-- Each morning at 07:40 IST (after PULSE.TASK_COST_DAILY at 07:20) yesterday's credits per warehouse are compared with
-- PULSE.COST_BUDGET. A warehouse over its share e-mails its owners (and Nikhil Chhokra); an account total over 68 credits
-- also e-mails a summary to Nikhil Chhokra, Akash and Shubham.
-- Undo: alter task V2RETAIL.PULSE.TASK_COST_BUDGET_ALERT suspend;  (and V2_ACCOUNT_BUDGET back to 2200)
use role ACCOUNTADMIN;

create notification integration if not exists COST_BUDGET_ALERT
  type = EMAIL enabled = TRUE
  -- Snowflake e-mails only addresses verified in Snowsight (Profile > Email > Verify). On 20-Nov only Akash and
  -- Shubham were verified; add others here once they verify: alter notification integration COST_BUDGET_ALERT
  -- set allowed_recipients = (...). The procedure reads this list, so nothing else changes.
  allowed_recipients = ('akash@v2kart.com', 'shubham.kushvanshi@v2kart.com')
  comment = 'Daily Snowflake budget alerts ($200/day target) - PULSE.SP_COST_BUDGET_ALERT';

create table if not exists V2RETAIL.PULSE.COST_BUDGET (
  WAREHOUSE VARCHAR, DAILY_CREDITS NUMBER(8,2), OWNERS VARCHAR, EMAILS VARCHAR, UPDATED_AT TIMESTAMP_NTZ);
truncate table V2RETAIL.PULSE.COST_BUDGET;
insert into V2RETAIL.PULSE.COST_BUDGET values
  ('WH_SAP_LOAD',   20, 'SAP sync team; Amjad (Retail Hub)', 'shubham.kushvanshi@v2kart.com,lovable2@v2kart.com', current_timestamp()),
  ('V2_WH',         16, 'V2Pulse; Akash (MCP, ARS); SAP .NET sync', 'akash@v2kart.com,shubham.kushvanshi@v2kart.com', current_timestamp()),
  ('AKS_WH_L',      12, 'Nikhil Vig (DFS/MIS); Akash (planning)', 'nikhil.vig@v2kart.com,akash@v2kart.com', current_timestamp()),
  ('COMPUTE_WH',     9, 'Rajat Verma; Anupam; SRM; scheduled tasks', 'rajat.verma@v2kart.com,anupam.singh@v2kart.com,akash@v2kart.com', current_timestamp()),
  ('CRM_INGEST_WH',  6, 'Dhyanu (CRM ingest)', 'dhyanu@v2kart.com', current_timestamp()),
  ('AKS_WH_XS',      3, 'Nikhil Vig (DFS reads); Akash', 'nikhil.vig@v2kart.com,akash@v2kart.com', current_timestamp()),
  ('WH_SAP_ADMIN',   1, 'SAP sync monitoring (Shubham)', 'shubham.kushvanshi@v2kart.com', current_timestamp()),
  ('SHARED_XS_WH',   0.5, 'unused (V2Pulse moved to V2_WH)', '', current_timestamp()),
  ('PULSE_WH',       0.5, 'unused (V2Pulse moved to V2_WH)', '', current_timestamp());

create or replace procedure V2RETAIL.PULSE.SP_COST_BUDGET_ALERT(DRY_RUN BOOLEAN, ONLY_TO VARCHAR)
  returns varchar language python runtime_version = '3.11' packages = ('snowflake-snowpark-python')
  handler = 'run' execute as owner
as $$
ACCOUNT_DAILY = 104
LEADS = ["nikhil.chhokra@v2kart.com", "akash@v2kart.com", "shubham.kushvanshi@v2kart.com"]
ME = "nikhil.chhokra@v2kart.com"

def allowed(session):
    rows = session.sql("describe integration COST_BUDGET_ALERT").collect()
    v = next((r[2] for r in rows if r[0] == "ALLOWED_RECIPIENTS"), "") or ""
    return {e.strip().lower() for e in v.strip("[]").replace("'", "").split(",") if e.strip()}

def run(session, dry_run, only_to):
    ok = allowed(session)
    d = session.sql("select max(D) from V2RETAIL.PULSE.COST_DAILY_WH "
                    "where D < convert_timezone('Asia/Kolkata', current_timestamp())::date").collect()[0][0]
    rows = session.sql(f"""
        select w.WAREHOUSE, round(sum(w.CREDITS), 1) cr, round(sum(w.IDLE), 1) idle, sum(w.RESUMES) wakes,
               any_value(b.DAILY_CREDITS) bud, any_value(b.OWNERS) owners, any_value(b.EMAILS) emails
          from V2RETAIL.PULSE.COST_DAILY_WH w left join V2RETAIL.PULSE.COST_BUDGET b on b.WAREHOUSE = w.WAREHOUSE
         where w.D = '{d}' group by 1 order by 2 desc""").collect()
    total = round(sum(float(r["CR"]) for r in rows), 1)
    usd = round(total * 2.75)
    sends = []
    for r in rows:
        bud = float(r["BUD"] or 0)
        cr = float(r["CR"])
        if bud and cr > bud:
            to = [e for e in (r["EMAILS"] or "").split(",") if e] + [ME]
            body = (f"Snowflake warehouse {r['WAREHOUSE']} used {cr} credits on {d} (about ${round(cr * 2.75)}). "
                    f"Its share of the $300/day budget is {bud} credits, so it was {round(cr - bud, 1)} over.\n\n"
                    f"Idle time (awake, nothing running): {r['IDLE']} credits. Warehouse wake-ups: {r['WAKES']}.\n"
                    f"Owners: {r['OWNERS']}.\n\n"
                    "Who used it and what to change: V2Pulse > Reports > Platform > 'Snowflake cost' "
                    "(pages 'Who uses it' and 'Idle and wake-ups'), and the action note shared on 18 Nov.\n"
                    "Most overspend is short queries every few seconds or minutes: each one wakes the warehouse "
                    "and bills at least 60 seconds.")
            sends.append((sorted(set(to)), f"Snowflake budget: {r['WAREHOUSE']} {cr} cr on {d} (budget {bud})", body))
    if total > ACCOUNT_DAILY:
        lines = "\n".join(f"  {r['WAREHOUSE']:<15} {float(r['CR']):>6.1f} cr   budget {float(r['BUD'] or 0):>5.1f}   idle {float(r['IDLE']):>5.1f}"
                          for r in rows)
        body = (f"Snowflake used {total} warehouse credits on {d} (about ${usd}); the target is {ACCOUNT_DAILY} (~$300 incl. other services).\n\n"
                f"{lines}\n\nOwners of each warehouse over budget were e-mailed separately.")
        sends.append((LEADS, f"Snowflake daily cost {d}: {total} credits (~${usd}), target 104", body))
    out = []
    for to, subject, body in sends:
        if only_to:
            to = [only_to]
        missing = [e for e in to if e.lower() not in ok]
        to = [e for e in to if e.lower() in ok]
        if missing:
            body += "\n\nNot yet e-mailed (address not verified in Snowsight): " + ", ".join(missing) + ". Please forward."
        if not to:
            out.append(f"SKIPPED (no verified recipient): {subject}")
            continue
        if dry_run:
            out.append(f"WOULD SEND to {','.join(to)}: {subject}")
            continue
        try:
            session.call("SYSTEM$SEND_EMAIL", "COST_BUDGET_ALERT", ",".join(to), subject, body)
            out.append(f"sent to {','.join(to)}: {subject}")
        except Exception as e:
            out.append(f"FAILED {','.join(to)}: {str(e)[:150]}")
    return f"{d}: total {total} cr | " + (" || ".join(out) if out else "all within budget")
$$;

create or replace task V2RETAIL.PULSE.TASK_COST_BUDGET_ALERT
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 40 7 * * * Asia/Kolkata'
  comment = 'Daily budget alert e-mails ($200/day target); see Projects\\cost-summary\\03_budget_alerts.sql'
as call V2RETAIL.PULSE.SP_COST_BUDGET_ALERT(FALSE, NULL);
alter task V2RETAIL.PULSE.TASK_COST_BUDGET_ALERT resume;

-- Account-level monthly alert at the $200/day pace (68 x 30 = 2,040 credits). Notify-only monitor: no suspend.
alter resource monitor V2_ACCOUNT_BUDGET set credit_quota = 2040;
