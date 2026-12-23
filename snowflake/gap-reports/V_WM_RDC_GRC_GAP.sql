-- 23-Dec-2026 (V64150): GAP versions of RDC GRC DAY WISE Dashboard and RDC GRC - Day wise (SCM > RDC-OPS > REPORTS > INBOUND >
-- RDC-GRC-RPT, Gap side): "the gap condition is FLOOR PENDING > 2 DAYS, only this gap, exact one-liner and detailed like the given
-- two reports". Gap = a GRC document (DH24 / DW01) that still has crates on the floor, not put away, more than 2 days after GRC:
-- all its lines, quantities the GRC's own (user's choice: "GRC doc has crates > 2 days"). Floor pending is from
-- V_WM_PUTAWAY_PENDING_CRATES (AGEING_DAYS = days since GRC scan). DK04 has no putaway data, so it never shows here.
--
-- Built without reading V_WM_RDC_GRC_DETAIL (owned by ACCOUNTADMIN since 10-Nov-2026, not readable by PROGRAMMER_DEV_ROLE):
-- V_WM_RDC_GRC_DETAIL_GAP repeats the live DETAIL view's definition (its 10-Nov-2026 create, from the account's query history,
-- with the vendor HU / GRC scan mode columns the dashboard's 'Vendor HU vs Crate GRC' tab uses) over the same sources
-- (GOLD.DT_RDC_GRC_DAILY, GOLD.V_VND_HU_PO, GOLD.RDC_GRC_SCAN_MODE), with the gap filter on the GRC documents.
-- If V_WM_RDC_GRC_DETAIL changes, change this view to match.

-- RDC GRC DAY WISE GAP Dashboard (dataset wm_rdc_grc_gap)
create or replace view V2RETAIL.PULSE.V_WM_RDC_GRC_DETAIL_GAP copy grants
  COMMENT='RDC GRC GAP: the V_WM_RDC_GRC_DETAIL lines of GRC documents with crates floor pending (not put away) more than 2 days (V_WM_PUTAWAY_PENDING_CRATES AGEING_DAYS > 2)'
as
with b as (
  SELECT RDC_CODE, RDC, RDC_NAME, TO_VARCHAR(GRC_DATE, 'YYYY-MM-DD') AS GRC_DATE, GRC_DATE AS GRC_DATE_D, GRC_TIME,
    GRC_USER, MAT_DOC, MAT_DOC_YEAR, MAT_DOC_ITEM, MVT_TYPE, LINE_STATUS, SLOC, GRC_TYPE, PO_NO, PO_ITEM, PO_TYPE,
    TO_VARCHAR(PO_DATE, 'YYYY-MM-DD') AS PO_DATE, PURCH_GROUP, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY, DELIVERY_NOTE,
    HEADER_TEXT, GATE_ENTRY_NO, TO_VARCHAR(GATE_ENTRY_DATE, 'YYYY-MM-DD') AS GATE_ENTRY_DATE, VEHICLE_NO, GE_TO_GRC_DAYS,
    ARTICLE, ARTICLE_DESC, MC_CODE, MC_DESC, SEGMENT, DIVISION, SUB_DIVISION, MAJ_CATEGORY, SIZE, COLOR, UOM,
    GRC_QTY, REVERSAL_QTY, NET_QTY, NET_VALUE,
    TO_VARCHAR(REFRESHED_AT, 'DD-MM-YYYY HH24:MI') AS LAST_REFRESHED,
    row_number() over (partition by RDC_CODE, MAT_DOC, PO_NO order by MAT_DOC_ITEM) as RN_DOC
  FROM V2RETAIL.GOLD.DT_RDC_GRC_DAILY d
  WHERE exists (select 1 from V2RETAIL.PULSE.V_WM_PUTAWAY_PENDING_CRATES p
                 where p.AGEING_DAYS > 2 and p.PLANT = d.RDC_CODE and ltrim(p.GRC_NO, '0') = ltrim(d.MAT_DOC, '0'))
), x as (
  select b.*,
    iff(v.PO_NO is not null, 'VENDOR HU PACKED', 'NOT HU PACKED') as VENDOR_PACKING,
    coalesce(v.VENDOR_HU_CREATED_VIA, 'NA') as VENDOR_HU_CREATED_VIA,
    v.VENDOR_HUS as VENDOR_HUS_PO,
    case when s.MAT_DOC is null then 'NO SCAN DATA'
         when s.HUS_SCANNED > 0 and s.CRATES_SCANNED = 0 then 'GRC IN VENDOR HU'
         when s.HUS_SCANNED = 0 and s.CRATES_SCANNED > 0 then 'GRC IN CRATE'
         else 'MIXED (HU + CRATE)' end as GRC_SCAN_MODE,
    s.HUS_SCANNED, s.CRATES_SCANNED, s.VENDOR_HUS_SCANNED, s.HU_SCAN_QTY, s.CRATE_SCAN_QTY
  from b
  left join V2RETAIL.GOLD.V_VND_HU_PO v on v.PO_NO = ltrim(b.PO_NO,'0')
  left join V2RETAIL.GOLD.RDC_GRC_SCAN_MODE s on s.RDC_CODE = b.RDC_CODE and s.MAT_DOC = b.MAT_DOC and s.PO_NO = ltrim(b.PO_NO,'0')
)
select RDC_CODE, RDC, RDC_NAME, GRC_DATE, GRC_DATE_D, GRC_TIME, GRC_USER, MAT_DOC, MAT_DOC_YEAR, MAT_DOC_ITEM, MVT_TYPE, LINE_STATUS, SLOC,
  GRC_TYPE, PO_NO, PO_ITEM, PO_TYPE, PO_DATE, PURCH_GROUP, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY, DELIVERY_NOTE, HEADER_TEXT,
  GATE_ENTRY_NO, GATE_ENTRY_DATE, VEHICLE_NO, GE_TO_GRC_DAYS, ARTICLE, ARTICLE_DESC, MC_CODE, MC_DESC, SEGMENT, DIVISION, SUB_DIVISION,
  MAJ_CATEGORY, SIZE, COLOR, UOM, GRC_QTY, REVERSAL_QTY, NET_QTY, NET_VALUE, LAST_REFRESHED,
  VENDOR_PACKING, VENDOR_HU_CREATED_VIA, GRC_SCAN_MODE,
  case when GRC_SCAN_MODE = 'NO SCAN DATA' then 'NO SCAN DATA'
       when VENDOR_PACKING = 'VENDOR HU PACKED' and GRC_SCAN_MODE = 'GRC IN VENDOR HU' then 'OK - VENDOR HU PACKED, HU GRC'
       when VENDOR_PACKING = 'VENDOR HU PACKED' and GRC_SCAN_MODE = 'GRC IN CRATE' then 'GAP - VENDOR HU PACKED, CRATE GRC'
       when VENDOR_PACKING = 'VENDOR HU PACKED' then 'PARTIAL - VENDOR HU PACKED, MIXED GRC'
       when GRC_SCAN_MODE = 'GRC IN CRATE' then 'VENDOR NOT HU PACKED - CRATE GRC'
       else 'HU GRC - NO VENDOR HU RECORD' end as HU_GRC_CHECK,
  VENDOR_HUS_PO,
  iff(RN_DOC = 1, HUS_SCANNED, 0) as HUS_SCANNED, iff(RN_DOC = 1, CRATES_SCANNED, 0) as CRATES_SCANNED,
  iff(RN_DOC = 1, VENDOR_HUS_SCANNED, 0) as VENDOR_HUS_SCANNED,
  iff(RN_DOC = 1, HU_SCAN_QTY, 0) as HU_SCAN_QTY, iff(RN_DOC = 1, CRATE_SCAN_QTY, 0) as CRATE_SCAN_QTY,
  iff(VENDOR_PACKING = 'VENDOR HU PACKED', PO_NO, null) as PO_VHU_PACKED,
  iff(VENDOR_PACKING = 'NOT HU PACKED', PO_NO, null) as PO_NOT_HU_PACKED,
  iff(GRC_SCAN_MODE = 'GRC IN VENDOR HU', MAT_DOC, null) as DOC_HU_GRC,
  iff(GRC_SCAN_MODE = 'GRC IN CRATE', MAT_DOC, null) as DOC_CRATE_GRC,
  iff(GRC_SCAN_MODE = 'MIXED (HU + CRATE)', MAT_DOC, null) as DOC_MIXED_GRC,
  iff(VENDOR_PACKING = 'VENDOR HU PACKED' and GRC_SCAN_MODE = 'GRC IN VENDOR HU', PO_NO, null) as PO_OK,
  iff(VENDOR_PACKING = 'VENDOR HU PACKED' and GRC_SCAN_MODE in ('GRC IN CRATE', 'MIXED (HU + CRATE)'), PO_NO, null) as PO_GAP
from x;

-- RDC GRC - Day wise GAP (V_WM_RDC_GRC_DATE's own columns, from the gap lines)
create or replace view V2RETAIL.PULSE.V_WM_RDC_GRC_DATE_GAP copy grants
  COMMENT='RDC GRC GAP day wise: RDC x GRC date x GRC type of the GRC documents with crates floor pending more than 2 days'
as
select RDC_CODE, RDC, GRC_DATE, GRC_TYPE, COUNT(DISTINCT MAT_DOC) AS GRC_DOCS, COUNT(DISTINCT PO_NO) AS POS,
    COUNT(DISTINCT VENDOR_CODE) AS VENDORS, COUNT(DISTINCT ARTICLE) AS ARTICLES, COUNT(DISTINCT GATE_ENTRY_NO) AS GATE_ENTRIES,
    SUM(GRC_QTY) AS GRC_QTY, SUM(REVERSAL_QTY) AS REVERSAL_QTY, SUM(NET_QTY) AS NET_QTY, SUM(NET_VALUE) AS NET_VALUE,
    MAX(LAST_REFRESHED) AS LAST_REFRESHED
from V2RETAIL.PULSE.V_WM_RDC_GRC_DETAIL_GAP
group by all;

grant select on view V2RETAIL.PULSE.V_WM_RDC_GRC_DETAIL_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_RDC_GRC_DATE_GAP to role PULSE_SVC_ROLE
