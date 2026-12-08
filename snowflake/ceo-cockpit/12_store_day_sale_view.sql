-- 2026-11-16: the cockpit matches the RXL report (merchandise sale only), so this is a plain pass-through of GOLD.MIS_STORE_DAY.
-- Kept because the live Compare-dates API (ceo_cockpit.py DAY_SRC) reads it.
create or replace view V2RETAIL.PULSE.V_CEO_STORE_DAY_SALE (STORE_CODE, SALES_DATE, SALE_V, GM_V, SALE_Q)
comment = 'CEO Cockpit Compare-dates source = GOLD.MIS_STORE_DAY merchandise sale, same basis as the RXL report (scrap / loyalty-card add-on reverted 2026-11-16).'
as
select upper(trim(store_code)), sales_date, sum(sale_v), sum(gm_v), sum(sale_q)
from V2RETAIL.GOLD.MIS_STORE_DAY where sale_v is not null group by 1, 2;
