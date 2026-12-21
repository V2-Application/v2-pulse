-- 06  Fire Safety tickets -> DHEERAJ on the Equipment Dashboard.   10-Dec-2026.
-- APPLIED 10-Dec-2026 on the user's go-ahead. Seen after: 1 row inserted; VW_EQUIP_STORE Fire Safety open
--   tickets = DHEERAJ 4 (HS05, HS11, HU88, HW15).
-- Harsh Yadav, 10-Dec-2026: "Fire safety m shirf Dheeraj hi h".
--
-- GOLD.ADMIN_HIER_RULE already has DC_HUB_ADMIN_FACILITIES_FIRE = DHEERAJ for T1 and T2 (501 stores in
-- SILVER.VW_ADMIN_HIER_STORE_FUNC). Only the equipment -> function link is missing, so SILVER.VW_EQUIP_STORE
-- falls back to the old short names. Seen before the change: 4 open Fire Safety tickets,
-- RAJ RANJAN 3 (HS05, HS11, HU88), SATISH 1 (HW15).
--
-- One data row, no view or grant change. Run as PROGRAMMER_DEV_ROLE.

insert into V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP (EQUIPMENT, FUNCTION_CODE, UPDATED_ON, UPDATED_BY, NOTE)
select 'FIRE SAFETY', 'DC_HUB_ADMIN_FACILITIES_FIRE', current_timestamp(), 'PRANJUL',
       'Harsh Yadav 10-Dec-2026: Fire Safety is only DHEERAJ (T1 and T2)';

-- Check: expect one row, R_ADMIN = DHEERAJ, 4 open tickets. GOLD.EQUIP_DASHBOARD picks it up at the next hh:05 refresh.
select R_ADMIN, sum(OPEN_TICKETS) open_t, listagg(distinct ST_CD, ',') stores
from V2RETAIL.SILVER.VW_EQUIP_STORE where EQUIPMENT = 'FIRE SAFETY' and OPEN_TICKETS > 0 group by 1;

-- Undo:
-- delete from V2RETAIL.GOLD.ADMIN_HIER_EQUIP_MAP where EQUIPMENT = 'FIRE SAFETY';
