"""PO-PENDING REPORT · RAG analysis: the business dashboard over the PO-PENDING REPORT in B&M (the DAILY-PO-PND-REPORT Excel,
sheet 01-SITE-VEND-ART-SER & NT, rebuilt as GOLD.PO_PND_REPORT and shown line by line by dataset po_pnd_report).

The report lists every open PO line; this dashboard answers which open POs are at risk, why, who owns them and where in the
pipeline they are stuck. The due date is the ex-factory date (always filled; SAP's GRC delivery date is blank on ~70% of
lines). Days past stage TAT come from the T&A report (GOLD.TNA_GRC_PEND_RPT, matched on PO + generic article, ~95% of lines).
Every line gets one RAG and the first reason that applies (checked in this order):

  Red    R1 ex-factory date passed and not yet shipped (before in-transit)
         R2 ex-factory within 7 days but still in pre-production or production
         R3 ASN rejected
         R4 more than 15 days past the current stage's TAT
  Amber  A1 ex-factory date passed, already in transit or at the DC (awaiting GRC)
         A2 ex-factory within 7 days, packed / QC / ASN stage but not dispatched
         A3 ex-factory within 30 days and production not started
         A4 4-15 days past the current stage's TAT
  Green  everything else

Each line also carries a suggested action (from its reason, phase and T&A status: _ACTION), who acts on it, and a priority:
P1 act today = Red and (15+ days past ex-factory, Rs 10 lakh+ pending, or ASN rejected); P2 = other Red; P3 = Amber; P4 = Green.
Drill-through is the engine's cross-filter: clicking a bar / column / donut filters every other visual on its page, so the
"Suggested actions" page puts the PO detail table under the action chart.

Duplicate PO (the user's rule, 22-Oct-26): the same vendor design number (VND_DZN_NO) and the same colour (CLR) in the same PO
month (DOC_DT) for the same plant (STORE_CODE), ordered again on a LATER day. POs raised together on one day are one order split
into several POs (94% of same-key POs were, e.g. one PO per ex-factory date), so they are not duplicates; the first day's POs are
kept and every later-day PO is the cancel candidate. Graded: 1 duplicate PO with the same ex-factory date, 2 duplicate
PO with another ex-factory date (can be a staggered delivery), 3 same design, month and plant but another colour (not a duplicate
PO, shown for review), 4 unique, 9 no design number (blank / 0 / NA / EA) or no colour. The vendor is part of the key because
short numbers like 101 are reused by up to 15 vendors; a blank colour cannot be matched, so it never makes a duplicate PO.

-> PULSE.V_BI_PO_PND_RAG (latest day only, like its source). snowflake_sql() prints the view. seed() files the dashboard link
in the Sourcing (B&M) tree beside the PO-PENDING REPORT. The first release (22-Oct-26) read the T&A GRC-pending report instead;
its link code is reused, so the link already in the tree now opens this dashboard."""
import json
import uuid

from .bi_catalog import D, M, V

PULSE = "V2RETAIL.PULSE"
TREE = "dept:SOURCING"
EXCEL_REPORT = "88e10faf-cda2-4068-b025-615162a508a1"   # the PO-PENDING REPORT (dataset po_pnd_report): file the link beside it
LINK_CODE = "dash-tna-po-pend-rag"
OLD_REPORT_ID, OLD_DATASET = "db15e4e8-543e-5e6d-bee5-7821261d8dbf", "tna_po_pend_rag"   # first release, removed by seed()
CATEGORY = "Sourcing reports"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "MERCH", "SOURCING", "FINANCE"]
VIEW = "V_BI_PO_PND_RAG"
_T, _R, _A, _DUP, _O, _V, _P, _PO = "Time", "Risk", "Action", "Duplicate check", "Owner", "Vendor", "Merchandise", "PO"

_PHASE = """case when r.CRNT_STAT in ('PO CREATED', 'PO ACKNOWLEDGED', 'PP MAKING', 'PP SEND TO V2', 'PP APPROVAL', 'PP REJECTED',
                              'PP DISPATCH BY V2', 'FABRIC ORDERED', 'FABRIC RECEIVED') then '1 · Pre-production'
            when r.CRNT_STAT in ('CUTTING', 'STITCHING', 'PRINTING', 'EMBROIDERY', 'VALUE ADDITION', 'FINISHING', 'IN PRODUCTION')
                 then '2 · Production'
            when r.CRNT_STAT in ('BARCODING', 'PACKING DONE', 'PACKED THROUGH HU', 'RFQC', 'QC DONE', 'READY FOR DISPATCH')
                 then '3 · Packing & QC'
            when r.CRNT_STAT in ('ASN APPLIED', 'ASN APPROVED', 'ASN REJECTED', 'ASN ON HOLD') then '4 · ASN'
            when r.CRNT_STAT in ('IN TRANSIT', 'IN SEA', 'IN INDIA PORT') then '5 · In transit'
            when r.CRNT_STAT in ('GATE ENTRY', 'STAGING DC') then '6 · At DC'
            else '9 · No T&A status' end"""
_REASON = """case when EXF_DAYS > 0 and PHASE < '5' then 'R1 · Ex-factory date passed, not shipped'
            when EXF_DAYS > -8 and PHASE in ('1 · Pre-production', '2 · Production') then 'R2 · Ex-factory in 7 days, still in production'
            when CRNT_STAT = 'ASN REJECTED' then 'R3 · ASN rejected'
            when OVER_TAT > 15 then 'R4 · Stuck over 15 days past stage TAT'
            when EXF_DAYS > 0 then 'A1 · Ex-factory passed, in transit / at DC'
            when EXF_DAYS > -8 and PHASE in ('3 · Packing & QC', '4 · ASN') then 'A2 · Ex-factory in 7 days, not dispatched'
            when EXF_DAYS > -31 and PHASE = '1 · Pre-production' then 'A3 · Ex-factory in 30 days, production not started'
            when OVER_TAT > 3 then 'A4 · 4-15 days past stage TAT'
            else 'G · On track' end"""
# The suggested next step for a line, from its RAG reason, pipeline phase and T&A status (first match wins), and who acts on it.
_ACTION = """case
            when RAG_REASON like 'R1%' and PHASE = '1 · Pre-production' and EXF_DAYS > 30
                 then '01 · Short-close or cancel: no production 30+ days after ex-factory'
            when RAG_REASON like 'R1%' and PHASE = '1 · Pre-production' then '02 · Confirm with vendor: re-plan or cancel (production not started)'
            when RAG_REASON like 'R1%' and PHASE = '2 · Production' then '03 · Get revised dispatch date from vendor; escalate if 15+ days late'
            when RAG_REASON like 'R1%' then '04 · Push dispatch today: clear QC / apply ASN'
            when RAG_REASON like 'R2%' then '05 · Take revised ex-factory date now; check part dispatch'
            when RAG_REASON like 'R3%' then '06 · Fix ASN rejection with vendor and re-apply'
            when RAG_REASON like 'R4%' and CRNT_STAT in ('PO CREATED', 'PO ACKNOWLEDGED') then '07 · Chase vendor to acknowledge and start the PO'
            when RAG_REASON like 'R4%' and CRNT_STAT in ('FABRIC ORDERED', 'FABRIC RECEIVED') then '08 · Expedite fabric with the fabric supplier'
            when RAG_REASON like 'R4%' and CRNT_STAT in ('RFQC', 'QC DONE') then '09 · Schedule / release QC inspection'
            when RAG_REASON like 'R4%' and PHASE = '5 · In transit' then '10 · Track shipment and clearing'
            when RAG_REASON like 'R4%' and PHASE = '6 · At DC' then '11 · DC to complete GRC'
            when RAG_REASON like 'R4%' then '12 · Move the stuck stage: vendor follow-up / update T&A'
            when RAG_REASON like 'A1%' and PHASE = '6 · At DC' then '11 · DC to complete GRC'
            when RAG_REASON like 'A1%' then '10 · Track shipment and clearing'
            when RAG_REASON like 'A2%' then '13 · Book dispatch / get ASN approved before ex-factory'
            when RAG_REASON like 'A3%' then '14 · Confirm fabric and cutting start date with vendor'
            when RAG_REASON like 'A4%' then '15 · Follow up to move the stage within TAT'
            else '99 · No action: monitor' end"""
_ACTION_OWNER = """case left(ACTION, 2)
            when '01' then 'B&M buyer' when '02' then 'B&M buyer' when '06' then 'Vendor + T&A owner' when '09' then 'QC team'
            when '10' then 'Logistics' when '11' then 'DC operations' when '99' then '-' else 'T&A owner' end"""


_RAG_RULE = """case left(RAG_REASON, 2)
            when 'R1' then 'RED if the ex-factory date has passed and the goods are not shipped yet (T&A status before In Transit).'
            when 'R2' then 'RED if the ex-factory date is within the next 7 days but the line is still in pre-production or production.'
            when 'R3' then 'RED if the ASN was rejected.'
            when 'R4' then 'RED if the line has sat in its current T&A stage more than 15 days beyond that stage''s TAT.'
            when 'A1' then 'AMBER if the ex-factory date has passed but the goods are already in transit or at the DC (awaiting GRC).'
            when 'A2' then 'AMBER if the ex-factory date is within 7 days and the line is packed / in QC / at ASN but not dispatched.'
            when 'A3' then 'AMBER if the ex-factory date is within 30 days and production has not started.'
            when 'A4' then 'AMBER if the line is 4-15 days beyond its current stage''s TAT.'
            else 'GREEN when none of the Red or Amber rules apply: on track.' end"""
_PRIORITY_RULE = """case left(PRIORITY, 2)
            when 'P1' then 'Red AND (15+ days past ex-factory, or Rs 10 lakh+ pending on the line, or ASN rejected): act today.'
            when 'P2' then 'Any other Red line: act this week.'
            when 'P3' then 'Amber: watch, act before it turns Red.'
            else 'Green: no action, monitor.' end"""
_DUP_RULE = """case left(DUP_FLAG, 1)
            when '1' then 'DUPLICATE PO: the same vendor + design no + colour + plant + PO month was ordered again on a later day. POs raised on the first day are the original order (keep); every PO raised on a later day is an extra PO to cancel.'
            when '2' then 'Not a duplicate: no re-order. Either no other PO has the same vendor + design no + colour + plant + PO month, or all such POs were raised together on the same day (one order split into several POs, e.g. by delivery date).'
            else 'Cannot be checked: no usable design number (blank, 0, NA or EA) or no colour.' end"""


def _blank(col, alias=None):
    return "coalesce(nullif(trim(r.%s), ''), 'Blank') %s" % (col, alias or col)


SQL = """with t as (
  select PO_NUMBER, GEN_ART, max(CRNT_STAT_OVER_AGING) OVER_TAT, max(CRNT_STAT_AGEING) IN_STATUS
  from V2RETAIL.GOLD.TNA_GRC_PEND_RPT group by 1, 2
), b as (
  select r.AS_OF, r.LAST_REFRESHED, r.PO_NUMBER, to_varchar(r.PO_NUMBER) PO, """ + _blank("STORE_CODE", "SITE") + """,
         """ + _blank("PO_STATS") + """, """ + _blank("ADHOC_PLAN_PO", "PLAN_ADHOC") + """, """ + _blank("PUJA_MAJ_STA", "PUJA") + """,
         """ + _blank("PGR") + """, r.VEND_CD, r.VEND_NM, """ + _blank("M_VND_NM") + """, """ + _blank("VND_CITY") + """,
         """ + _blank("VND_STAT") + """, """ + _blank("VND_TYPE_NEW", "VND_TYPE") + """, """ + _blank("ZONE") + """, """ + _blank("TA_NM") + """,
         """ + _blank("SEG") + """, """ + _blank("DIV", "DIVISION") + """, """ + _blank("SUB_DIV") + """, """ + _blank("MAJ_CAT") + """, """ + _blank("SSN") + """,
         """ + _blank("FABRIC_MAIN_MVGR_01", "FABRIC") + """, """ + _blank("MACRO_MVGR") + """, """ + _blank("M_FIT", "FIT") + """,
         """ + _blank("RNG_SEG") + """, r.GEN_ART, r.GEN_ART_DESC, r.VAR_ART, """ + _blank("CLR", "COLOUR") + """,
         upper(trim(r.VND_DZN_NO)) DESIGN_RAW, to_char(r.DOC_DT, 'YYYY-MM') PO_MONTH, r.DOC_DT, r.EX_FAC_DT, r.EX_FAC_MONTH, r.WEEK_NO,
         coalesce(nullif(trim(r.CRNT_STAT), ''), 'NO T&A STATUS') CRNT_STAT, """ + _PHASE + """ PHASE,
         datediff(day, r.EX_FAC_DT, r.AS_OF) EXF_DAYS, datediff(day, r.DOC_DT, r.AS_OF) PO_AGE_DAYS, r.AGEING_DAYS LEAD_DAYS,
         t.OVER_TAT, t.IN_STATUS, pl.SENT_PLANT ORIGINAL_PLANT, pl.MOVED PLANT_MOVED, pl.MOVED_ON PLANT_MOVED_ON, pl.MOVED_BY PLANT_MOVED_BY, r.MARKDOWN_PCT, r.PO_QTY, r.PO_VAL, r.GRC_QTY, r.PEND_QTY, r.PEND_VAL
  from V2RETAIL.GOLD.PO_PND_REPORT r left join t on t.PO_NUMBER = r.PO_NUMBER and t.GEN_ART = r.GEN_ART
       left join (select * from V2RETAIL.BRONZE.SRM_PO_CHILD_SAP_PLANT  -- daily snapshots: the latest one only
                  qualify SNAPSHOT_DATE = max(SNAPSHOT_DATE) over ()) pl on pl.SAP_PO_NUMBER = to_varchar(r.PO_NUMBER)
), d as (select b.*, iff(DESIGN_RAW is null or DESIGN_RAW in ('', '0', 'NA', 'N/A', 'EA', '-', '.'), null, DESIGN_RAW) DESIGN_NO from b
), e as (
  select d.*, count(distinct PO_NUMBER) over (partition by VEND_CD, DESIGN_NO, PO_MONTH, SITE) DZ_POS,
         count(distinct PO_NUMBER) over (partition by VEND_CD, DESIGN_NO, PO_MONTH, SITE, COLOUR) DZ_CLR_POS,
         min(DOC_DT) over (partition by VEND_CD, DESIGN_NO, PO_MONTH, SITE, COLOUR) DZ_FIRST_DOC,
         max(DOC_DT) over (partition by VEND_CD, DESIGN_NO, PO_MONTH, SITE, COLOUR) DZ_LAST_DOC
  from d
), g as (select e.*, """ + _REASON + """ RAG_REASON from e),
a as (select g.*, """ + _ACTION + """ ACTION from g)
select a.*, """ + _ACTION_OWNER + """ ACTION_OWNER,
       case when left(RAG_REASON, 1) = 'R' and (EXF_DAYS > 15 or PEND_VAL >= 1000000 or RAG_REASON like 'R3%') then 'P1 · Act today'
            when left(RAG_REASON, 1) = 'R' then 'P2 · This week' when left(RAG_REASON, 1) = 'A' then 'P3 · Watch' else 'P4 · On track' end PRIORITY,
       case left(RAG_REASON, 1) when 'R' then '1 · Red' when 'A' then '2 · Amber' else '3 · Green' end RAG,
       case when EXF_DAYS > 30 then '1 · Passed 30+ days ago' when EXF_DAYS > 7 then '2 · Passed 8-30 days ago'
            when EXF_DAYS > 0 then '3 · Passed 1-7 days ago' when EXF_DAYS > -8 then '4 · Due in 7 days'
            when EXF_DAYS > -31 then '5 · Due in 8-30 days' else '6 · Due later' end EXF_WINDOW,
       case when OVER_TAT is null then '9 · No T&A match' when OVER_TAT <= 0 then '0 · Within TAT' when OVER_TAT <= 3 then '1 · 1-3 days'
            when OVER_TAT <= 7 then '2 · 4-7 days' when OVER_TAT <= 15 then '3 · 8-15 days' else '4 · Over 15 days' end TAT_BAND,
       case when PO_AGE_DAYS <= 30 then '1 · 0-30 days' when PO_AGE_DAYS <= 60 then '2 · 31-60 days' when PO_AGE_DAYS <= 90 then '3 · 61-90 days'
            when PO_AGE_DAYS <= 180 then '4 · 91-180 days' else '5 · Over 180 days' end PO_AGE_BAND,
       iff(EXF_DAYS > 0, EXF_DAYS, null) DAYS_PAST_EXF, iff(OVER_TAT > 0, OVER_TAT, null) DAYS_PAST_TAT,
       iff(left(RAG_REASON, 1) = 'R', PEND_VAL, 0) RED_V, iff(left(RAG_REASON, 1) = 'A', PEND_VAL, 0) AMBER_V,
       iff(left(RAG_REASON, 1) = 'G', PEND_VAL, 0) GREEN_V, iff(left(RAG_REASON, 1) = 'R', PEND_QTY, 0) RED_Q,
       iff(left(RAG_REASON, 1) = 'R', 1, 0) RED_F, iff(left(RAG_REASON, 1) = 'A', 1, 0) AMBER_F, iff(left(RAG_REASON, 1) = 'G', 1, 0) GREEN_F,
       iff(left(RAG_REASON, 1) = 'R', PO_NUMBER, null) RED_PO,
       iff(EXF_DAYS > 0, PEND_VAL, 0) EXF_PASSED_V, iff(EXF_DAYS > 0, PEND_QTY, 0) EXF_PASSED_Q,
       iff(OVER_TAT > 0, 1, 0) PAST_TAT_F, iff(left(RAG_REASON, 1) in ('R', 'A'), PO_NUMBER, null) ACTION_PO,
       iff(left(RAG_REASON, 1) = 'R' and (EXF_DAYS > 15 or PEND_VAL >= 1000000 or RAG_REASON like 'R3%'), PO_NUMBER, null) P1_PO,
       iff(left(RAG_REASON, 1) = 'R' and (EXF_DAYS > 15 or PEND_VAL >= 1000000 or RAG_REASON like 'R3%'), PEND_VAL, 0) P1_V,
       iff(ACTION like '01%', PEND_VAL, 0) SHORT_CLOSE_V,
       case when DESIGN_NO is null or COLOUR = 'Blank' then '9 · Cannot check (no design no / colour)'
            when DZ_LAST_DOC > DZ_FIRST_DOC then '1 · Duplicate PO' else '2 · Not a duplicate' end DUP_FLAG, coalesce(DESIGN_NO, '(none)') DESIGN,
       case when not (DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC) then '3 · Not a duplicate' when DOC_DT = DZ_FIRST_DOC then '2 · Original order, first day (keep)' else '1 · Re-ordered later (cancel candidate)' end DUP_ROLE,
       iff(DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC, VEND_CD || '|' || DESIGN_NO || '|' || COLOUR || '|' || SITE || '|' || PO_MONTH, null) DUP_KEY,
       iff(DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC and DOC_DT > DZ_FIRST_DOC, PO_NUMBER, null) EXTRA_PO, iff(DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC and DOC_DT > DZ_FIRST_DOC, PEND_VAL, 0) EXTRA_V,
       iff(DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC, 'Duplicate PO', 'Not a duplicate PO') DUP_PO_FLAG,
       case when ORIGINAL_PLANT is null then '9 · Not tracked (not an SRM PO)'
            when PLANT_MOVED or ORIGINAL_PLANT <> SITE then '1 · Plant changed'
            else '2 · Plant not changed' end PLANT_CHANGE,
       iff(ORIGINAL_PLANT is not null and (PLANT_MOVED or ORIGINAL_PLANT <> SITE), ORIGINAL_PLANT || ' to ' || SITE, '-') PLANT_MOVE,
       coalesce(ORIGINAL_PLANT, '-') ORIGINAL_PLANT_D, coalesce(to_char(PLANT_MOVED_ON, 'YYYY-MM-DD'), '-') PLANT_MOVED_ON_D,
       coalesce(PLANT_MOVED_BY, '-') PLANT_MOVED_BY_D,
       iff(ORIGINAL_PLANT is not null and (PLANT_MOVED or ORIGINAL_PLANT <> SITE), PO_NUMBER, null) PLANT_CHANGED_PO,
       iff(ORIGINAL_PLANT is not null and (PLANT_MOVED or ORIGINAL_PLANT <> SITE), PEND_VAL, 0) PLANT_CHANGED_V,
       iff(DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC, PO_NUMBER, null) DUP_PO,
       iff(DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC, PEND_VAL, 0) DUP_V,
       iff(DESIGN_NO is not null and COLOUR <> 'Blank' and DZ_LAST_DOC > DZ_FIRST_DOC, DZ_CLR_POS, null) DZ_POS_N, 1 LINE_F
from a"""
# The plain-words rule behind each line's RAG, priority and duplicate grade, shown in the legend tables on each tab.
SQL = """select f.*, decode(left(RAG_REASON, 2), 'R1', 'Step 1', 'R2', 'Step 2', 'R3', 'Step 3', 'R4', 'Step 4', 'A1', 'Step 5',
       'A2', 'Step 6', 'A3', 'Step 7', 'A4', 'Step 8', 'Step 9') RAG_STEP, %s RAG_RULE, %s PRIORITY_RULE, %s DUP_RULE
from (
%s
) f""" % (_RAG_RULE, _PRIORITY_RULE, _DUP_RULE, SQL)

DIMS = [
    D("as_of", "As of", "AS_OF", "date", _T), D("exf_month", "Ex-factory month", "EX_FAC_MONTH", group=_T),
    D("exf_week", "Ex-factory week", "WEEK_NO", group=_T), D("exf_window", "Ex-factory window", "EXF_WINDOW", group=_T),
    D("po_age_band", "PO age", "PO_AGE_BAND", group=_T),
    D("rag", "RAG", "RAG", group=_R), D("rag_reason", "RAG reason", "RAG_REASON", group=_R),
    D("phase", "Pipeline phase", "PHASE", group=_R), D("status", "T&A status", "CRNT_STAT", group=_R),
    D("tat_band", "Days past stage TAT", "TAT_BAND", group=_R),
    D("action", "Suggested action", "ACTION", group=_A), D("action_owner", "Who acts", "ACTION_OWNER", group=_A),
    D("priority", "Priority", "PRIORITY", group=_A),
    D("rag_step", "Rule order", "RAG_STEP", group=_R), D("rag_rule", "RAG rule (how it is decided)", "RAG_RULE", group=_R), D("priority_rule", "Priority rule", "PRIORITY_RULE", group=_A),
    D("dup_rule", "Duplicate rule", "DUP_RULE", group=_DUP),
    D("dup_flag", "Duplicate check", "DUP_FLAG", group=_DUP), D("dup_po_flag", "Duplicate PO?", "DUP_PO_FLAG", group=_DUP), D("dup_role", "Keep or cancel", "DUP_ROLE", group=_DUP), D("design", "Vendor design no", "DESIGN", group=_DUP),
    D("po_month", "PO month", "PO_MONTH", group=_DUP), D("colour", "Colour", "COLOUR", group=_DUP),
    D("zone", "Zone", "ZONE", group=_O), D("ta_owner", "T&A owner", "TA_NM", group=_O), D("pgr", "Purchase group", "PGR", group=_O),
    D("vendor", "Vendor", "VEND_NM", group=_V), D("vendor_code", "Vendor code", "VEND_CD", group=_V),
    D("merge_vendor", "Merge vendor", "M_VND_NM", group=_V), D("city", "Vendor city", "VND_CITY", group=_V),
    D("vendor_state", "Vendor state", "VND_STAT", group=_V), D("vendor_type", "Vendor type", "VND_TYPE", group=_V),
    D("segment", "Segment", "SEG", group=_P), D("division", "Division", "DIVISION", group=_P),
    D("sub_division", "Sub-division", "SUB_DIV", group=_P), D("major_category", "Major category", "MAJ_CAT", group=_P),
    D("season", "Season", "SSN", group=_P), D("fabric", "Fabric (MVGR-01)", "FABRIC", group=_P),
    D("macro_mvgr", "Macro MVGR", "MACRO_MVGR", group=_P), D("fit", "Fit", "FIT", group=_P),
    D("range_segment", "Range segment", "RNG_SEG", group=_P),
    D("article", "Generic article", "GEN_ART", group=_P), D("article_desc", "Article description", "GEN_ART_DESC", group=_P),
    D("variant", "Variant article", "VAR_ART", group=_P),
    D("plant_change", "Plant changed?", "PLANT_CHANGE", group=_PO), D("plant_move", "Plant move (original to current)", "PLANT_MOVE", group=_PO),
    D("original_plant", "Original plant (sent by SRM)", "ORIGINAL_PLANT_D", group=_PO),
    D("plant_moved_on", "Plant changed on", "PLANT_MOVED_ON_D", group=_PO), D("plant_moved_by", "Plant changed by", "PLANT_MOVED_BY_D", group=_PO),
    D("po", "PO number", "PO", group=_PO), D("site", "Site", "SITE", group=_PO), D("po_release", "PO release", "PO_STATS", group=_PO),
    D("plan_adhoc", "Plan / ad-hoc PO", "PLAN_ADHOC", group=_PO), D("puja", "Puja major category", "PUJA", group=_PO),
    D("exf_date", "Ex-factory date", "EX_FAC_DT", "date", _PO), D("po_date", "PO date", "DOC_DT", "date", _PO),
]
MEASURES = [
    M("pos", "Open POs", "PO_NUMBER", agg="count_distinct"), M("lines", "PO lines", "LINE_F"),
    M("vendors", "Vendors", "VEND_CD", agg="count_distinct"), M("articles", "Generic articles", "GEN_ART", agg="count_distinct"),
    M("po_qty", "PO qty", "PO_QTY"), M("po_val", "PO value", "PO_VAL", fmt="inr"), M("grc_qty", "Received (GRC) qty", "GRC_QTY"),
    M("pend_qty", "Pending qty", "PEND_QTY"), M("pend_val", "Pending value", "PEND_VAL", fmt="inr"),
    M("red_val", "Red pending value", "RED_V", fmt="inr"), M("amber_val", "Amber pending value", "AMBER_V", fmt="inr"),
    M("green_val", "Green pending value", "GREEN_V", fmt="inr"), M("red_qty", "Red pending qty", "RED_Q"),
    M("red_lines", "Red lines", "RED_F"), M("amber_lines", "Amber lines", "AMBER_F"), M("green_lines", "Green lines", "GREEN_F"),
    M("red_pos", "Red POs", "RED_PO", agg="count_distinct"),
    M("red_share", "Red share of pending value", agg="ratio", num="red_val", den="pend_val", fmt="pct"),
    M("amber_share", "Amber share of pending value", agg="ratio", num="amber_val", den="pend_val", fmt="pct"),
    M("on_track", "On-track share (green)", agg="ratio", num="green_val", den="pend_val", fmt="pct"),
    M("exf_passed_val", "Pending value past ex-factory", "EXF_PASSED_V", fmt="inr"),
    M("exf_passed_qty", "Pending qty past ex-factory", "EXF_PASSED_Q"),
    M("exf_passed_share", "Share of pending value past ex-factory", agg="ratio", num="exf_passed_val", den="pend_val", fmt="pct"),
    M("avg_past_exf", "Avg days past ex-factory", "DAYS_PAST_EXF", agg="avg"),
    M("max_past_exf", "Max days past ex-factory", "DAYS_PAST_EXF", agg="max"),
    M("received", "Received share (qty)", agg="ratio", num="grc_qty", den="po_qty", fmt="pct"),
    M("action_pos", "POs needing action", "ACTION_PO", agg="count_distinct"), M("p1_pos", "P1 POs (act today)", "P1_PO", agg="count_distinct"),
    M("p1_val", "P1 pending value", "P1_V", fmt="inr"), M("short_close_val", "Short-close candidates (value)", "SHORT_CLOSE_V", fmt="inr"),
    M("dup_pos", "Duplicate POs", "DUP_PO", agg="count_distinct"), M("dup_val", "Pending value on duplicate POs", "DUP_V", fmt="inr"),
    M("dup_groups", "Duplicate groups", "DUP_KEY", agg="count_distinct"),
    M("plant_changed_pos", "POs with plant changed", "PLANT_CHANGED_PO", agg="count_distinct"),
    M("plant_changed_val", "Pending value on plant-changed POs", "PLANT_CHANGED_V", fmt="inr"),
    M("extra_pos", "Re-ordered POs (cancel candidates)", "EXTRA_PO", agg="count_distinct"),
    M("extra_val", "Pending value on re-ordered POs", "EXTRA_V", fmt="inr"),
    M("designs", "Designs", "DESIGN", agg="count_distinct"), M("group_pos", "POs with this design + colour / month / plant", "DZ_POS_N", agg="max"),
    M("past_tat", "Lines past stage TAT", "PAST_TAT_F"), M("avg_past_tat", "Avg days past stage TAT", "DAYS_PAST_TAT", agg="avg"),
    M("days_in_status", "Avg days in current status", "IN_STATUS", agg="avg"),
    M("avg_lead", "Avg lead time (PO to ex-factory, days)", "LEAD_DAYS", agg="avg"),
    M("avg_po_age", "Avg PO age (days)", "PO_AGE_DAYS", agg="avg"), M("markdown", "Avg markdown", "MARKDOWN_PCT", agg="avg", fmt="pct"),
]


def _k(id_, title, m, x, y, w=3):
    return V(id_, "kpi", title, x, y, w, 2, measures=[m])


def _tbl(id_, title, x, y, w, h, dims, measures, by, dir_="desc", limit=1000):
    return V(id_, "table", title, x, y, w, h, dims=dims, measures=measures, sort={"by": by, "dir": dir_}, limit=limit)


def _ch(id_, type_, title, x, y, w, h, dim, measure, dir_="desc", limit=15, by=None):
    return V(id_, type_, title, x, y, w, h, dims=[dim], measures=[measure], sort={"by": by or measure, "dir": dir_}, limit=limit)


def _mx(id_, title, x, y, w, h, rows, cols, measure, limit=1000):
    return V(id_, "matrix", title, x, y, w, h, dims=[rows, cols], measures=[measure], sort={"by": rows, "dir": "asc"}, limit=limit)


_RAG3 = ["red_lines", "amber_lines", "green_lines"]
_SCORE = ["pos", "pend_val", "red_val", "red_share", "amber_val", "on_track", "exf_passed_val", "avg_past_exf", "past_tat", "avg_past_tat"]
_F_MERCH = [{"dim": "division"}, {"dim": "sub_division"}, {"dim": "major_category"}]
_F_OWNER = [{"dim": "zone"}, {"dim": "ta_owner"}]
_F_PO = [{"dim": "site"}, {"dim": "plan_adhoc"}, {"dim": "season"}]

PAGES = [
    {"id": "p1", "name": "Summary", "slicers": [{"dim": "division"}] + _F_OWNER + _F_PO + [{"dim": "puja"}, {"dim": "rag"}],
     "visuals": [
         _k("k1", "Open POs", "pos", 0, 0), _k("k2", "Pending value", "pend_val", 3, 0),
         _k("k3", "Red pending value", "red_val", 6, 0), _k("k4", "On-track share (green)", "on_track", 9, 0),
         _k("k5", "Pending value past ex-factory", "exf_passed_val", 0, 2), _k("k6", "Red POs", "red_pos", 3, 2),
         _k("k7", "Lines past stage TAT", "past_tat", 6, 2), _k("k8", "Amber pending value", "amber_val", 9, 2),
         _ch("c1", "donut", "Pending value by RAG", 0, 4, 4, 7, "rag", "pend_val", "asc", 5, by="rag"),
         _ch("c2", "bar", "Why lines are Red / Amber (pending value)", 4, 4, 8, 7, "rag_reason", "pend_val", "asc", 10, by="rag_reason"),
         _mx("m1", "RAG matrix: division × RAG (pending value)", 0, 11, 6, 8, "division", "rag", "pend_val"),
         _mx("m2", "RAG matrix: ex-factory window × RAG (pending value)", 6, 11, 6, 8, "exf_window", "rag", "pend_val"),
         _tbl("t1", "Divisions at a glance", 0, 19, 12, 8, ["division"], _SCORE, "red_val"),
     ]},
    {"id": "p9", "name": "Suggested actions", "slicers": [{"dim": "priority"}, {"dim": "action_owner"}] + _F_OWNER + [{"dim": "division"},
                                                                                                                   {"dim": "vendor"}, {"dim": "site"}],
     "visuals": [
         _k("k1", "POs needing action", "action_pos", 0, 0), _k("k2", "P1 POs (act today)", "p1_pos", 3, 0),
         _k("k3", "P1 pending value", "p1_val", 6, 0), _k("k4", "Short-close candidates (value)", "short_close_val", 9, 0),
         _ch("c1", "bar", "Click an action to open its POs below (click again to clear)", 0, 2, 8, 9, "action", "pend_val", "asc", 20,
             by="action"),
         _ch("c2", "donut", "Who acts (click to filter)", 8, 2, 4, 5, "action_owner", "action_pos", limit=10),
         _ch("c3", "column", "Priority (click to filter)", 8, 7, 4, 4, "priority", "pos", "asc", 5, by="priority"),
         _tbl("t3", "PO details for the picked action — P1 first, biggest value first", 0, 11, 12, 14,
              ["priority", "action", "action_owner", "po", "vendor", "vendor_code", "ta_owner", "zone", "site", "plant_change", "major_category",
               "article",
               "colour", "status", "exf_date", "rag_reason"],
              ["pend_qty", "pend_val", "p1_val", "avg_past_exf", "avg_past_tat"], "p1_val", limit=5000),
         _tbl("t1", "Action plan by owner: T&A owner > suggested action", 0, 25, 12, 10, ["ta_owner", "action", "action_owner"],
              ["pos", "p1_pos", "pend_val", "p1_val", "avg_past_exf", "avg_past_tat"], "p1_val", limit=1000),
         _tbl("t2", "Vendor follow-up list: vendor > suggested action", 0, 35, 12, 10, ["vendor", "vendor_code", "action"],
              ["pos", "p1_pos", "pend_val", "p1_val", "avg_past_exf"], "p1_val", limit=1000),
     ]},
    {"id": "pd", "name": "Duplicate POs", "slicers": [{"dim": "dup_flag"}, {"dim": "dup_role"}, {"dim": "plant_change"}, {"dim": "po_month"}, {"dim": "site"}, {"dim": "vendor"}]
                                                         + _F_OWNER + [{"dim": "division"}],
     "visuals": [
         _k("k1", "Duplicate POs", "dup_pos", 0, 0), _k("k2", "Pending value on duplicate POs", "dup_val", 3, 0),
         _k("k3", "Re-ordered POs (cancel candidates)", "extra_pos", 6, 0), _k("k4", "Pending value on re-ordered POs", "extra_val", 9, 0),
         _ch("c1", "column", "Keep or cancel (click a bar to open its POs below)", 0, 2, 6, 7, "dup_role", "pos", "asc", 10, by="dup_role"),
         _ch("c2", "bar", "Vendors with the most duplicate POs (click to filter)", 6, 2, 6, 7, "vendor", "dup_pos", limit=15),
         _mx("m1", "Duplicate matrix: PO month × duplicate check (POs)", 0, 9, 6, 8, "po_month", "dup_flag", "pos"),
         _mx("m2", "Duplicate matrix: plant × duplicate check (POs)", 6, 9, 6, 8, "site", "dup_flag", "pos"),
         _mx("m3", "Duplicate matrix: zone × duplicate check (pending value)", 0, 17, 12, 7, "zone", "dup_flag", "pend_val"),
         _tbl("t1", "Duplicate groups: same vendor + design no + colour + plant + PO month, re-ordered on a later day", 0, 24, 12, 12,
              ["dup_flag", "vendor", "vendor_code", "design", "colour", "site", "po_month", "ta_owner"],
              ["pos", "extra_pos", "articles", "pend_qty", "pend_val", "extra_val"], "extra_pos", limit=3000),
         _tbl("t2", "Duplicate PO details, biggest groups first: check and cancel the extra PO", 0, 36, 12, 14,
              ["dup_role", "vendor", "design", "colour", "site", "plant_change", "plant_move", "po_month", "po", "po_date", "article", "exf_date",
               "status",
               "plan_adhoc", "ta_owner"],
              ["group_pos", "pend_qty", "pend_val"], "group_pos", limit=5000),
     ]},
    {"id": "p2", "name": "RAG matrix","slicers": _F_MERCH + _F_OWNER + _F_PO,
     "visuals": [
         _mx("m1", "Risk heat-map: pipeline phase × ex-factory window (pending value)", 0, 0, 12, 7, "phase", "exf_window", "pend_val"),
         _mx("m2", "Zone × RAG (pending value)", 0, 7, 6, 6, "zone", "rag", "pend_val"),
         _mx("m3", "Plan / ad-hoc PO × RAG (pending value)", 6, 7, 6, 6, "plan_adhoc", "rag", "pend_val"),
         _mx("m4", "T&A owner × RAG (pending value)", 0, 13, 6, 9, "ta_owner", "rag", "pend_val"),
         _mx("m5", "Pipeline phase × RAG (open POs)", 6, 13, 6, 9, "phase", "rag", "pos"),
         _mx("m6", "Sub-division × RAG (pending value)", 0, 22, 12, 10, "sub_division", "rag", "pend_val"),
     ]},
    {"id": "p3", "name": "Pipeline & TAT", "slicers": _F_MERCH + _F_OWNER + [{"dim": "plan_adhoc"}, {"dim": "rag"}],
     "visuals": [
         _ch("c1", "column", "Pending value by pipeline phase", 0, 0, 6, 7, "phase", "pend_val", "asc", 10, by="phase"),
         _ch("c2", "column", "Pending value by days past stage TAT", 6, 0, 6, 7, "tat_band", "pend_val", "asc", 10, by="tat_band"),
         _mx("m1", "Days past stage TAT × pipeline phase (open POs)", 0, 7, 12, 6, "tat_band", "phase", "pos"),
         _tbl("t1", "T&A status: where POs wait and for how long", 0, 13, 12, 10, ["phase", "status"],
              ["pos", "pend_val", "red_val", "days_in_status", "past_tat", "avg_past_tat", "exf_passed_val"], "phase", "asc"),
     ]},
    {"id": "p4", "name": "Ex-factory calendar", "slicers": _F_MERCH + _F_OWNER + [{"dim": "plan_adhoc"}, {"dim": "rag"}],
     "visuals": [
         _k("k1", "Pending value past ex-factory", "exf_passed_val", 0, 0), _k("k2", "Share past ex-factory", "exf_passed_share", 3, 0),
         _k("k3", "Avg days past ex-factory", "avg_past_exf", 6, 0), _k("k4", "Max days past ex-factory", "max_past_exf", 9, 0),
         _ch("c1", "column", "Pending value by ex-factory month", 0, 2, 8, 7, "exf_month", "pend_val", "asc", 36, by="exf_month"),
         _ch("c2", "column", "Pending value by ex-factory window", 8, 2, 4, 7, "exf_window", "pend_val", "asc", 10, by="exf_window"),
         _mx("m1", "Ex-factory month × RAG (pending value)", 0, 9, 6, 9, "exf_month", "rag", "pend_val"),
         _mx("m2", "Ex-factory week × RAG (pending value)", 6, 9, 6, 9, "exf_week", "rag", "pend_val"),
         _mx("m3", "PO age × ex-factory window (pending value)", 0, 18, 12, 6, "po_age_band", "exf_window", "pend_val"),
     ]},
    {"id": "p5", "name": "Owners scorecard", "slicers": _F_MERCH + [{"dim": "zone"}] + _F_PO,
     "visuals": [
         _ch("c1", "bar", "T&A owners by red pending value", 0, 0, 5, 10, "ta_owner", "red_val"),
         _tbl("t1", "Zones", 5, 0, 7, 5, ["zone"], ["pos", "pend_val", "red_val", "red_share", "on_track", "exf_passed_val", "past_tat"], "red_val"),
         _tbl("t2", "T&A owners", 5, 5, 7, 5, ["ta_owner"], ["pos", "pend_val", "red_val", "red_share", "on_track", "exf_passed_val", "past_tat"],
              "red_val"),
         _tbl("t3", "Owner scorecard (zone > T&A owner > purchase group)", 0, 10, 12, 10, ["zone", "ta_owner", "pgr"], _SCORE + _RAG3, "red_val"),
     ]},
    {"id": "p6", "name": "Vendor scorecard", "slicers": _F_MERCH + _F_OWNER + [{"dim": "vendor_state"}, {"dim": "vendor_type"}],
     "visuals": [
         _ch("c1", "bar", "Top vendors by red pending value", 0, 0, 6, 10, "vendor", "red_val", limit=20),
         _ch("c2", "bar", "Vendor states by red pending value", 6, 0, 6, 10, "vendor_state", "red_val", limit=20),
         _tbl("t1", "Vendor scorecard, riskiest first", 0, 10, 12, 12, ["vendor", "vendor_code", "city"],
              _SCORE + ["received", "avg_lead"], "red_val", limit=1000),
     ]},
    {"id": "p7", "name": "Category", "slicers": [{"dim": "segment"}, {"dim": "division"}] + _F_OWNER + _F_PO + [{"dim": "puja"}],
     "visuals": [
         _ch("c1", "bar", "Major categories by red pending value", 0, 0, 6, 10, "major_category", "red_val", limit=20),
         _mx("m1", "Fabric × RAG (pending value)", 6, 0, 6, 10, "fabric", "rag", "pend_val"),
         _tbl("t1", "Division > sub-division > major category", 0, 10, 12, 12, ["division", "sub_division", "major_category"],
              _SCORE + ["markdown"], "red_val", limit=1000),
     ]},
    {"id": "p8", "name": "Action list", "slicers": [{"dim": "priority"}, {"dim": "action"}, {"dim": "rag_reason"}] + _F_OWNER
                                                   + [{"dim": "vendor"}, {"dim": "division"}, {"dim": "site"}],
     "visuals": [
         _k("k1", "P1 POs (act today)", "p1_pos", 0, 0), _k("k2", "P1 pending value", "p1_val", 3, 0),
         _k("k3", "Red pending value", "red_val", 6, 0), _k("k4", "Max days past ex-factory", "max_past_exf", 9, 0),
         _tbl("t1", "POs to chase with the suggested action — P1 first, biggest value first", 0, 2, 12, 20,
              ["priority", "action", "action_owner", "rag_reason", "po", "vendor", "ta_owner", "zone", "site", "plant_change", "major_category",
               "article",
               "status", "exf_date"],
              ["pend_qty", "pend_val", "p1_val", "red_val", "avg_past_exf", "avg_past_tat"], "p1_val", limit=3000),
     ]},
]


def _insert(page_id, y, h, visual):
    """Put a visual at row y of a page, pushing everything at or below it down by h."""
    page = [p for p in PAGES if p["id"] == page_id][0]
    for v in page["visuals"]:
        if v["y"] >= y:
            v["y"] += h
    page["visuals"].append(visual)


def _rag_legend(h=6):
    return _tbl("lg", "How RAG is decided: rules are checked top to bottom, the first one that matches sets the colour", 0, 0, 12, h,
                ["rag_step", "rag", "rag_reason", "rag_rule"], ["pos", "lines", "pend_val"], "rag_step", "asc", limit=20)


def _prio_legend():
    return _tbl("lp", "How priority is decided", 0, 0, 12, 4, ["priority", "priority_rule"], ["pos", "pend_val"], "priority", "asc", limit=10)


# The RAG logic sits next to the values on every tab that shows RAG figures (KPIs stay on top where a tab has them).
for _pid, _y in (("p1", 4), ("p2", 0), ("p3", 0), ("p4", 2), ("p5", 0), ("p6", 0), ("p7", 0), ("p8", 2)):
    _insert(_pid, _y, 6, dict(_rag_legend(), y=_y))
for _pid, _y in (("p9", 2), ("p8", 2)):
    _insert(_pid, _y, 4, dict(_prio_legend(), y=_y))
_insert("pd", 2, 5, dict(_tbl("ld", "How the duplicate check is decided", 0, 0, 12, 5, ["dup_flag", "dup_rule"], ["pos", "pend_val"],
                              "dup_flag", "asc", limit=10), y=2))

# Plant change (SRM's original plant against SAP's current plant) beside the duplicate check: a moved PO can create a duplicate
# at its new plant.
_insert("pd", 14, 7, _ch("cp", "column", "Plant changed? SRM original plant vs current SAP plant (click to filter)", 0, 14, 4, 7, "plant_change", "pos", "asc", 5, by="plant_change"))
_insert("pd", 14, 0, _mx("mp", "Plant move × duplicate check (POs)", 4, 14, 8, 7, "plant_move", "dup_flag", "pos"))

DATASETS = [dict(code="po_pnd_rag", name="PO-PENDING REPORT · RAG", view=VIEW, sql=SQL, snapshot_dim="as_of", scope=None, cache=1800,
                 audience=AUDIENCE, dimensions=DIMS, measures=MEASURES,
                 description="Open PO lines from the PO-PENDING REPORT, each rated Red / Amber / Green on ex-factory date, pipeline "
                             "stage and stage TAT, with the reason.",
                 refresh="Daily with GOLD.PO_PND_REPORT (latest day only); stage TAT from GOLD.TNA_GRC_PEND_RPT.")]
REPORTS = [dict(name="PO-PENDING REPORT · RAG analysis", category=CATEGORY, dataset="po_pnd_rag", audience=AUDIENCE,
                report_code=LINK_CODE,
                description="RAG basis (checked in this order, first match wins). RED: ex-factory date passed and not shipped; ex-factory "
                            "within 7 days but still in production; ASN rejected; 15+ days beyond the stage TAT. AMBER: ex-factory passed "
                            "but in transit or at the DC; ex-factory within 7 days and not dispatched; ex-factory within 30 days and "
                            "production not started; 4-15 days beyond the stage TAT. GREEN: none of these. "
                            "Which open POs are at risk and why: RAG on ex-factory date, pipeline stage and stage TAT; RAG matrices "
                            "by division, zone, owner, phase and ex-factory window; owner, vendor and category scorecards; and the "
                            "action list.",
                definition={"version": 1, "filters": [], "pages": PAGES})]


def snowflake_sql():
    return "\n".join(["-- V2Pulse: dataset view behind 'PO-PENDING REPORT · RAG analysis'. Generated from pulse/modules/po_pend_rag.py.",
                      "use role ACCOUNTADMIN;", "use warehouse COMPUTE_WH;", "",
                      "create or replace view %s.%s\n  comment = 'V2Pulse dataset po_pnd_rag: PO-PENDING REPORT lines with RAG and reason'\nas %s;"
                      % (PULSE, VIEW, SQL), "grant select on view %s.%s to role PULSE_SVC_ROLE;" % (PULSE, VIEW), ""])


def seed(cur, rid):
    """The dashboard link, filed beside the PO-PENDING REPORT in the Sourcing tree. The link row is ours: its name, description and
    url follow this module. It is placed (or moved, if it sits elsewhere) only while a folder holding the PO-PENDING REPORT exists."""
    # The first release's dashboard over the T&A GRC-pending report, retired 22-Oct-26 at the user's request (idempotent).
    cur.execute("delete from bi.report where id = %s and dataset_code = %s", (OLD_REPORT_ID, OLD_DATASET))
    cur.execute("delete from bi.dataset d where d.code = %s and not exists (select 1 from bi.report r where r.dataset_code = d.code)",
                (OLD_DATASET,))
    # hero_catalog.seed only inserts missing rows; this dashboard's dataset and definition follow this module, so refresh them
    # (admin edits to this one dashboard are overwritten on deploy - change it here instead).
    d, r = DATASETS[0], REPORTS[0]
    cur.execute("update bi.dataset set name = %s, description = %s, dimensions = %s, measures = %s, refresh_note = %s,"
                " audience_roles = %s, updated_at = now() where code = %s",
                (d["name"], d["description"], json.dumps(d["dimensions"]), json.dumps(d["measures"]), d["refresh"], d["audience"], d["code"]))
    cur.execute("update bi.report set name = %s, description = %s, definition = %s, audience_roles = %s, updated_at = now() where id = %s",
                (r["name"], r["description"], json.dumps(r["definition"]), r["audience"], rid(r)))
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s) on conflict (code) do update set url = excluded.url,"
                " name = excluded.name, description = excluded.description, tags = excluded.tags",
                (LINK_CODE, r["name"], r["description"], TREE.split(":", 1)[1], "/reports/dynamic/%s" % rid(r),
                 ["B&M", "PO pending", "RAG", "dashboard"]))
    cur.execute("select id from rpt.report where code = %s", (LINK_CODE,))
    did = cur.fetchone()["id"]
    cur.execute("select distinct on (i.folder_id) i.folder_id, i.sort_order from nav.item i join nav.folder f on f.id = i.folder_id"
                " join rpt.report p on p.id = i.report_id where f.tree = %s and f.section = 'reports' and not f.is_archived"
                " and p.id <> %s and p.url like %s order by i.folder_id, i.sort_order desc", (TREE, did, "%" + EXCEL_REPORT + "%"))
    targets = cur.fetchall()
    cur.execute("select i.id, i.folder_id from nav.item i join nav.folder f on f.id = i.folder_id where f.tree = %s"
                " and f.section = 'reports' and i.report_id = %s", (TREE, did))
    have = cur.fetchall()
    if not targets:
        if not have:   # the PO-PENDING REPORT is not filed as a link: fall back to the folder holding the Sourcing reports
            cur.execute("select i.folder_id, max(i.sort_order) + 10 sort_order from nav.item i join nav.folder f on f.id = i.folder_id"
                        " join rpt.report p on p.id = i.report_id where f.tree = %s and f.section = 'reports' and not f.is_archived"
                        " and p.code like 'srm-%%' group by i.folder_id order by count(*) desc limit 1", (TREE,))
            for row in cur.fetchall():
                cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                            (uuid.uuid4(), row["folder_id"], did, row["sort_order"]))
        return
    if {h["folder_id"] for h in have} & {t["folder_id"] for t in targets}:
        return   # already beside the report
    for h in have:   # the first release filed it beside the GRC-PEND report: move it to the PO-PENDING REPORT
        cur.execute("delete from nav.item where id = %s", (h["id"],))
    for t in targets:
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                    (uuid.uuid4(), t["folder_id"], did, t["sort_order"]))
