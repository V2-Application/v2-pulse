-- EBIDTA report: read-only check of SAP ACDOCA (Snowflake copy) against the finance Excel
-- GL-WISE-MRDC-MRST-2026-11_UPDATED_P&L-NEW-3.xlsb (GL-WISE sheet: profit centre x GL x month, Rs lakh, credits negative).
-- Sections: TOTAL = Nov-2026 by P&L head / group GL; STORE = three stores by P&L head; MONTH = Apr..Nov-2026 by P&L head;
-- FRESH = ACDOCA's latest posting date. NOV_BUDAT = posting date in Nov-2026, NOV_POPER = fiscal period 008 of 2026.
use role ACCOUNTADMIN;
with a as (
  select a.racct, upper(trim(a.prctr)) pc, left(a.budat, 6) ym, a.budat,
         iff(a.gjahr::varchar = '2026' and ltrim(a.poper, '0') = '8', 1, 0) p8,
         iff(right(a.hsl, 1) = '-', -try_to_decimal(rtrim(a.hsl, '-'), 23, 2), try_to_decimal(a.hsl, 23, 2)) amt
  from V2RETAIL.BRONZE.ACDOCA a
  where a.rldnr = '0L' and a.rbukrs = '1100' and a.poper <> '000' and a.budat between '20260401' and '20261231'),
m as (select a.*, g.pnl_group, g.group_gl from a join V2RETAIL.BRONZE.PNL_GL_MAP g on g.gl_account = a.racct)
select 'TOTAL' sec, pnl_group, group_gl, null pc, null ym,
       round(sum(iff(ym = '202611', amt, 0)) / 1e5, 2) nov_budat, round(sum(iff(p8 = 1, amt, 0)) / 1e5, 2) nov_poper
from m group by 1, 2, 3
union all
select 'STORE', pnl_group, null, pc, null, round(sum(iff(ym = '202611', amt, 0)) / 1e5, 4), round(sum(iff(p8 = 1, amt, 0)) / 1e5, 4)
from m where pc in ('HJ08', 'HA10', 'HB05') group by 1, 2, 4
union all
select 'MONTH', pnl_group, null, null, ym, round(sum(amt) / 1e5, 2), null
from m where pnl_group in ('01. SALE', '02.COGS', '04.OTR INCOME', '05.EXP', '10.FIN COST') and ym <= '202611' group by 1, 2, 5
union all
select 'FRESH', null, null, null, max(budat), null, null from a where budat <= '20261231'
order by 1, 2, 3, 4, 5;
