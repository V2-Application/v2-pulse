"""PR+GRC RDC PR-VS-PO (MJ) · RAG analysis: the business dashboard over the PR+GRC RDC PR-VS-PO (MJ) report in V2Pulse (the
PR+GRC-RDC_PR-VS-PO-MJ-Q-REPORT Excel, sheet MJ-PR-VS-PO, rebuilt as GOLD.PRGRC_PR_VS_PO and shown by dataset prgrc_pr_vs_po).

The report lists PR against GRC for every major category (thousand pcs, DH24 + DW01 together). This dashboard answers which
categories are behind their PR for the month, which received more than planned or without a PR, what to do, and how the PR plan
runs over the coming months. GRC is judged on pace: MJ-MIN (GRC capped at the revised PR) against the share of the month gone
by the report date (yesterday). Every category gets one RAG and the first reason that applies (checked in this order):

  Red    R1 PR this month, no GRC yet, and more than 7 days of the month gone
         R2 GRC under 60% of pace (achievement < 0.6 x share of month gone)
  Amber  A1 GRC 60-90% of pace
         A2 GRC above PR by more than 10% (receiving over plan: OTB risk)
         A3 GRC without any PR this month (unplanned receipt)
  Green  G  on pace (90%+ of pace, not over PR by more than 10%)
  Grey   N  no PR and no GRC this month (not in plan; left out of the RAG counts)

Each category also carries a suggested action and a priority (P1 = Red with PR of 100K pcs or more; P2 = other Red; P3 = Amber).
The view unpivots the PR plan to one row per category x month (M0 = current month .. M10); the current month's GRC and RAG
measures sit on the M0 row only, so plan months can be shown side by side without double counting.

-> PULSE.V_BI_PRGRC_RAG. Clicking a bar / column / donut filters the other visuals on its page (the engine's cross-filter), so the
detail tables sit under the charts. seed() refreshes this dashboard's dataset and definition and files its link beside the report."""
import json
import uuid

from .bi_catalog import D, M, V

PULSE = "V2RETAIL.PULSE"
SOURCE_REPORT = "fed56af4-56b9-45e4-b042-7d6daa0c3fea"   # the PR+GRC RDC PR-VS-PO (MJ) report: file the link beside it
FALLBACK_TREE = "dept:SOURCING"
LINK_CODE = "dash-prgrc-pr-vs-po-rag"
CATEGORY = "Sourcing reports"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "MERCH", "SOURCING", "FINANCE"]
VIEW = "V_BI_PRGRC_RAG"
_T, _R, _A, _P = "Month", "Risk", "Action", "Merchandise"

_MONTHS = " union all\n    ".join(
    "select %d IDX, M%d_LABEL LBL, %s INI_PR, M%d_REV_PR REV_PR, M%d_AUTO_PR AUTO_PR, MAJ_CAT from b" % (
        i, i, "M0_INT_PR" if i == 0 else "M%d_INI_PR" % i, i, i) for i in range(11))

SQL = """with b as (select * from V2RETAIL.GOLD.PRGRC_PR_VS_PO),
k as (
  select b.SEG, b.DIV, b.SUB_DIV, b.MAJ_CAT, b.SSN, b.REPORT_DATE, b.AS_OF, b.LAST_REFRESHED,
         coalesce(b.M0_REV_PR, 0) PR, coalesce(b.MTD_GRC, 0) GRC, coalesce(b.MJ_MIN_GRC_PR, 0) MJ_MIN,
         day(b.REPORT_DATE) DAYS_GONE, day(last_day(b.REPORT_DATE)) DAYS_IN_MONTH,
         day(b.REPORT_DATE) / day(last_day(b.REPORT_DATE)) ELAPSED
  from b
), c as (
  select k.*, iff(PR > 0, MJ_MIN / PR, null) ACH, iff(PR > 0, MJ_MIN / PR / ELAPSED, null) PACE,
         case when PR > 0 and GRC = 0 and DAYS_GONE > 7 then 'R1 · PR this month, no GRC yet'
              when PR > 0 and MJ_MIN / PR / ELAPSED < 0.6 then 'R2 · GRC under 60% of pace'
              when PR > 0 and MJ_MIN / PR / ELAPSED < 0.9 then 'A1 · GRC 60-90% of pace'
              when PR > 0 and GRC > 1.1 * PR then 'A2 · GRC above PR by over 10%'
              when PR = 0 and GRC > 0 then 'A3 · GRC without PR'
              when PR = 0 then 'N · No PR, no GRC'
              else 'G · On pace' end RAG_REASON
  from k
), r as (
  select c.*,
         case left(RAG_REASON, 1) when 'R' then '1 · Red' when 'A' then '2 · Amber' when 'G' then '3 · Green' else '4 · Not in plan' end RAG,
         decode(left(RAG_REASON, 2), 'R1', 'Step 1', 'R2', 'Step 2', 'A1', 'Step 3', 'A2', 'Step 4', 'A3', 'Step 5', 'G ', 'Step 6', 'Step 7') RAG_STEP,
         case left(RAG_REASON, 2)
              when 'R1' then 'RED if the category has PR this month, no GRC at all, and more than 7 days of the month have gone.'
              when 'R2' then 'RED if GRC achievement (MJ-MIN / revised PR) is under 60% of what the days gone call for.'
              when 'A1' then 'AMBER if GRC achievement is 60-90% of what the days gone call for.'
              when 'A2' then 'AMBER if month-to-date GRC is more than 110% of the revised PR (receiving over plan).'
              when 'A3' then 'AMBER if GRC came in although the category has no PR this month (unplanned receipt).'
              when 'G ' then 'GREEN if GRC is at 90% or more of the pace the days gone call for, and not over PR by more than 10%.'
              else 'NOT IN PLAN: no PR and no GRC this month; not counted in Red / Amber / Green.' end RAG_RULE,
         case left(RAG_REASON, 2)
              when 'R1' then '1 · Raise / release POs and chase vendors: PR has no GRC this month'
              when 'R2' then '2 · Expedite open POs: GRC far behind pace'
              when 'A1' then '3 · Push this week''s GRC to close the gap'
              when 'A2' then '4 · Hold further POs: GRC already above PR (OTB risk)'
              when 'A3' then '5 · Check the unplanned receipt: add the PR or stop the PO'
              else '9 · No action: monitor' end ACTION,
         case when left(RAG_REASON, 1) = 'R' and PR >= 100 then 'P1 · Act today' when left(RAG_REASON, 1) = 'R' then 'P2 · This week'
              when left(RAG_REASON, 1) = 'A' then 'P3 · Watch' else 'P4 · No action' end PRIORITY,
         case when PACE is null then '9 · No PR' when PACE < 0.3 then '1 · Under 30%' when PACE < 0.6 then '2 · 30-60%'
              when PACE < 0.9 then '3 · 60-90%' when PACE <= 1.1 then '4 · 90-110%' else '5 · Over 110%' end PACE_BAND,
         greatest(PR - GRC, 0) BALANCE, GRC / ELAPSED PROJECTED,
         iff(PR > 0, greatest(PR - GRC, 0) / greatest(DAYS_IN_MONTH - DAYS_GONE, 1), 0) REQ_DAILY, GRC / DAYS_GONE CUR_DAILY
  from c
), m as (""" + _MONTHS + """
)
select r.SEG, r.DIV DIVISION, r.SUB_DIV, r.MAJ_CAT, r.SSN, r.REPORT_DATE, r.AS_OF, r.LAST_REFRESHED, r.ELAPSED, r.DAYS_GONE,
       r.RAG, r.RAG_REASON, r.RAG_STEP, r.RAG_RULE, r.ACTION, r.PRIORITY, r.PACE_BAND,
       lpad(m.IDX, 2, '0') || ' · ' || m.LBL PLAN_MONTH, m.IDX MONTH_IDX,
       coalesce(m.INI_PR, 0) INI_PR, coalesce(m.REV_PR, 0) REV_PR, coalesce(m.AUTO_PR, 0) AUTO_PR,
       coalesce(m.AUTO_PR, 0) - coalesce(m.REV_PR, 0) AUTO_VS_REV,
       iff(m.IDX = 0, 1, 0) CAT_F, iff(m.IDX = 0, r.PR, 0) CUR_PR, iff(m.IDX = 0, r.GRC, 0) CUR_GRC, iff(m.IDX = 0, r.MJ_MIN, 0) CUR_MJ_MIN,
       iff(m.IDX = 0, b.TD_GRC, 0) TD_GRC, iff(m.IDX = 0, b.WK_GRC, 0) WK_GRC, iff(m.IDX = 0, b.AUTO_GRC, 0) AUTO_GRC,
       iff(m.IDX = 0, r.BALANCE, 0) BALANCE, iff(m.IDX = 0, r.PROJECTED, 0) PROJECTED,
       iff(m.IDX = 0, r.REQ_DAILY, 0) REQ_DAILY, iff(m.IDX = 0, r.CUR_DAILY, 0) CUR_DAILY,
       iff(m.IDX = 0, r.PR * r.ELAPSED, 0) PACE_TARGET,
       iff(m.IDX = 0 and left(r.RAG_REASON, 1) = 'R', 1, 0) RED_F, iff(m.IDX = 0 and left(r.RAG_REASON, 1) = 'A', 1, 0) AMBER_F,
       iff(m.IDX = 0 and left(r.RAG_REASON, 1) = 'G', 1, 0) GREEN_F,
       iff(m.IDX = 0 and left(r.RAG_REASON, 1) = 'R', r.PR, 0) RED_PR, iff(m.IDX = 0 and left(r.RAG_REASON, 1) = 'R', r.BALANCE, 0) RED_BAL,
       iff(m.IDX = 0 and r.RAG_REASON like 'A2%', r.GRC - r.PR, 0) OVER_Q, iff(m.IDX = 0 and r.RAG_REASON like 'A3%', r.GRC, 0) NO_PR_Q,
       iff(m.IDX = 0 and r.RAG_REASON like 'A2%', r.GRC - r.PR, 0) + iff(m.IDX = 0 and r.RAG_REASON like 'A3%', r.GRC, 0) EXCEPTION_Q,
       iff(m.IDX = 0 and r.PRIORITY like 'P1%', 1, 0) P1_F, iff(m.IDX = 0 and left(r.RAG_REASON, 1) in ('R', 'A'), 1, 0) ACTION_F,
       iff(m.IDX = 0, r.ELAPSED, null) ELAPSED_M0
from r join b on b.MAJ_CAT = r.MAJ_CAT join m on m.MAJ_CAT = r.MAJ_CAT"""

DIMS = [
    D("as_of", "As of", "AS_OF", "date", _T), D("plan_month", "PR month", "PLAN_MONTH", group=_T),
    D("rag", "RAG", "RAG", group=_R), D("rag_reason", "RAG reason", "RAG_REASON", group=_R), D("rag_step", "Rule order", "RAG_STEP", group=_R),
    D("rag_rule", "RAG rule (how it is decided)", "RAG_RULE", group=_R), D("pace_band", "GRC pace", "PACE_BAND", group=_R),
    D("action", "Suggested action", "ACTION", group=_A), D("priority", "Priority", "PRIORITY", group=_A),
    D("segment", "Segment", "SEG", group=_P), D("division", "Division", "DIVISION", group=_P),
    D("sub_division", "Sub-division", "SUB_DIV", group=_P), D("major_category", "Major category", "MAJ_CAT", group=_P),
    D("season", "Season", "SSN", group=_P),
]
_K = " (000 pcs)"
MEASURES = [
    M("categories", "Categories", "CAT_F"), M("red_cats", "Red categories", "RED_F"), M("amber_cats", "Amber categories", "AMBER_F"),
    M("green_cats", "Green categories", "GREEN_F"), M("p1_cats", "P1 categories (act today)", "P1_F"),
    M("action_cats", "Categories needing action", "ACTION_F"),
    M("pr", "Revised PR this month" + _K, "CUR_PR"), M("grc", "GRC MTD" + _K, "CUR_GRC"), M("mj_min", "GRC against PR (MJ-MIN)" + _K, "CUR_MJ_MIN"),
    M("td_grc", "GRC today" + _K, "TD_GRC"), M("wk_grc", "GRC this week" + _K, "WK_GRC"), M("auto_grc", "AUTO GRC" + _K, "AUTO_GRC"),
    M("achievement", "Achievement (MJ-MIN / PR)", agg="ratio", num="mj_min", den="pr", fmt="pct"),
    M("pace_target", "GRC due by today on pace" + _K, "PACE_TARGET"),
    M("pace", "Pace (achievement / month gone)", agg="ratio", num="mj_min", den="pace_target", fmt="pct"),
    M("month_gone", "Share of month gone", "ELAPSED_M0", agg="max", fmt="pct"),
    M("balance", "Balance to receive" + _K, "BALANCE"), M("projected", "Projected month GRC" + _K, "PROJECTED"),
    M("projected_ach", "Projected achievement", agg="ratio", num="projected", den="pr", fmt="pct"),
    M("req_daily", "Daily GRC needed" + _K, "REQ_DAILY"), M("cur_daily", "Daily GRC so far" + _K, "CUR_DAILY"),
    M("red_pr", "PR in Red categories" + _K, "RED_PR"), M("red_balance", "Balance in Red categories" + _K, "RED_BAL"),
    M("over_q", "GRC above PR" + _K, "OVER_Q"), M("no_pr_q", "GRC without PR" + _K, "NO_PR_Q"),
    M("exception_q", "GRC over PR or without PR" + _K, "EXCEPTION_Q"),
    M("rev_pr", "Revised PR" + _K, "REV_PR"), M("ini_pr", "Initial PR" + _K, "INI_PR"), M("auto_pr", "AUTO PR" + _K, "AUTO_PR"),
    M("auto_vs_rev", "AUTO PR minus revised PR" + _K, "AUTO_VS_REV"),
]


def _k(id_, title, m, x, y, w=3):
    return V(id_, "kpi", title, x, y, w, 2, measures=[m])


def _tbl(id_, title, x, y, w, h, dims, measures, by, dir_="desc", limit=1000):
    return V(id_, "table", title, x, y, w, h, dims=dims, measures=measures, sort={"by": by, "dir": dir_}, limit=limit)


def _ch(id_, type_, title, x, y, w, h, dim, measure, dir_="desc", limit=15, by=None):
    return V(id_, type_, title, x, y, w, h, dims=[dim], measures=[measure], sort={"by": by or measure, "dir": dir_}, limit=limit)


def _mx(id_, title, x, y, w, h, rows, cols, measure, limit=1000):
    return V(id_, "matrix", title, x, y, w, h, dims=[rows, cols], measures=[measure], sort={"by": rows, "dir": "asc"}, limit=limit)


_SCORE = ["categories", "pr", "grc", "mj_min", "achievement", "pace", "balance", "projected_ach", "req_daily", "cur_daily"]
_F = [{"dim": "segment"}, {"dim": "division"}, {"dim": "sub_division"}, {"dim": "season"}]
_DETAIL = ["rag", "rag_reason", "priority", "action", "segment", "division", "sub_division", "major_category"]

PAGES = [
    {"id": "p1", "name": "Summary", "slicers": _F + [{"dim": "rag"}],
     "visuals": [
         _k("k1", "Revised PR this month (000 pcs)", "pr", 0, 0), _k("k2", "GRC MTD (000 pcs)", "grc", 3, 0),
         _k("k3", "Achievement (MJ-MIN / PR)", "achievement", 6, 0), _k("k4", "Share of month gone", "month_gone", 9, 0),
         _k("k5", "Red categories", "red_cats", 0, 2), _k("k6", "Balance to receive (000 pcs)", "balance", 3, 2),
         _k("k7", "GRC above PR (000 pcs)", "over_q", 6, 2), _k("k8", "GRC without PR (000 pcs)", "no_pr_q", 9, 2),
         _ch("c1", "donut", "Revised PR by RAG (click to filter)", 0, 4, 4, 7, "rag", "pr", "asc", 5, by="rag"),
         _ch("c2", "bar", "Why categories are Red / Amber (click to filter)", 4, 4, 8, 7, "rag_reason", "categories", "asc", 10, by="rag_reason"),
         _mx("m1", "RAG matrix: division × RAG (categories)", 0, 11, 6, 8, "division", "rag", "categories"),
         _mx("m2", "RAG matrix: division × RAG (revised PR, 000 pcs)", 6, 11, 6, 8, "division", "rag", "pr"),
         _tbl("t1", "Divisions at a glance", 0, 19, 12, 8, ["division"], _SCORE, "pr"),
     ]},
    {"id": "p2", "name": "Suggested actions", "slicers": [{"dim": "priority"}] + _F,
     "visuals": [
         _k("k1", "Categories needing action", "action_cats", 0, 0), _k("k2", "P1 categories (act today)", "p1_cats", 3, 0),
         _k("k3", "Balance in Red categories (000 pcs)", "red_balance", 6, 0), _k("k4", "GRC above PR (000 pcs)", "over_q", 9, 0),
         _ch("c1", "bar", "Click an action to open its categories below (click again to clear)", 0, 2, 8, 8, "action", "categories", "asc", 10,
             by="action"),
         _ch("c2", "column", "Priority (click to filter)", 8, 2, 4, 8, "priority", "categories", "asc", 5, by="priority"),
         _tbl("t1", "Categories for the picked action — biggest balance first", 0, 10, 12, 14, _DETAIL,
              ["pr", "grc", "achievement", "pace", "balance", "req_daily", "cur_daily", "over_q", "no_pr_q"], "balance", limit=1000),
     ]},
    {"id": "p3", "name": "RAG matrix", "slicers": _F,
     "visuals": [
         _mx("m1", "Pace heat-map: division × GRC pace (categories)", 0, 0, 12, 7, "division", "pace_band", "categories"),
         _mx("m2", "Sub-division × RAG (revised PR, 000 pcs)", 0, 7, 12, 10, "sub_division", "rag", "pr"),
         _mx("m3", "Segment × RAG (categories)", 0, 17, 6, 5, "segment", "rag", "categories"),
         _mx("m4", "Season × RAG (categories)", 6, 17, 6, 5, "season", "rag", "categories"),
     ]},
    {"id": "p4", "name": "GRC pace", "slicers": _F + [{"dim": "rag"}],
     "visuals": [
         _k("k1", "GRC today (000 pcs)", "td_grc", 0, 0), _k("k2", "GRC this week (000 pcs)", "wk_grc", 3, 0),
         _k("k3", "Daily GRC so far (000 pcs)", "cur_daily", 6, 0), _k("k4", "Daily GRC needed (000 pcs)", "req_daily", 9, 0),
         _ch("c1", "column", "Categories by GRC pace (click to filter)", 0, 2, 6, 7, "pace_band", "categories", "asc", 10, by="pace_band"),
         _ch("c2", "bar", "Divisions by balance to receive (click to filter)", 6, 2, 6, 7, "division", "balance"),
         _tbl("t1", "Major categories: PR, GRC and the run-rate needed to close", 0, 9, 12, 14,
              ["rag", "division", "sub_division", "major_category"],
              ["pr", "td_grc", "wk_grc", "grc", "auto_grc", "achievement", "pace", "projected_ach", "balance", "req_daily", "cur_daily"],
              "balance", limit=1000),
     ]},
    {"id": "p5", "name": "Over / unplanned GRC", "slicers": _F,
     "visuals": [
         _k("k1", "GRC above PR (000 pcs)", "over_q", 0, 0, 6), _k("k2", "GRC without PR (000 pcs)", "no_pr_q", 6, 0, 6),
         _ch("c1", "bar", "GRC above PR by division (click to filter)", 0, 2, 6, 7, "division", "over_q"),
         _ch("c2", "bar", "GRC without PR by division (click to filter)", 6, 2, 6, 7, "division", "no_pr_q"),
         _tbl("t1", "Categories received over PR or without PR", 0, 9, 12, 12, ["rag_reason", "division", "sub_division", "major_category"],
              ["exception_q", "pr", "grc", "over_q", "no_pr_q", "wk_grc", "td_grc"], "exception_q", limit=1000),
     ]},
    {"id": "p6", "name": "PR plan ahead", "slicers": _F + [{"dim": "plan_month"}],
     "visuals": [
         _ch("c1", "column", "Revised PR by month (000 pcs, click to filter)", 0, 0, 6, 7, "plan_month", "rev_pr", "asc", 12, by="plan_month"),
         _ch("c2", "column", "AUTO PR by month (000 pcs)", 6, 0, 6, 7, "plan_month", "auto_pr", "asc", 12, by="plan_month"),
         _mx("m1", "Division × PR month (revised PR, 000 pcs)", 0, 7, 12, 8, "division", "plan_month", "rev_pr"),
         _mx("m2", "Division × PR month (AUTO PR minus revised PR, 000 pcs)", 0, 15, 12, 8, "division", "plan_month", "auto_vs_rev"),
         _tbl("t1", "Categories where AUTO PR and revised PR differ most (pick a month above)", 0, 23, 12, 12,
              ["division", "sub_division", "major_category", "plan_month"], ["ini_pr", "rev_pr", "auto_pr", "auto_vs_rev"], "auto_vs_rev",
              limit=2000),
     ]},
    {"id": "p7", "name": "Category detail", "slicers": [{"dim": "rag"}, {"dim": "rag_reason"}, {"dim": "priority"}] + _F,
     "visuals": [
         _tbl("t1", "Every major category this month — biggest balance to receive first", 0, 0, 12, 20, _DETAIL + ["pace_band"],
              ["pr", "td_grc", "wk_grc", "grc", "mj_min", "achievement", "pace", "projected_ach", "balance", "req_daily", "over_q", "no_pr_q"],
              "balance", limit=1000),
     ]},
]


def _insert(page_id, y, h, visual):
    """Put a visual at row y of a page, pushing everything at or below it down by h."""
    page = [p for p in PAGES if p["id"] == page_id][0]
    for v in page["visuals"]:
        if v["y"] >= y:
            v["y"] += h
    page["visuals"].append(visual)


def _rag_legend():
    return _tbl("lg", "How RAG is decided: rules are checked top to bottom, the first one that matches sets the colour", 0, 0, 12, 6,
                ["rag_step", "rag", "rag_reason", "rag_rule"], ["categories", "pr", "grc"], "rag_step", "asc", limit=20)


for _pid, _y in (("p1", 4), ("p2", 2), ("p3", 0), ("p4", 2), ("p7", 0)):
    _insert(_pid, _y, 6, dict(_rag_legend(), y=_y))
_insert("p2", 2, 3, _tbl("lp", "How priority is decided: P1 = Red with PR of 100K pcs or more; P2 = other Red; P3 = Amber; P4 = no action",
                         0, 2, 12, 3, ["priority"], ["categories", "pr", "balance"], "priority", "asc", limit=10))

DATASETS = [dict(code="prgrc_rag", name="PR+GRC PR-VS-PO (MJ) · RAG", view=VIEW, sql=SQL, snapshot_dim="as_of", scope=None, cache=1800,
                 audience=AUDIENCE, dimensions=DIMS, measures=MEASURES,
                 description="Every major category's PR against GRC this month, rated Red / Amber / Green on GRC pace, with the reason, "
                             "a suggested action and the PR plan for the coming months (thousand pcs, DH24 + DW01).",
                 refresh="Daily with GOLD.PRGRC_PR_VS_PO (report date = yesterday, latest day only).")]
REPORTS = [dict(name="PR+GRC RDC PR-VS-PO (MJ) · RAG analysis", category=CATEGORY, dataset="prgrc_rag", audience=AUDIENCE,
                report_code=LINK_CODE,
                description="RAG basis (checked in this order, first match wins; pace = GRC achievement against the share of the month "
                            "gone). RED: PR but no GRC after day 7; GRC under 60% of pace. AMBER: GRC 60-90% of pace; GRC over PR by "
                            "10%+; GRC without PR. GREEN: on pace. Categories with no PR and no GRC are 'Not in plan'. "
                            "Which categories are behind their PR, which are over or unplanned, what to do, and the PR plan ahead.",
                definition={"version": 1, "filters": [], "pages": PAGES})]


def snowflake_sql():
    return "\n".join(["-- V2Pulse: dataset view behind 'PR+GRC RDC PR-VS-PO (MJ) · RAG analysis'. Generated from pulse/modules/prgrc_rag.py.",
                      "use role ACCOUNTADMIN;", "use warehouse COMPUTE_WH;", "",
                      "create or replace view %s.%s\n  comment = 'V2Pulse dataset prgrc_rag: PR vs GRC by major category with RAG, action and PR plan'\nas %s;"
                      % (PULSE, VIEW, SQL), "grant select on view %s.%s to role PULSE_SVC_ROLE;" % (PULSE, VIEW), ""])


def seed(cur, rid):
    """Refresh this dashboard's dataset and definition (hero_catalog.seed only inserts missing rows), then file its link beside the
    PR+GRC RDC PR-VS-PO (MJ) report in whichever tree holds it (else the Sourcing reports folder), once."""
    d, r = DATASETS[0], REPORTS[0]
    cur.execute("update bi.dataset set name = %s, description = %s, dimensions = %s, measures = %s, refresh_note = %s,"
                " audience_roles = %s, updated_at = now() where code = %s",
                (d["name"], d["description"], json.dumps(d["dimensions"]), json.dumps(d["measures"]), d["refresh"], d["audience"], d["code"]))
    cur.execute("update bi.report set name = %s, description = %s, definition = %s, audience_roles = %s, updated_at = now() where id = %s",
                (r["name"], r["description"], json.dumps(r["definition"]), r["audience"], rid(r)))
    cur.execute("select f.tree, i.folder_id, i.sort_order from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report p"
                " on p.id = i.report_id where f.section = 'reports' and not f.is_archived and p.url like %s and p.code <> %s",
                ("%" + SOURCE_REPORT + "%", LINK_CODE))
    targets = cur.fetchall()
    tree = targets[0]["tree"] if targets else FALLBACK_TREE
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags)"
                " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s) on conflict (code) do update set url = excluded.url,"
                " name = excluded.name, description = excluded.description",
                (LINK_CODE, r["name"], r["description"], tree.split(":", 1)[1], "/reports/dynamic/%s" % rid(r),
                 ["B&M", "PR vs PO", "RAG", "dashboard"]))
    cur.execute("select id from rpt.report where code = %s", (LINK_CODE,))
    did = cur.fetchone()["id"]
    cur.execute("select 1 from nav.item where report_id = %s", (did,))
    if cur.fetchone():   # already filed (an admin may have moved it since): leave it
        return
    if not targets:
        cur.execute("select i.folder_id, max(i.sort_order) + 10 sort_order from nav.item i join nav.folder f on f.id = i.folder_id"
                    " join rpt.report p on p.id = i.report_id where f.tree = %s and f.section = 'reports' and not f.is_archived"
                    " and p.code like 'srm-%%' group by i.folder_id order by count(*) desc limit 1", (FALLBACK_TREE,))
        targets = cur.fetchall()
    for t in targets:
        cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,%s)",
                    (uuid.uuid4(), t["folder_id"], did, t["sort_order"]))
