"""Retail Ops Dashboard (/retail-ops-dashboard) data that no Retail Ops report pack serves (2026-12-04).

Store-level datasets, all from PULSE views V2Pulse already reads (no new Snowflake object):
  rxl      sale vs budget / LYSD, TD (last sale date) and MTD   PULSE.V_BI_RXL_DAILY (the RXL page's view and access)
  mrst     MRST one liner of its latest day                     PULSE.V_BI_MRST_ONE_LINER
  cart     C-article sale TD / MTD (vs PD / LMTD)               PULSE.V_CO_C_ARTICLE_BI
  ssn      sale by season code, TD / MTD with LY same date      PULSE.V_BI_HERO_SALES
  prd0005  store 0005 HU dispatched / packed / in process       PULSE.V_WM_STORE_PRD_0005_BI
  joined   joining by designation (COUNTS ONLY: the view has personal data)   PULSE.V_HR_EMPLOYEE_MASTER
  gaprel   gap line items released (BGT) vs worked (ACT)        PULSE.YNX_FM_6_GAP_REPORT_WORKING (FM Yes/No '6. GAP REPORT WORKING')
Access per dataset: the BI dataset over its view (audience roles, as bi._dataset); RXL: rxl._access. Rows: the caller's stores
(rxl._scope rule). /bundle serves all of them in one call from memory: built for every store in the background every REFRESH
seconds, so a page load never waits for Snowflake ("load under 2-4 seconds"). The single endpoints stay for direct use."""
import gzip
import json as _json
import threading
import time as _time
from concurrent.futures import ThreadPoolExecutor
from datetime import date as _date

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from .. import db
from ..data import gateway as _gw
from ..iam.context import Ctx
from ..web import require
from . import bi, rxl

router = APIRouter(prefix="/api/v1/retail-ops-dashboard")
VIEW = require("reports.view")

MRST = "V2RETAIL.PULSE.V_BI_MRST_ONE_LINER"
CART = "V2RETAIL.PULSE.V_CO_C_ARTICLE_BI"
HERO = "V2RETAIL.PULSE.V_BI_HERO_SALES"
PRD5 = "V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI"
EMP = "V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER"
GAPW = "V2RETAIL.PULSE.YNX_FM_6_GAP_REPORT_WORKING"
INV = "V2RETAIL.PULSE.INV_MRST_MIS_DAY"          # daily store x maj-cat x SLOC stock (MIS), ~36 days kept
INVG = "V2RETAIL.PULSE.INV_GRID_MIS_DAY"         # its maj-cat -> SSN
V01 = "V2RETAIL.PULSE.V_CO_V01_PENDING_BI"       # V01 pending stock with ageing, per plant x HU x article
# maj cat -> season, from the MIS grid's latest day
_SSNMAP = "(select MJ, max(SSN) SSN from " + INVG + " where SNAP_DATE = (select max(SNAP_DATE) from " + INVG + ") group by MJ)"
JOIN_DESIG = ("SM", "ASM", "FM", "LP", "DC HEAD")
GAP_REPORTS = (("GND DIFF", "C012", "C013"), ("PARAS PATHAR PHOTO", "C014", "C015"), ("VV-C ARTICLE", "C016", "C017"),
               ("VILLAIN MAJ CAT", "C018", "C019"), ("VV ARTICLE", "C020", "C021"))

MRST_COLS = ("ST_CD, ST_NM, STATE, ZONE_CODE, CLUSTER_CODE, SALE_V_TD, SALE_Q_TD, GM_V_TD, SALE_V_L7D, SALE_Q_L7D, GM_V_L7D, SALE_V_MTD, SALE_Q_MTD,"
             " GM_V_MTD, SALE_V_QTR, SALE_V_L4W, SALE_V_YTD, SALE_V_L6M, SALE_V_LYSP_MTH, SALE_V_LYSP_SSN, K0001_V, K0001_Q, K0006_V, K0006_Q,"
             " K0017_V, K0017_Q, KTTL_V, KTTL_Q, STR_TD, STR_NUM, STR_DEN, HV_RATED, HV_G, HV_HH, HV_H, HV_N, HV_V, HV_VV, HV_D, HV_NA")
_GAP_COLS = ", ".join("sum(iff(d = m.L, try_to_double(%s::varchar), 0)) TD_B%d, sum(iff(d = m.L, try_to_double(%s::varchar), 0)) TD_A%d,"
                      " sum(try_to_double(%s::varchar)) MTD_B%d, sum(try_to_double(%s::varchar)) MTD_A%d" % (b, i, a, i, b, i, a, i)
                      for i, (_, b, a) in enumerate(GAP_REPORTS))

# per dataset: (store column expression for the scope condition, SQL with one %s = that condition)
SQL = {
    "mrst": ("ST_CD", "select to_varchar(AS_OF) AS_OF, " + MRST_COLS + " from " + MRST + " where AS_OF = (select max(AS_OF) from " + MRST + ") and %s"),
    "cart": ("PLANT", "with m as (select max(SALE_DATE) L from " + CART + " where ROW_KIND = 'SALE')"
                      " select PLANT, sum(iff(SALE_DATE = dateadd(day, -7, m.L), SALE_QTY, 0)) LW_Q, sum(iff(SALE_DATE = dateadd(day, -7, m.L), SALE_VALUE, 0)) LW_V,"
                      " to_varchar(max(dateadd(day, -7, m.L))) LW_DATE, sum(TD_VALUE) TD_V, sum(TD_QTY) TD_Q, sum(PD_VALUE) PD_V, sum(PD_QTY) PD_Q, sum(MTD_VALUE) MTD_V, sum(MTD_QTY) MTD_Q,"
                      " sum(LMTD_VALUE) LMTD_V, sum(LMTD_QTY) LMTD_Q, max(TD_DATE) TD_DATE, coalesce(max(SEASON), '(BLANK)') SSN0,"
                      " coalesce(SEASON, '(BLANK)') SSN from " + CART + ", m where ROW_KIND = 'SALE' and %s group by PLANT, coalesce(SEASON, '(BLANK)')"),
    "ssn": ("v.ST_CD", "with m as (select max(DT) L from " + HERO + " where DT >= dateadd(day, -10, current_date()))"
                       " select v.ST_CD, max(v.STATE) STATE, max(v.ZONE_CODE) ZONE_CODE, coalesce(v.SSN, '(BLANK)') SSN,"
                       " sum(iff(v.DT = m.L, v.SALE_V, 0)) TD_V, sum(iff(v.DT = m.L, v.LY_SALE_V, 0)) TD_LY, sum(v.SALE_V) MTD_V, sum(v.LY_SALE_V) MTD_LY,"
                       " to_varchar(max(m.L)) L from " + HERO + " v, m where v.DT between date_trunc('month', m.L) and m.L and %s"
                       " group by v.ST_CD, coalesce(v.SSN, '(BLANK)')"),
    "prd0005": ("v.STORE_CODE", "with m as (select max(EVENT_DATE) L from " + PRD5 + " where EVENT = 'DISPATCHED' and EVENT_DATE >= dateadd(day, -10, current_date()))"
                                " select v.STORE_CODE,"
                                " count(distinct iff(v.EVENT = 'DISPATCHED' and v.EVENT_DATE = m.L, v.HU, null)) TD_DISP_HU,"
                                " sum(iff(v.EVENT = 'DISPATCHED' and v.EVENT_DATE = m.L, v.DISPATCHED_QTY, 0)) TD_DISP_Q,"
                                " count(distinct iff(v.EVENT = 'DISPATCHED' and v.EVENT_DATE >= date_trunc('month', m.L), v.HU, null)) MTD_DISP_HU,"
                                " sum(iff(v.EVENT = 'DISPATCHED' and v.EVENT_DATE >= date_trunc('month', m.L), v.DISPATCHED_QTY, 0)) MTD_DISP_Q,"
                                " count(distinct iff(v.EVENT = 'CREATED' and v.EVENT_DATE = m.L, v.HU, null)) TD_PACK_HU,"
                                " count(distinct iff(v.EVENT = 'CREATED' and v.EVENT_DATE >= date_trunc('month', m.L), v.HU, null)) MTD_PACK_HU,"
                                # 10-Dec-2026 (user): HU made / dispatched in pieces too (the view's QTY column is empty: CREATED_QTY / DISPATCHED_QTY)
                                " sum(iff(v.EVENT = 'CREATED' and v.EVENT_DATE = m.L, v.CREATED_QTY, 0)) TD_PACK_Q,"
                                " sum(iff(v.EVENT = 'CREATED' and v.EVENT_DATE >= date_trunc('month', m.L), v.CREATED_QTY, 0)) MTD_PACK_Q,"
                                " sum(iff(v.EVENT = 'IN PROCESS', v.IN_PROCESS_QTY, 0)) INPROC_Q,"
                                " count(distinct iff(v.EVENT = 'IN PROCESS', v.HU, null)) INPROC_HU, to_varchar(max(m.L)) L"
                                " from " + PRD5 + " v, m where v.ROW_TYPE = 'TD HU' and (v.EVENT_DATE between date_trunc('month', m.L) and m.L or v.EVENT = 'IN PROCESS')"
                                " and %s group by v.STORE_CODE"),
    "joined": ("upper(trim(LOC_CD))", "with m as (select dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date) D)"
                                      " select upper(trim(LOC_CD)) ST_CD, upper(trim(DESIGNATION)) DS, count_if(JOINING_DATE = m.D) TD,"
                                      " count_if(JOINING_DATE between date_trunc('month', m.D) and m.D) MTD,"
                                      " count_if(upper(STATUS) = 'LEFT' and LEAVING_DATE = m.D) SEP_TD,"
                                      " count_if(upper(STATUS) = 'LEFT' and LEAVING_DATE between date_trunc('month', m.D) and m.D) SEP_MTD,"
                                      " to_varchar(max(m.D)) D from " + EMP + ", m where (JOINING_DATE between date_trunc('month', m.D) and m.D"
                                      " or LEAVING_DATE between date_trunc('month', m.D) and m.D)"
                                      " and upper(trim(DESIGNATION)) in (" + ", ".join("'%s'" % d for d in JOIN_DESIG) + ") and %s group by 1, 2"),
    "gaprel": ("upper(trim(C003))", "with t as (select *, try_to_date(C001, 'DD-Mon-YYYY') d from " + GAPW + "), m as (select max(d) L from t)"
                                    " select upper(trim(C003)) ST_CD, " + _GAP_COLS + ", to_varchar(max(m.L)) L from t, m"
                                    " where d between date_trunc('month', m.L) and m.L and %s group by 1"),
}
SQL["stock"] = ("i.STORE_CODE", "with m as (select max(SNAP_DATE) L from " + INV + "), f as (select min(SNAP_DATE) F from " + INV + ", m where SNAP_DATE >= date_trunc('month', m.L))"
                 " select i.STORE_CODE, i.SLOC, coalesce(s.SSN, '(BLANK)') SSN, sum(iff(i.SNAP_DATE = m.L, i.MIS_CL_Q, 0)) TD_Q, sum(iff(i.SNAP_DATE = m.L, i.MIS_CL_V, 0)) TD_V,"
                 " sum(iff(i.SNAP_DATE = f.F, i.MIS_CL_Q, 0)) MS_Q, sum(iff(i.SNAP_DATE = f.F, i.MIS_CL_V, 0)) MS_V, to_varchar(max(m.L)) L, to_varchar(max(f.F)) F"
                 " from " + INV + " i cross join m cross join f left join " + _SSNMAP + " s on s.MJ = i.MJ"
                 " where i.SLOC in ('0017', '0006') and i.SNAP_DATE in (m.L, f.F) and %s group by 1, 2, 3")
# 08-Dec-2026: V01 per store and season from PULSE.V_RODASH_V01_SSN (season per article: DC bin stock class, else the MIS grid) - no (BLANK) season
SQL["v01"] = ("ST_CD", "select ST_CD, SSN, Q1, V1, Q, HU1, L from V2RETAIL.PULSE.V_RODASH_V01_SSN where %s")
# V02 STOCK card = stores only (07-Dec-2026): each store's own MSA storage type in SAP warehouse SDC (LX03 / LQUA), view PULSE.V_RODASH_STORE_MSA
SQL["v02"] = ("ST_CD", "select ST_CD, Q, V, ARTS, L from V2RETAIL.PULSE.V_RODASH_STORE_MSA where %s")
# 08-Dec-2026: the same store MSA stock by season (V02 card SSN WISE tab); CM / RM / ZM scorecard status (Karma SCORECARD FOR CM / RM / ZM)
SQL["v02s"] = ("ST_CD", "select ST_CD, SSN, Q, V from V2RETAIL.PULSE.V_RODASH_STORE_MSA_SSN where %s")
SQL["mgrsc"] = ("ST", "select ROLE, to_varchar(MON) MON, ST, EMP_ID, EMP_NAME, AREA, N, DONE, PEND, BGT, ACT, ACT_REV, to_varchar(LAST_DT) L"
                      " from V2RETAIL.PULSE.V_RODASH_MGR_SCORECARD where MON >= dateadd(month, -1, date_trunc('month', convert_timezone('Asia/Kolkata', current_timestamp())::date)) and %s")
# zone / cluster names (the head's name, as the retail app names them) for the dashboard's labels
SQL["names"] = ("1", "select ZONE_LABEL Z, max(ZH) ZN, CLUSTER_CODE C, max(CLUSTER_MANAGER) CN from V2RETAIL.PULSE.OPSD_STORE where %s group by 1, 3")
# CCTV Monitoring report (Audit): store MTD grade / week grades / observations / ATR, its own view
# 08-Dec-2026: both CCTV C-GRADE cards read the monthly CCTV MONITORING REPORT files (\file ... CCTV\<MON>-2026\CCTV REPORT, sheet WEEK WISE),
# loaded to PULSE.CCTV_XLSB_MONTH by cctv_xlsb_load.ps1; MTD card = the latest month in the files
SQL["cctv"] = ("ST", "select ST, to_varchar(MON) MON, N, TDN, DONE, PEND, GRADE, FILE_MODIFIED L from V2RETAIL.PULSE.V_RODASH_CCTV_XLSB where MON = (select max(MON) from V2RETAIL.PULSE.V_RODASH_CCTV_XLSB) and %s")
# month-wise CCTV grade, MONTH CLOSING (SM + ASM monthly review checklists) and SCORE CARD (STORE SCORECARD REVIEW): retail app data, PULSE.V_RODASH_* views
_MON = "date_trunc('month', convert_timezone('Asia/Kolkata', current_timestamp())::date)"
SQL["cctvm"] = ("ST", "select ST, to_varchar(MON) MON, N, GRADE, FILE_MODIFIED L from V2RETAIL.PULSE.V_RODASH_CCTV_XLSB where %s")
SQL["mclose"] = ("ST", "with m as (select " + _MON + " M) select ST, sum(iff(MON = m.M, SM, 0)) SM_M, sum(iff(MON = m.M, ASM, 0)) ASM_M,"
                       " sum(iff(MON < m.M, SM, 0)) SM_L, sum(iff(MON < m.M, ASM, 0)) ASM_L, to_varchar(max(m.M)) L, to_varchar(max(LAST_DT)) D"
                       " from V2RETAIL.PULSE.V_RODASH_MONTH_CLOSE, m where MON >= dateadd(month, -1, m.M) and %s group by ST")
SQL["score"] = ("ST", "with m as (select " + _MON + " M) select ST, " + ", ".join(
    "sum(iff(MON %s m.M, %s, 0)) %s_%s" % (op, f, f, suf) for op, suf in (("=", "M"), ("<", "L")) for f in ("N", "DONE", "PEND", "SCN", "ACT_SUM", "ACT_PAIR", "BGT_PAIR")) +
    ", to_varchar(max(m.M)) L, to_varchar(max(LAST_DT)) D from V2RETAIL.PULSE.V_RODASH_SCORECARD, m where MON >= dateadd(month, -1, m.M) and %s group by ST")
# 08-Dec-2026 HIGH STR C-ARTICLE card: per store, C-articles whose L7D sell-through (L7D sale qty / (L7D sale qty + stock now)) is 50 % or more
SQL["cstr"] = ("k.PLANT", "with s as (select PLANT, ARTICLE, sum(L7_QTY) Q, sum(L7_VALUE) V, max(L7_PERIOD) P from " + CART + " where ROW_KIND = 'SALE' and IN_L7 = 'Y' group by 1, 2),"
                          " k as (select PLANT, ARTICLE, greatest(max(STOCK_QTY), 0) S from " + CART + " where ROW_KIND = 'C-LIST' and PLANT_TYPE = 'STORE' group by 1, 2)"
                          " select k.PLANT, count_if(s.Q > 0) SOLD_ARTS, sum(coalesce(s.Q, 0)) L7_Q, count_if(s.Q > 0 and s.Q / (s.Q + k.S) >= 0.5) HI_ARTS,"
                          " sum(iff(s.Q > 0 and s.Q / (s.Q + k.S) >= 0.5, s.Q, 0)) HI_Q, sum(iff(s.Q > 0 and s.Q / (s.Q + k.S) >= 0.5, s.V, 0)) HI_V,"
                          " sum(iff(s.Q > 0 and s.Q / (s.Q + k.S) >= 0.5, k.S, 0)) HI_S, max(s.P) L"
                          " from k left join s on s.PLANT = k.PLANT and s.ARTICLE = k.ARTICLE where %s group by k.PLANT")
# 08-Dec-2026 GRT BGT VS ACT cards (user): SAP YWM_PRDNEW data = store PRD 0005 (PRD5), season S only (territory 2 filter on the page)
SQL["grts"] = ("STORE_CODE", "select * from (with v as (select * from " + PRD5 + "),"
                             " l as (select max(EVENT_DATE) L from v where ROW_TYPE = 'TD HU' and EVENT = 'DISPATCHED' and EVENT_DATE >= dateadd(day, -10, current_date())),"
                             " a as (select ARTICLE, max(SSN) SSN from v where ROW_TYPE = 'CLOSING' and SSN is not null group by 1),"
                             " m as (select MAJ_CAT, mode(SSN) SSN from v where ROW_TYPE = 'CLOSING' and SSN is not null group by 1),"
                             " c as (select STORE_CODE, sum(QTY) CL from v where ROW_TYPE = 'CLOSING' and SSN = 'S'"
                             " and CLOSING_DATE = (select max(CLOSING_DATE) from v where ROW_TYPE = 'CLOSING') group by 1),"
                             " d2 as (select v.STORE_CODE, sum(iff(v.EVENT_DATE = l.L, v.DISPATCHED_QTY, 0)) TD, sum(v.DISPATCHED_QTY) MTD"
                             " from v cross join l left join a on a.ARTICLE = v.ARTICLE left join m on m.MAJ_CAT = v.MAJ_CAT"
                             " where v.ROW_TYPE = 'TD HU' and v.EVENT = 'DISPATCHED' and v.EVENT_DATE between date_trunc('month', l.L) and l.L"
                             " and coalesce(a.SSN, m.SSN) = 'S' group by 1),"
                             # 10-Dec-2026 (user): BGT = season-S SAP MB52 stock (MARD) in 0001/0006/0017 on the 1st of the month, frozen per store
                             # (PULSE.RODASH_GRT_BGT_MB52, pulled per T2 store once a month, snowflake/grt-budget/02); DIM = days in the month
                             " b as (select STORE_CODE, BGT, Q0001, Q0006, Q0017 from V2RETAIL.PULSE.RODASH_GRT_BGT_MB52 where MON = (select date_trunc('month', L) from l))"
                             " select coalesce(c.STORE_CODE, d2.STORE_CODE, b.STORE_CODE) STORE_CODE, coalesce(c.CL, 0) CL, coalesce(d2.TD, 0) TD, coalesce(d2.MTD, 0) MTD,"
                             " b.BGT, b.Q0001, b.Q0006, b.Q0017, (select day(last_day(L)) from l) DIM, (select to_varchar(L) from l) L"
                             " from c full join d2 on d2.STORE_CODE = c.STORE_CODE full join b on b.STORE_CODE = coalesce(c.STORE_CODE, d2.STORE_CODE)) where %s")
# today's C-articles sold on the same date last year / last year's same month to date (article-level history, PULSE.V_RODASH_CART_LY)
SQL["cartly"] = ("PLANT", "select PLANT, LY_TD_Q, LY_TD_V, LY_MTD_Q, LY_MTD_V, LYD L from V2RETAIL.PULSE.V_RODASH_CART_LY where %s")
# 10-Dec-2026 (user): C-article transfer 0017 -> 0006 (C-ARTICLE REPORT tab 'Transfer 0017 -> 0006': REV_QTY / REV_MRP_VALUE of its TRF rows), TD = latest day, MTD
SQL["trf0617"] = ("PLANT", "with m as (select max(TRF_DATE) L from " + CART + " where ROW_KIND = 'TRF 0001-0017' and REV_QTY <> 0)"
                           " select PLANT, sum(iff(TRF_DATE = m.L, REV_QTY, 0)) TD_Q, sum(iff(TRF_DATE = m.L, REV_MRP_VALUE, 0)) TD_V,"
                           " sum(REV_QTY) MTD_Q, sum(REV_MRP_VALUE) MTD_V, to_varchar(max(m.L)) L from " + CART + ", m"
                           " where ROW_KIND = 'TRF 0001-0017' and TRF_DATE between date_trunc('month', m.L) and m.L and %s group by PLANT")
# 10-Dec-2026 (user): the dashboard shows ACTIVE stores only = MIS store status Active (OLD + NEW stores; not Closed / Upcoming).
# Read through PULSE.V_HR_RETAIL_ONE_LINER (its ST_STATUS = GOLD.V_MIS_NAV_STORE_STATUS, latest row per store): the service role reads the PULSE schema only
STM = "V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER"
ACTIVE_STATUS = ("ACTIVE",)
# 21-Dec-2026 STAFF DRESS card + report (rocards "sdress"): retail app checklist DAILY ATTENDANCE SUMMURY dress answers, PULSE.V_STAFF_DRESS_DAY
# (snowflake/staff-dress). TD = the latest day at least 100 stores filled (the day's checklist fills through the day); MTD = the 1st to TD.
# MTD sums staff-days (present / in uniform); the uniform BGT / dress available are stock-like and shown for TD only. E / EN / ED = TD filler.
SDRESS = "V2RETAIL.PULSE.V_STAFF_DRESS_DAY"
SQL["sdress"] = ("ST_CD", "with m as (select max(REPORT_DATE) L from (select REPORT_DATE from " + SDRESS + " where REPORT_DATE >= dateadd(day, -10, current_date())"
                          " group by 1 having count(*) >= 100))"
                          " select ST_CD, to_varchar(max(m.L)) L, count_if(REPORT_DATE = m.L) TD_F, count(*) MTD_F, day(max(m.L)) DAYS, " + ", ".join(
    "sum(iff(REPORT_DATE = m.L, coalesce(%s, 0), 0)) TD_%s" % (f, f) for f in ("UNIF_BGT", "DRESS_AVL", "TD_BGT", "PRES", "IN_UNIF", "WO_UNIF", "MG_UNIF_BGT", "MG_UNIF_ACT", "MG_IN_UNIF")) + ", " +
    ", ".join("sum(coalesce(%s, 0)) MTD_%s" % (f, f) for f in ("PRES", "IN_UNIF", "WO_UNIF", "MG_IN_UNIF")) +
    ", max(iff(REPORT_DATE = m.L, FILLED_ECODE, null)) E, max(iff(REPORT_DATE = m.L, FILLED_NAME, null)) EN, max(iff(REPORT_DATE = m.L, FILLED_DESIG, null)) ED"
    " from " + SDRESS + ", m where REPORT_DATE between date_trunc('month', m.L) and m.L and %s group by ST_CD")
# 23-Dec-2026 (user) STAFF DRESS card = one card, all to date (no TD / MTD): the retail app Staff Dress module (PULSE.V_STAFF_DRESS_LINES,
# copied every 2 hours; the STAFF DRESS DETAILS report, sdressx.py). Per store: GOT = staff rows received anything (a store with GOT > 0 has
# filled), received / budget summer, winter and blazer. "sdress" above (the attendance checklist dress answers) stays for the old figures.
SQL["sdressm"] = ("upper(trim(STORE_CODE))", "select upper(trim(STORE_CODE)) ST, to_varchar(max(_LOADED_AT)) L,"
                  " count_if(coalesce(SUMMER_ACT, 0) + coalesce(WINTER_ACT, 0) + coalesce(BLAZER_ACT, 0) > 0) GOT, " + ", ".join(
    "sum(coalesce(%s_%s, 0)) %s_%s" % (g, k, g[0], k) for g in ("SUMMER", "WINTER", "BLAZER") for k in ("BGT", "ACT")) +
    " from V2RETAIL.PULSE.V_STAFF_DRESS_LINES where %s group by 1")
# 22-Dec-2026 BARCODE ISSUE card (Retail Ops > HO > REPORT FORMAT > BARCODE ISSUE, bci.py): retail app Barcode Issue requests, PULSE.V_BARCODE_ISSUE
# (copied every 2 hours, snowflake/barcode-issue). Requests by the IST day raised: TD = yesterday IST (29-Dec-2026, was today), MTD = the 1st to TD.
# Per period: T total, NBC / WBC / BIL by issue type, and the request's step now (SM / LP / AUD / PAS / INV / CLO / RET / REJ).
BCI = "V2RETAIL.PULSE.V_BARCODE_ISSUE"
_BCI_F = [("T", "true"), ("NBC", "TAB = 'NBC'"), ("WBC", "TAB = 'WBC'"), ("BIL", "TAB = 'BILLING'"), ("SM", "STAGE = 'SM_PENDING'"),
          ("LP", "STAGE = 'LP_PENDING'"), ("AUD", "STAGE = 'AUDIT_PENDING'"), ("PAS", "STAGE = 'PASTING'"), ("INV", "STAGE = 'INVENTORY_PENDING'"),
          ("CLO", "STAGE = 'CLOSED'"), ("RET", "STAGE = 'RETURNED'"), ("REJ", "STAGE = 'REJECTED'")]
# 29-Dec-2026 (user: TD showed all zeros in the morning while the app had yesterday's requests): TD = yesterday IST, like the other
# cards (was today IST, empty until stores raise requests); MTD = the 1st of yesterday's month to yesterday
# 29-Dec-2026 (user): NBC / WBC / POS NOT SCAN ARTICLE (BILLING) cards, one per issue type, the current month only (the 1st of this month
# to today IST, today's requests included): CM_<type>_<field>, C = today
_BCI_CM = [(t, "TAB = '%s'" % v) for t, v in (("NBC", "NBC"), ("WBC", "WBC"), ("BIL", "BILLING"))]
SQL["bci"] = ("STORE_CODE", "with m as (select dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date) L,"
                            " convert_timezone('Asia/Kolkata', current_timestamp())::date C)"
                            " select STORE_CODE, to_varchar(max(m.L)) L, to_varchar(max(m.C)) C, " + ", ".join(
    "count_if(RAISED_DATE = m.L and %s) TD_%s, count_if(RAISED_DATE <= m.L and %s) MTD_%s" % (c, f, c, f) for f, c in _BCI_F) + ", " + ", ".join(
    "count_if(RAISED_DATE >= date_trunc('month', m.C) and %s and %s) CM_%s_%s" % (tc, c, t, f)
    for t, tc in _BCI_CM for f, c in _BCI_F if f not in ("NBC", "WBC", "BIL")) +
    " from " + BCI + ", m where RAISED_DATE between date_trunc('month', m.L) and m.C and %s group by STORE_CODE")
# 23-Dec-2026 MERCHANDISE ISSUES card (Retail Ops > HO > ISSUE TRACKER > MERCHANDISE ISSUES, miss.py): the Karma issues that went to B&M SUPPORT
# (PULSE.KISS_ISSUES, CATEGORY = 'B&M SUPPORT'; Karma copy daily ~04:00 IST) by the day created: TD = the copy's latest day, MTD = the 1st to TD.
# Per period: T raised, and their status now PEN (pending = to do) / WIP (in progress) / DONE (completed), OVA = open and older than 2 days.
MISS = "V2RETAIL.PULSE.KISS_ISSUES"
_MISS_F = [("T", "true"), ("PEN", "C003 = 'Pending'"), ("WIP", "C003 = 'In Progress'"), ("DONE", "C003 = 'Completed'"),
           ("OVA", "C003 in ('Pending', 'In Progress') and try_to_number(C019) > 2")]
SQL["miss"] = ("upper(trim(C004))", "with m as (select max(try_to_date(C002, 'DD-Mon-YYYY')) L from " + MISS + "),"
                                    " t as (select *, try_to_date(C002, 'DD-Mon-YYYY') D from " + MISS + " where C006 = 'B&M SUPPORT')"
                                    " select upper(trim(C004)) ST, coalesce(nullif(upper(trim(C011)), ''), '(BLANK)') SC, to_varchar(max(m.L)) L, " + ", ".join(
    "count_if(D = m.L and %s) TD_%s, count_if(D >= date_trunc('month', m.L) and %s) MTD_%s, count_if(%s) ALL_%s" % (c, f, c, f, c, f) for f, c in _MISS_F) +
    " from t, m where D <= m.L and %s group by 1, 2")   # 29-Dec-2026 (user): ALL_ = every issue to date (MERCHANDISE ISSUES · SUB CAT card)   # 23-Dec-2026: a row per store and SUB CAT (card tab)
# 24-Dec-2026 CM VISIT STORE card (+ report rocards "cmv", HO > CM VISIT): retail app Karma checklists CM VISIT CHECKLIST DAY 1 / DAY 2
# (the cluster manager at a store: DAY 1, then DAY 2 there the next day), PULSE.V_CM_VISIT (snowflake/cm-visit; Karma copy daily).
# TD = the copy's latest day, MTD = the 1st to TD. Per store and period: V visited (any checklist), D1 / D2 checklists, P = DAY 1 with its
# DAY 2, M1 / X1 and M2 / X2 = marks got / max marks of DAY 1 and DAY 2, E = the e-codes that visited (comma list, the card counts CMs).
# LD / LE / LN = the store's last visit this month and who made it (store sheet of the report).
CMV = "V2RETAIL.PULSE.V_CM_VISIT"
_CMV_F = [("D1", "count_if(DAY_NO = 1%s)"), ("D2", "count_if(DAY_NO = 2%s)"), ("P", "count_if(DAY_NO = 1 and HAS_D2%s)"),
          ("M1", "sum(iff(DAY_NO = 1%s, MARKS, 0))"), ("X1", "sum(iff(DAY_NO = 1%s, MAX_MARKS, 0))"),
          ("M2", "sum(iff(DAY_NO = 2%s, MARKS, 0))"), ("X2", "sum(iff(DAY_NO = 2%s, MAX_MARKS, 0))")]
SQL["cmv"] = ("ST_CD", "with m as (select max(REPORT_DATE) L from " + CMV + " where REPORT_DATE <= convert_timezone('Asia/Kolkata', current_timestamp())::date)"
                       " select ST_CD, to_varchar(max(m.L)) L, " + ", ".join(
    (c % " and REPORT_DATE = m.L") + " TD_" + f + ", " + (c % "") + " MTD_" + f for f, c in _CMV_F) +
    ", iff(count_if(REPORT_DATE = m.L) > 0, 1, 0) TD_V, 1 MTD_V,"
    " listagg(distinct iff(REPORT_DATE = m.L, ECODE, null), ',') TD_E, listagg(distinct ECODE, ',') MTD_E,"
    " to_varchar(max(REPORT_DATE)) LD, max_by(ECODE, SUBMITTED_AT_IST) LE, max_by(EMP_NAME, SUBMITTED_AT_IST) LN"
    " from " + CMV + ", m where ST_CD is not null and REPORT_DATE between date_trunc('month', m.L) and m.L and %s group by ST_CD")
# 24-Dec-2026 DISCOUNT TABLE card (Retail Ops > HO > REPORT FORMAT > DISCOUNT TABLE, dti.py): retail app Karma checklist DISCOUNT TABLE
# IMPLEMENTATION, PULSE.V_DISCOUNT_TABLE_SUBS / V_DISCOUNT_TABLE_STORES (copied every 2 hours, snowflake/discount-table). By the IST day
# submitted, as the report: TD = today IST, MTD = the 1st to today. Per store: A = assigned to the checklist, C = checklists, F = filled (1/0),
# NF = assigned and not filled, TT / PT = filled with temporary / permanent discount table numbers.
DTI_S, DTI_A = "V2RETAIL.PULSE.V_DISCOUNT_TABLE_SUBS", "V2RETAIL.PULSE.V_DISCOUNT_TABLE_STORES"
SQL["dti"] = ("STORE_CODE", "with m as (select convert_timezone('Asia/Kolkata', current_timestamp())::date L),"
              " s as (select STORE_CODE, SUBMIT_DATE D, contains(coalesce(TEMP_OPTIONS, ''), '\"value\"') TT,"
              " contains(coalesce(PERM_OPTIONS, ''), '\"value\"') PT from " + DTI_S + ", m where SUBMIT_DATE between date_trunc('month', m.L) and m.L),"
              " k as (select STORE_CODE from " + DTI_A + " union select STORE_CODE from s),"
              " x as (select k.STORE_CODE, iff(a.STORE_CODE is null, 0, 1) A from k left join " + DTI_A + " a on a.STORE_CODE = k.STORE_CODE)"
              " select * from (select x.STORE_CODE, to_varchar(max(m.L)) L, max(x.A) TD_A, max(x.A) MTD_A,"
              " count_if(s.D = m.L) TD_C, count(s.D) MTD_C, iff(count_if(s.D = m.L) > 0, 1, 0) TD_F, iff(count(s.D) > 0, 1, 0) MTD_F,"
              " iff(max(x.A) = 1 and count_if(s.D = m.L) = 0, 1, 0) TD_NF, iff(max(x.A) = 1 and count(s.D) = 0, 1, 0) MTD_NF,"
              " iff(count_if(s.D = m.L and s.TT) > 0, 1, 0) TD_TT, iff(count_if(s.TT) > 0, 1, 0) MTD_TT,"
              " iff(count_if(s.D = m.L and s.PT) > 0, 1, 0) TD_PT, iff(count_if(s.PT) > 0, 1, 0) MTD_PT"
              " from x cross join m left join s on s.STORE_CODE = x.STORE_CODE group by x.STORE_CODE) where %s")
SQL["active"] = ("upper(trim(ST_CD))","select upper(trim(ST_CD)) ST, max(upper(trim(ST_STATUS))) S from " + STM + " where %s group by 1")
KEYS = {"dti": "STORE_CODE", "cmv": "ST_CD", "sdressm": "ST", "miss": "ST", "bci": "STORE_CODE", "sdress": "ST_CD", "trf0617": "PLANT", "active": "ST", "grts": "STORE_CODE", "v02s": "ST_CD", "mgrsc": "ST", "cstr": "PLANT", "rxld": "STORE_CODE", "cartly": "PLANT", "names": None, "cctv": "ST", "cctvm": "ST", "mclose": "ST", "score": "ST", "stock": "STORE_CODE", "v01": "ST_CD", "v02": "ST_CD", "rxl": "STORE_CODE", "mrst": "ST_CD", "cart": "PLANT", "ssn": "ST_CD", "prd0005": "STORE_CODE", "joined": "ST_CD", "gaprel": "ST_CD"}
ACCESS = {"mrst": (MRST, "MRST one liner"), "cart": (CART, "C-article report"), "trf0617": (CART, "C-article report"), "cstr": (CART, "C-article report"), "ssn": (HERO, "hero sales report"),
          "prd0005": (PRD5, "store 0005 PRD report"), "grts": (PRD5, "store 0005 PRD report"), "joined": (EMP, "HR employee master"), "stock": (INV, "MIS stock report"),
          "v01": (V01, "V01 pending report"), "v02": (INV, "MIS stock report"), "v02s": (INV, "MIS stock report")}


def _view_access(ctx: Ctx, view: str, what: str):
    """The BI dataset over a PULSE view decides who may read it through the dashboard (403 otherwise)."""
    with db.tx() as cur:
        cur.execute("select * from bi.dataset where upper(source_object) like %s order by (status = 'live') desc limit 1",
                    ("%." + view.split(".")[-1],))
        d = cur.fetchone()
    if d and not bi._dataset_visible(d, ctx):
        raise HTTPException(403, "No access to the %s." % what)


def _access(ctx: Ctx, k: str):
    if k in ("rxl", "rxld"):
        rxl._access(ctx)
    elif k in ACCESS:
        _view_access(ctx, *ACCESS[k])


_REPORT_URL = {"at": 0.0, "url": None}


def _mrst_report():
    """The library report named like MRST ONE LINER, for the dashboard's "Open full report" link (None when there is none)."""
    if _time.time() - _REPORT_URL["at"] < 3600:
        return _REPORT_URL["url"]
    try:
        with db.tx() as cur:
            cur.execute("select code from rpt.report where name ilike %s order by name limit 1", ("%MRST%ONE%LINER%",))
            r = cur.fetchone()
        _REPORT_URL["url"] = "/reports/view/%s" % r["code"] if r else None
    except Exception:  # noqa: BLE001
        _REPORT_URL["url"] = None
    _REPORT_URL["at"] = _time.time()
    return _REPORT_URL["url"]


def _one(k, ctx):
    """A single dataset for the caller, live (cached by the gateway)."""
    _access(ctx, k)
    binds = {}
    col, sql = SQL[k]
    cond, skey = rxl._scope(ctx, binds, col)
    rows, cached = rxl._run("rodash:" + k, sql % cond, binds, [k, skey], ctx)
    return rows, cached


def _date_of(rows):
    return next((r.get(c) for r in rows for c in ("L", "D", "AS_OF") if r.get(c)), None)


@router.get("/mrst")
def mrst(ctx: Ctx = Depends(VIEW)):
    rows, cached = _one("mrst", ctx)
    return {"data": {"as_of": _date_of(rows), "stores": rows, "report_url": _mrst_report(), "cached_at": cached}}


@router.get("/cart")
def cart(ctx: Ctx = Depends(VIEW)):
    rows, cached = _one("cart", ctx)
    return {"data": {"stores": rows, "td_date": max((r["TD_DATE"] for r in rows if r.get("TD_DATE")), default=None), "cached_at": cached}}


@router.get("/ssn")
def ssn(ctx: Ctx = Depends(VIEW)):
    rows, cached = _one("ssn", ctx)
    return {"data": {"stores": rows, "date": _date_of(rows), "cached_at": cached}}


@router.get("/prd0005")
def prd0005(ctx: Ctx = Depends(VIEW)):
    rows, cached = _one("prd0005", ctx)
    return {"data": {"stores": rows, "date": _date_of(rows), "cached_at": cached}}


@router.get("/joined")
def joined(ctx: Ctx = Depends(VIEW)):
    rows, cached = _one("joined", ctx)
    return {"data": {"stores": rows, "date": _date_of(rows), "cached_at": cached}}


@router.get("/gaprel")
def gaprel(ctx: Ctx = Depends(VIEW)):
    rows, cached = _one("gaprel", ctx)
    return {"data": {"stores": rows, "reports": [g[0] for g in GAP_REPORTS], "date": _date_of(rows), "cached_at": cached}}


# ── the bundle: every dataset for ALL stores, in memory, rebuilt in the background (stale-while-revalidate)
REFRESH = 600
_B = {"at": 0.0, "data": None, "busy": False}
_BL = threading.Lock()


# 09-Dec-2026: V01 reads dynamic tables refreshed hourly by GOLD.TASK_LQUA_V01_SDC_INTRADAY. The change token of
# PULSE.V_RODASH_V01_SSN does not move when they refresh, so its cached answer lived 12 h (VERSIONED_TTL) and the live
# card showed old numbers. A 15-minute slot in its cache key makes it re-read at least every 15 minutes.
LIVE = {"v01", "grts"}   # 10-Dec-2026: grts too - its frozen MB52 BGT table changes without moving the 0005 mart token


def _q(code, sql, binds=None):
    key = ["bundle", code, sql]
    if code in LIVE:
        key.append(int(_time.time() // 900))
    res = _gw.run_sql("rodash:" + code, sql, binds or {}, key, None, cache_seconds=300, max_rows=200000,
                      bucket="bi", limit=900)
    names = [str(c).upper() for c in res["columns"]]
    return [dict(zip(names, r)) for r in res["rows"]]


def _rxl_last(mon=None):
    """The TD date: the latest sale date (current), or a past month's last day with sale (month picker, 08-Dec-2026)."""
    if not mon:
        m = _q("rxl-meta", "select to_varchar(max(LAST_SALE_DATE)) L from %s where SALES_DATE >= dateadd(day, -7, current_date())" % rxl.V)
    else:
        m = _q("rxl-meta-" + mon, "select to_varchar(max(SALES_DATE)) L from %s where SALES_DATE between %%(f)s::date and last_day(%%(f)s::date) and SALE_V <> 0" % rxl.V,
               {"f": mon + "-01"})
    return m[0]["L"] if m and m[0]["L"] else None


def _b_rxl(L=None):
    L = L or _rxl_last()
    if not L:
        return {"date": None, "stores": []}
    f1 = _date.fromisoformat(L).replace(day=1).isoformat()
    sql = "select STORE_CODE, %s, %s from %s where SALES_DATE between %%(f)s::date and %%(t)s::date group by STORE_CODE" % (rxl.ATTRS, rxl.SUMS, rxl.V)
    by = {}
    for pre, rows in (("TD_", _q("rxl-td-" + L, sql, {"f": L, "t": L})), ("MTD_", _q("rxl-mtd-" + f1 + "-" + L, sql, {"f": f1, "t": L}))):
        for r in rows:
            o = by.setdefault(r["STORE_CODE"], {"STORE_CODE": r["STORE_CODE"], "STORE_NAME": r.get("STORE_NAME"), "STATE": r.get("STATE"),
                                                 "ZONE": r.get("ZONE"), "CLUSTER": r.get("CLUSTER")})
            for f in ("MONTH_BUDGET", "BUDGET", "ACTUAL", "ACTUAL_BGT", "BUDGET_ACH", "LYSP", "GM", "SSCY", "SSLY", "QTY", "AREA_DAY", "AREA_BDAY"):
                o[pre + f] = r.get(f)
            if r.get("OPENING_DATE"):
                o["OPENING_DATE"] = r.get("OPENING_DATE")
    # 08-Dec-2026 (user): LYSD / LYSP = the same weekday last year (364 days back, Mon vs Mon), not the calendar date; same store =
    # opened on or before that last-year day and had sale on it. LWSD = 7 days back, LMTD = last month's same dates.
    # YTD (from 1-Apr) sale / GM / area-days for PSF; AREA_SQFT = the store's area on the TD date.
    d0 = _date.fromisoformat(L)
    fy = _date(d0.year if d0.month >= 4 else d0.year - 1, 4, 1).isoformat()
    shift = ("select STORE_CODE, sum(SALE_V) S, sum(GM_V) G from %s where SALES_DATE between %s and %s group by 1")
    legs = {"TD_LYW": ("dateadd(day, -364, %(f)s::date)", "dateadd(day, -364, %(t)s::date)", L, L),
            "MTD_LYW": ("dateadd(day, -364, %(f)s::date)", "dateadd(day, -364, %(t)s::date)", f1, L),
            "TD_LW": ("dateadd(day, -7, %(f)s::date)", "dateadd(day, -7, %(t)s::date)", L, L),
            "MTD_LM": ("dateadd(month, -1, %(f)s::date)", "dateadd(month, -1, %(t)s::date)", f1, L)}
    for k, (a, b, f, tt) in legs.items():
        for r in _q("rxl-" + k.lower() + "-" + f + "-" + tt, shift % (rxl.V, a, b), {"f": f, "t": tt}):
            o = by.get(r["STORE_CODE"])
            if o is not None:
                o[k], o[k + "_GM"] = r.get("S"), r.get("G")
    for r in _q("rxl-ytd-" + fy + "-" + L, sql, {"f": fy, "t": L}):
        o = by.get(r["STORE_CODE"])
        if o is not None:
            for f in ("ACTUAL", "GM", "AREA_DAY", "BUDGET"):
                o["YTD_" + f] = r.get(f)
    # 10-Dec-2026 (user): last financial year's sale (1-Apr to 31-Mar) and last FY to the same date (growth of this FY's YTD)
    lfy = _date(int(fy[:4]) - 1, 4, 1)
    try:
        ly_to = d0.replace(year=d0.year - 1)
    except ValueError:   # 29-Feb
        ly_to = d0.replace(year=d0.year - 1, day=28)
    lfy_sql = ("select STORE_CODE, max(STORE_NAME) STORE_NAME, max(STATE) STATE, max(ZONE_CODE) ZONE, max(CLUSTER_CODE) CLUSTER, sum(SALE_V) S,"
               " sum(iff(SALES_DATE <= %%(y)s::date, SALE_V, 0)) Y from %s where SALES_DATE between %%(f)s::date and %%(t)s::date group by 1" % rxl.V)
    for r in _q("rxl-lfy-" + lfy.isoformat() + "-" + ly_to.isoformat(), lfy_sql,
                {"f": lfy.isoformat(), "t": _date(lfy.year + 1, 3, 31).isoformat(), "y": ly_to.isoformat()}):
        o = by.get(r["STORE_CODE"])
        if o is None:   # a store with sale last FY but none this month still counts in last FY's total
            o = by.setdefault(r["STORE_CODE"], {"STORE_CODE": r["STORE_CODE"], "STORE_NAME": r.get("STORE_NAME"), "STATE": r.get("STATE"),
                                                "ZONE": r.get("ZONE"), "CLUSTER": r.get("CLUSTER")})
        o["LFY_ACTUAL"], o["LFYTD_ACTUAL"] = r.get("S"), r.get("Y")
    for r in _q("rxl-area-" + L, "select STORE_CODE, max(AREA_SQFT) A from %s where SALES_DATE = %%(t)s::date group by 1" % rxl.V, {"t": L}):
        o = by.get(r["STORE_CODE"])
        if o is not None:
            o["AREA_SQFT"] = r.get("A")
    for pre, lyd in (("TD_", (d0.toordinal() - 364)), ("MTD_", (_date.fromisoformat(f1).toordinal() - 364))):
        lyd = _date.fromordinal(lyd).isoformat()
        for o in by.values():
            ly = o.get(pre + "LYW")
            o[pre + "LYSP"], o[pre + "LY_GM"] = ly, o.get(pre + "LYW_GM")
            ss = bool(ly) and float(ly) > 0 and str(o.get("OPENING_DATE") or "9999")[:10] <= lyd
            o[pre + "SSCY"], o[pre + "SSLY"] = (o.get(pre + "ACTUAL"), ly) if ss else (None, None)
    return {"date": L, "stores": list(by.values()), "ly_date": _date.fromordinal(d0.toordinal() - 364).isoformat(), "fy": fy,
            "lfy": lfy.isoformat(), "ly_to": ly_to.isoformat()}


def _b_rxld(L=None):
    """Day-wise sale of the month (08-Dec-2026): per store and day this month (and 7 days before it) + the weekday-aligned days last year."""
    L = L or _rxl_last()
    if not L:
        return {"date": None, "stores": []}
    f1 = _date.fromisoformat(L).replace(day=1).isoformat()
    rows = _q("rxl-day-" + L, "select STORE_CODE, to_varchar(SALES_DATE) D, sum(SALE_V) S, sum(BUDGET_V) B from %s"
                              " where SALES_DATE between dateadd(day, -7, %%(f)s::date) and %%(t)s::date"
                              " or SALES_DATE between dateadd(day, -364, %%(f)s::date) and dateadd(day, -364, %%(t)s::date) group by 1, 2" % rxl.V,
              {"f": f1, "t": L})
    return {"date": L, "stores": rows}


def _b_one(k):
    rows = _q(k, SQL[k][1] % "1=1")
    return {"date": _date_of(rows), "stores": rows}


def _build():
    out = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {"rxl": ex.submit(_b_rxl), "rxld": ex.submit(_b_rxld)}
        for k in SQL:
            futs[k] = ex.submit(_b_one, k)
        for k, f in futs.items():
            try:
                out[k] = f.result()
            except Exception as e:  # noqa: BLE001 - one source down must not empty the others
                print("rodash %s failed: %s: %s" % (k, type(e).__name__, str(e)[:300]), flush=True)
                out[k] = {"error": "This source could not be read just now (%s)." % str(e)[:120], "stores": []}
    out["built_at"] = _time.strftime("%Y-%m-%d %H:%M:%S")
    return out


def _refresh():
    try:
        t0 = _time.time()
        data = _build()
        print("rodash bundle built in %.1fs: %s" % (_time.time() - t0, ", ".join("%s=%d%s" % (k, len(v.get("stores") or []), " ERR" if v.get("error") else "")
                                                                           for k, v in data.items() if isinstance(v, dict))), flush=True)
        with _BL:
            _B["data"], _B["at"] = data, _time.time()
    finally:
        _B["busy"] = False


def _bundle_all():
    with _BL:
        data, age = _B["data"], _time.time() - _B["at"]
        start = age > REFRESH and not _B["busy"]
        if start:
            _B["busy"] = True
    if data is None:   # the very first build after a start: this caller waits for it
        if start:
            _refresh()
        else:
            for _ in range(400):
                if _B["data"] is not None or not _B["busy"]:
                    break
                _time.sleep(0.3)
        return _B["data"] or {}
    if start:
        threading.Thread(target=_refresh, daemon=True, name="rodash-refresh").start()
    return data


def _prewarm():
    """Build at start (30 s after) and keep it fresh, so no page load waits for Snowflake."""
    _time.sleep(30)
    while True:
        try:
            with _BL:
                go = not _B["busy"]
                if go:
                    _B["busy"] = True
            if go:
                _refresh()
        except Exception:  # noqa: BLE001
            pass
        _time.sleep(REFRESH - 60)


threading.Thread(target=_prewarm, daemon=True, name="rodash-prewarm").start()


_HIST = {}
_HIST_LOCK = threading.Lock()


def _active_set(data=None):
    """Codes of the active stores (MIS store status ACTIVE), or None when the master could not be read (then nothing is cut)."""
    data = data if data is not None else (_B["data"] or _bundle_all())
    rows = (data.get("active") or {}).get("stores") or []
    s = {str(r.get("ST") or "").strip().upper() for r in rows if str(r.get("S") or "").strip().upper() in ACTIVE_STATUS}
    return s or None


@router.get("/rxl-month")
def rxl_month(request: Request, m: str, ctx: Ctx = Depends(VIEW)):
    """Month picker (08-Dec-2026): the RXL sale datasets (rxl + rxld) of a past month - TD = its last day with sale, MTD = the whole month,
    last year = the same weekdays (364 days back). Kept 30 min in memory per month; rows limited to the caller's stores."""
    import re as _re
    if not _re.fullmatch(r"\d{4}-\d{2}", m or ""):
        raise HTTPException(400, "Month must be YYYY-MM.")
    first = _date.fromisoformat(m + "-01")
    if first < rxl.FIRST_DAY.replace(day=1) or first > _date.today():
        raise HTTPException(400, "Month out of range (from %s)." % rxl.FIRST_DAY.strftime("%b-%Y"))
    rxl._access(ctx)
    with _HIST_LOCK:
        h = _HIST.get(m)
    if not h or _time.time() - h["at"] > 1800:
        L = _rxl_last(m)
        if not L:
            raise HTTPException(404, "No sale in %s." % first.strftime("%b-%Y"))
        h = {"at": _time.time(), "rxl": _b_rxl(L), "rxld": _b_rxld(L)}
        with _HIST_LOCK:
            _HIST[m] = h
    sites = None if ctx.scope.all else {str(s).strip().upper() for s in (ctx.scope.sites or [])}
    act = _active_set()
    out = {}
    for k in ("rxl", "rxld"):
        v = h[k]
        rows = v.get("stores") or []
        if sites is not None:
            rows = [r for r in rows if str(r.get("STORE_CODE") or "").strip().upper() in sites]
        if act is not None:
            rows = [r for r in rows if str(r.get("STORE_CODE") or "").strip().upper() in act]
        out[k] = {"date": v.get("date"), "stores": rows, "ly_date": v.get("ly_date"), "fy": v.get("fy"), "lfy": v.get("lfy"), "ly_to": v.get("ly_to")}
    body = _json.dumps({"data": out}, default=str, separators=(",", ":")).encode()
    if "gzip" in (request.headers.get("accept-encoding") or ""):
        return Response(gzip.compress(body, 5), media_type="application/json", headers={"Content-Encoding": "gzip", "Cache-Control": "no-store"})
    return Response(body, media_type="application/json", headers={"Cache-Control": "no-store"})


@router.get("/rxl-date")
def rxl_date(request: Request, d: str, ctx: Ctx = Depends(VIEW)):
    """Date picker (14-Dec-2026, user: replaces the month picker): the RXL sale datasets (rxl + rxld) for a picked day - TD = that day,
    MTD = the 1st of its month to that day, last year = the same weekdays (364 days back). 404 when the day has no sale (yet).
    Kept 30 min in memory per day; rows limited to the caller's (active) stores."""
    import re as _re
    if not _re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or ""):
        raise HTTPException(400, "Date must be YYYY-MM-DD.")
    try:
        day = _date.fromisoformat(d)
    except ValueError:
        raise HTTPException(400, "Not a date.")
    if day < rxl.FIRST_DAY or day > _date.today():
        raise HTTPException(400, "Date out of range (from %s to today)." % rxl.FIRST_DAY.strftime("%d-%b-%Y"))
    rxl._access(ctx)
    key = "D" + d
    with _HIST_LOCK:
        h = _HIST.get(key)
    if not h or _time.time() - h["at"] > 1800:
        n = _q("rxl-has-" + d + "-" + str(int(_time.time() // 900)),
               "select count(*) N from %s where SALES_DATE = %%(d)s::date and SALE_V <> 0" % rxl.V, {"d": d})
        if not n or not n[0]["N"]:
            raise HTTPException(404, "No sale on %s yet. Pick an earlier date." % day.strftime("%d-%b-%Y"))
        h = {"at": _time.time(), "rxl": _b_rxl(d), "rxld": _b_rxld(d)}
        with _HIST_LOCK:
            if len(_HIST) > 60:
                _HIST.clear()
            _HIST[key] = h
    sites = None if ctx.scope.all else {str(s).strip().upper() for s in (ctx.scope.sites or [])}
    act = _active_set()
    out = {}
    for k in ("rxl", "rxld"):
        v = h[k]
        rows = v.get("stores") or []
        if sites is not None:
            rows = [r for r in rows if str(r.get("STORE_CODE") or "").strip().upper() in sites]
        if act is not None:
            rows = [r for r in rows if str(r.get("STORE_CODE") or "").strip().upper() in act]
        out[k] = {"date": v.get("date"), "stores": rows, "ly_date": v.get("ly_date"), "fy": v.get("fy"), "lfy": v.get("lfy"), "ly_to": v.get("ly_to")}
    body = _json.dumps({"data": out}, default=str, separators=(",", ":")).encode()
    if "gzip" in (request.headers.get("accept-encoding") or ""):
        return Response(gzip.compress(body, 5), media_type="application/json", headers={"Content-Encoding": "gzip", "Cache-Control": "no-store"})
    return Response(body, media_type="application/json", headers={"Cache-Control": "no-store"})


# 14-Dec-2026 (user): ZM, CM and territory-head Yes/No from the Karma (issue tracker) app, a card after Emp Wise Yes/No.
# Roster = the Karma employee snapshot (PULSE.V_RODASH_KMYN_ROSTER), filled = Karma Yes/No lines that day (PULSE.V_RODASH_KMYN_DAY).
# Karma is filled Monday to Friday: T-1D = the last weekday up to the picked date, L7D / MTD count weekdays only.
KMYN_COLS = [("ZONE", "text", ["ZONE"]), ("ZM NAME", "text", ["ZONE"]), ("GROUP", "text", ["ZONE"]),
             ("EMP COUNT", "num", ["EMPLOYEES"]), ("EMP Y (T-1D)", "num", ["EMPLOYEES"]), ("EMP N (T-1D)", "num", ["EMPLOYEES"]),
             ("T-1D", "pct", ["YES/NO FILLED %"]), ("L7D", "pct", ["YES/NO FILLED %"]), ("MTD", "pct", ["YES/NO FILLED %"]),
             ("YES (MTD)", "num", ["ITEMS"]), ("NO (MTD)", "num", ["ITEMS"])]
KMYN_GROUPS = ("ZM", "CM", "TERRITORY HEAD")


def _kmyn_day(d):
    if not d:
        return _date.fromordinal(_date.today().toordinal() - 1)
    try:
        return _date.fromisoformat(d)
    except ValueError:
        raise HTTPException(400, "Date must be YYYY-MM-DD.")


def _kmyn(day):
    """The SUMMARY rows: zone x group (ZM / CM / TERRITORY HEAD / ALL) and PAN INDIA x group."""
    from datetime import timedelta as _td
    wd = lambda x: x.weekday() < 5
    t1 = day
    while not wd(t1):
        t1 -= _td(days=1)
    first = day.replace(day=1)
    l7 = [day - _td(days=k) for k in range(7) if wd(day - _td(days=k))]
    mtd = [first + _td(days=k) for k in range((day - first).days + 1) if wd(first + _td(days=k))]
    lo = min([first, t1] + l7)
    ds = day.isoformat()
    ros = _q("kmyn-ros-" + ds, "select E_CODE, EMP_NAME, GRP, SUB_DEPT_2 ZONE from PULSE.V_RODASH_KMYN_ROSTER where REPORT_DATE = "
             "(select max(REPORT_DATE) from PULSE.V_RODASH_KMYN_ROSTER where REPORT_DATE <= dateadd(day, 1, %(d)s::date))", {"d": ds})
    days = _q("kmyn-day-" + lo.isoformat() + "-" + ds, "select E_CODE, to_varchar(ACT_DATE) D, YES_ITEMS Y, NO_ITEMS N from PULSE.V_RODASH_KMYN_DAY "
              "where ACT_DATE between %(f)s::date and %(t)s::date", {"f": lo.isoformat(), "t": ds})
    filled, items = {}, {}
    for r in days:
        filled.setdefault(r["E_CODE"], set()).add(r["D"])
        if first.isoformat() <= r["D"] <= ds:
            y, n = items.get(r["E_CODE"], (0, 0))
            items[r["E_CODE"]] = (y + int(r["Y"] or 0), n + int(r["N"] or 0))
    zm = {}
    for r in ros:
        if r["GRP"] == "ZM" and r["ZONE"] and r["EMP_NAME"] and r["EMP_NAME"] not in zm.setdefault(r["ZONE"], []):
            zm[r["ZONE"]].append(r["EMP_NAME"])
    agg = {}
    for r in ros:
        e, f = r["E_CODE"], filled.get(r["E_CODE"], set())
        zone = r["ZONE"] or "-"
        for key in ((zone, r["GRP"]), (zone, "ALL"), ("PAN INDIA", r["GRP"]), ("PAN INDIA", "ALL")):
            a = agg.setdefault(key, [0, 0, 0, 0, 0, 0, 0, 0])
            a[0] += 1
            a[1] += 1 if t1.isoformat() in f else 0
            a[2] += sum(1 for x in l7 if x.isoformat() in f)
            a[3] += len(l7)
            a[4] += sum(1 for x in mtd if x.isoformat() in f)
            a[5] += len(mtd)
            a[6] += items.get(e, (0, 0))[0]
            a[7] += items.get(e, (0, 0))[1]
    order = {g: i for i, g in enumerate(KMYN_GROUPS + ("ALL",))}
    keys = sorted(agg, key=lambda k: (k[0] != "PAN INDIA", k[0], order.get(k[1], 9)))   # PAN INDIA first: the card takes its role order from the first rows
    rows = []
    for z, g in keys:
        a = agg[(z, g)]
        rows.append([z, " / ".join(sorted(zm.get(z, []))), g, a[0], a[1], a[0] - a[1], a[1] / a[0] if a[0] else None,
                     a[2] / a[3] if a[3] else None, a[4] / a[5] if a[5] else None, a[6], a[7]])
    return rows, t1


@router.get("/kmyn")
def kmyn_meta(d: str = "", ctx: Ctx = Depends(VIEW)):
    day = _kmyn_day(d)
    t1 = day
    while t1.weekday() >= 5:
        t1 = _date.fromordinal(t1.toordinal() - 1)
    return {"source": "Karma (issue tracker) app Yes/No via Snowflake", "loaded_at": "", "date": day.isoformat(),
            "report": {"td": t1.strftime("%d-%b-%Y")}, "sheets": [{"key": "SUMMARY", "sheet": "SUMMARY", "kind": "detail", "title": "ZM / CM / Territory Yes/No"}]}


@router.get("/kmyn/{sheet}")
def kmyn_sheet(sheet: str, d: str = "", ctx: Ctx = Depends(VIEW)):
    if sheet.upper() != "SUMMARY":
        raise HTTPException(404, "No such sheet.")
    rows, t1 = _kmyn(_kmyn_day(d))
    cols = [{"col": "C%03d" % (i + 1), "name": n, "fmt": f, "groups": g} for i, (n, f, g) in enumerate(KMYN_COLS)]
    return {"key": "SUMMARY", "sheet": "SUMMARY", "title": "ZM / CM / Territory Yes/No (Karma) - T-1D " + t1.strftime("%d-%b-%Y"),
            "kind": "detail", "depth": 1, "columns": cols, "rows": rows, "total": len(rows), "offset": 0, "page_rows": len(rows),
            "level": "", "hide": [], "subtotal": None}


# 15-Dec-2026 (user, point 6): Emp Wise Yes/No cluster wise - PULSE.EYN_EMP (the EMP WISE sheet) summed per cluster x group as the
# report's SUMMARY sheet sums zones: EMP Y / N = staff with MTD filled = / < expected, compliance % = filled / expected (T-1D, L7D, MTD)
EYNCL_COLS = [("ZONE", "text", ["CLUSTER"]), ("ZM NAME", "text", ["CLUSTER"]), ("CLUSTER", "text", ["CLUSTER"]), ("CM NAME", "text", ["CLUSTER"]),
              ("GROUP", "text", ["CLUSTER"]), ("EMP COUNT", "num", ["EMPLOYEES"]), ("EMP Y (MTD)", "num", ["EMPLOYEES"]),
              ("EMP N (MTD)", "num", ["EMPLOYEES"]), ("EMP Y %", "pct", ["EMPLOYEES"]), ("T-1D", "pct", ["YES/NO COMPLIANCE %"]),
              ("L7D", "pct", ["YES/NO COMPLIANCE %"]), ("MTD", "pct", ["YES/NO COMPLIANCE %"])]
EYN_GROUPS = ("ALL", "SM", "ASM", "FM", "LOBM", "LP", "ELECTRICIAN", "OTHER")


@router.get("/eyncl")
def eyncl_meta(ctx: Ctx = Depends(VIEW)):
    return {"source": "Emp Wise Yes/No (PULSE.EYN_EMP), cluster wise", "loaded_at": "", "report": {},
            "sheets": [{"key": "CLUSTER", "sheet": "CLUSTER", "kind": "detail", "title": "Emp Wise Yes/No - cluster wise"}]}


@router.get("/eyncl/{sheet}")
def eyncl_sheet(sheet: str, ctx: Ctx = Depends(VIEW)):
    if sheet.upper() != "CLUSTER":
        raise HTTPException(404, "No such sheet.")
    rows = _q("eyncl", "select iff(grouping(C005) = 1, 'PAN INDIA', max(C001)) ZONE, iff(grouping(C005) = 1, null, max(C002)) ZM, "
              "iff(grouping(C005) = 1, null, C005) CL, iff(grouping(C005) = 1, null, max(C006)) CM, iff(grouping(C012) = 1, 'ALL', C012) GRP, "
              "count(*) N, sum(iff(C022::number > 0 and C023::number >= C022::number, 1, 0)) Y, "
              "sum(iff(C022::number > 0 and C023::number < C022::number, 1, 0)) NN, "
              "sum(C019::number) / nullif(sum(C018::number), 0) T1, sum(C021::number) / nullif(sum(C020::number), 0) L7, "
              "sum(C023::number) / nullif(sum(C022::number), 0) MTD "
              "from PULSE.EYN_EMP where nullif(trim(C005), '') is not null "
              "group by grouping sets ((C005, C012), (C005), (C012), ())")
    order = {g: i for i, g in enumerate(EYN_GROUPS)}
    rows.sort(key=lambda r: (r["ZONE"] != "PAN INDIA", r["ZONE"] or "", r["CL"] or "", order.get(r["GRP"], 9)))
    f = lambda v: None if v is None else float(v)
    out = [[r["ZONE"], r["ZM"], r["CL"], r["CM"], r["GRP"], f(r["N"]), f(r["Y"]), f(r["NN"]), (f(r["Y"]) / f(r["N"])) if r["N"] else None,
            f(r["T1"]), f(r["L7"]), f(r["MTD"])] for r in rows]
    cols = [{"col": "C%03d" % (i + 1), "name": n, "fmt": f, "groups": g} for i, (n, f, g) in enumerate(EYNCL_COLS)]
    return {"key": "CLUSTER", "sheet": "CLUSTER", "title": "Emp Wise Yes/No - cluster wise", "kind": "detail", "depth": 1,
            "columns": cols, "rows": out, "total": len(out), "offset": 0, "page_rows": len(out), "level": "", "hide": [], "subtotal": None}


# 15-Dec-2026 (user, points 1-2): the Issue / Task Tracker cards zone, cluster, store and department wise. The Karma issue / task rows
# (PULSE.RISS_ISSUES: raising store C004, department C005, status C003, age C019; PULSE.RTSK_TASKS: assigned-to C014 = a store code
# or a department, status C017, ageing C016) are put on the store master (PULSE.OPSD_STORE); rows not of a store go under NON-STORE.
# Issues are also split by department (the card's department pages). Totals agree with the trackers' own DEPT sheets.
TRK_KEYS = ("coalesce(s.ZONE_LABEL, 'NON-STORE') K_ZONE, s.ZH K_ZH, coalesce(s.CLUSTER_CODE, 'NON-STORE') K_CL, s.CLUSTER_MANAGER K_CM, "
            "coalesce(s.STORE_CODE, 'NON-STORE') K_ST, s.STORE_NAME K_STN")
TRK_LEVELS = {   # level: (group keys, [(column, value)])
    "ZONE": (["K_ZONE"], [("ZONE", "K_ZONE"), ("ZONAL HEAD", "max(K_ZH)")]),
    "CLUSTER": (["K_ZONE", "K_CL"], [("ZONE", "K_ZONE"), ("ZONAL HEAD", "max(K_ZH)"), ("CLUSTER", "K_CL"), ("CM", "max(K_CM)")]),
    "STORE": (["K_ZONE", "K_CL", "K_ST"], [("ZONE", "K_ZONE"), ("ZONAL HEAD", "max(K_ZH)"), ("CLUSTER", "K_CL"), ("CM", "max(K_CM)"),
                                           ("ST_CD", "K_ST"), ("ST_NM", "max(K_STN)")]),
}
TRK = {
    "riss": {"title": "Issue Tracker", "from": "PULSE.RISS_ISSUES t left join PULSE.OPSD_STORE s on s.STORE_CODE = trim(t.C004)",
             "where": "true", "dept": "nullif(trim(t.C005), '')", "split": True,
             "mets": [("TOTAL", "num", "count(*)"), ("PENDING", "num", "count_if(t.C003 = 'Pending')"),
                      ("IN PROGRESS", "num", "count_if(t.C003 = 'In Progress')"), ("COMPLETED", "num", "count_if(t.C003 = 'Completed')"),
                      ("OVERAGED (>2 DAYS)", "num", "count_if(t.C003 in ('Pending', 'In Progress') and t.C019::number > 2)"),
                      ("COMPLETED %", "pct", "count_if(t.C003 = 'Completed') / nullif(count(*), 0)"),
                      ("AVG AGE (OPEN)", "num", "round(avg(iff(t.C003 in ('Pending', 'In Progress'), t.C019::number, null)), 1)")],
             "group": "ISSUES"},
    "rtsk": {"title": "Task Tracker", "from": "PULSE.RTSK_TASKS t left join PULSE.OPSD_STORE s on s.STORE_CODE = trim(t.C014)",
             "where": "true", "dept": "iff(s.STORE_CODE is not null, 'STORES', nullif(trim(t.C014), ''))", "split": False,
             "mets": [("TOTAL", "num", "count(*)"), ("COMPLETED", "num", "count_if(t.C017 = 'Completed')"),
                      ("PENDING", "num", "count_if(t.C017 = 'Pending')"), ("WIP", "num", "count_if(t.C017 = 'WIP')"),
                      ("OVERDUE (AGEING)", "num", "count_if(t.C017 = 'Overaging')"), ("HOLD", "num", "count_if(t.C017 = 'Hold')"),
                      ("COMPLETED %", "pct", "count_if(t.C017 = 'Completed') / nullif(count(*), 0)"),
                      ("AVG AGEING (OPEN)", "num", "round(avg(iff(t.C017 <> 'Completed', t.C016::number, null)), 1)")],
             "group": "TASKS"},
}


def _trk(kind, level):
    k = TRK[kind]
    mets = ", ".join("%s M%d" % (e, i) for i, (_, _, e) in enumerate(k["mets"]))
    base = "(select t.*, %s, coalesce(%s, '(BLANK)') K_DEPT from %s where %s) t" % (TRK_KEYS, k["dept"], k["from"], k["where"])
    if level == "DEPT":
        keys, lab = ["K_DEPT"], [("DEPT", "K_DEPT")]
        split = False
    else:
        keys, lab = TRK_LEVELS[level]
        split = k["split"]
    sets = (["(%s)" % ", ".join(keys + ["K_DEPT"]), "(%s)" % ", ".join(keys), "(K_DEPT)"] if split else ["(%s)" % ", ".join(keys)]) + ["()"]
    sel = ", ".join("%s L%d" % (v, j) for j, (_, v) in enumerate(lab))
    sql = ("select grouping(%s) GT, %s, %s %s from %s group by grouping sets (%s)"
           % (keys[0], sel, "iff(grouping(K_DEPT) = 1, 'ALL', K_DEPT) DPT, " if split else "", mets, base, ", ".join(sets)))
    rows = _q("trk-%s-%s" % (kind, level), sql)
    f = lambda v: None if v is None else float(v)
    out = []
    for r in rows:
        tot = r["GT"] == 1
        labels = [("PAN INDIA" if j == 0 else None) if tot else r["L%d" % j] for j in range(len(lab))]
        if split or (level == "DEPT" and k["split"]):
            labels.append(r["DPT"] if split else "ALL")
        out.append(labels + [f(r["M%d" % i]) for i in range(len(k["mets"]))])
    nl = len(out[0]) - len(k["mets"]) if out else len(lab)
    if level == "DEPT":
        out.sort(key=lambda row: (row[0] != "PAN INDIA", -(row[nl] or 0)))
    else:
        out.sort(key=lambda row: (row[0] != "PAN INDIA", row[0] == "NON-STORE", [str(row[j] or "") for j in range(0, len(lab), 2)],
                                  (row[nl - 1] != "ALL") if nl > len(lab) else 0, -(row[nl] or 0)))
    cols = [{"col": "C%03d" % (i + 1), "name": n, "fmt": "text", "groups": [level]} for i, (n, _) in enumerate(lab)]
    if nl > len(lab):
        cols.append({"col": "C%03d" % (len(cols) + 1), "name": "DEPARTMENT", "fmt": "text", "groups": [level]})
    cols += [{"col": "C%03d" % (len(cols) + i + 1), "name": n, "fmt": fm, "groups": [k["group"]]} for i, (n, fm, _) in enumerate(k["mets"])]
    return cols, out


@router.get("/rotrk/{kind}")
def rotrk_meta(kind: str, ctx: Ctx = Depends(VIEW)):
    if kind not in TRK:
        raise HTTPException(404, "No such tracker.")
    return {"source": "Karma app %s via Snowflake, on the store master" % TRK[kind]["title"], "loaded_at": "", "report": {},
            "sheets": [{"key": L, "sheet": L, "kind": "detail", "title": TRK[kind]["title"] + " - " + L.lower() + " wise"} for L in ("ZONE", "CLUSTER", "STORE", "DEPT")]}


@router.get("/rotrk/{kind}/{sheet}")
def rotrk_sheet(kind: str, sheet: str, ctx: Ctx = Depends(VIEW)):
    L = sheet.upper()
    if kind not in TRK or L not in ("ZONE", "CLUSTER", "STORE", "DEPT"):
        raise HTTPException(404, "No such sheet.")
    cols, rows = _trk(kind, L)
    return {"key": L, "sheet": L, "title": TRK[kind]["title"] + " - " + L.lower() + " wise", "kind": "detail", "depth": 1,
            "columns": cols, "rows": rows, "total": len(rows), "offset": 0, "page_rows": len(rows), "level": "", "hide": [], "subtotal": None}


NO_STORE_OK = {"mgrsc"}   # datasets whose rows may have no store code (kept for callers who see every store)


@router.get("/bundle")
def bundle(request: Request, ctx: Ctx = Depends(VIEW)):
    """Every store-level dataset in one call, from memory, limited to the caller's stores and the datasets the caller may read."""
    data = _bundle_all()
    sites = None if ctx.scope.all else {str(s).strip().upper() for s in (ctx.scope.sites or [])}
    act = _active_set(data)   # 10-Dec-2026 (user): active stores only, in every card
    out = {"built_at": data.get("built_at"), "mrst_report": _mrst_report(), "active_filter": act is not None}
    for k, key in KEYS.items():
        v = data.get(k) or {"stores": []}
        try:
            _access(ctx, k)
        except HTTPException as e:
            out[k] = {"error": e.detail if isinstance(e.detail, str) else "No access.", "stores": []}
            continue
        rows = v.get("stores") or []
        if sites is not None and key:
            rows = [r for r in rows if str(r.get(key) or "").strip().upper() in sites]
        if act is not None and key:
            # 15-Dec-2026 (user, point 8): a CM / ZM scorecard filed by the manager has no store code - it is not a store's row, so the
            # active-store cut keeps it (the page places it by its cluster / zone); before, every such scorecard was dropped here
            keep_blank = k in NO_STORE_OK and sites is None
            rows = [r for r in rows if str(r.get(key) or "").strip().upper() in act or (keep_blank and not str(r.get(key) or "").strip())]
        if k == "active":   # the page needs the codes only
            rows = [{"ST": r.get("ST")} for r in rows]
        out[k] = {"date": v.get("date"), "error": v.get("error"), "stores": rows, "ly_date": v.get("ly_date"), "fy": v.get("fy"),
                  "lfy": v.get("lfy"), "ly_to": v.get("ly_to")}
    body = _json.dumps({"data": out}, default=str, separators=(",", ":")).encode()
    if "gzip" in (request.headers.get("accept-encoding") or ""):
        return Response(gzip.compress(body, 5), media_type="application/json", headers={"Content-Encoding": "gzip", "Cache-Control": "no-store"})
    return Response(body, media_type="application/json", headers={"Cache-Control": "no-store"})
