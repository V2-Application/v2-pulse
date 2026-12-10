-- 09-Dec-2026 GRT BGT VS ACT cards (Retail Ops Dashboard): the month's budget is frozen per store.
-- BGT = season-S qty in store PRD 0005 at the start of the month
--     = today's season-S closing in 0005 + season-S qty dispatched (HU gate exit) this month so far.
-- SAP keeps only the latest 0005 closing, so the budget is captured once per month and per store and never changed:
-- on the 1st it is the opening stock; December 2026 was captured on 09-Dec (closing 08-Dec + dispatch 1..7 Dec).
-- A store first seen later in the month gets its budget the day it first appears.
-- The dashboard: MTD BGT = BGT, TD BGT = BGT / days in the month; ACT = dispatch TD / MTD (pulse/modules/rodash.py SQL["grts"]).

create table if not exists V2RETAIL.PULSE.RODASH_GRT_BGT (
    MON        date          not null,   -- first day of the month
    STORE_CODE varchar       not null,
    BGT        number(18, 3) not null,   -- season-S qty in 0005 at the start of the month
    CLOSING    number(18, 3),            -- the 0005 closing used, and the dispatch already done that month when frozen
    DISP_DONE  number(18, 3),
    FROZEN_AT  timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
    primary key (MON, STORE_CODE)
);

create or replace procedure V2RETAIL.PULSE.SP_RODASH_GRT_BGT_FREEZE()
returns varchar
language sql
execute as owner
as
$$
begin
    insert into V2RETAIL.PULSE.RODASH_GRT_BGT (MON, STORE_CODE, BGT, CLOSING, DISP_DONE)
    with v as (select * from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI),
         mon as (select date_trunc('month', convert_timezone('Asia/Kolkata', current_timestamp())::date) M),
         a as (select ARTICLE, max(SSN) SSN from v where ROW_TYPE = 'CLOSING' and SSN is not null group by 1),
         m as (select MAJ_CAT, mode(SSN) SSN from v where ROW_TYPE = 'CLOSING' and SSN is not null group by 1),
         c as (select STORE_CODE, sum(QTY) CL from v where ROW_TYPE = 'CLOSING' and SSN = 'S'
               and CLOSING_DATE = (select max(CLOSING_DATE) from v where ROW_TYPE = 'CLOSING') group by 1),
         d as (select v.STORE_CODE, sum(v.DISPATCHED_QTY) Q
               from v cross join mon left join a on a.ARTICLE = v.ARTICLE left join m on m.MAJ_CAT = v.MAJ_CAT
               where v.ROW_TYPE = 'TD HU' and v.EVENT = 'DISPATCHED' and v.EVENT_DATE >= mon.M
                 and coalesce(a.SSN, m.SSN) = 'S' group by 1),
         s as (select coalesce(c.STORE_CODE, d.STORE_CODE) STORE_CODE, coalesce(c.CL, 0) CL, coalesce(d.Q, 0) Q
               from c full join d on d.STORE_CODE = c.STORE_CODE)
    select mon.M, s.STORE_CODE, s.CL + s.Q, s.CL, s.Q
    from s cross join mon
    where s.STORE_CODE is not null
      and not exists (select 1 from V2RETAIL.PULSE.RODASH_GRT_BGT b where b.MON = mon.M and b.STORE_CODE = s.STORE_CODE);
    return 'frozen ' || sqlrowcount || ' store budgets';
end;
$$;

-- 06:30 IST daily: after the nightly SAP loads; inserts only stores that have no budget for the month yet.
create or replace task V2RETAIL.PULSE.TASK_RODASH_GRT_BGT_FREEZE
    warehouse = COMPUTE_WH
    schedule = 'USING CRON 30 6 * * * Asia/Kolkata'
as
    call V2RETAIL.PULSE.SP_RODASH_GRT_BGT_FREEZE();

grant select on table V2RETAIL.PULSE.RODASH_GRT_BGT to role PULSE_SVC_ROLE;
-- call V2RETAIL.PULSE.SP_RODASH_GRT_BGT_FREEZE();   -- first run (December 2026)
-- alter task V2RETAIL.PULSE.TASK_RODASH_GRT_BGT_FREEZE resume;

-- Rollback: alter task ... suspend; drop task V2RETAIL.PULSE.TASK_RODASH_GRT_BGT_FREEZE;
--           drop procedure V2RETAIL.PULSE.SP_RODASH_GRT_BGT_FREEZE(); drop table V2RETAIL.PULSE.RODASH_GRT_BGT;
