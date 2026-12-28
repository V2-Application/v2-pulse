-- VEHICLE TAT date-wise (28-Dec-2026, user: "i need date wise vehicle tat, for now november and december"): SAP gate exits (YWM_GENR) kept as history.
-- GOLD.RDC_GATE_EXIT_DETAIL holds the last 30 days only, but re-read from SAP on every run, so a vehicle / driver corrected later is right there.
-- BRONZE.ZGEHD (gate exit) + ZGENHD (gate entry) hold every day, but as first posted (about 3% of passes were corrected afterwards).
-- So: days GOLD has = GOLD; older days = BRONZE once, at the first load. The task (scm_fleet_vehicle_tat_snap_task.sql) then replaces GOLD's days on
-- every run, so a day keeps its last GOLD version when it leaves the 30 days. One row per gate pass with an invoice, exits from 25-Oct-2026
-- (a few days before November: passes exited while the lorry was still at the DC belong to the next real departure).
-- VEHICLE_NO: numbers mistyped in SAP, checked against the GPS geofence visits of the real lorry on the same trip.
create or replace view V2RETAIL.PULSE.V_SCM_VEHICLE_GATE_PASS_SRC as
with fix as (
  select * from (values ('HR55BD6848', 'HR55BC6848'), ('HR55BD4489', 'HR55BC4489'), ('HR55BD8644', 'HR55BC8644'), ('HR55BD5593', 'HR55BC5593'),
                        ('HER55AZ7435', 'HR55AZ7435'), ('DL01LAR2340', 'DL1LAR2340'), ('DL01LAR2371', 'DL1LAR2371')) v(sap_no, real_no)
),
g as (      -- the days GOLD has
  select upper(replace(vehicle_no, ' ', '')) as vno, rdc_code, gate_pass_no, max(gate_exit_no) as gate_exit_no, max(receiving_site) as receiving_site,
         max(receiving_site_name) as receiving_site_name, max(receiver_type) as receiver_type, max(transporter) as transporter,
         min(exit_date) as exit_date, min(exit_time) as exit_time, max(entry_date) as entry_date, max(entry_time) as entry_time,
         max(gate_pass_packs) as gate_pass_packs, sum(sap_qty) as sap_qty, sum(gross_value) as gross_value,
         max(driver_name) as driver_name, max(journey_no) as journey_no
  from V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL where exit_date is not null group by 1, 2, 3
),
d0 as (select min(exit_date) as d from g),
hub as (select distinct trim(hub) as hub from V2RETAIL.BRONZE.ZWMHUB01 where hub like 'D%'),
nm as (select werks, max(name1) as name1 from V2RETAIL.BRONZE.T001W group by 1),
inv as (select vbeln, max(qty) as qty, max(net_value + tax_value) as val, max(hu_count) as hu from V2RETAIL.GOLD.RDC_GE_INV_STORE where store = '' group by 1),
z as (      -- older days
  select h.*, try_to_date(h.exdate::varchar, 'YYYYMMDD') as xd
  from V2RETAIL.BRONZE.ZGEHD h
  where h.pcode in ('DH24', 'DW01', 'DK04', 'DH25') and h.exdate::varchar between '20261025' and '20261231' and nullif(trim(h.chno), '') is not null
  qualify row_number() over (partition by h.docno1 order by h.extract_date desc) = 1
),
zi as (
  select docno1, sum(inv.qty) as qty, sum(inv.val) as val, sum(inv.hu) as hu
  from (select docno1, chno as i from z union select docno1, chno1 from z union select docno1, chno2 from z union select docno1, chno3 from z
        union select docno1, chno4 from z union select docno1, chno5 from z) x join inv on inv.vbeln = x.i group by 1
),
en as (
  select sdocno, eplant, ssite, edate::varchar as ed, lpad(etime::varchar, 6, '0') as et from V2RETAIL.BRONZE.ZGENHD where edate::varchar >= '20261025'
  qualify row_number() over (partition by sdocno, eplant, ssite order by edate desc, etime desc) = 1
),
u as (
  select * from g
  union all
  select upper(replace(z.lrno, ' ', '')), z.pcode, z.docno1, z.docno2, z.scode, nm.name1, iff(hub.hub is not null, 'HUB', 'DIRECT'),
         upper(trim(regexp_replace(z.tname, '[[:space:]]+', ' '))), z.xd, substr(lpad(z.extime::varchar, 6, '0'), 1, 2) || ':' || substr(lpad(z.extime::varchar, 6, '0'), 3, 2),
         try_to_date(en.ed, 'YYYYMMDD'), substr(en.et, 1, 2) || ':' || substr(en.et, 3, 2), zi.hu, zi.qty, zi.val, z.drnam, z.zjour
  from z join d0 on z.xd < d0.d
  left join hub on hub.hub = z.scode
  left join nm on nm.werks = z.scode
  left join en on en.sdocno = z.docno2 and en.eplant = z.scode and en.ssite = z.pcode
  left join zi on zi.docno1 = z.docno1
)
select coalesce(fix.real_no, u.vno) as vehicle_no, u.* exclude (vno), u.vno as sap_vehicle_no
from u left join fix on fix.sap_no = u.vno;

create table if not exists V2RETAIL.PULSE.SCM_VEHICLE_GATE_PASS_HIST as select * from V2RETAIL.PULSE.V_SCM_VEHICLE_GATE_PASS_SRC;
