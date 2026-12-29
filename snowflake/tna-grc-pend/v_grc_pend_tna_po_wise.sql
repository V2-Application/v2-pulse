-- GOLD.V_GRC_PEND_TNA_PO_WISE (owner PROGRAMMER_DEV_ROLE) - source of GOLD.TNA_GRC_PEND_PO_WISE (task 08:45 IST) ->
-- GOLD.TNA_GRC_PEND_PO_WISE_HIST -> _XL -> PULSE.V_BI_TNA_GRC_PEND_HIST (V2Pulse GRC PEND PO WISE report + explorer).
-- 29-Dec-2026 (user: INITIAL DEL DATE blank, PO RAISED DEL AGEING and ORG.DEL AGING not matching the MIS Excel):
--   INT_DEL_DT = first OLD date in SAP's delivery-date change log (PO line, else PO), else the current EX-FACTORY date;
--   PO_RAISED_DEL_AGEING (+ PO_ART_AGE_KEY) = EX-FACTORY-DEL DT - INT. DEL DT (Excel =AI-AJ). ORG_DEL_AGING follows the
--   new INT_DEL_DT (HIST re-dates it to the snapshot day). Backup: backup_20261229_V_GRC_PEND_TNA_PO_WISE.sql
create or replace view V2RETAIL.GOLD.V_GRC_PEND_TNA_PO_WISE(
	S_NO,
	PO_NUMBER,
	CLR,
	SITE_CD,
	VND_DZN_NO,
	MARKA_NO,
	ZONE_STAT,
	ZONE_HEAD,
	ZONE_ASSISTANT_HEAD,
	TA_NAME,
	VND_CD,
	VND_NM,
	VND_CITY,
	M_VND_CD,
	YEAR,
	V2_AFS_VND_NAME,
	SSN,
	SEG,
	SEG_FEED,
	DIV,
	SUB_DIV,
	MAJ_CAT,
	FABRIC_MAIN_MVGR_01,
	FABRIC_MAIN_MVGR_02,
	M_FIT,
	SZ,
	RNG_SEG,
	MRP,
	SEG_DIV,
	PO_TYPE,
	MC_DESC,
	VEND_TYPE,
	MTH,
	COMB,
	DOC_DT,
	EX_FACTORY_DEL_DT,
	INT_DEL_DT,
	GRC_DEL_DT,
	DEL_OVR_AGING,
	CUR_DELIVERY_DATE,
	DELIVERY_COUNT,
	DEL_EXTEND_1,
	DEL_EXTEND_2,
	DEL_EXTEND_3,
	DEL_EXTEND_4,
	DEL_EXTEND_5,
	DEL_EXTEND_6,
	DEL_EXTEND_7,
	DEL_EXTEND_8,
	DEL_EXTEND_9,
	DEL_EXTEND_10,
	DEL_EXTEND_11,
	DEL_EXTEND_12,
	CREATION_CHECK,
	GEN_ART,
	GEN_ART_DESC,
	TAGGED_OPTION_ART,
	WORKING,
	PO_RAISED_DEL_AGEING,
	PO_ART_AGE_KEY,
	PO_QTY,
	PO_VAL,
	PEND_PO_QTY,
	PEND_PO_VAL,
	MIN_GRC,
	PO_REL_STATUS,
	PO_AGING,
	PO_VS_DEL_OVER_AGING,
	DIFF_QTY,
	MAJCAT_STAT,
	GRC_QTY,
	NO_OF_EXTENSION,
	ORG_DEL_AGING,
	CRNT_DEL_AGING,
	C_STAT_DATE,
	CRNT_STAT,
	ROUTING_BGT_TAT,
	ASN_REMARKS,
	CRNT_STAT_AGEING,
	CRNT_STAT_OVER_AGING,
	LR_NO,
	TRANSPORTER_NAME,
	VEHICLE_NUMBER,
	SAP_PACKING_LIST,
	ART_PIC,
	STAGE_REACHED,
	STG_PO_ACKNOWLEDGED_BUDGETED,
	STG_PO_ACKNOWLEDGED,
	STG_PO_ACKNOWLEDGED_STATUS,
	STG_YARDAGE_RECEIVED_BUDGETED,
	STG_YARDAGE_RECEIVED,
	STG_YARDAGE_RECEIVED_STATUS,
	STG_PP_MAKING_BUDGETED,
	STG_PP_MAKING,
	STG_PP_MAKING_STATUS,
	STG_PP_SEND_TO_V2_BUDGETED,
	STG_PP_SEND_TO_V2,
	STG_PP_SEND_TO_V2_STATUS,
	STG_PP_APPROVED_BUDGETED,
	STG_PP_APPROVED,
	STG_PP_APPROVED_STATUS,
	STG_PP_PACKED_BY_V2_BUDGETED,
	STG_PP_PACKED_BY_V2,
	STG_PP_PACKED_BY_V2_STATUS,
	STG_PP_DISPATCH_BY_V2_BUDGETED,
	STG_PP_DISPATCH_BY_V2,
	STG_PP_DISPATCH_BY_V2_STATUS,
	STG_PP_RECEIVED_BY_VENDOR_BUDGETED,
	STG_PP_RECEIVED_BY_VENDOR,
	STG_PP_RECEIVED_BY_VENDOR_STATUS,
	STG_FABRIC_ORDERED_BUDGETED,
	STG_FABRIC_ORDERED,
	STG_FABRIC_ORDERED_STATUS,
	STG_FABRIC_RECEIVED_BUDGETED,
	STG_FABRIC_RECEIVED,
	STG_FABRIC_RECEIVED_STATUS,
	STG_CUTTING_BUDGETED,
	STG_CUTTING,
	STG_CUTTING_STATUS,
	STG_STITCHING_BUDGETED,
	STG_STITCHING,
	STG_STITCHING_STATUS,
	STG_PRINTING_BUDGETED,
	STG_PRINTING,
	STG_PRINTING_STATUS,
	STG_EMBROIDERY_BUDGETED,
	STG_EMBROIDERY,
	STG_EMBROIDERY_STATUS,
	STG_VALUE_ADDITION_BUDGETED,
	STG_VALUE_ADDITION,
	STG_VALUE_ADDITION_STATUS,
	STG_FINISHING_BUDGETED,
	STG_FINISHING,
	STG_FINISHING_STATUS,
	STG_BARCODING_BUDGETED,
	STG_BARCODING,
	STG_BARCODING_STATUS,
	STG_PO_HOLD_V2,
	STG_PO_HOLD_V2_STATUS,
	STG_RFQC_BUDGETED,
	STG_RFQC,
	STG_RFQC_STATUS,
	STG_QC_DONE_BUDGETED,
	STG_QC_DONE,
	STG_QC_DONE_STATUS,
	STG_ASN_APPLIED_BUDGETED,
	STG_ASN_APPLIED,
	STG_ASN_APPLIED_STATUS,
	STG_ASN_APPROVED_BUDGETED,
	STG_ASN_APPROVED,
	STG_ASN_APPROVED_STATUS,
	STG_DISPATCH_BUDGETED,
	STG_DISPATCH,
	STG_DISPATCH_STATUS,
	STG_GRC,
	STG_GRC_STATUS,
	STG_DC_GATE_ENTRY_BUDGETED,
	STG_DC_GATE_ENTRY,
	STG_DC_GATE_ENTRY_STATUS,
	STG_DC_VEHICLE_UNLOADING_BUDGETED,
	STG_DC_VEHICLE_UNLOADING,
	STG_DC_VEHICLE_UNLOADING_STATUS,
	STG_DC_INTERNAL_QC_BUDGETED,
	STG_DC_INTERNAL_QC,
	STG_DC_INTERNAL_QC_STATUS,
	STG_DC_SORTING_BUDGETED,
	STG_DC_SORTING,
	STG_DC_SORTING_STATUS,
	STG_DC_BARCODING_BUDGETED,
	STG_DC_BARCODING,
	STG_DC_BARCODING_STATUS,
	STG_DC_STAGING_BUDGETED,
	STG_DC_STAGING,
	STG_DC_STAGING_STATUS,
	STG_DC_GRC_DONE_BUDGETED,
	STG_DC_GRC_DONE,
	STG_DC_GRC_DONE_STATUS,
	STG_DC_PUT01_SCANNING_BUDGETED,
	STG_DC_PUT01_SCANNING,
	STG_DC_PUT01_SCANNING_STATUS,
	STG_DC_TRANSFER_TO_MSA_BUDGETED,
	STG_DC_TRANSFER_TO_MSA,
	STG_DC_TRANSFER_TO_MSA_STATUS,
	STG_DC_GRT_BUDGETED,
	STG_DC_GRT,
	STG_DC_GRT_STATUS,
	STG_SBATING,
	STG_SBATING_STATUS,
	STG_MRN,
	STG_MRN_STATUS,
	STG_QUALITY_DONE,
	STG_QUALITY_DONE_STATUS,
	MAX_STAGE_DELAY,
	DELAYED_STAGE,
	RISK_SCORE,
	CRTN_MTH_POS_OTB,
	CRTN_MTH_NEG_OTB,
	NEXT_MTH_POS_OTB,
	NEXT_MTH_NEG_OTB,
	GRID_OTB_NEG_COUNT_SEP_26,
	GRID_OTB_NEG_COUNT_OCT_26,
	GRID_OTB_NEG_COUNT_NOV_26,
	GRID_OTB_NEG_COUNT_DEC_26,
	GRID_OTB_NEG_COUNT_JAN_27,
	GRID_OTB_NEG_COUNT_FEB_27,
	MAJ_CAT_OTB_SEP_26,
	MAJ_CAT_OTB_OCT_26,
	MAJ_CAT_OTB_NOV_26,
	MAJ_CAT_OTB_DEC_26,
	MAJ_CAT_OTB_JAN_27,
	MAJ_CAT_OTB_FEB_27,
	MVGR_01_OTB_SEP_26,
	MVGR_01_OTB_OCT_26,
	MVGR_01_OTB_NOV_26,
	MVGR_01_OTB_DEC_26,
	MVGR_01_OTB_JAN_27,
	MVGR_01_OTB_FEB_27,
	RNG_SEG_OTB_SEP_26,
	RNG_SEG_OTB_OCT_26,
	RNG_SEG_OTB_NOV_26,
	RNG_SEG_OTB_DEC_26,
	RNG_SEG_OTB_JAN_27,
	RNG_SEG_OTB_FEB_27,
	FIT_OTB_SEP_26,
	FIT_OTB_OCT_26,
	FIT_OTB_NOV_26,
	FIT_OTB_DEC_26,
	FIT_OTB_JAN_27,
	FIT_OTB_FEB_27,
	SZ_OTB_SEP_26,
	SZ_OTB_OCT_26,
	SZ_OTB_NOV_26,
	SZ_OTB_DEC_26,
	SZ_OTB_JAN_27,
	SZ_OTB_FEB_27,
	ZPO_ROUTING,
	ZPO_PROCESS,
	ZONE_ID,
	PORTAL_CONTROLLED,
	IS_STALE,
	LOADED_AT
) COPY GRANTS COMMENT='GRC-PEND (Time & Action) report, PO-wise. Snowflake rebuild of the Excel macro workbook\n\"GRC-PEND- REPORT-MACRO -PO WISE-\", sheet \"GRC PEND CLR\". Grain: one row per PO x gen-article x site,\ni.e. exactly the grain of BRONZE.SRM_TNA_REPORT (the daily Supabase T&A push).\n\nSOURCES\n  BRONZE.SRM_TNA_REPORT      - the T&A feed (was the workbook''s \"TNA_REPORT\" paste, Module3.XXXXXXXX)\n  SILVER.VW_PO_PENDING_NEW   - PO qty/value/GR qty/release status (EKPO+EKKO+EKET+EKBE, EKORG 1100)\n  BRONZE.MARA + ZMC_MASTER   - material group -> MC_DESC / segment hierarchy\n  BRONZE.SRM_SEED_PO_DATA    - gen-article attributes (yarn/weave/fit/size/rng-seg/MRP)\n  BRONZE.SRM_SEED_ARTICLE_ATTR - live SRM article master, per-attribute fallback under PO_DATA\n  BRONZE.SRM_SEED_OTB_*      - the 5 monthly OTB grids\n  BRONZE.SRM_SEED_DEL_EXTEND - delivery-date extension history, live from SRM\n  BRONZE.SRM_SEED_ASN_REMARKS - ASN remarks, live from SRM\n  GOLD.MIS_NATIONAL_ARTICLE_REPORT - M_VND_CD (col N) only; frozen at 2026-04-16\n  BRONZE.SRM_SEED_*          - the workbook''s lookup tabs, loaded as seed tables\n\nSTAGE STATUS CASCADE reproduces Module3.DRAG_D_FORMULA + the CL/CO/CR... COUNTIF formulas: a stage is\nDONE if its own actual date is set OR any later stage is done. STAGE_REACHED exposes the index used.\n\nARTICLE ATTRIBUTES - FABRIC_MAIN_MVGR_01/02, M_FIT, SZ, RNG_SEG and MRP now come from\nBRONZE.SRM_SEED_PO_DATA, seeded from the workbook''s own \"PO-DATA\" tab (pasted there from\n\\file-CENTRAL- REPORTS-DAILY-PO-PND-REPORT, sheet \"01-SITE-VEND-ART-SER & NT\").\nCoverage is 29,059 of 29,404 pending rows (98.8%), up from ~5.3k via the frozen MIS report this\nview used before. But that seed table is a SNAPSHOT of a network workbook, not a live SAP feed:\nit must be re-seeded whenever the report is rebuilt, or these six columns go stale silently.\nBRONZE.ET_ARTICLE stays unusable here - right MVGR_* columns, but they are >99% empty.\n\nSZ CAVEAT - the upstream PO-DATA grain is gen-article x SIZE, so a gen-article has one row per\nsize. The workbook''s VLOOKUP resolves to the FIRST of those rows, making SZ an arbitrary pick\namong the article''s sizes rather than \"the\" size. SRM_SEED_PO_DATA is deduped the same way so\nthe view matches the workbook, but do not read SZ (or the SZ_OTB_* columns it keys) as\nmeaningful per-PO sizing.\n\nNOT SOURCEABLE (NULL placeholders, kept for shape parity with the workbook):\n  (nothing from the delivery-extension block any more - see DELIVERY EXTENSIONS below)\n  MIN_GRC, TAGGED_OPTION_ART, WORKING, CREATION_CHECK, REMARKS, PIC_HL/PIC_LINK - manual entry or\n    #REF!-broken formulas in the workbook.\n  CRTN_MTH_POS_OTB / CRTN_MTH_NEG_OTB / NEXT_MTH_POS_OTB / NEXT_MTH_NEG_OTB (cols GP..GS) -\n    these four cells carry no formula at all in the workbook, so there is nothing to reproduce.\n\nOTB BLOCK (cols GU..ID) is now sourced, from BRONZE.SRM_SEED_OTB_{MAJCAT,MVGR1,RNG_SEG,FIT,SZ} -\nthe workbook''s MJ-PRPO / MVGR-1 / MJ-RNG-SEG / MJ-FIT / MJ-SZ tabs, themselves pastes of 5 RDC\nPR-vs-PO monthly workbooks listed on the MACRO_1 tab. Keys are the workbook''s own $D&$U(&attr),\ni.e. SITE_CD||MAJ_CAT optionally suffixed with MVGR_01 / RNG_SEG / M_FIT / SZ. Excel wraps each\nVLOOKUP in IFERROR(...,0) so a miss is 0, not NULL, and the view does the same - meaning a zero\nhere is genuinely ambiguous between \"no OTB row\" and \"an OTB of zero\" (~84% of rows match).\nGRID_OTB_NEG_COUNT_<month> reproduces the COUNTIFS in GU..GZ: how many of the 5 grids are\nnegative that month. The month columns are POSITIONAL (M0..M5 = the 6 months in header row 6,\ncurrently SEP-26..FEB-27) - when the OTB months roll forward, re-seed the tables AND rename\nthese columns.\n\nDELIVERY EXTENSIONS (cols AM, AN, AO..AZ, BS) and ASN_REMARKS (col BY) are now sourced FROM SRM\n(Supabase project v2srm), not from BRONZE.SRM_TNA_REPORT, which does not carry them.\n  * AM/AN/AO..AZ/BS come from SRM public.po_routing_date_revisions via BRONZE.SRM_SEED_DEL_EXTEND.\n    2,160 of 21,651 pending POs have moved; max 5 moves on any one PO, so the workbook''s 12 slots\n    are nowhere near full. DEL_EXTEND_n is the nth DISTINCT date the PO moved to in revised_at\n    order; CUR_DELIVERY_DATE is the last of them - the chronologically latest applied value, NOT\n    the max date, since a PO can be pulled in as well as pushed out. A PO with no revision row has\n    never moved, so DELIVERY_COUNT / NO_OF_EXTENSION are 0 rather than NULL, dates stay NULL.\n    [!] po_routing_date_revisions IS NOT A CLEAN AUDIT CHAIN. Never count its rows. Three defects:\n      (1) 60.6% of rows (5,747 of 9,477) have old_date = new_date - pure DD.MM.YYYY <-> YYYY-MM-DD\n          churn in the old_ex_fac_dt / new_ex_fac_dt TEXT columns. Use old_date/new_date only.\n      (2) the same transition is sometimes logged twice, hours apart: PO 5100187120 ids 41126 and\n          46921 both record 2026-08-27 -> 2026-09-01.\n      (3) old_date does not always chain from the previous row''s new_date: same PO, id 200172 has\n          old_date 2026-09-01 even though id 198196 had just set 2026-09-04.\n    The rule that survives all three: keep a row only where new_date differs from the PREVIOUS\n    row''s new_date (and, for a PO''s first row, from its own old_date). Raw row counts overstate\n    extensions ~2.4x; the simpler old_date <> new_date filter still double-counts (2) and misses\n    two POs whose only movement was logged as self-transitions at differing values.\n  * BY comes from SRM public.tna_report_flat_v2_with_budgeted (ordinal 147) via\n    BRONZE.SRM_SEED_ASN_REMARKS. That column exists in the source view and is simply missing from\n    the push-tna-report-to-snowflake edge function''s COLUMNS list; adding it there is the durable\n    fix and would retire the seed. Sparse: ~190 of ~29,400 rows are filled.\n  * NOT in SRM: po_modification_rfc looks like the right table (it has del_extend_1..12 and\n    del_count) but it is abandoned - frozen at pur_date 2025-05-29, and it matches only 13 of\n    21,651 pending POs with zero extension data. Do not wire it in.\n\nKNOWN WORKBOOK BUG, corrected here: the ZONE STAT / ZONE HEAD / ZONE ASSISTANT HEAD formulas (G9/H9/I9)\nlook up $AK9 (GRC-DEL-DT, a date) against the DATA sheet''s city columns, so in Excel they always\nreturn \"NA\". This view looks up the vendor city, which is the evident intent.'
 as
WITH tna AS (
  SELECT



    t.* REPLACE (
      COALESCE(t.CRNT_STAT_AGEING,
               IFF(UPPER(TRIM(t.CRNT_STAT)) IN ('PO CREATED', 'PO CREATE DONE'),
                   GREATEST(DATEDIFF('day', TRY_TO_DATE(t.DOC_DT, 'DD.MM.YYYY'),
                                     CONVERT_TIMEZONE('America/Los_Angeles', 'Asia/Kolkata', t.LOADED_AT)::DATE) - 1, 0),
                   NULL)) AS CRNT_STAT_AGEING),
    TRY_TO_DATE(t.DOC_DT,          'DD.MM.YYYY') AS DOC_DT_D,
    TRY_TO_DATE(t.BUDGETED_DATE,   'DD.MM.YYYY') AS EX_FAC_DT_D,
    TRY_TO_DATE(t.CRNT_SAP_DEL_DT, 'DD.MM.YYYY') AS GRC_DEL_DT_D,
    TRY_TO_DATE(t.DELIVERY_DATE,   'DD.MM.YYYY') AS DELIVERY_DT_D,
    LTRIM(NVL(t.VENDOR_CODE,''),'0')             AS VENDOR_CODE_N
  FROM V2RETAIL.BRONZE.SRM_TNA_REPORT t
),
po AS (   
  SELECT
    PO_NUMBER,
    LEFT(TO_VARCHAR(ARTICLE_NUMBER),10)            AS GEN_ART,
    SUM(ACTUAL_PO_QUANTITY)                        AS PO_QTY,
    SUM(ACTUAL_PO_VALUE)                           AS PO_VAL,
    SUM(GR_QTY)                                    AS GRC_QTY,
    SUM(PENDING_PO_QUANTITY)                       AS PEND_QTY_SAP,
    SUM(PENDING_PO_VALUE)                          AS PEND_VAL_SAP,
    MAX(PO_STATS)                                  AS PO_REL_STATUS,
    MIN(TRY_TO_DATE(EX_FAC_DT,'DD.MM.YYYY'))       AS EX_FAC_DT_SAP,
    MAX(TRY_TO_DATE(DC_DEL_DT,'DD.MM.YYYY'))       AS INT_DEL_DT,
    COUNT(*)                                       AS PO_LINE_COUNT
  FROM V2RETAIL.SILVER.VW_PO_PENDING_NEW
  GROUP BY 1,2
),
mat AS (  
  SELECT LTRIM(MATNR,'0') AS GEN_ART, MAX(MATKL) AS MATKL
  FROM V2RETAIL.BRONZE.MARA
  GROUP BY 1
),
zmc AS (
  SELECT MATKL, MAX(MC_DESC) AS MC_DESC, MAX(SEG) AS SEG_ZMC, MAX(MAJ_CAT) AS MAJ_CAT_ZMC
  FROM V2RETAIL.BRONZE.ZMC_MASTER
  GROUP BY 1
),
art AS (  
  SELECT TO_VARCHAR(GEN_ART) AS GEN_ART, MAX(M_VND_CD) AS M_VND_CD
  FROM V2RETAIL.GOLD.MIS_NATIONAL_ARTICLE_REPORT
  GROUP BY 1
),
pod AS (  



  SELECT
    COALESCE(d.GEN_ART, s.GEN_ART)              AS GEN_ART,
    COALESCE(d.M_YARN_02, s.FAB)                AS FAB,
    COALESCE(d.M_WEAVE_2, s.FAB_2)              AS FAB_2,
    COALESCE(d.M_FIT,     s.FIT)                AS FIT,
    d.SZ                                        AS SZ,
    COALESCE(d.RNG_SEG,   s.RNG_SEG)            AS RNG_SEG,
    COALESCE(d.MRP,       s.MRP)                AS MRP
  FROM            V2RETAIL.BRONZE.SRM_SEED_PO_DATA      d
  FULL OUTER JOIN V2RETAIL.BRONZE.SRM_SEED_ARTICLE_ATTR s ON s.GEN_ART = d.GEN_ART
),
sapx AS (


  SELECT LTRIM(ep.EBELN,'0') AS PO_NUMBER, LEFT(LTRIM(ep.MATNR,'0'),10) AS GEN_ART,
         MIN(TRY_TO_DATE(LEFT(REPLACE(ee.EINDT,'-',''),8),'YYYYMMDD')) AS EX_FAC_DT_EKET
  FROM V2RETAIL.BRONZE.EKPO ep
  JOIN V2RETAIL.BRONZE.EKET ee ON LTRIM(ee.EBELN,'0') = LTRIM(ep.EBELN,'0') AND LTRIM(ee.EBELP,'0') = LTRIM(ep.EBELP,'0')
  WHERE COALESCE(ep.LOEKZ,'') = ''
    AND LTRIM(ep.EBELN,'0') IN (SELECT TO_VARCHAR(PO_NUMBER) FROM V2RETAIL.BRONZE.SRM_TNA_REPORT)
  GROUP BY 1, 2
), ini_l AS (
  -- 29-Dec-2026 INT. DEL DT = the delivery date the PO line was made with: the OLD date of its first change in SAP's
  -- delivery-date log (CDPOS, SILVER.V_PO_DEL_DATE_CHANGE_LOG), PO line -> gen article through EKPO
  SELECT LTRIM(c.EBELN,'0') AS PO_NUMBER, LEFT(LTRIM(ep.MATNR,'0'),10) AS GEN_ART,
         MIN_BY(c.OLD_DATE, TO_CHAR(c.CHANGED_AT_IST,'YYYYMMDDHH24MISS') || TO_CHAR(c.OLD_DATE,'YYYYMMDD')) AS INI_DT
  FROM V2RETAIL.SILVER.V_PO_DEL_DATE_CHANGE_LOG c
  JOIN V2RETAIL.BRONZE.EKPO ep ON LTRIM(ep.EBELN,'0') = LTRIM(c.EBELN,'0') AND LTRIM(ep.EBELP,'0') = LTRIM(c.PO_LINE_NO,'0')
  WHERE LTRIM(c.EBELN,'0') IN (SELECT TO_VARCHAR(PO_NUMBER) FROM V2RETAIL.BRONZE.SRM_TNA_REPORT)
  GROUP BY 1, 2
), ini_p AS (
  -- the same per PO, for a line whose article is not found on the changed PO line
  SELECT LTRIM(c.EBELN,'0') AS PO_NUMBER,
         MIN_BY(c.OLD_DATE, TO_CHAR(c.CHANGED_AT_IST,'YYYYMMDDHH24MISS') || TO_CHAR(c.OLD_DATE,'YYYYMMDD')) AS INI_DT
  FROM V2RETAIL.SILVER.V_PO_DEL_DATE_CHANGE_LOG c
  WHERE LTRIM(c.EBELN,'0') IN (SELECT TO_VARCHAR(PO_NUMBER) FROM V2RETAIL.BRONZE.SRM_TNA_REPORT)
  GROUP BY 1
), base AS (
  SELECT
    t.* EXCLUDE (EX_FAC_DT_D),

    COALESCE(p.EX_FAC_DT_SAP, sx.EX_FAC_DT_EKET, t.EX_FAC_DT_D) AS EX_FAC_DT_D,
    p.PO_QTY, p.PO_VAL, p.GRC_QTY, p.PEND_QTY_SAP, p.PEND_VAL_SAP,
    p.PO_REL_STATUS, p.EX_FAC_DT_SAP,
    -- 29-Dec-2026: was MAX(DC_DEL_DT) of SILVER.VW_PO_PENDING_NEW = today's DC date, not the initial one (blank on some lines);
    -- never changed -> the current EX-FACTORY date (the Excel matches on 17,007 of 17,028 lines of 27-Dec)
    COALESCE(il.INI_DT, ip.INI_DT, p.EX_FAC_DT_SAP, sx.EX_FAC_DT_EKET, t.EX_FAC_DT_D) AS INT_DEL_DT, p.PO_LINE_COUNT,
    z.MC_DESC, z.SEG_ZMC,
    vc.VND_CITY,
    cz.ZONE           AS ZONE_STAT,
    ch.ZONE_HEAD, ch.ZONE_ASST_HEAD,
    mk.MARKA_NO,
    sn.SSN,
    tt.BGT_TAT        AS ROUTING_BGT_TAT,
    a.M_VND_CD,
    pd.MRP, pd.RNG_SEG, pd.FAB, pd.FAB_2, pd.FIT, pd.SZ,

    dx.CUR_DELIVERY_DATE, dx.DELIVERY_COUNT, dx.NO_OF_EXTENSION,
    dx.DEL_EXTEND_1,  dx.DEL_EXTEND_2,  dx.DEL_EXTEND_3,  dx.DEL_EXTEND_4,
    dx.DEL_EXTEND_5,  dx.DEL_EXTEND_6,  dx.DEL_EXTEND_7,  dx.DEL_EXTEND_8,
    dx.DEL_EXTEND_9,  dx.DEL_EXTEND_10, dx.DEL_EXTEND_11, dx.DEL_EXTEND_12,
    ar.ASN_REMARKS,


    ob.OTB_M0 AS MJ_OTB_M0, ob.OTB_M1 AS MJ_OTB_M1, ob.OTB_M2 AS MJ_OTB_M2,
    ob.OTB_M3 AS MJ_OTB_M3, ob.OTB_M4 AS MJ_OTB_M4, ob.OTB_M5 AS MJ_OTB_M5,
    o1.OTB_M0 AS MV_OTB_M0, o1.OTB_M1 AS MV_OTB_M1, o1.OTB_M2 AS MV_OTB_M2,
    o1.OTB_M3 AS MV_OTB_M3, o1.OTB_M4 AS MV_OTB_M4, o1.OTB_M5 AS MV_OTB_M5,
    o2.OTB_M0 AS RS_OTB_M0, o2.OTB_M1 AS RS_OTB_M1, o2.OTB_M2 AS RS_OTB_M2,
    o2.OTB_M3 AS RS_OTB_M3, o2.OTB_M4 AS RS_OTB_M4, o2.OTB_M5 AS RS_OTB_M5,
    o3.OTB_M0 AS FT_OTB_M0, o3.OTB_M1 AS FT_OTB_M1, o3.OTB_M2 AS FT_OTB_M2,
    o3.OTB_M3 AS FT_OTB_M3, o3.OTB_M4 AS FT_OTB_M4, o3.OTB_M5 AS FT_OTB_M5,
    o4.OTB_M0 AS SZ_OTB_M0, o4.OTB_M1 AS SZ_OTB_M1, o4.OTB_M2 AS SZ_OTB_M2,
    o4.OTB_M3 AS SZ_OTB_M3, o4.OTB_M4 AS SZ_OTB_M4, o4.OTB_M5 AS SZ_OTB_M5,

    GREATEST(
      IFF(t.STG_PO_ACKNOWLEDGED        IS NOT NULL OR t.STG_PO_ACKNOWLEDGED_STATUS        = 'DONE',  1, 0),
      IFF(t.STG_YARDAGE_RECEIVED       IS NOT NULL OR t.STG_YARDAGE_RECEIVED_STATUS       = 'DONE',  2, 0),
      IFF(t.STG_PP_MAKING              IS NOT NULL OR t.STG_PP_MAKING_STATUS              = 'DONE',  3, 0),
      IFF(t.STG_PP_SEND_TO_V2          IS NOT NULL OR t.STG_PP_SEND_TO_V2_STATUS          = 'DONE',  4, 0),
      IFF(t.STG_PP_APPROVED            IS NOT NULL OR t.STG_PP_APPROVED_STATUS            = 'DONE',  5, 0),
      IFF(t.STG_PP_PACKED_BY_V2        IS NOT NULL OR t.STG_PP_PACKED_BY_V2_STATUS        = 'DONE',  6, 0),
      IFF(t.STG_PP_DISPATCH_BY_V2      IS NOT NULL OR t.STG_PP_DISPATCH_BY_V2_STATUS      = 'DONE',  7, 0),
      IFF(t.STG_PP_RECEIVED_BY_VENDOR  IS NOT NULL OR t.STG_PP_RECEIVED_BY_VENDOR_STATUS  = 'DONE',  8, 0),
      IFF(t.STG_FABRIC_ORDERED         IS NOT NULL OR t.STG_FABRIC_ORDERED_STATUS         = 'DONE',  9, 0),
      IFF(t.STG_FABRIC_RECEIVED        IS NOT NULL OR t.STG_FABRIC_RECEIVED_STATUS        = 'DONE', 10, 0),
      IFF(t.STG_CUTTING                IS NOT NULL OR t.STG_CUTTING_STATUS                = 'DONE', 11, 0),
      IFF(t.STG_STITCHING              IS NOT NULL OR t.STG_STITCHING_STATUS              = 'DONE', 12, 0),
      IFF(t.STG_PRINTING               IS NOT NULL OR t.STG_PRINTING_STATUS               = 'DONE', 13, 0),
      IFF(t.STG_EMBROIDERY             IS NOT NULL OR t.STG_EMBROIDERY_STATUS             = 'DONE', 14, 0),
      IFF(t.STG_VALUE_ADDITION         IS NOT NULL OR t.STG_VALUE_ADDITION_STATUS         = 'DONE', 15, 0),
      IFF(t.STG_FINISHING              IS NOT NULL OR t.STG_FINISHING_STATUS              = 'DONE', 16, 0),
      IFF(t.STG_BARCODING              IS NOT NULL OR t.STG_BARCODING_STATUS              = 'DONE', 17, 0),
      IFF(t.STG_PO_HOLD_V2             IS NOT NULL OR t.STG_PO_HOLD_V2_STATUS             = 'DONE', 18, 0),
      IFF(t.STG_RFQC                   IS NOT NULL OR t.STG_RFQC_STATUS                   = 'DONE', 19, 0),
      IFF(t.STG_QC_DONE                IS NOT NULL OR t.STG_QC_DONE_STATUS                = 'DONE', 20, 0),
      IFF(t.STG_ASN_APPLIED            IS NOT NULL OR t.STG_ASN_APPLIED_STATUS            = 'DONE', 21, 0),
      IFF(t.STG_ASN_APPROVED           IS NOT NULL OR t.STG_ASN_APPROVED_STATUS           = 'DONE', 22, 0),
      IFF(t.STG_DISPATCH               IS NOT NULL OR t.STG_DISPATCH_STATUS               = 'DONE', 23, 0),
      IFF(t.STG_GRC                    IS NOT NULL OR t.STG_GRC_STATUS                    = 'DONE', 24, 0),
      IFF(t.STG_DC_GATE_ENTRY          IS NOT NULL OR t.STG_DC_GATE_ENTRY_STATUS          = 'DONE', 25, 0),
      IFF(t.STG_DC_VEHICLE_UNLOADING   IS NOT NULL OR t.STG_DC_VEHICLE_UNLOADING_STATUS   = 'DONE', 26, 0),
      IFF(t.STG_DC_INTERNAL_QC         IS NOT NULL OR t.STG_DC_INTERNAL_QC_STATUS         = 'DONE', 27, 0),
      IFF(t.STG_DC_SORTING             IS NOT NULL OR t.STG_DC_SORTING_STATUS             = 'DONE', 28, 0),
      IFF(t.STG_DC_BARCODING           IS NOT NULL OR t.STG_DC_BARCODING_STATUS           = 'DONE', 29, 0),
      IFF(t.STG_DC_STAGING             IS NOT NULL OR t.STG_DC_STAGING_STATUS             = 'DONE', 30, 0),
      IFF(t.STG_DC_GRC_DONE            IS NOT NULL OR t.STG_DC_GRC_DONE_STATUS            = 'DONE', 31, 0),
      IFF(t.STG_DC_PUT01_SCANNING      IS NOT NULL OR t.STG_DC_PUT01_SCANNING_STATUS      = 'DONE', 32, 0),
      IFF(t.STG_DC_TRANSFER_TO_MSA     IS NOT NULL OR t.STG_DC_TRANSFER_TO_MSA_STATUS     = 'DONE', 33, 0),
      IFF(t.STG_DC_GRT                 IS NOT NULL OR t.STG_DC_GRT_STATUS                 = 'DONE', 34, 0),
      IFF(t.STG_SBATING                IS NOT NULL OR t.STG_SBATING_STATUS                = 'DONE', 35, 0),
      IFF(t.STG_MRN                    IS NOT NULL OR t.STG_MRN_STATUS                    = 'DONE', 36, 0),
      IFF(t.STG_QUALITY_DONE           IS NOT NULL OR t.STG_QUALITY_DONE_STATUS           = 'DONE', 37, 0)
    ) AS STAGE_REACHED
  FROM tna t
  LEFT JOIN po  p  ON p.PO_NUMBER = t.PO_NUMBER AND p.GEN_ART = t.ARTICLE_NUMBER
  LEFT JOIN sapx sx ON sx.PO_NUMBER = TO_VARCHAR(t.PO_NUMBER) AND sx.GEN_ART = TO_VARCHAR(t.ARTICLE_NUMBER)
  LEFT JOIN ini_l il ON il.PO_NUMBER = TO_VARCHAR(t.PO_NUMBER) AND il.GEN_ART = TO_VARCHAR(t.ARTICLE_NUMBER)
  LEFT JOIN ini_p ip ON ip.PO_NUMBER = TO_VARCHAR(t.PO_NUMBER)
  LEFT JOIN mat m  ON m.GEN_ART   = t.ARTICLE_NUMBER
  LEFT JOIN zmc z  ON z.MATKL     = m.MATKL
  LEFT JOIN art a  ON a.GEN_ART   = t.ARTICLE_NUMBER
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_VENDOR_CITY vc ON vc.VENDOR_CODE = t.VENDOR_CODE_N
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_CITY_ZONE   cz ON cz.VND_CITY    = vc.VND_CITY
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_CITY_HEADS  ch ON ch.VND_CITY    = vc.VND_CITY
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_MARKA       mk ON mk.VENDOR_DESIGN_NO = t.VENDOR_DESIGN_NO
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_MAJCAT_SSN  sn ON sn.MAJ_CAT_NM  = UPPER(TRIM(t.MAJOR_CATEGORY))
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_STAGE_TAT   tt ON tt.CRNT_STAT   = UPPER(TRIM(t.CRNT_STAT))
  LEFT JOIN pod pd ON pd.GEN_ART = t.ARTICLE_NUMBER
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_DEL_EXTEND  dx ON dx.PO_NUMBER = t.PO_NUMBER
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_ASN_REMARKS ar
         ON ar.PO_NUMBER = t.PO_NUMBER
        AND ar.GEN_ART   = t.ARTICLE_NUMBER
        AND ar.SITE_CD   = UPPER(t.STORE_CODE)

  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_OTB_MAJCAT  ob
         ON ob.COMB = UPPER(t.STORE_CODE || t.MAJOR_CATEGORY)
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_OTB_MVGR1   o1
         ON o1.COMB = UPPER(t.STORE_CODE || t.MAJOR_CATEGORY || pd.FAB)
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_OTB_RNG_SEG o2
         ON o2.COMB = UPPER(t.STORE_CODE || t.MAJOR_CATEGORY || pd.RNG_SEG)
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_OTB_FIT     o3
         ON o3.COMB = UPPER(t.STORE_CODE || t.MAJOR_CATEGORY || pd.FIT)
  LEFT JOIN V2RETAIL.BRONZE.SRM_SEED_OTB_SZ      o4
         ON o4.COMB = UPPER(t.STORE_CODE || t.MAJOR_CATEGORY || pd.SZ)
)
SELECT

  ROW_NUMBER() OVER (ORDER BY PO_NUMBER, ARTICLE_NUMBER, STORE_CODE) AS S_NO,           
  PO_NUMBER,                                                                            
  COLOR_LIST                                              AS CLR,                       
  STORE_CODE                                              AS SITE_CD,                   
  VENDOR_DESIGN_NO                                        AS VND_DZN_NO,                
  NVL(MARKA_NO,'0')                                       AS MARKA_NO,                  
  NVL(ZONE_STAT,'NA')                                     AS ZONE_STAT,                 
  NVL(ZONE_HEAD,'NA')                                     AS ZONE_HEAD,                 
  NVL(ZONE_ASST_HEAD,'NA')                                AS ZONE_ASSISTANT_HEAD,       
  TA_NAME,                                                                              
  VENDOR_CODE                                             AS VND_CD,                    
  VENDOR_NAME                                             AS VND_NM,                    
  NVL(VND_CITY,'NA')                                      AS VND_CITY,                  
  M_VND_CD,                                                                             
  TO_CHAR(EX_FAC_DT_D,'YYYY')                             AS YEAR,                      
  CASE WHEN NVL(VENDOR_DESIGN_NO,'') = '' THEN ''
       WHEN UPPER(LEFT(VENDOR_DESIGN_NO,3)) IN ('V2M','V2L','V2K','V2S') THEN 'V2S'
       ELSE 'V2R' END                                     AS V2_AFS_VND_NAME,            
  NVL(SSN,'NA')                                           AS SSN,                       
  COALESCE(NULLIF(TRIM(SEGMENT),''), SEG_ZMC)              AS SEG,                       
  SEGMENT                                                 AS SEG_FEED,                  
  DIVISION                                                AS DIV,                       
  SUB_DIVISION                                            AS SUB_DIV,                   
  MAJOR_CATEGORY                                          AS MAJ_CAT,                   
  FAB                                                     AS FABRIC_MAIN_MVGR_01,       
  FAB_2                                                   AS FABRIC_MAIN_MVGR_02,       
  FIT                                                     AS M_FIT,                     
  SZ,                                                                                   
  RNG_SEG,                                                                              
  MRP,                                                                                  
  IFF(COALESCE(NULLIF(TRIM(SEGMENT),''), SEG_ZMC) = 'GM',
      COALESCE(NULLIF(TRIM(SEGMENT),''), SEG_ZMC), DIVISION) AS SEG_DIV,                   
  PO_TYPE,                                                                              
  MC_DESC,                                                                              
  IFF(UPPER(LEFT(NVL(VENDOR_DESIGN_NO,''),4)) IN ('V2KD','V2LD','V2MS'),'N','NN')
                                                          AS VEND_TYPE,                 
  UPPER(TO_CHAR(EX_FAC_DT_D,'MON'))                       AS MTH,                       
  STORE_CODE || MAJOR_CATEGORY                            AS COMB,                      

  DOC_DT_D                                                AS DOC_DT,                    
  EX_FAC_DT_D                                             AS EX_FACTORY_DEL_DT,         
  INT_DEL_DT                                              AS INT_DEL_DT,                
  GRC_DEL_DT_D                                            AS GRC_DEL_DT,                
  IFF(EX_FAC_DT_D IS NOT NULL AND EX_FAC_DT_D < CURRENT_DATE(),
      DATEDIFF('day', EX_FAC_DT_D, CURRENT_DATE()), 0)    AS DEL_OVR_AGING,             
  CUR_DELIVERY_DATE,                                                                    

  NVL(DELIVERY_COUNT, 0)                                  AS DELIVERY_COUNT,            
  DEL_EXTEND_1,  DEL_EXTEND_2,  DEL_EXTEND_3,  DEL_EXTEND_4,                            
  DEL_EXTEND_5,  DEL_EXTEND_6,  DEL_EXTEND_7,  DEL_EXTEND_8,
  DEL_EXTEND_9,  DEL_EXTEND_10, DEL_EXTEND_11, DEL_EXTEND_12,
  CAST(NULL AS VARCHAR)                                   AS CREATION_CHECK,            

  ARTICLE_NUMBER                                          AS GEN_ART,                   
  GEN_ART_DESC,                                                                         
  CAST(NULL AS VARCHAR)                                   AS TAGGED_OPTION_ART,         
  CAST(NULL AS VARCHAR)                                   AS WORKING,                   
  DATEDIFF('day', INT_DEL_DT, EX_FAC_DT_D)                AS PO_RAISED_DEL_AGEING,   -- 29-Dec-2026: the Excel's =AI-AJ (EX-FACTORY-DEL DT - INT. DEL DT); was DOC DT -> GRC-DEL-DT      
  PO_NUMBER || '-' || ARTICLE_NUMBER || '-' ||
      NVL(TO_VARCHAR(DATEDIFF('day', INT_DEL_DT, EX_FAC_DT_D)),'')
                                                          AS PO_ART_AGE_KEY,            
  PO_QTY,                                                                               
  PO_VAL,                                                                               
  PEND_PO_QTY,                                                                          
  PEND_PO_VALUE                                           AS PEND_PO_VAL,               
  CAST(NULL AS NUMBER)                                    AS MIN_GRC,                   
  PO_REL_STATUS,                                                                        
  DATEDIFF('day', GRC_DEL_DT_D, DOC_DT_D)                 AS PO_AGING,                  
  DATEDIFF('day', EX_FAC_DT_D, GRC_DEL_DT_D)              AS PO_VS_DEL_OVER_AGING,      
  PO_QTY - PEND_PO_QTY                                    AS DIFF_QTY,                  
  MAJOR_CATEGORY || NVL(CRNT_STAT,'')                     AS MAJCAT_STAT,               
  GRC_QTY,                                                                              
  NVL(NO_OF_EXTENSION, 0)                                 AS NO_OF_EXTENSION,           
  DATEDIFF('day', INT_DEL_DT,  CURRENT_DATE())            AS ORG_DEL_AGING,             
  DATEDIFF('day', EX_FAC_DT_D, CURRENT_DATE())            AS CRNT_DEL_AGING,            

  C_STAT_DATE,                                                                          
  CRNT_STAT,                                                                            
  ROUTING_BGT_TAT,                                                                      
  ASN_REMARKS,                                                                          
  CRNT_STAT_AGEING,                                                                     
  IFF(ROUTING_BGT_TAT IS NULL, NULL,
      GREATEST(NVL(CRNT_STAT_AGEING,0) - ROUTING_BGT_TAT, 0))
                                                          AS CRNT_STAT_OVER_AGING,      
  LR_NO, TRANSPORTER_NAME, VEHICLE_NUMBER, SAP_PACKING_LIST,                            
  '\\\\192.168.151.21\\03-picture-master\\' || ARTICLE_NUMBER || '.jpg'
                                                          AS ART_PIC,                   

  STAGE_REACHED,
  STG_PO_ACKNOWLEDGED_BUDGETED,       STG_PO_ACKNOWLEDGED,
    IFF(STAGE_REACHED >=  1,'DONE', NVL(STG_PO_ACKNOWLEDGED_STATUS,''))       AS STG_PO_ACKNOWLEDGED_STATUS,
  STG_YARDAGE_RECEIVED_BUDGETED,      STG_YARDAGE_RECEIVED,
    IFF(STAGE_REACHED >=  2,'DONE', NVL(STG_YARDAGE_RECEIVED_STATUS,''))      AS STG_YARDAGE_RECEIVED_STATUS,
  STG_PP_MAKING_BUDGETED,             STG_PP_MAKING,
    IFF(STAGE_REACHED >=  3,'DONE', NVL(STG_PP_MAKING_STATUS,''))             AS STG_PP_MAKING_STATUS,
  STG_PP_SEND_TO_V2_BUDGETED,         STG_PP_SEND_TO_V2,
    IFF(STAGE_REACHED >=  4,'DONE', NVL(STG_PP_SEND_TO_V2_STATUS,''))         AS STG_PP_SEND_TO_V2_STATUS,
  STG_PP_APPROVED_BUDGETED,           STG_PP_APPROVED,
    IFF(STAGE_REACHED >=  5,'DONE', NVL(STG_PP_APPROVED_STATUS,''))           AS STG_PP_APPROVED_STATUS,
  STG_PP_PACKED_BY_V2_BUDGETED,       STG_PP_PACKED_BY_V2,
    IFF(STAGE_REACHED >=  6,'DONE', NVL(STG_PP_PACKED_BY_V2_STATUS,''))       AS STG_PP_PACKED_BY_V2_STATUS,
  STG_PP_DISPATCH_BY_V2_BUDGETED,     STG_PP_DISPATCH_BY_V2,
    IFF(STAGE_REACHED >=  7,'DONE', NVL(STG_PP_DISPATCH_BY_V2_STATUS,''))     AS STG_PP_DISPATCH_BY_V2_STATUS,
  STG_PP_RECEIVED_BY_VENDOR_BUDGETED, STG_PP_RECEIVED_BY_VENDOR,
    IFF(STAGE_REACHED >=  8,'DONE', NVL(STG_PP_RECEIVED_BY_VENDOR_STATUS,'')) AS STG_PP_RECEIVED_BY_VENDOR_STATUS,
  STG_FABRIC_ORDERED_BUDGETED,        STG_FABRIC_ORDERED,
    IFF(STAGE_REACHED >=  9,'DONE', NVL(STG_FABRIC_ORDERED_STATUS,''))        AS STG_FABRIC_ORDERED_STATUS,
  STG_FABRIC_RECEIVED_BUDGETED,       STG_FABRIC_RECEIVED,
    IFF(STAGE_REACHED >= 10,'DONE', NVL(STG_FABRIC_RECEIVED_STATUS,''))       AS STG_FABRIC_RECEIVED_STATUS,
  STG_CUTTING_BUDGETED,               STG_CUTTING,
    IFF(STAGE_REACHED >= 11,'DONE', NVL(STG_CUTTING_STATUS,''))               AS STG_CUTTING_STATUS,
  STG_STITCHING_BUDGETED,             STG_STITCHING,
    IFF(STAGE_REACHED >= 12,'DONE', NVL(STG_STITCHING_STATUS,''))             AS STG_STITCHING_STATUS,
  STG_PRINTING_BUDGETED,              STG_PRINTING,
    IFF(STAGE_REACHED >= 13,'DONE', NVL(STG_PRINTING_STATUS,''))              AS STG_PRINTING_STATUS,
  STG_EMBROIDERY_BUDGETED,            STG_EMBROIDERY,
    IFF(STAGE_REACHED >= 14,'DONE', NVL(STG_EMBROIDERY_STATUS,''))            AS STG_EMBROIDERY_STATUS,
  STG_VALUE_ADDITION_BUDGETED,        STG_VALUE_ADDITION,
    IFF(STAGE_REACHED >= 15,'DONE', NVL(STG_VALUE_ADDITION_STATUS,''))        AS STG_VALUE_ADDITION_STATUS,
  STG_FINISHING_BUDGETED,             STG_FINISHING,
    IFF(STAGE_REACHED >= 16,'DONE', NVL(STG_FINISHING_STATUS,''))             AS STG_FINISHING_STATUS,
  STG_BARCODING_BUDGETED,             STG_BARCODING,
    IFF(STAGE_REACHED >= 17,'DONE', NVL(STG_BARCODING_STATUS,''))             AS STG_BARCODING_STATUS,
  STG_PO_HOLD_V2,
    IFF(STAGE_REACHED >= 18,'DONE', NVL(STG_PO_HOLD_V2_STATUS,''))            AS STG_PO_HOLD_V2_STATUS,
  STG_RFQC_BUDGETED,                  STG_RFQC,
    IFF(STAGE_REACHED >= 19,'DONE', NVL(STG_RFQC_STATUS,''))                  AS STG_RFQC_STATUS,
  STG_QC_DONE_BUDGETED,               STG_QC_DONE,
    IFF(STAGE_REACHED >= 20,'DONE', NVL(STG_QC_DONE_STATUS,''))               AS STG_QC_DONE_STATUS,
  STG_ASN_APPLIED_BUDGETED,           STG_ASN_APPLIED,
    IFF(STAGE_REACHED >= 21,'DONE', NVL(STG_ASN_APPLIED_STATUS,''))           AS STG_ASN_APPLIED_STATUS,
  STG_ASN_APPROVED_BUDGETED,          STG_ASN_APPROVED,
    IFF(STAGE_REACHED >= 22,'DONE', NVL(STG_ASN_APPROVED_STATUS,''))          AS STG_ASN_APPROVED_STATUS,
  STG_DISPATCH_BUDGETED,              STG_DISPATCH,
    IFF(STAGE_REACHED >= 23,'DONE', NVL(STG_DISPATCH_STATUS,''))              AS STG_DISPATCH_STATUS,
  STG_GRC,
    IFF(STAGE_REACHED >= 24,'DONE', NVL(STG_GRC_STATUS,''))                   AS STG_GRC_STATUS,
  STG_DC_GATE_ENTRY_BUDGETED,         STG_DC_GATE_ENTRY,
    IFF(STAGE_REACHED >= 25,'DONE', NVL(STG_DC_GATE_ENTRY_STATUS,''))         AS STG_DC_GATE_ENTRY_STATUS,
  STG_DC_VEHICLE_UNLOADING_BUDGETED,  STG_DC_VEHICLE_UNLOADING,
    IFF(STAGE_REACHED >= 26,'DONE', NVL(STG_DC_VEHICLE_UNLOADING_STATUS,''))  AS STG_DC_VEHICLE_UNLOADING_STATUS,
  STG_DC_INTERNAL_QC_BUDGETED,        STG_DC_INTERNAL_QC,
    IFF(STAGE_REACHED >= 27,'DONE', NVL(STG_DC_INTERNAL_QC_STATUS,''))        AS STG_DC_INTERNAL_QC_STATUS,
  STG_DC_SORTING_BUDGETED,            STG_DC_SORTING,
    IFF(STAGE_REACHED >= 28,'DONE', NVL(STG_DC_SORTING_STATUS,''))            AS STG_DC_SORTING_STATUS,
  STG_DC_BARCODING_BUDGETED,          STG_DC_BARCODING,
    IFF(STAGE_REACHED >= 29,'DONE', NVL(STG_DC_BARCODING_STATUS,''))          AS STG_DC_BARCODING_STATUS,
  STG_DC_STAGING_BUDGETED,            STG_DC_STAGING,
    IFF(STAGE_REACHED >= 30,'DONE', NVL(STG_DC_STAGING_STATUS,''))            AS STG_DC_STAGING_STATUS,
  STG_DC_GRC_DONE_BUDGETED,           STG_DC_GRC_DONE,
    IFF(STAGE_REACHED >= 31,'DONE', NVL(STG_DC_GRC_DONE_STATUS,''))           AS STG_DC_GRC_DONE_STATUS,
  STG_DC_PUT01_SCANNING_BUDGETED,     STG_DC_PUT01_SCANNING,
    IFF(STAGE_REACHED >= 32,'DONE', NVL(STG_DC_PUT01_SCANNING_STATUS,''))     AS STG_DC_PUT01_SCANNING_STATUS,
  STG_DC_TRANSFER_TO_MSA_BUDGETED,    STG_DC_TRANSFER_TO_MSA,
    IFF(STAGE_REACHED >= 33,'DONE', NVL(STG_DC_TRANSFER_TO_MSA_STATUS,''))    AS STG_DC_TRANSFER_TO_MSA_STATUS,
  STG_DC_GRT_BUDGETED,                STG_DC_GRT,
    IFF(STAGE_REACHED >= 34,'DONE', NVL(STG_DC_GRT_STATUS,''))                AS STG_DC_GRT_STATUS,
  STG_SBATING,
    IFF(STAGE_REACHED >= 35,'DONE', NVL(STG_SBATING_STATUS,''))               AS STG_SBATING_STATUS,
  STG_MRN,
    IFF(STAGE_REACHED >= 36,'DONE', NVL(STG_MRN_STATUS,''))                   AS STG_MRN_STATUS,
  STG_QUALITY_DONE,
    IFF(STAGE_REACHED >= 37,'DONE', NVL(STG_QUALITY_DONE_STATUS,''))          AS STG_QUALITY_DONE_STATUS,
  MAX_STAGE_DELAY, DELAYED_STAGE, RISK_SCORE,                                           

  CAST(NULL AS FLOAT)   AS CRTN_MTH_POS_OTB,   
  CAST(NULL AS FLOAT)   AS CRTN_MTH_NEG_OTB,   
  CAST(NULL AS FLOAT)   AS NEXT_MTH_POS_OTB,   
  CAST(NULL AS FLOAT)   AS NEXT_MTH_NEG_OTB,   
  (   IFF(NVL(MJ_OTB_M0, 0) < 0, 1, 0) +
    IFF(NVL(MV_OTB_M0, 0) < 0, 1, 0) +
    IFF(NVL(RS_OTB_M0, 0) < 0, 1, 0) +
    IFF(NVL(FT_OTB_M0, 0) < 0, 1, 0) +
    IFF(NVL(SZ_OTB_M0, 0) < 0, 1, 0)
  )                     AS GRID_OTB_NEG_COUNT_SEP_26,   
  (   IFF(NVL(MJ_OTB_M1, 0) < 0, 1, 0) +
    IFF(NVL(MV_OTB_M1, 0) < 0, 1, 0) +
    IFF(NVL(RS_OTB_M1, 0) < 0, 1, 0) +
    IFF(NVL(FT_OTB_M1, 0) < 0, 1, 0) +
    IFF(NVL(SZ_OTB_M1, 0) < 0, 1, 0)
  )                     AS GRID_OTB_NEG_COUNT_OCT_26,   
  (   IFF(NVL(MJ_OTB_M2, 0) < 0, 1, 0) +
    IFF(NVL(MV_OTB_M2, 0) < 0, 1, 0) +
    IFF(NVL(RS_OTB_M2, 0) < 0, 1, 0) +
    IFF(NVL(FT_OTB_M2, 0) < 0, 1, 0) +
    IFF(NVL(SZ_OTB_M2, 0) < 0, 1, 0)
  )                     AS GRID_OTB_NEG_COUNT_NOV_26,   
  (   IFF(NVL(MJ_OTB_M3, 0) < 0, 1, 0) +
    IFF(NVL(MV_OTB_M3, 0) < 0, 1, 0) +
    IFF(NVL(RS_OTB_M3, 0) < 0, 1, 0) +
    IFF(NVL(FT_OTB_M3, 0) < 0, 1, 0) +
    IFF(NVL(SZ_OTB_M3, 0) < 0, 1, 0)
  )                     AS GRID_OTB_NEG_COUNT_DEC_26,   
  (   IFF(NVL(MJ_OTB_M4, 0) < 0, 1, 0) +
    IFF(NVL(MV_OTB_M4, 0) < 0, 1, 0) +
    IFF(NVL(RS_OTB_M4, 0) < 0, 1, 0) +
    IFF(NVL(FT_OTB_M4, 0) < 0, 1, 0) +
    IFF(NVL(SZ_OTB_M4, 0) < 0, 1, 0)
  )                     AS GRID_OTB_NEG_COUNT_JAN_27,   
  (   IFF(NVL(MJ_OTB_M5, 0) < 0, 1, 0) +
    IFF(NVL(MV_OTB_M5, 0) < 0, 1, 0) +
    IFF(NVL(RS_OTB_M5, 0) < 0, 1, 0) +
    IFF(NVL(FT_OTB_M5, 0) < 0, 1, 0) +
    IFF(NVL(SZ_OTB_M5, 0) < 0, 1, 0)
  )                     AS GRID_OTB_NEG_COUNT_FEB_27,   
  NVL(MJ_OTB_M0, 0)      AS MAJ_CAT_OTB_SEP_26,
  NVL(MJ_OTB_M1, 0)      AS MAJ_CAT_OTB_OCT_26,
  NVL(MJ_OTB_M2, 0)      AS MAJ_CAT_OTB_NOV_26,
  NVL(MJ_OTB_M3, 0)      AS MAJ_CAT_OTB_DEC_26,
  NVL(MJ_OTB_M4, 0)      AS MAJ_CAT_OTB_JAN_27,
  NVL(MJ_OTB_M5, 0)      AS MAJ_CAT_OTB_FEB_27,
  NVL(MV_OTB_M0, 0)      AS MVGR_01_OTB_SEP_26,
  NVL(MV_OTB_M1, 0)      AS MVGR_01_OTB_OCT_26,
  NVL(MV_OTB_M2, 0)      AS MVGR_01_OTB_NOV_26,
  NVL(MV_OTB_M3, 0)      AS MVGR_01_OTB_DEC_26,
  NVL(MV_OTB_M4, 0)      AS MVGR_01_OTB_JAN_27,
  NVL(MV_OTB_M5, 0)      AS MVGR_01_OTB_FEB_27,
  NVL(RS_OTB_M0, 0)      AS RNG_SEG_OTB_SEP_26,
  NVL(RS_OTB_M1, 0)      AS RNG_SEG_OTB_OCT_26,
  NVL(RS_OTB_M2, 0)      AS RNG_SEG_OTB_NOV_26,
  NVL(RS_OTB_M3, 0)      AS RNG_SEG_OTB_DEC_26,
  NVL(RS_OTB_M4, 0)      AS RNG_SEG_OTB_JAN_27,
  NVL(RS_OTB_M5, 0)      AS RNG_SEG_OTB_FEB_27,
  NVL(FT_OTB_M0, 0)      AS FIT_OTB_SEP_26,
  NVL(FT_OTB_M1, 0)      AS FIT_OTB_OCT_26,
  NVL(FT_OTB_M2, 0)      AS FIT_OTB_NOV_26,
  NVL(FT_OTB_M3, 0)      AS FIT_OTB_DEC_26,
  NVL(FT_OTB_M4, 0)      AS FIT_OTB_JAN_27,
  NVL(FT_OTB_M5, 0)      AS FIT_OTB_FEB_27,
  NVL(SZ_OTB_M0, 0)      AS SZ_OTB_SEP_26,
  NVL(SZ_OTB_M1, 0)      AS SZ_OTB_OCT_26,
  NVL(SZ_OTB_M2, 0)      AS SZ_OTB_NOV_26,
  NVL(SZ_OTB_M3, 0)      AS SZ_OTB_DEC_26,
  NVL(SZ_OTB_M4, 0)      AS SZ_OTB_JAN_27,
  NVL(SZ_OTB_M5, 0)      AS SZ_OTB_FEB_27,

  ZPO_ROUTING, ZPO_PROCESS, ZONE_ID, PORTAL_CONTROLLED, IS_STALE, LOADED_AT
FROM base;
