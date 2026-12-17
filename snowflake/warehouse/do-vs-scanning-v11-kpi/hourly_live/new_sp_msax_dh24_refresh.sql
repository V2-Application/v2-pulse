CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE."SP_MSAX_DH24_REFRESH"()
RETURNS VARCHAR
LANGUAGE SQL
EXECUTE AS CALLER
AS '
begin
alter session set timezone = ''Asia/Kolkata'';
-- report date = SAP closing, cycle = 26th to 25th (built by build_msax_sql.py)
create or replace table V2RETAIL.PULSE.MSAX_META as
select CD AS_OF, CS MTD_FROM, datediff(day, CS, CD) + 1 MTD_DAYS, convert_timezone(''Asia/Kolkata'', current_timestamp())::timestamp_ntz BUILT_AT
from (select CD, iff(day(CD) >= 26, date_from_parts(year(CD), month(CD), 26), dateadd(month, -1, date_from_parts(year(CD), month(CD), 26))) CS
      from (select max(CLOSING_DATE) CD from V2RETAIL.PULSE.MSA_DO_SCAN_DONE));
-- no dated copies (the DONE sheet is millions of rows): an empty _H, so the page offers no past dates
create table if not exists V2RETAIL.PULSE.MSAX_META_H like V2RETAIL.PULSE.MSAX_META;
-- DONE sheet: one row per pick line, the TOTAL row on top (ROW_NO 0) as the Excel''s grand-total row
create or replace table V2RETAIL.PULSE.MSAX_DONE_DH24 as
with d as (select * from V2RETAIL.PULSE.MSA_DO_SCAN_DONE where DC = ''DH24'')
select 0 ROW_NO, ''TOTAL'' C001, null::date C002, null::date C003, null::date C004, null::varchar C005, null::varchar C006, null::varchar C007, null::varchar C008, null::varchar C009, null::varchar C010, null::varchar C011, null::varchar C012, null::varchar C013, null::varchar C014, null::varchar C015, null::varchar C016, null::varchar C017, null::varchar C018, null::varchar C019, null::varchar C020, null::varchar C021, null::varchar C022, sum(DO_QTY) C023, sum(NET_DO_QTY) C024, sum(SCAN) C025, sum(DIFF_QTY) C026, iff(sum(NET_DO_QTY) > 0, sum(DIFF_QTY) / sum(NET_DO_QTY), 0) C027, iff(sum(NET_DO_QTY) > 0, sum(SCAN) / sum(NET_DO_QTY), 0) C028, null::varchar C029, null::varchar C030, null::varchar C031, null::varchar C032, null::varchar C033 from d
union all
select row_number() over (order by DO_START_DATE desc, DO_NO, BIN, ART) ROW_NO, DO_NO::varchar C001, DO_DATE C002, DO_START_DATE C003, DO_END_DATE C004, DO_START_TIME C005, DO_END_TIME C006, SITE C007, STORE_NM C008, CARD_NO C009, NAME C010, ART::varchar C011, DIV C012, STO_NO::varchar C013, SECTION_FLOOR C014, SECTION C015, FLOOR C016, BIN C017, CRATE_NO C018, VENDOR_SITE C019, MSA_HU_TYPE C020, MC_NO::varchar C021, MC_DESC C022, DO_QTY C023, NET_DO_QTY C024, SCAN C025, DIFF_QTY C026, DIFF_PCT / 100 C027, ACH_PCT / 100 C028, REMARKS_MSA C029, ''-'' C030, ''-'' C031, ''-'' C032, ''-'' C033 from d;
-- DATA sheet: the Excel pivot for the cycle, DIV x NET DO / SCAN / DIFF / ACH %, and ACH % per DO START DATE (26th .. 25th)
create or replace table V2RETAIL.PULSE.MSAX_DATA_DH24 as
with m as (select * from V2RETAIL.PULSE.MSAX_META),
d as (select coalesce(DIV, ''-'') DV, iff(day(DO_START_DATE) >= 26, day(DO_START_DATE) - 26, day(DO_START_DATE) + 5) K,   -- column by day of month (26..31, 1..25)
             NET_DO_QTY, SCAN, DIFF_QTY
      from V2RETAIL.PULSE.MSA_DO_SCAN_DONE, m where DC = ''DH24'' and DO_START_DATE between m.MTD_FROM and m.AS_OF),
g as (select ''TOTAL'' DV, 0 GRP, K, NET_DO_QTY, SCAN, DIFF_QTY from d union all select DV, 1, K, NET_DO_QTY, SCAN, DIFF_QTY from d),
a as (select DV C001, min(GRP) GRP, sum(NET_DO_QTY) C002, sum(SCAN) C003, sum(DIFF_QTY) C004, iff(sum(NET_DO_QTY) > 0, sum(SCAN) / sum(NET_DO_QTY), 0) C005,
             iff(sum(iff(K = 0, NET_DO_QTY, 0)) > 0, sum(iff(K = 0, SCAN, 0)) / sum(iff(K = 0, NET_DO_QTY, 0)), null) C006, iff(sum(iff(K = 1, NET_DO_QTY, 0)) > 0, sum(iff(K = 1, SCAN, 0)) / sum(iff(K = 1, NET_DO_QTY, 0)), null) C007, iff(sum(iff(K = 2, NET_DO_QTY, 0)) > 0, sum(iff(K = 2, SCAN, 0)) / sum(iff(K = 2, NET_DO_QTY, 0)), null) C008, iff(sum(iff(K = 3, NET_DO_QTY, 0)) > 0, sum(iff(K = 3, SCAN, 0)) / sum(iff(K = 3, NET_DO_QTY, 0)), null) C009, iff(sum(iff(K = 4, NET_DO_QTY, 0)) > 0, sum(iff(K = 4, SCAN, 0)) / sum(iff(K = 4, NET_DO_QTY, 0)), null) C010, iff(sum(iff(K = 5, NET_DO_QTY, 0)) > 0, sum(iff(K = 5, SCAN, 0)) / sum(iff(K = 5, NET_DO_QTY, 0)), null) C011, iff(sum(iff(K = 6, NET_DO_QTY, 0)) > 0, sum(iff(K = 6, SCAN, 0)) / sum(iff(K = 6, NET_DO_QTY, 0)), null) C012, iff(sum(iff(K = 7, NET_DO_QTY, 0)) > 0, sum(iff(K = 7, SCAN, 0)) / sum(iff(K = 7, NET_DO_QTY, 0)), null) C013, iff(sum(iff(K = 8, NET_DO_QTY, 0)) > 0, sum(iff(K = 8, SCAN, 0)) / sum(iff(K = 8, NET_DO_QTY, 0)), null) C014, iff(sum(iff(K = 9, NET_DO_QTY, 0)) > 0, sum(iff(K = 9, SCAN, 0)) / sum(iff(K = 9, NET_DO_QTY, 0)), null) C015, iff(sum(iff(K = 10, NET_DO_QTY, 0)) > 0, sum(iff(K = 10, SCAN, 0)) / sum(iff(K = 10, NET_DO_QTY, 0)), null) C016, iff(sum(iff(K = 11, NET_DO_QTY, 0)) > 0, sum(iff(K = 11, SCAN, 0)) / sum(iff(K = 11, NET_DO_QTY, 0)), null) C017, iff(sum(iff(K = 12, NET_DO_QTY, 0)) > 0, sum(iff(K = 12, SCAN, 0)) / sum(iff(K = 12, NET_DO_QTY, 0)), null) C018, iff(sum(iff(K = 13, NET_DO_QTY, 0)) > 0, sum(iff(K = 13, SCAN, 0)) / sum(iff(K = 13, NET_DO_QTY, 0)), null) C019, iff(sum(iff(K = 14, NET_DO_QTY, 0)) > 0, sum(iff(K = 14, SCAN, 0)) / sum(iff(K = 14, NET_DO_QTY, 0)), null) C020, iff(sum(iff(K = 15, NET_DO_QTY, 0)) > 0, sum(iff(K = 15, SCAN, 0)) / sum(iff(K = 15, NET_DO_QTY, 0)), null) C021, iff(sum(iff(K = 16, NET_DO_QTY, 0)) > 0, sum(iff(K = 16, SCAN, 0)) / sum(iff(K = 16, NET_DO_QTY, 0)), null) C022, iff(sum(iff(K = 17, NET_DO_QTY, 0)) > 0, sum(iff(K = 17, SCAN, 0)) / sum(iff(K = 17, NET_DO_QTY, 0)), null) C023, iff(sum(iff(K = 18, NET_DO_QTY, 0)) > 0, sum(iff(K = 18, SCAN, 0)) / sum(iff(K = 18, NET_DO_QTY, 0)), null) C024, iff(sum(iff(K = 19, NET_DO_QTY, 0)) > 0, sum(iff(K = 19, SCAN, 0)) / sum(iff(K = 19, NET_DO_QTY, 0)), null) C025, iff(sum(iff(K = 20, NET_DO_QTY, 0)) > 0, sum(iff(K = 20, SCAN, 0)) / sum(iff(K = 20, NET_DO_QTY, 0)), null) C026, iff(sum(iff(K = 21, NET_DO_QTY, 0)) > 0, sum(iff(K = 21, SCAN, 0)) / sum(iff(K = 21, NET_DO_QTY, 0)), null) C027, iff(sum(iff(K = 22, NET_DO_QTY, 0)) > 0, sum(iff(K = 22, SCAN, 0)) / sum(iff(K = 22, NET_DO_QTY, 0)), null) C028, iff(sum(iff(K = 23, NET_DO_QTY, 0)) > 0, sum(iff(K = 23, SCAN, 0)) / sum(iff(K = 23, NET_DO_QTY, 0)), null) C029, iff(sum(iff(K = 24, NET_DO_QTY, 0)) > 0, sum(iff(K = 24, SCAN, 0)) / sum(iff(K = 24, NET_DO_QTY, 0)), null) C030, iff(sum(iff(K = 25, NET_DO_QTY, 0)) > 0, sum(iff(K = 25, SCAN, 0)) / sum(iff(K = 25, NET_DO_QTY, 0)), null) C031, iff(sum(iff(K = 26, NET_DO_QTY, 0)) > 0, sum(iff(K = 26, SCAN, 0)) / sum(iff(K = 26, NET_DO_QTY, 0)), null) C032, iff(sum(iff(K = 27, NET_DO_QTY, 0)) > 0, sum(iff(K = 27, SCAN, 0)) / sum(iff(K = 27, NET_DO_QTY, 0)), null) C033, iff(sum(iff(K = 28, NET_DO_QTY, 0)) > 0, sum(iff(K = 28, SCAN, 0)) / sum(iff(K = 28, NET_DO_QTY, 0)), null) C034, iff(sum(iff(K = 29, NET_DO_QTY, 0)) > 0, sum(iff(K = 29, SCAN, 0)) / sum(iff(K = 29, NET_DO_QTY, 0)), null) C035, iff(sum(iff(K = 30, NET_DO_QTY, 0)) > 0, sum(iff(K = 30, SCAN, 0)) / sum(iff(K = 30, NET_DO_QTY, 0)), null) C036
      from g group by DV)
select iff(GRP = 0, 0, row_number() over (order by GRP, C002 desc)) ROW_NO, * exclude GRP from a;
-- dashboard ''DO vs Scanning - picking dashboard'' (msadash.py): DONE lines of DH24 + DW01 with the qty SAP moved to V11 when it
-- closed the DO (LTAP V04 -> V11, source bin = the DO number), given to the short lines of the DO + article in bin order.
-- PICK_STATUS per DO: FULLY PICKED (every line scanned), FULLY PICKED - V11 (short qty all moved to V11, DO closed),
-- OPEN - WAITING FOR V11 (short, SAP still shows the DO pending), PARTIAL (DO closed, short qty not in V11).
create or replace table V2RETAIL.PULSE.MSA_DO_PICK as
with d as (select * from V2RETAIL.PULSE.MSA_DO_SCAN_DONE),
v as (select VLPLA DO_NO, ltrim(MATNR, ''0'') ART, sum(try_to_number(VSOLM, 18, 3)) V11Q from V2RETAIL.PULSE.V_MSA_X_LTAP
      where WERKS in (''DH24'', ''DW01'') and VLTYP = ''V04'' and NLTYP = ''V11'' and QDATU >= (select to_char(min(DO_START_DATE), ''YYYYMMDD'') from d)
        and VLPLA in (select DO_NO::varchar from d) group by 1, 2),
l as (select d.*, greatest(d.DIFF_QTY, 0) SHORT_QTY, coalesce(v.V11Q, 0) V11_DOART,   -- over-scanned lines (scan > DO qty) are not short
             sum(greatest(d.DIFF_QTY, 0)) over (partition by d.DO_NO, d.ART order by d.BIN rows between unbounded preceding and current row)
               - greatest(d.DIFF_QTY, 0) DIFF_BEFORE
      from d left join v on v.DO_NO = d.DO_NO::varchar and v.ART = d.ART::varchar),
x as (select *, least(SHORT_QTY, greatest(V11_DOART - DIFF_BEFORE, 0)) V11_QTY from l),
s as (select DO_NO, sum(SHORT_QTY) DO_DIFF, sum(V11_QTY) DO_V11 from x group by 1),
-- DOs SAP still shows open (pending qty > 0) in the latest pending snapshot: their short qty is waiting for V11, not partial
o as (select distinct DEST_BIN DO_NO from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PLANT in (''DH24'', ''DW01'') and PEN_QTY > 0
        and PUR_DATE = (select max(PUR_DATE) from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PLANT in (''DH24'', ''DW01'') and PUR_DATE <= current_date())
      union select VBELN from V2RETAIL.PULSE.V_MSA_X_NEW_DO)   -- live 26-11-2026: DOs created after the snapshot are open
select x.DC, x.DO_START_DATE, x.DO_END_DATE, x.DO_DATE, x.DO_NO::varchar DO_NO, x.SITE, coalesce(x.SITE || '' '' || x.STORE_NM, x.SITE, ''-'') STORE,
       coalesce(x.CARD_NO, ''-'') CARD_NO, coalesce(x.NAME, ''-'') NAME, coalesce(x.CARD_NO, ''-'') || '' '' || coalesce(x.NAME, ''-'') PICKER,
       coalesce(x.DIV, ''-'') DIVISION, coalesce(x.SECTION, ''-'') SECTION, coalesce(x.FLOOR, ''-'') FLOOR, coalesce(x.SECTION_FLOOR, ''-'') SECTION_FLOOR,
       x.BIN, x.ART::varchar ART, x.MC_DESC, x.MSA_HU_TYPE, x.REMARKS_MSA,
       x.NET_DO_QTY, x.SCAN SCAN_QTY, x.SHORT_QTY NOT_SCAN_QTY, x.V11_QTY, iff(o.DO_NO is null, x.SHORT_QTY - x.V11_QTY, 0) PARTIAL_QTY,
       iff(o.DO_NO is null, 0, x.SHORT_QTY - x.V11_QTY) OPEN_QTY, x.NET_DO_QTY - (x.SHORT_QTY - x.V11_QTY) DONE_QTY,
       case when s.DO_DIFF = 0 then ''FULLY PICKED'' when s.DO_V11 >= s.DO_DIFF then ''FULLY PICKED - V11 (DO CLOSED)''
            when o.DO_NO is not null then ''OPEN - WAITING FOR V11'' else ''PARTIAL (DO CLOSED, NOT IN V11)'' end PICK_STATUS,
       iff(s.DO_DIFF = 0, x.DO_NO::varchar, null) FULL_DO, iff(s.DO_DIFF > 0 and s.DO_V11 >= s.DO_DIFF, x.DO_NO::varchar, null) V11_DO,
       iff(s.DO_DIFF > s.DO_V11 and o.DO_NO is null, x.DO_NO::varchar, null) PARTIAL_DO,
       iff(s.DO_DIFF > s.DO_V11 and o.DO_NO is not null, x.DO_NO::varchar, null) OPEN_DO,
       -- DO qty of the DOs in each pick status (the status cards show qty, not DO counts)
       iff(s.DO_DIFF = 0, x.NET_DO_QTY, 0) FULL_DO_QTY, iff(s.DO_DIFF > 0 and s.DO_V11 >= s.DO_DIFF, x.NET_DO_QTY, 0) V11_DO_QTY,
       iff(s.DO_DIFF > s.DO_V11 and o.DO_NO is not null, x.NET_DO_QTY, 0) OPEN_DO_QTY,
       iff(s.DO_DIFF > s.DO_V11 and o.DO_NO is null, x.NET_DO_QTY, 0) PARTIAL_DO_QTY, x.REFRESHED_AT
from x join s on s.DO_NO = x.DO_NO left join o on o.DO_NO = x.DO_NO::varchar;
create or replace view V2RETAIL.PULSE.V_BI_MSA_DO_PICK comment = ''V2Pulse dataset msa_do_pick: DO vs scanning DONE lines with V11 and pick status (build_msax_sql.py)''
as select * from V2RETAIL.PULSE.MSA_DO_PICK;
grant select on view V2RETAIL.PULSE.V_BI_MSA_DO_PICK to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.MSAX_META to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.MSAX_META_H to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.MSAX_DONE_DH24 to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.MSAX_DATA_DH24 to role PULSE_SVC_ROLE;
return ''MSAX DH24 built for closing '' || (select AS_OF::string from V2RETAIL.PULSE.MSAX_META);
end;
';