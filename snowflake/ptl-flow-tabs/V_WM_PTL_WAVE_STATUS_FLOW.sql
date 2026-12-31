-- DO vs Scanning - picking dashboard - PTL (dashboard f38db886), 31-Dec-2026, V64150. Reads the dashboard's current view, which stays as it is.
--   PTL-GRT:        new next-action texts for 11b V08 / 12 V15 / 13 V16; the qty split into two: FLOW_QTY_REV = the 4 reverse putaway
--                   steps (11a, 11b, 12, 13), FLOW_QTY_MAIN = all the other steps. FLOW_QTY = both together.
--   PTL-BIN TO BIN: only V05, V06 and V07 (V07 renumbered 8 -> 3).
create or replace view V2RETAIL.PULSE.V_WM_PTL_WAVE_STATUS_FLOW copy grants
comment = 'PTL picking dashboard f38db886: V_WM_PTL_WAVE_STATUS_DEST + reverse putaway qty split, BIN TO BIN only V05/V06/V07 (31-Dec-2026)'
as
select d.* replace (
         case when d.FLOW_TYPE = 'PTL-GRT' and startswith(d.FLOW_STEP, '11b.') then 'Return Putaway Scanned Crate'
              when d.FLOW_TYPE = 'PTL-GRT' and startswith(d.FLOW_STEP, '12.') then 'Reverse putaway crate tag with Pallet'
              when d.FLOW_TYPE = 'PTL-GRT' and startswith(d.FLOW_STEP, '13.') then 'Reverse pallet received on MSA floor'
              else d.FLOW_NEXT end as FLOW_NEXT,
         iff(d.FLOW_TYPE = 'PTL-BIN TO BIN' and startswith(d.FLOW_STEP, '8. V07'), '3' || substr(d.FLOW_STEP, 2), d.FLOW_STEP) as FLOW_STEP),
       iff(d.FLOW_TYPE = 'PTL-GRT' and d.STORAGE_TYPE in ('V08', 'V15', 'V16'), d.FLOW_QTY, 0) as FLOW_QTY_REV,
       iff(d.FLOW_TYPE = 'PTL-GRT' and d.STORAGE_TYPE in ('V08', 'V15', 'V16'), 0, d.FLOW_QTY) as FLOW_QTY_MAIN
from V2RETAIL.PULSE.V_WM_PTL_WAVE_STATUS_DEST d
where not (coalesce(d.FLOW_TYPE, '') = 'PTL-BIN TO BIN' and d.STORAGE_TYPE not in ('V05', 'V06', 'V07'));
