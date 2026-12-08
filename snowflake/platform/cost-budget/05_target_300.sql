-- $300/day target (2026-11-27, user: "keep it at 300$"). ~109 credits a day at $2.75; ~5 go to non-warehouse
-- services, so warehouses get 104. Shares follow 26-Nov usage minus the fixes owners are asked to make.
use role ACCOUNTADMIN;

update V2RETAIL.PULSE.COST_BUDGET b set DAILY_CREDITS = v.cr, OWNERS = coalesce(v.own, b.OWNERS), UPDATED_AT = current_timestamp()
  from (select column1 wh, column2 cr, column3 own from values
        ('AKS_WH_L',      25, null),
        ('SHARED_XS_WH',  22, 'V2Pulse (Nikhil Chhokra)'),
        ('V2_WH',         18, 'SAP .NET sync; MCP; Abhay (mpos)'),
        ('WH_SAP_LOAD',   14, null),
        ('COMPUTE_WH',    12, null),
        ('AKS_WH_XS',      7, null),
        ('CRM_INGEST_WH',  5, null),
        ('WH_SAP_ADMIN',   1, null),
        ('PULSE_WH',       0, 'unused')) v
 where b.WAREHOUSE = v.wh;
alter notification integration COST_BUDGET_ALERT set comment = 'Snowflake budget alerts ($300/day target): daily 07:40 + same-day pace 14:00/18:00';
alter resource monitor V2_ACCOUNT_BUDGET set credit_quota = 3120;   -- 104 x 30, notify-only

-- Same-day pace check: by 14:00 IST a normal day has used ~56% of its warehouse credits, by 18:00 ~76% (26-Nov
-- hourly profile). If today is ahead of the $300 pace, e-mail the leads plus the owners of warehouses over their pace.
create or replace procedure V2RETAIL.PULSE.SP_COST_PACE_ALERT(SHARE FLOAT, DRY_RUN BOOLEAN)
  returns varchar language python runtime_version = '3.11' packages = ('snowflake-snowpark-python')
  handler = 'run' execute as owner
as $$
ACCOUNT_DAILY = 104
LEADS = ["nikhil.chhokra@v2kart.com", "akash@v2kart.com", "shubham.kushvanshi@v2kart.com"]

def allowed(session):
    rows = session.sql("describe integration COST_BUDGET_ALERT").collect()
    v = next((r[2] for r in rows if r[0] == "ALLOWED_RECIPIENTS"), "") or ""
    return {e.strip().lower() for e in v.strip("[]").replace("'", "").split(",") if e.strip()}

def run(session, share, dry_run):
    rows = session.sql("""
        select m.warehouse_name w, round(sum(m.credits_used), 1) cr, any_value(b.DAILY_CREDITS) bud, any_value(b.OWNERS) owners,
               any_value(b.EMAILS) emails
          from table(V2RETAIL.information_schema.warehouse_metering_history(
                 date_trunc('day', convert_timezone('Asia/Kolkata', current_timestamp()))::timestamp_ltz)) m
          left join V2RETAIL.PULSE.COST_BUDGET b on b.WAREHOUSE = m.warehouse_name
         group by 1 order by 2 desc""").collect()
    total = round(sum(float(r["CR"]) for r in rows), 1)
    pace = round(ACCOUNT_DAILY * share, 1)
    if total <= pace:
        return "on track: %s cr so far vs pace %s" % (total, pace)
    over = [r for r in rows if r["BUD"] is not None and float(r["CR"]) > float(r["BUD"]) * share]
    lines = "\n".join("  %-15s %6.1f cr so far   pace %5.1f   owners: %s" % (r["W"], float(r["CR"]), float(r["BUD"] or 0) * share, r["OWNERS"] or "")
                      for r in rows)
    body = ("Snowflake is ahead of the $300/day budget today: %s warehouse credits so far against a pace of %s "
            "(%d%% of the 104-credit day). At this rate the day ends near %s credits (~$%d).\n\n%s\n\n"
            "Owners of warehouses over their pace are copied. Please hold back non-urgent exports, rebuilds and "
            "backfills until tomorrow.") % (total, pace, round(share * 100), round(total / share), round(total / share * 2.75 + 15), lines)
    to = set(LEADS)
    for r in over:
        to.update(e for e in (r["EMAILS"] or "").split(",") if e)
    ok = allowed(session)
    send = sorted(e for e in to if e.lower() in ok)
    missing = sorted(e for e in to if e.lower() not in ok)
    if missing:
        body += "\n\nNot e-mailed (address not verified in Snowsight): " + ", ".join(missing) + "."
    subject = "Snowflake over $300 pace today: %s cr by now (pace %s)" % (total, pace)
    if dry_run or not send:
        return "WOULD SEND to %s: %s | over: %s" % (",".join(send), subject, [r["W"] for r in over])
    session.call("SYSTEM$SEND_EMAIL", "COST_BUDGET_ALERT", ",".join(send), subject, body)
    return "sent to %s: %s" % (",".join(send), subject)
$$;

create or replace task V2RETAIL.PULSE.TASK_COST_PACE_1400
  user_task_managed_initial_warehouse_size = 'XSMALL'
  schedule = 'USING CRON 0 14 * * * Asia/Kolkata'
  comment = '$300/day same-day pace check (56% of the day by 14:00); see Projects/cost-summary/05_target_300.sql'
as call V2RETAIL.PULSE.SP_COST_PACE_ALERT(0.56, FALSE);
create or replace task V2RETAIL.PULSE.TASK_COST_PACE_1800
  user_task_managed_initial_warehouse_size = 'XSMALL'
  schedule = 'USING CRON 0 18 * * * Asia/Kolkata'
  comment = '$300/day same-day pace check (76% of the day by 18:00); see Projects/cost-summary/05_target_300.sql'
as call V2RETAIL.PULSE.SP_COST_PACE_ALERT(0.76, FALSE);
alter task V2RETAIL.PULSE.TASK_COST_PACE_1400 resume;
alter task V2RETAIL.PULSE.TASK_COST_PACE_1800 resume;
