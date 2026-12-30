-- 23-Dec-2026 (V64150): GAP of RDC GRC - Article details (SCM > RDC-OPS > REPORTS > INBOUND > RDC-GRC-RPT, Gap side):
-- "DELIVERY LOCATION VARIANCE - PO VS ASN VS ACTUAL". Per GRC line:
--   PO LOCATION     = the PO line's plant in SAP (BRONZE.EKPO WERKS)
--   ASN LOCATION    = the PO's SRM ASN ship-to DC (BRONZE.SRM_ASN_HEADER SHIP_TO_DC, archived ASNs left out - user's choice)
--   ACTUAL LOCATION = the RDC where the GRC was posted (RDC_CODE)
-- Gap = the three differ. GRCs whose PO has no ASN are left out (user's choice, 23-Dec-2026: "a missing ASN is a different gap").
-- SAP posts a GRC at the PO line's plant, so PO and ACTUAL agree in practice and the variance seen is ASN vs PO / ACTUAL.
-- LOC_VARIANCE names which one differs.
-- ASN NO = the ASN whose invoice matches the GRC's delivery note, else the PO's latest ASN. ASNS = the PO's ASN count.
--
-- Columns = RDC GRC - Article details (V_WM_RDC_GRC_DETAIL, Anupam's view, owned by ACCOUNTADMIN and not readable by us: never
-- read or changed) + the location columns. The body repeats its live definition (10-Nov-2026, from the query history) over the
-- same GOLD sources. If V_WM_RDC_GRC_DETAIL changes, change this view to match.

create or replace view V2RETAIL.PULSE.V_WM_RDC_GRC_LOC_GAP copy grants
  COMMENT='RDC GRC GAP Article details: GRC lines whose delivery location differs - PO plant (EKPO) vs ASN ship-to DC (SRM) vs actual GRC RDC (POs without an ASN left out)'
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
  FROM V2RETAIL.GOLD.DT_RDC_GRC_DAILY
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
), det as (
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
  from x
),
po_loc as (
  select ltrim(EBELN, '0') as PO, ltrim(EBELP, '0') as ITM, max(WERKS) as PO_LOCATION
    from V2RETAIL.BRONZE.EKPO group by 1, 2),
asn as (
  select ltrim(PO_NUMBER, '0') as PO, upper(trim(INVOICE_NO)) as INV, ASN_NUMBER, SHIP_TO_DC, CREATED_AT
    from V2RETAIL.BRONZE.SRM_ASN_HEADER where nvl(IS_ARCHIVED, false) = false),
asn_po as (
  select PO, listagg(distinct SHIP_TO_DC, '/') within group (order by SHIP_TO_DC) as ASN_LOCATION,
         max_by(ASN_NUMBER, CREATED_AT) as LATEST_ASN, count(distinct ASN_NUMBER) as ASNS
    from asn group by 1),
asn_inv as (
  select PO, INV, max_by(ASN_NUMBER, CREATED_AT) as ASN_NUMBER from asn where INV is not null group by 1, 2),
j as (
  select det.*, pl.PO_LOCATION, coalesce(ai.ASN_NUMBER, ap.LATEST_ASN) as ASN_NO, coalesce(ap.ASNS, 0) as ASNS,
         ap.ASN_LOCATION, det.RDC_CODE as ACTUAL_LOCATION,
         case when ap.ASN_LOCATION is null then 'NO ASN'
              when equal_null(pl.PO_LOCATION, det.RDC_CODE) and ap.ASN_LOCATION = det.RDC_CODE then 'MATCH'
              when equal_null(pl.PO_LOCATION, det.RDC_CODE) then 'ASN ≠ PO / ACTUAL'
              when ap.ASN_LOCATION = det.RDC_CODE then 'PO ≠ ASN / ACTUAL'
              when equal_null(ap.ASN_LOCATION, pl.PO_LOCATION) then 'ACTUAL ≠ PO / ASN'
              else 'ALL DIFFERENT' end as LOC_VARIANCE
    from det
    left join po_loc pl on pl.PO = ltrim(det.PO_NO, '0') and pl.ITM = ltrim(det.PO_ITEM, '0')
    left join asn_po ap on ap.PO = ltrim(det.PO_NO, '0')
    left join asn_inv ai on ai.PO = ltrim(det.PO_NO, '0') and ai.INV = upper(trim(det.DELIVERY_NOTE)))
select j.*
  from j
 where LOC_VARIANCE not in ('MATCH', 'NO ASN');

grant select on view V2RETAIL.PULSE.V_WM_RDC_GRC_LOC_GAP to role PULSE_SVC_ROLE
