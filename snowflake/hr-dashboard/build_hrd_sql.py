"""HR DASHBOARD ONE LINER (Retail Operations > HR, page /hr-dashboard, pack HRD).

Design reference only: \\\\retail\\01-RETAIL OPERATION\\00-PAN INDIA\\01-DASHBOARD RPT\\<yyyy-mm>\\03- HR DASHBOARD\\HR DASHBOARD ONE LINER-<date>.xlsb
(macro HR_DASHBOARD_UPDATE: template formulas in row 8 of HR DASHBOARD over the raw sheets, frozen to values). Sheets here:
HR DASHBOARD (store one-liner), CLUSTER / REG / ZONE WISE (sums), ST SEAT WISE RAW, EMP MASTER, PUNCH DETAIL.
BGV VERIFICATION has no source in the app / HRMS / Snowflake (the Excel's is the NSO-LP team's document-verification file).
The Excel's hidden columns are left out: REGION / RM NAME / ZONE / ZM NM / first ST-CD / CLUSTER on HR DASHBOARD, CLUSTER / REG WISE
(width 0) and AVAILABLE UNIFORM (width 0.25, no formula); ABSCONDING (hidden sheet, no longer updated by the macro).
2026-12-14 (user): EMP MASTER added with all its columns (earlier left out, user 2026-11-30); salary columns "NA" as the macro's NA_COLS.
2026-12-14: PUNCH DETAIL in the Excel's layout (the attendance file's DAY-WISE columns), all locations; ST SEAT WISE RAW all locations.
This file is the source of the procedure / views (moved from v2pulse_work into the repo 2026-12-14).
Sources (Snowflake):
  employees  BRONZE.HRMS_EMP_VIEW_WITH_EXP (= the Excel EMP MASTER columns; one row per employee)
  seats      PULSE.HR_SEAT_MASTER: LOC_TYPE STORE for the one-liners; every location for ST SEAT WISE RAW (as the Excel)
  attendance BRONZE.HRMS_ATTENDANCE (= PUNCH DETAIL), month of the report date up to the latest attendance date; punch places
             BRONZE.HRMS_ATTENDANCE_PUNCH_LOCATION
  uniform    retail app Karma checklists (RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV): 1.SM Y/N FLOOR WALK "STAFF DRESS AVAILABLE?",
             DAILY ATTENDANCE SUMMURY "TD ACT (TODAY PRESENT STAFF)", "TTL DRESS AVAILABLE", "TD STAFF IN UNIFORM" — by question, because the
             Excel's column-position lookups now point at other questions (trial room qty / hierarchy BGT)
  locations  PULSE.OPSD_STORE (zone / region / cluster + open date: opened = ACTIVE) + seat-master store locations + app store codes (UPC)
No source: CANDIDATE REFERRAL (Excel file on the share), BGV VERIFICATION (BGV file), HK / SG 3RD PARTY (#REF! in the Excel) -> blank.
JOINING / SEPARATION MTD = the report month (the Excel's formulas still say "OCT-26").

  python build_hrd_sql.py      writes hrd_build.sql (procedures + views, run on Snowflake) and pulse/modules/hrd_spec.json
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_OUT = os.path.join(HERE, "..", "..", "pulse", "modules", "hrd_spec.json")
P = "V2RETAIL.PULSE"
YEL, BLU, DBL, BRT, RED, ORG = "#FFF2CC", "#DDEBF7", "#8EA9DB", "#FFFF00", "#C00000", "#F4B084"

# designation blocks of HIERARCHY BGT VS ACT: (header, seat designations counted)
DESIG = [("SM", ["SM"]), ("BENCH-SM", ["BENCH-SM"]), ("ASM", ["ASM"]), ("BENCH-ASM", ["BENCH-ASM"]), ("LP", ["LP"]), ("FM", ["FM"]),
         ("HEAD CASHIER", ["HEAD CASHIER"]), ("ELECTRICIAN", ["ELECTRICIAN"]), ("INTERNAL", ["INTERNAL"]),
         ("CASHIER", ["CASHIER", "NAPS CASHIER"]), ("LOBM", ["LOBM"]),
         ("TINNY/WINNY - LOBM", ["TINNY/WINNY - LOBM", "NAPS TINNY/WINNY - LOBM"]), ("DC EXECUTIVE", ["DC EXECUTIVE", "NAPS DC EXECUTIVE"]),
         ("DC HEAD", ["DC HEAD"]), ("HK", ["HK", "NAPS HK"]), ("SG", ["SG", "NAPS SG"])]
BENCH = [("BENCH-FM", ["BENCH-FM"]), ("BENCH-DC HEAD", ["BENCH-DC HEAD"]), ("BENCH-DC EXECUTIVE", ["BENCH-DC EXECUTIVE"]),
         ("BENCH-HEAD CASHIER", ["BENCH-HEAD CASHIER"]), ("BENCH-CASHIER", ["BENCH-CASHIER"]), ("BENCH-LOBM", ["BENCH-LOBM", "NAPS BENCH-LOBM"])]
IN_TOTAL = ["SM", "BENCH-SM", "ASM", "BENCH-ASM", "LP", "FM", "HEAD CASHIER", "ELECTRICIAN", "INTERNAL", "CASHIER", "LOBM", "TINNY/WINNY - LOBM", "HK", "SG"]
KYC = [("D.O.J", "DOJ"), ("NAME OF BANK", "BANK"), ("A/C NO.", "ACNO"), ("IFSC CODE", "IFSC"), ("PERMANENT ADDESS", "PADR"), ("PRESENT ADDRESS", "RADR"),
       ("MOB NO.", "MOB"), ("EMAIL ID", "MAIL"), ("AADHAR NO.", "AADH"), ("PAN NO.", "PAN"), ("REPORTING HEAD ECODE", "RHEAD"), ("UAN", "UAN"), ("ESIC", "ESIC")]


def key(n):
    return "D_" + "".join(ch if ch.isalnum() else "_" for ch in n.upper())


def S(x):
    return "sum(%s)" % x


# measures: (groups, name, fmt, expression over the store base columns with S() = sum over stores, header fill, extra)
M = []


def m(groups, name, fmt, expr, bg, **kw):
    """A measure. Physical column = its place in M (new measures go at the end, so the dated _H copies keep their columns);
    seq = where it shows (default: its place in M); dname / dgroups = its header on HR DASHBOARD when that differs; hide = sheet keys
    where it is kept in the data but not shown."""
    kw.setdefault("seq", len(M) * 10)
    M.append(dict(groups=groups, name=name, fmt=fmt, expr=expr, bg=bg, **kw))


DASH_ONLY = []   # names of the blocks only on HR DASHBOARD (the ZONE / REG / CLUSTER sheets start at SEAT MASTER)
g = ["STAFF UNIFORM DETAIL"]
m(g, "BGT", "num", "S(SEATBGT) * 2", BLU); m(g, "ACT", "num", "S(UNIF_ACT)", BLU); m(g, "DIFF", "num", "S(UNIF_ACT) - S(SEATBGT) * 2", BLU)
g = ["STAFF AVAIL IN UNIFORM DETAIL"]
m(g, "TTL PRESENT STAFF", "num", "S(PRES_STAFF)", BLU)   # AVAILABLE UNIFORM: a 0.25-wide (hidden) column in the Excel - left out
m(g, "STAFF IN UNIFORM", "num", "S(IN_UNIF)", BLU); m(g, "DIFF", "num", "S(IN_UNIF) - S(PRES_STAFF)", BLU)
g = ["GENDER (LOBM + CASHIER + DC EXECUTIVE)"]
m(g, "TOTAL", "num", "S(MALE) + S(FEMALE)", BLU); m(g, "MALE", "num", "S(MALE)", BLU); m(g, "FEMALE", "num", "S(FEMALE)", BLU)
m(g, "FEMALE CONT%", "pct", "S(FEMALE) / nullif(S(MALE) + S(FEMALE), 0)", BLU, ratio=("FEMALE", "TOTAL"))
g = ["CANDIDATE REFERRAL PROGRAM"]
m(g, "TD REFER", "num", "null", BLU, nosum=True); m(g, "MTD REFER", "num", "null", BLU, nosum=True)
DASH_ONLY = [x["name"] for x in M]
NDASH = len(M)
g = ["EMPLOYEE DATA", "SEAT MASTER"]
m(g, "BGT AS PER SEAT BGT-MASTER", "num", "S(SEATBGT)", BLU); m(g, "TTL EMP AVL AS PER SEAT", "num", "S(SEATS) - S(VAC)", BLU)
m(g, "TTL EMP VACANT", "num", "S(VAC)", BLU); m(g, "TTL EXCESS DESG EMP", "num", "S(EXC)", BLU)
m(g, "WRONG DEPARTMENT UPDATED", "num", "S(EMP_ALL)", RED, fg="#FFFFFF"); m(g, "TTL EMP AVAILABLE", "num", "S(EMP)", BRT)
m(["EMPLOYEE DATA", ""], "TTL MNPR SHORT/EXCESS", "num", "S(SEATS) - S(VAC) - S(SEATBGT)", BRT)
for h, k in KYC:
    m(["EMPLOYEE DATA", h], "AVL", "num", "S(%s_A)" % k, BLU)
    m(["EMPLOYEE DATA", h], "NOT AVL", "num", "S(%s_N)" % k, BLU)
m(["EMPLOYEE DATA", "DISP. TOTAL"], "TTL AVL", "num", " + ".join("S(%s_A)" % k for _, k in KYC), BLU)
m(["EMPLOYEE DATA", "DISP. TOTAL"], "TTL NOT AVL", "num", " + ".join("S(%s_N)" % k for _, k in KYC), ORG)
g, dg = ["ATTENDANCE", "MANPOWER"], ["ATTENDANCE", "TTL ATTENDENCE STATUS"]   # HR DASHBOARD's name since Dec-2026; the sum sheets keep MANPOWER
m(g, "BGT", "num", "S(MP_BGT)", YEL, dgroups=dg, dname="BGT STAFF"); m(g, "ACT", "num", "S(PRES_TD)", YEL, dgroups=dg, dname="ACT PRESENT")
m(g, "COMP", "pct", "S(PRES_TD) / nullif(S(MP_BGT), 0)", YEL, ratio=("ACT", "BGT"), dgroups=dg)
m(g, "SHT/EXC", "num", "S(PRES_TD) - S(MP_BGT)", YEL, dgroups=dg)
G_ATT, DG_ATT, SEQ_SE = g, dg, M[-1]["seq"]   # SHORT / EXCESS (14-Dec-2026) show right after SHT/EXC
for h, k in (("PRESENT", "PRES"), ("ABSENT", "ABS"), ("MISS PUNCH", "MIS"), ("LEAVE", "LV")):
    m(["ATTENDANCE", h], "TD", "num", "S(%s_TD)" % k, YEL); m(["ATTENDANCE", h], "MTD", "num", "S(%s_MTD)" % k, YEL)
    if k == "ABS":
        SEQ_WO = M[-1]["seq"] + 5   # WEEK-OFF (Dec-2026) shows after ABSENT
for h in ("JOINING", "E- CODE ISSUE"):
    m(["JOINING / SEPARATION", h], "TD", "num", "S(JOIN_TD)", YEL); m(["JOINING / SEPARATION", h], "MTD", "num", "S(JOIN_MTD)", YEL)
for n in ("TD APPROVED", "TD REJECTED", "MTD APPROVED", "MTD REJECTED"):
    m(["JOINING / SEPARATION", "BGV VERIFICATION"], n, "num", "null", YEL, nosum=True)
m(["JOINING / SEPARATION", "SEPERATION"], "TD", "num", "S(SEP_TD)", YEL); m(["JOINING / SEPARATION", "SEPERATION"], "MTD", "num", "S(SEP_MTD)", YEL)
m(["JOINING / SEPARATION", "ATTRITION %"], "MTD", "num", "S(SEP_MTD)", YEL)
m(["JOINING / SEPARATION", "ATTRITION %"], "COMP%", "pct", "S(SEP_MTD) / nullif(S(EMP), 0)", YEL)
H = "HIERARCHY BGT VS ACT"
# TOTAL (13-Dec Excel): NAPS* + the designation blocks + DC EXECUTIVE + DC HEAD, no bench (29-Nov: designations + TTL-BENCH)
tb = "S(NAPS_B) + " + " + ".join("S(%s_B)" % key(n) for n in IN_TOTAL + ["DC EXECUTIVE", "DC HEAD"])
ta = "S(NAPS_A) + " + " + ".join("S(%s_A)" % key(n) for n in IN_TOTAL + ["DC EXECUTIVE", "DC HEAD"])
dg = [H, "TOTAL STAFF AS PER SEAT MASTER"]   # HR DASHBOARD's name since Dec-2026; the sum sheets keep TOTAL
m([H, "TOTAL"], "BGT", "num", tb, YEL, dgroups=dg); m([H, "TOTAL"], "ACT", "num", ta, YEL, dgroups=dg)
m([H, "TOTAL"], "SH/EX", "num", "(%s) - (%s)" % (ta, tb), YEL, dgroups=dg)
for n in ("REASON", "ACTION", "REMARK"):
    m([H, ""], n, "text", "null", BRT, nosum=True)
m([H, "NAPS*"], "BGT", "num", "S(NAPS_B)", DBL); m([H, "NAPS*"], "ACT", "num", "S(NAPS_A)", DBL)
m([H, "NAPS*"], "SH/EX", "num", "S(NAPS_A) - S(NAPS_B)", DBL)
m([H, "NAPS*"], "NAPS COMP%", "pct", "S(NAPS_A) / nullif(%s, 0)" % ta, DBL)
for n, _ in DESIG:
    k = key(n)
    m([H, n], "BGT", "num", "S(%s_B)" % k, YEL)
    if n in ("HK", "SG"):
        m([H, n], "V2 PAYROLL", "num", "S(%s_A)" % k, YEL); m([H, n], "3RD PARTY", "num", "null", YEL, nosum=True)
    else:
        m([H, n], "ACT", "num", "S(%s_A)" % k, YEL)
    m([H, n], "SH/EX", "num", "S(%s_A) - S(%s_B)" % (k, k), YEL)
m(["BENCH", "TTL-BENCH"], "BGT", "num", " + ".join("S(%s_B)" % key(n) for n, _ in BENCH), YEL)
m(["BENCH", "TTL-BENCH"], "ACT", "num", " + ".join("S(%s_A)" % key(n) for n, _ in BENCH), YEL)
m(["BENCH", "TTL-BENCH"], "SH/EX", "num", "(%s) - (%s)" % (" + ".join("S(%s_A)" % key(n) for n, _ in BENCH), " + ".join("S(%s_B)" % key(n) for n, _ in BENCH)), YEL)
for n, _ in BENCH:
    k = key(n)
    m(["BENCH", n], "BGT", "num", "S(%s_B)" % k, YEL); m(["BENCH", n], "ACT", "num", "S(%s_A)" % k, YEL)
    m(["BENCH", n], "SH/EX", "num", "S(%s_A) - S(%s_B)" % (k, k), YEL)

# ---- added Dec-2026 (13-Dec Excel); new physical columns at the end, shown where the Excel has them
MG = ["SM", "ASM", "BENCH-SM", "BENCH-ASM", "LP", "FM", "HEAD CASHIER", "DC HEAD"]   # ST-MNGMT = these designation blocks
mb, ma = " + ".join("S(%s_B)" % key(n) for n in MG), " + ".join("S(%s_A)" % key(n) for n in MG)
m(["ST-MNGMT"], "BGT", "num", mb, BLU, seq=-30); m(["ST-MNGMT"], "ACT", "num", ma, BLU, seq=-29)
m(["ST-MNGMT"], "DIFF", "num", "(%s) - (%s)" % (ma, mb), BLU, seq=-28)
m(["ATTENDANCE", "WEEK-OFF"], "TD", "num", "S(WO_TD)", YEL, seq=SEQ_WO, hide=("REG",))   # TERITORY WISE has no WEEK-OFF
m(["ATTENDANCE", "WEEK-OFF"], "MTD", "num", "S(WO_MTD)", YEL, seq=SEQ_WO + 1, hide=("REG",))
m(["NO. OF STORE"], "ACTIVE", "num", "S(ACT_ST)", BLU, seq=-40, hide=("DASH", "CLUSTER", "ZONE"))   # TERITORY WISE only
# SHT/EXC split per store (14-Dec-2026, user): SHORT = stores below budget (negative), EXCESS = stores above; SHORT + EXCESS = SHT/EXC
m(G_ATT, "SHORT", "num", "S(least(PRES_TD - MP_BGT, 0))", YEL, dgroups=DG_ATT, seq=SEQ_SE + 1)
m(G_ATT, "EXCESS", "num", "S(greatest(PRES_TD - MP_BGT, 0))", YEL, dgroups=DG_ATT, seq=SEQ_SE + 2)

SHEETS = [("DASH", "HR DASHBOARD", [("ST-CD", "ST"), ("ST-NAME", "STNM"), ("CM_NAME", "CM"), ("ST.OP.DATE", "OD"), ("ST-STATUS OLD/NEW", "STAT")], True),
          ("CLUSTER", "CLUSTER WISE", [("CLUSTER", "CLUSTER"), ("CM_NAME", "CM")], False),
          ("REG", "REG WISE", [("REGION", "REG"), ("RM NAME", "RM")], False),
          ("ZONE", "ZONE WISE", [("ZONE", "ZONE"), ("ZM NM", "ZM")], False)]


def meas(dash):
    return M if dash else M[NDASH:]


# HR DASHBOARD TTL row = open stores only (STAT ACTIVE), as the Excel: UPC stores and other locations are listed but not totalled (14-Dec-2026)
def sheet_sql(labels, dash, src):
    ms = meas(dash)
    if dash:   # one row per location, TTL first
        body = ", ".join("%s C%03d" % (b if b != "OD" else "to_varchar(OD)", i + 1) for i, (_, b) in enumerate(labels))
        vals = ", ".join("to_varchar((%s)::float) C%03d" % (x["expr"].replace("S(", "("), len(labels) + 1 + k) if x["fmt"] != "text"
                         else "null C%03d" % (len(labels) + 1 + k) for k, x in enumerate(ms))
        tot = ", ".join(["'TTL' C001"] + ["null C%03d" % (i + 1) for i in range(1, len(labels))])
        tv = ", ".join("to_varchar((%s)::float) C%03d" % (x["expr"].replace("S(", "sum("), len(labels) + 1 + k) if x["fmt"] != "text" and not x.get("nosum")
                       else "null C%03d" % (len(labels) + 1 + k) for k, x in enumerate(ms))
        return ("select 0 ROW_NO, %s, %s from %s where STAT = 'ACTIVE' union all select row_number() over (order by ZONE, REG, CLUSTER, ST) ROW_NO, %s, %s from %s"
                % (tot, tv, src, body, vals, src))
    grp = labels[0][1]
    lab = ", ".join("case when grouping(%s) = 1 then %s else %s end C%03d" % (grp, "'TOTAL'" if i == 0 else "null", b if b == grp else "max(%s)" % b, i + 1)
                    for i, (_, b) in enumerate(labels))
    vals = ", ".join("to_varchar((%s)::float) C%03d" % (x["expr"].replace("S(", "sum("), len(labels) + 1 + k) if x["fmt"] != "text" and not x.get("nosum")
                     else "null C%03d" % (len(labels) + 1 + k) for k, x in enumerate(ms))
    return ("select row_number() over (order by grouping(%s) desc, %s nulls last) - 1 ROW_NO, %s, %s from %s where %s is not null "
            "group by grouping sets ((%s), ())" % (grp, grp, lab, vals, src, grp, grp))


def nz(c):
    return "nullif(trim(%s), '') is not null" % c


seat_cols = []
for n, ds in DESIG + BENCH:
    k, lst = key(n), ", ".join("'%s'" % d for d in ds)
    seat_cols.append("count_if(BGTF and DS in (%s)) %s_B, count_if(not VAC and DS in (%s)) %s_A" % (lst, k, lst, k))
seat_cols.append("count_if(BGTF and DS like 'NAPS%') NAPS_B, count_if(not VAC and DS like 'NAPS%') NAPS_A")

BASE = r"""
with hh as (select upper(STORE_CODE) ST, any_value(STORE_NAME) STNM, any_value(ZONE_LABEL) ZONE, any_value(ZH) ZM, any_value(TERRITORY) REG,
                  any_value(coalesce(TERRITORY_NAME, RM)) RM, any_value(CLUSTER_CODE) CLUSTER, any_value(CLUSTER_MANAGER) CM from {P}.OPSD_STORE group by 1),
ah as (select upper(STORE_CODE) ST, any_value(STORE_NAME) STNM from V2RETAIL.RETAIL_HUB.STORE_HIERARCHY group by 1),
sl as (select ST, any_value(LOCATION) LN from {P}.HRD_TMP_SEAT group by 1),
u0 as (select coalesce(hh.ST, sl.ST) ST, hh.STNM, sl.LN, hh.ZONE, hh.ZM, hh.REG, hh.RM, hh.CLUSTER, hh.CM from hh full join sl on sl.ST = hh.ST),
u as (select coalesce(u0.ST, ah.ST) ST, coalesce(u0.STNM, ah.STNM, u0.LN) STNM, u0.ZONE, u0.ZM, u0.REG, u0.RM, u0.CLUSTER, u0.CM
      from u0 full join ah on ah.ST = u0.ST where regexp_like(coalesce(u0.ST, ah.ST), '^(H[A-Z0-9]{3}|U[0-9]{3})$')),
o as (select upper(STORE_CODE) ST, max(try_to_date(to_varchar(OPEN_DATE))) OD from {P}.OPSD_STORE group by 1),
e as (select * from {P}.HRD_TMP_EMP),
ea as (select ST, count_if(ACT and not DEPT_OK) EMP_ALL, count_if(ACT and not ISST) EMP,
              count_if(ACT and not ISST and SEX = 'MALE' and DS in ('LOBM', 'CASHIER', 'DC EXECUTIVE')) MALE,
              count_if(ACT and not ISST and SEX = 'FEMALE' and DS in ('LOBM', 'CASHIER', 'DC EXECUTIVE')) FEMALE,
              count_if(ACT and not ISST and DOJ_S) DOJ_A, count_if(ACT and not ISST and not DOJ_S) DOJ_N,
              count_if(ACT and V and BANK_S) BANK_A, count_if(ACT and not ISST and not (V and BANK_S)) BANK_N,
              count_if(ACT and V and ACNO_S) ACNO_A, count_if(ACT and not ISST and not (V and ACNO_S)) ACNO_N,
              count_if(ACT and V and IFSC_OK) IFSC_A, count_if(ACT and V and not IFSC_OK) IFSC_N,
              count_if(ACT and not ISST and PADR_S) PADR_A, count_if(ACT and not ISST and not PADR_S) PADR_N,
              count_if(ACT and not ISST and RADR_S) RADR_A, count_if(ACT and not ISST and not RADR_S) RADR_N,
              count_if(ACT and V and MOB_OK) MOB_A, count_if(ACT and V and not MOB_OK) MOB_N,
              count_if(ACT and V and MAIL_OK) MAIL_A, count_if(ACT and V and not MAIL_OK) MAIL_N,
              count_if(ACT and V and AADH_OK) AADH_A, count_if(ACT and not ISST and not (V and AADH_OK)) AADH_N,
              count_if(ACT and V and PAN_OK) PAN_A, count_if(ACT and V and not PAN_OK) PAN_N,
              count_if(ACT and not ISST and RHEAD_S) RHEAD_A, count_if(ACT and not ISST and not RHEAD_S) RHEAD_N,
              count_if(ACT and V and UAN_OK) UAN_A, count_if(ACT and V and not UAN_OK) UAN_N,
              count_if(ACT and V and ESIC_OK) ESIC_A, count_if(ACT and V and ESIC_BAD) ESIC_N,
              count_if(DOJ = :D) JOIN_TD, count_if(DOJ between :MS and :D) JOIN_MTD,
              count_if(not ACT and DOL = :D) SEP_TD, count_if(not ACT and DOL between :MS and :D) SEP_MTD
       from e group by 1),
s as (select ST, count(*) SEATS, count_if(VAC) VAC, count_if(EXC) EXC, count(*) - count_if(EXC) SEATBGT, count_if(BGTF) MP_BGT, {SEATCOLS}
      from {P}.HRD_TMP_SEAT group by 1),
a as (select ST, count_if(D = :AD and S in ('PRESENT', 'HALF DAY ABSENT')) PRES_TD, count_if(S = 'PRESENT') PRES_MTD,
             count_if(D = :AD and S = 'ABSENT') ABS_TD, count_if(S = 'ABSENT') ABS_MTD, count_if(D = :AD and S = 'MIS') MIS_TD, count_if(S = 'MIS') MIS_MTD,
             count_if(D = :AD and S = 'ON LEAVE') LV_TD, count_if(S = 'ON LEAVE') LV_MTD,
             count_if(D = :AD and S = 'WEEKLY OFF') WO_TD, count_if(S = 'WEEKLY OFF') WO_MTD
      from (select upper(trim(t."STCode")) ST, t."AttendanceDate"::date D, upper(trim(t."Status")) S from V2RETAIL.BRONZE.HRMS_ATTENDANCE t
            join e on e.EC = upper(trim(t."ECode")) and (e.ACT or e.DOL >= :MS)   -- employees active or separated in the month (as PUNCH DETAIL)
            where t."AttendanceDate"::date between :MS and :AD) group by 1),
k as (select ST, max(iff(K = 'DA_DRESS', V, null)) UNIF_ACT, max(iff(K = 'DA_PRES', V, null)) PRES_STAFF,
             max(iff(K = 'DA_DRESS', V, null)) DRESS_AVL, max(iff(K = 'DA_UNIF', V, null)) IN_UNIF
      from (select upper(STORE_CODE) ST,
                   case when PROCESS_NAME ilike '1.SM Y%FLOOR WALK%' and upper(trim(QUESTION_TEXT)) = 'STAFF DRESS AVAILABLE?' then 'FW_DRESS'
                        when PROCESS_NAME ilike 'DAILY ATTENDANCE SUMM%' and upper(trim(QUESTION_TEXT)) = 'TD ACT (TODAY PRESENT STAFF)' then 'DA_PRES'
                        when PROCESS_NAME ilike 'DAILY ATTENDANCE SUMM%' and upper(trim(QUESTION_TEXT)) = 'TTL DRESS AVAILABLE' then 'DA_DRESS'
                        when PROCESS_NAME ilike 'DAILY ATTENDANCE SUMM%' and upper(trim(QUESTION_TEXT)) = 'TD STAFF IN UNIFORM' then 'DA_UNIF' end K,
                   try_to_number(trim(ANSWER_VALUE)) V
            from V2RETAIL.RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV where REPORT_DATE = :D and STATUS = 'submitted'
            qualify K is not null and row_number() over (partition by upper(STORE_CODE), K order by SUBMITTED_AT) = 1) group by 1)
select u.*, o.OD, iff(o.OD <= :D, 'ACTIVE', 'UPC') STAT,
       coalesce(s.SEATS, 0) SEATS, coalesce(s.VAC, 0) VAC, coalesce(s.EXC, 0) EXC, coalesce(s.SEATBGT, 0) SEATBGT, coalesce(s.MP_BGT, 0) MP_BGT,
       {SEATSEL},
       coalesce(ea.EMP_ALL, 0) EMP_ALL, coalesce(ea.EMP, 0) EMP, coalesce(ea.MALE, 0) MALE, coalesce(ea.FEMALE, 0) FEMALE,
       {KYCSEL},
       coalesce(ea.JOIN_TD, 0) JOIN_TD, coalesce(ea.JOIN_MTD, 0) JOIN_MTD, coalesce(ea.SEP_TD, 0) SEP_TD, coalesce(ea.SEP_MTD, 0) SEP_MTD,
       coalesce(a.PRES_TD, 0) PRES_TD, coalesce(a.PRES_MTD, 0) PRES_MTD, coalesce(a.ABS_TD, 0) ABS_TD, coalesce(a.ABS_MTD, 0) ABS_MTD,
       coalesce(a.MIS_TD, 0) MIS_TD, coalesce(a.MIS_MTD, 0) MIS_MTD, coalesce(a.LV_TD, 0) LV_TD, coalesce(a.LV_MTD, 0) LV_MTD,
       coalesce(a.WO_TD, 0) WO_TD, coalesce(a.WO_MTD, 0) WO_MTD, iff(o.OD <= :D, 1, 0) ACT_ST,
       coalesce(k.UNIF_ACT, 0) UNIF_ACT, coalesce(k.PRES_STAFF, 0) PRES_STAFF, coalesce(k.DRESS_AVL, 0) DRESS_AVL, coalesce(k.IN_UNIF, 0) IN_UNIF
from u left join o on o.ST = u.ST left join s on s.ST = u.ST left join ea on ea.ST = u.ST left join a on a.ST = u.ST left join k on k.ST = u.ST
"""

EMP = r"""
select EC, ST, ACT, ISST, V, SEX, DS, DOJ, DOL, DEPT_OK, DOJ_S, BANK_S, ACNO_S, PADR_S, RADR_S, RHEAD_S,
       length(trim(IFSC)) = 11 IFSC_OK, length(trim(MOB)) = 10 MOB_OK, (lower(trim(MAIL)) like '%.com' or lower(trim(MAIL)) like '%.in') MAIL_OK,
       length(trim(AADH)) = 12 AADH_OK, (length(trim(PAN)) = 10 and upper(substr(trim(PAN), 4, 1)) = 'P') PAN_OK,
       (DS like 'NAPS%' or EC like 'N%' or length(trim(UAN)) = 12) UAN_OK,
       (DS like 'NAPS%' or (ESIAPP and length(trim(ESIC)) = 10 and try_to_number(trim(ESIC)) is not null)) ESIC_OK,
       (not DS like 'NAPS%' and ESIAPP and not (length(trim(ESIC)) = 10 and try_to_number(trim(ESIC)) is not null)) ESIC_BAD
from (select upper(trim("Employee Code")) EC, upper(trim("states")) ST, "Is Active" = '1' ACT, upper(trim("Sex")) SEX, upper(trim("Designation")) DS, coalesce(upper(trim("Department")), '') = 'RETAIL OPERATIONS' DEPT_OK,
             try_to_date(trim("D.O.J."), 'DD/MM/YYYY') DOJ, try_to_date(trim("D.O.L."), 'DD/MM/YYYY') DOL,
             nullif(trim("D.O.J."), '') is not null DOJ_S, nullif(trim("Name of Bank"), '') is not null BANK_S, nullif(trim("A/c No."), '') is not null ACNO_S,
             nullif(trim("Permanent Addess"), '') is not null PADR_S, nullif(trim("Present Address"), '') is not null RADR_S,
             nullif(trim("Reporting Head ECode"), '') is not null RHEAD_S,
             "IFSC Code" IFSC, "Mob No." MOB, "Email Id" MAIL, "Aadhar No." AADH, "PAN No." PAN, "Universal A/c Number" UAN, "ESIC_NO" ESIC,
             "E.S.I. Applicable?" in ('1', 'TRUE', 'true') ESIAPP,
             upper(trim("Employee Code")) like 'V%' V, ("Is Store" = '1' or upper(trim("Employee Code")) = upper(trim("states"))) ISST
      from V2RETAIL.BRONZE.HRMS_EMP_VIEW_WITH_EXP
      qualify row_number() over (partition by upper(trim("Employee Code")) order by "Is Active" desc) = 1)
where EC <> ''
"""

SEAT = r"""
select upper(trim(ST_CODE)) ST, LOCATION, upper(trim(DESIG)) DS, DEPT, SEAT_OR_STATUS SEAT, ECODE, FULL_NAME, REPORT_ECODE, REPORT_FULL_NAME,
       ACTUAL_REPORTING_DESIG, ACTIVE, left(SEAT_OR_STATUS, 4) = ST_CODE BGTF, upper(trim(ECODE)) = 'VACANT' VAC, upper(SEAT_OR_STATUS) like 'EXCESS%' EXC
from {P}.HR_SEAT_MASTER where upper(LOC_TYPE) = 'STORE'
"""

PROC = r'''CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH(AS_OF DATE, SET_CURRENT BOOLEAN)
RETURNS VARCHAR
LANGUAGE PYTHON
RUNTIME_VERSION = '3.11'
PACKAGES = ('snowflake-snowpark-python')
HANDLER = 'run'
COMMENT = 'HR DASHBOARD ONE LINER (V2Pulse /hr-dashboard): PULSE.HRD_DASH / CLUSTER / REG / ZONE (+ _H), HRD_SEAT_H, HRD_META (+ _H) for AS_OF from HRMS (employee view, seat master, attendance) + Karma uniform checklists. Generated by v2pulse_work/build_hrd_sql.py.'
EXECUTE AS OWNER
AS $$
import datetime

P = '__P__'
EMP = __EMP__
SEAT = __SEAT__
SEAT_ALL = SEAT.split(" where upper(LOC_TYPE)")[0]   # 2026-12-14: ST SEAT WISE RAW lists every location, as the Excel
BASE = __BASE__
MEAS = __MEAS__
NDASH = __NDASH__
SHEETDEF = __SHEETDEF__
__SHEETFN__


def run(session, as_of, set_current):
    d = as_of if isinstance(as_of, datetime.date) else datetime.date.fromisoformat(str(as_of)[:10])
    ms = d.replace(day=1)
    ad = session.sql("select max(\"AttendanceDate\"::date) from V2RETAIL.BRONZE.HRMS_ATTENDANCE where \"AttendanceDate\"::date between '%s' and '%s' "
                     "and upper(\"Status\") in ('PRESENT', 'HALF DAY ABSENT')" % (ms, d)).collect()[0][0] or d
    rep = {':D': "'%s'::date" % d, ':MS': "'%s'::date" % ms, ':AD': "'%s'::date" % ad}

    def sub(s):
        for k in (':MS', ':AD', ':D'):
            s = s.replace(k, rep[k])
        return s
    session.sql("create or replace transient table %s.HRD_TMP_EMP as %s" % (P, EMP)).collect()
    session.sql("create or replace transient table %s.HRD_TMP_SEAT as %s" % (P, SEAT)).collect()
    session.sql("create or replace transient table %s.HRD_TMP_BASE as %s" % (P, sub(BASE))).collect()
    n = session.sql("select count(*) from %s.HRD_TMP_BASE" % P).collect()[0][0]
    tabs = []
    for key, labels, dash in SHEETDEF:
        sql = sheet_sql(labels, dash, '__SRC__')
        session.sql("create or replace transient table %s.HRD_TMP_%s as %s" % (P, key, sql.replace('__SRC__', '%s.HRD_TMP_BASE' % P))).collect()
        tabs.append(('HRD_%s' % key, '%s.HRD_TMP_%s' % (P, key)))
    session.sql("create or replace transient table %s.HRD_TMP_SEATS as select row_number() over (order by ST, DS, SEAT) ROW_NO, ST C001, LOCATION C002, "
                "DS C003, DEPT C004, SEAT C005, ECODE C006, FULL_NAME C007, REPORT_ECODE C008, REPORT_FULL_NAME C009, ACTUAL_REPORTING_DESIG C010, "
                "ACTIVE C011 from (%s)" % (P, SEAT_ALL)).collect()
    tabs.append(('HRD_SEAT', '%s.HRD_TMP_SEATS' % P))
    meta = ("select '%s'::date AS_OF, '%s'::date MTD_FROM, %d MTD_DAYS, '%s'::date ATT_DATE, "
            "convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz BUILT_AT" % (d, ms, (d - ms).days + 1, ad))
    tabs.append(('HRD_META', '(%s)' % meta))
    for t, src in tabs:
        pre = "" if t == 'HRD_META' else "'%s'::date AS_OF, " % d
        session.sql("create table if not exists %s.%s_H as select %s* from %s where 1 = 0" % (P, t, pre, src)).collect()
        if t != 'HRD_META':   # columns added to a sheet go to the end of its dated copy too (older dates: empty)
            have = set(c.upper() for c in session.table('%s.%s_H' % (P, t)).columns)
            for c in session.table(src).columns:
                if c.upper() not in have:
                    session.sql("alter table %s.%s_H add column %s varchar" % (P, t, c)).collect()
        session.sql("delete from %s.%s_H where AS_OF = '%s'" % (P, t, d)).collect()
        session.sql("insert into %s.%s_H select %s* from %s" % (P, t, pre, src)).collect()
        if set_current:
            session.sql("create or replace table %s.%s as select * from %s" % (P, t, src)).collect()
        for suf in ('', '_H'):
            try:
                session.sql("grant select on table %s.%s%s to role PULSE_SVC_ROLE" % (P, t, suf)).collect()
            except Exception:
                pass
    return 'HRD %s: %d locations, attendance date %s%s' % (d, n, ad, ' [current]' if set_current else '')
$$'''

RUN = r'''CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE.SP_V2PULSE_HRD_RUN()
RETURNS VARCHAR
LANGUAGE SQL
COMMENT = 'HR DASHBOARD ONE LINER: rebuild T-2D (attendance firms up a day late) and T-1D (current). T-1D = yesterday IST.'
EXECUTE AS OWNER
AS $$
DECLARE
  t1 DATE DEFAULT DATEADD(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date);
  r VARCHAR;
BEGIN
  CALL V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH(DATEADD(day, -1, :t1), FALSE);
  CALL V2RETAIL.PULSE.SP_V2PULSE_HRD_REFRESH(:t1, TRUE) INTO :r;
  RETURN r;
END;
$$'''

# PUNCH DETAIL (2026-12-14): the Excel's columns, which its macro pastes header to header from the central attendance report (DAY-WISE sheet).
# One row per employee per day, month of the report date up to the attendance date, every location (as the Excel); employees active or
# separated in the month. Columns the Excel leaves empty (EMP ATTEND STATUS, AGEING, L WORKING DAY, D O SEPETAION, MANUAL (HALF),
# MCH / MANUAL / TTL-MTH-P CONT: its formula row is not dragged) stay empty; MANUAL (FULL) 0 and MANUAL "NA" as in the file.
# Inferred from the 29-Nov file (50,646 rows): MACHINE (FULL) / (HALF) = the employee's Present / Half Day Absent days in the sheet,
# TOTAL_PRESENT_DAYS = FULL + HALF / 2, TTL-AVG ATTEND = the location's daily Present count averaged over the days, rounded down.
# PUNCH IN / OUT LOCATION CODE: HRMS device-location map (as the Excel), else the location master, else the code in brackets.
# STATS ST/DC/HO from the seat master's location type, STATS OLD/NEW from the store open date (opened 13+ months before the month: OLD;
# opened in the report month or later, or no date: UPC - as the 29-Nov file).
NUL = "null"
T0 = "'00:00:00'"


def _sec(x):   # HRMS PunchIn / PunchOut / Regularize* are TIME columns -> HH:MM:SS
    return "coalesce(to_varchar(%s, 'HH24:MI:SS'), %s)" % (x, T0)


PUNCH = [("EMP WORK LOC-CD", "r.ST"), ("EMP WORK LOC-NM", "r.LN"), ("EMP CODE", "r.ECR"), ("EMP NM", "r.NM"),
         ("D.O.J", "to_varchar(r.DOJ)"), ("D.O.L", "coalesce(to_varchar(r.DOL), 'NA')"), ("CRNT-DEPT.", "coalesce(nullif(trim(r.DEPT), ''), 'NA')"),
         ("STATS ST/DC/ HO", "r.LT"), ("STATS OLD/NEW", "r.LS"), ("EMP ATTEND STATUS", NUL), ("AGEING", NUL), ("L WORKING DAY", NUL),
         ("D O SEPETAION", NUL), ("ATTENDANCE-DATE", "to_varchar(r.D)"), ("FINAL STATUS FROM HRMS", "r.S"),
         ("TOTAL_PRESENT_DAYS", "(r.MF + r.MH * 0.5)::float"), ("MACHINE (FULL)", "r.MF"), ("MACHINE (HALF)", "r.MH"), ("MANUAL (FULL)", "0"),
         ("MANUAL (HALF)", NUL), ("FINAL STATUS FROM HRMS", "r.S"), ("FINAL STATUS", "r.S"),
         ("MACHINE STATUS", "case r.SU when 'PRESENT' then 'P' when 'ABSENT' then 'A' when 'HALF DAY ABSENT' then 'HLF' end"),
         ("MIS PUNCH", "iff(r.SU = 'MIS', 'MIS', 'NA')"), ("MANUAL", "'NA'"), ("TTL WORK HRS (F)", "coalesce(nullif(trim(r.TWM), ''), '00:00')"),
         ("NO OF PUNCH", "r.NP")] + \
        [("%d / %s" % (i, "IN" if i % 2 else "OUT"), "coalesce(nullif(trim(r.P%d), ''), %s)" % (i, T0)) for i in range(1, 11)] + \
        [("GEO FENCE IN", "iff(r.SU = 'GF', %s, %s)" % (_sec("r.PIN"), T0)), ("GEO FENCE OUT", "iff(r.SU = 'GF', %s, %s)" % (_sec("r.POUT"), T0)),
         ("MANUAL IN", "iff(r.RG, %s, %s)" % (_sec("r.RIN"), T0)), ("MANUAL OUT", "iff(r.RG, %s, %s)" % (_sec("r.ROUT"), T0)),
         ("MCH-MTH-P CONT", NUL), ("MANUAL-MTH-P CONT", NUL), ("TTL-MTH-P CONT", NUL), ("TTL-AVG ATTEND", "r.AU"),
         ("PUNCH IN LOCATION CODE", "r.LIC"), ("PUNCH IN LOCATION", "r.LI"), ("PUNCH OUT LOCATION CODE", "r.LOC"), ("PUNCH OUT LOCATION", "r.LO")]

PUNCH_SRC = r"""
with m as (select {ASOF} AS_OF, MTD_FROM, ATT_DATE from {P}.{META}),
w as (select min(MTD_FROM) F, max(ATT_DATE) T from m),
eb as (select upper(trim("Employee Code")) EC, any_value("Department") DEPT from V2RETAIL.BRONZE.HRMS_EMP_VIEW_WITH_EXP group by 1),
lt as (select upper(trim(ST_CODE)) ST, max(upper(trim(LOC_TYPE))) T from {P}.HR_SEAT_MASTER group by 1),
od as (select upper(STORE_CODE) ST, max(try_to_date(to_varchar(OPEN_DATE))) OD from {P}.OPSD_STORE group by 1),
lm as (select LN, ST from (
         select upper(trim("DeviceLocation")) LN, upper(trim("STCode")) ST, 1 K from V2RETAIL.BRONZE.HRMS_BIOMAX_LOCATION_MAP where not "IsDeleted"
         union all select upper(trim("LocationName")), upper(trim("STCode")), 2 from V2RETAIL.BRONZE.HRMS_LOCATION_MASTER)
       where ST is not null qualify row_number() over (partition by LN order by K, ST) = 1),
pl as (select upper(trim(p."ECode")) EC, p."AttendanceDate"::date D, min_by(p."PunchLocation", p."PunchNo") LI, max_by(p."PunchLocation", p."PunchNo") LO
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE_PUNCH_LOCATION p, w where p."AttendanceDate"::date between w.F and w.T group by 1, 2),
a0 as (select m.AS_OF, m.MTD_FROM, upper(trim(a."STCode")) ST, a."LocationName" LN, upper(trim(a."ECode")) EC,
              a."ECode" ECR, a."EmployeeName" NM, a."AttendanceDate"::date D, a."Status" S, upper(trim(a."Status")) SU,
              a."TotalWorkingMinutes" TWM, a."ValidPunchCount" NP, a."PunchIn" PIN, a."PunchOut" POUT,
              coalesce(lower(to_varchar(a."IsRegularize")) in ('1', 'true'), false) RG, a."RegularizePunchIn" RIN, a."RegularizePuncOut" ROUT,
              a."Punch1" P1, a."Punch2" P2, a."Punch3" P3, a."Punch4" P4, a."Punch5" P5, a."Punch6" P6, a."Punch7" P7, a."Punch8" P8,
              a."Punch9" P9, a."Punch10" P10, e.DOJ, iff(e.ACT, null, e.DOL) DOL
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a
       join {P}.HRD_TMP_EMP e on e.EC = upper(trim(a."ECode"))
       join m on a."AttendanceDate"::date between m.MTD_FROM and m.ATT_DATE and (e.ACT or e.DOL >= m.MTD_FROM)),
av as (select AS_OF, ST, floor(avg(C)) AU from (select AS_OF, ST, D, count_if(SU = 'PRESENT') C from a0 group by 1, 2, 3) group by 1, 2),
r as (select a0.*, eb.DEPT,
             case lt.T when 'STORE' then 'STORE' when 'DC' then 'DC' when 'HUB' then 'HUB' when 'HO-NEW' then 'OFFICE-NEW' when 'HO-OLD' then 'OFFICE-OLD'
                  else iff(od.ST is not null and regexp_like(a0.ST, '^(H[A-Z0-9]{3}|U[0-9]{3})$'), 'STORE', 'NA') end LT,
             count_if(a0.SU = 'PRESENT') over (partition by a0.AS_OF, a0.EC) MF, count_if(a0.SU = 'HALF DAY ABSENT') over (partition by a0.AS_OF, a0.EC) MH,
             av.AU, coalesce(li.ST, regexp_substr(pl.LI, '\\(([A-Z]{1,3}[0-9]{2,3})\\)', 1, 1, 'e', 1)) LIC, pl.LI,
             coalesce(lo.ST, regexp_substr(pl.LO, '\\(([A-Z]{1,3}[0-9]{2,3})\\)', 1, 1, 'e', 1)) LOC, pl.LO, od.OD
      from a0 left join eb on eb.EC = a0.EC left join lt on lt.ST = a0.ST left join od on od.ST = a0.ST
      left join av on av.AS_OF = a0.AS_OF and av.ST = a0.ST left join pl on pl.EC = a0.EC and pl.D = a0.D
      left join lm li on li.LN = upper(trim(pl.LI)) left join lm lo on lo.LN = upper(trim(pl.LO))),
r2 as (select r.*, iff(r.LT = 'STORE', case when r.OD is null or r.OD >= r.MTD_FROM then 'UPC' when r.OD < dateadd(month, -13, r.MTD_FROM) then 'OLD' else 'NEW' end,
                       'NA') LS from r)
"""


def punch_views():
    cols = ", ".join("to_varchar(%s) C%03d" % (e, i + 1) for i, (_, e) in enumerate(PUNCH)).replace("r.", "r2.")
    # ROW_NO: newest day first, then location and employee (HRMS EmpAttendanceId comes through empty, so it is not used)
    rn = "(50000 - datediff(day, '2000-01-01', r2.D)) * 10000000000 + row_number() over (partition by r2.AS_OF, r2.D order by r2.ST, r2.EC)"
    out = []
    for name, meta, asof, pre in (("HRD_PUNCHD", "HRD_META", "AS_OF", ""), ("HRD_PUNCHD_H", "HRD_META_H", "AS_OF", "r2.AS_OF, ")):
        src = PUNCH_SRC.replace("{P}", P).replace("{META}", meta).replace("{ASOF}", asof)
        out.append("create or replace view %s.%s comment = 'HR Dashboard PUNCH DETAIL (Excel layout, every location). build_hrd_sql.py' as %s"
                   "select %s%s ROW_NO, %s from r2" % (P, name, src, pre, rn, cols))
        out.append("grant select on view %s.%s to role PULSE_SVC_ROLE" % (P, name))
    return out


# EMP MASTER (2026-12-14, user: all columns): the HRMS employee export the Excel pastes in, one row per employee (active and separated).
# Columns in the Excel's order; HRMS view columns of the same name one to one. As the Excel's macro: salary columns (NA_COLS) "NA",
# D.O.J. / D.O.L. / Resignation Date real dates (YYYY-MM-DD), JOINING / LEAVING MONTH = Mon-YY of D.O.J. / D.O.L.
# Sub Department = the employee's first HRMS sub-department. EMAIL ID .. ESIC (the last 10) are empty in the Excel (formula row not dragged).
EMP_COLS = ["Employee Code", "LocBasedECode", "Name of Employee", "Posted Location", "Joined Location", "Sex", "D.O.B.", "Department",
            "Sub Department", "Designation", "Home Town", "D.O.J.", "D.O.L.", "Resignation Date", "Name of Bank", "A/c No.", "IFSC Code",
            "Permanent Addess", "Present Address", "Mob No.", "Phone No.", "Email Id", "Aadhar No.", "PAN No.", "Qualification", "Father's Name",
            "Mothers Name", "Marital Status", "Reporting Head ECode", "Reporting Head Name", "Relation", "CHILD DOB", "Company", "Gross Salary",
            "Joining Salary", "Annual CTC", "Sal Structure", "D.O.J.Group", "P.F. Applicable?", "P.F. No.", "Previous P.F. No.",
            "E.S.I. Applicable?", "ESIC_NO", "E.S.I. No.", "Universal A/c Number", "Basic Salary", "D.A.", "H.R.A.", "C.C.A.",
            "Special Allowance", "Extra Allowance", "MONTHLY CTC.", "Annually Net CTC", "Salary Expectation", "Conveyance", "Medical Allowance",
            "Incentive", "Fooding Allowance", "Leave Encashment", "Medical Reim", "Lta", "Bonus/Ex-Gratia", "Cca", "P.Tax", "L.W.F.", "Inc.Paid",
            "Tds", "Esi", "Recovery", "Cash Short", "Diesel Deduction", "Penalty", "Lwf", "Medical", "Fuel & Maintenance", "Books & Periodicals",
            "Professional Attire", "Driver Wages", "Meal Voucher", "Gross Salary_2", "Employeer PF", "Employeer ESI", "AC NO.2", "AC NO.21",
            "GRATITY", "T.D.S.", "Payment Mode", "Passport No.", "FATHER DOB", "MOTHER DOB", "SPOUSE DOB", "CHILD NAME_2", "Relation_2",
            "CHILD DOB_2", "LIC No.", "P.A.policy no.", "Mediclaim No.", "Fooding Details", "Accomodation Details", "Desig. Band",
            "Annual Gross", "Hold Salary ?", "Hold Reason/Remark", "Reimbursement A/c No.", "Reimbursement Bank", "Notice Days",
            "Date of Confirmation", "branch", "empstatus", "trfreason", "trfrdate", "trfremark", "senior", "junior", "icustomer", "hod",
            "rmanager", "jbname", "jobprofile", "subdesig", "sdsgrade", "states", "Is Active/SEPARATED", "Is Store", "Employee Role ID",
            "Role Name", "JOINING MONTH", "LEAVING MONTH", "EMAIL ID", "MOBILE NUMBER", "DATE OF JOINING", "NAME OF BANK", "A\\C NO",
            "IFSC CODE", "PAN CARD", "ADHAR CARD", "UAN", "ESIC"]
NA_COLS = ("Gross Salary|Basic Salary|D.A.|H.R.A.|C.C.A.|Special Allowance|Extra Allowance|MONTHLY CTC.|Annually Net CTC|Salary Expectation|"
           "Conveyance|Medical Allowance|Incentive|Fooding Allowance|Leave Encashment|Medical Reim|Lta|Bonus/Ex-Gratia|Cca|P.Tax|L.W.F.|Inc.Paid|"
           "Tds|Esi|Recovery|Cash Short|Diesel Deduction|Penalty|Lwf|Medical|Fuel & Maintenance|Books & Periodicals|Professional Attire|"
           "Driver Wages|Meal Voucher|Gross Salary_2|Employeer PF|Employeer ESI|AC NO.2|AC NO.21|GRATITY|T.D.S.").split("|")
EMP_EMPTY = ["EMAIL ID", "MOBILE NUMBER", "DATE OF JOINING", "NAME OF BANK", "A\\C NO", "IFSC CODE", "PAN CARD", "ADHAR CARD", "UAN", "ESIC"]


def _q(c):
    return '"%s"' % c.replace('"', '""')


def emp_expr(c):
    if c in NA_COLS:
        return "'NA'"
    if c in EMP_EMPTY:
        return "null"
    if c in ("D.O.J.", "D.O.L.", "Resignation Date"):
        return "coalesce(to_varchar(try_to_date(trim(v.%s), 'DD/MM/YYYY')), nullif(trim(v.%s), ''))" % (_q(c), _q(c))
    if c == "D.O.J.Group":
        return "to_varchar(v.%s::date)" % _q(c)
    if c == "Sub Department":
        return "sd.SDN"
    if c == "Is Active/SEPARATED":
        return "iff(v.\"Is Active\", 'Active', 'SEPARATED')"
    if c == "Is Store":
        return "iff(v.\"Is Store\", 'TRUE', 'FALSE')"
    if c in ("JOINING MONTH", "LEAVING MONTH"):
        k = "D.O.J." if c == "JOINING MONTH" else "D.O.L."
        return "to_varchar(try_to_date(trim(v.%s), 'DD/MM/YYYY'), 'Mon-YY')" % _q(k)
    return "v.%s" % _q(c)


EMP_SRC = r"""
with v as (select * from V2RETAIL.BRONZE.HRMS_EMP_VIEW_WITH_EXP where nullif(trim("Employee Code"), '') is not null
           qualify row_number() over (partition by upper(trim("Employee Code")) order by "Is Active" desc nulls last) = 1),
sd as (select upper(trim(m."Ecode")) EC, any_value(s."SubDepartmentName") SDN from V2RETAIL.BRONZE.HRMS_EMP_MASTER m
       join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT s on s."SubDepartmentId" = m."SubDepartmentId1" group by 1)
"""


def emp_views():
    cols = ", ".join("to_varchar(%s) C%03d" % (emp_expr(c), i + 1) for i, c in enumerate(EMP_COLS))
    rn = "row_number() over (order by upper(trim(v.\"states\")), upper(trim(v.\"Employee Code\")))"
    frm = "from v left join sd on sd.EC = upper(trim(v.\"Employee Code\"))"
    out = ["create or replace view %s.HRD_EMP comment = 'HR Dashboard EMP MASTER (HRMS employee view, all columns of the Excel). build_hrd_sql.py' as %s"
           "select %s ROW_NO, %s %s" % (P, EMP_SRC, rn, cols, frm),
           # a picked report date: the master as it is now (HRMS keeps no dated copy of it)
           "create or replace view %s.HRD_EMP_H comment = 'HRD_EMP for every report date of HRD_META_H (the current master). build_hrd_sql.py' as "
           "select m.AS_OF, e.* from %s.HRD_META_H m cross join %s.HRD_EMP e" % (P, P, P)]
    out += ["grant select on view %s.%s to role PULSE_SVC_ROLE" % (P, n) for n in ("HRD_EMP", "HRD_EMP_H")]
    return out


def spec_cols(labels, dash, sk=""):
    ms = meas(dash)
    cols = [{"col": "C%03d" % (i + 1), "groups": [], "name": n, "fmt": "text", "bg": YEL} for i, (n, _) in enumerate(labels)]
    by = {}
    for x in ms:
        c = {"col": "C%03d" % (len(cols) + 1), "groups": (x.get("dgroups") or x["groups"]) if dash else x["groups"],
             "name": (x.get("dname") or x["name"]) if dash else x["name"], "fmt": x["fmt"], "bg": x["bg"], "_seq": x["seq"]}
        if sk in x.get("hide", ()):
            c["omit"] = True
        gb = [x["bg"] if x["bg"] not in (BRT, RED, ORG) else (DBL if x["groups"][-1:] == ["NAPS*"] else (BLU if x["groups"][:1] in (["EMPLOYEE DATA"], ["STAFF UNIFORM DETAIL"], ["STAFF AVAIL IN UNIFORM DETAIL"]) else YEL)) for _ in x["groups"]]
        if x["groups"][-1:] in (["REASON"],) or x["name"] in ("REASON", "ACTION", "REMARK"):
            gb = [YEL, BRT]
        c["gbg"] = [g_ or "" for g_ in gb] + [x["bg"]]
        if x.get("fg"):
            c["fg"] = x["fg"]
        if x["fmt"] == "num" and not x.get("nosum"):
            c["sum"] = True
        if x.get("ratio"):
            c["ratio"] = [by[x["ratio"][0]], by[x["ratio"][1]]]
        by[x["name"]] = c["col"]
        cols.append(c)
    lab = cols[:len(labels)]
    body = sorted(cols[len(labels):], key=lambda c: c.pop("_seq"))
    return lab + body


def main():
    seatsel = ", ".join("coalesce(s.%s, 0) %s" % (c, c) for c in
                        [x for n, _ in DESIG + BENCH for x in ("%s_B" % key(n), "%s_A" % key(n))] + ["NAPS_B", "NAPS_A"])
    kycsel = ", ".join("coalesce(ea.%s_A, 0) %s_A, coalesce(ea.%s_N, 0) %s_N" % (k, k, k, k) for _, k in KYC)
    base = BASE.replace("{P}", P).replace("{SEATCOLS}", ", ".join(seat_cols)).replace("{SEATSEL}", seatsel).replace("{KYCSEL}", kycsel)
    sheets = [(k, sheet_sql(lab, dash, "__SRC__")) for k, _, lab, dash in SHEETS]
    import inspect
    fn = inspect.getsource(sheet_sql).replace("ms = meas(dash)", "ms = MEAS if dash else MEAS[NDASH:]").replace('x["expr"]', "x[0]").replace('x["fmt"]', "x[1]").replace('x.get("nosum")', "x[2]")
    body = (PROC.replace("__P__", P).replace("__EMP__", repr(EMP)).replace("__SEAT__", repr(SEAT.replace("{P}", P)))
            .replace("__BASE__", repr(base)).replace("__MEAS__", repr([(x["expr"], x["fmt"], bool(x.get("nosum"))) for x in M]))
            .replace("__NDASH__", str(NDASH)).replace("__SHEETDEF__", repr([(k, lab, dash) for k, _, lab, dash in SHEETS])).replace("__SHEETFN__", fn))
    meta_v = ["create or replace view %s.HRD_METAV%s as select * from %s.HRD_META%s" % (P, h, P, h) for h in ("", "_H")]
    with open(os.path.join(HERE, "hrd_build.sql"), "w", encoding="utf-8") as fh:
        fh.write(body + ";\n\n" + RUN + ";\n\n" + ";\n\n".join(punch_views() + emp_views()) + ";\n")
    specs = []
    for k, name, lab, dash in SHEETS:
        specs.append({"key": k, "sheet": name, "kind": "one", "title": "HR Dashboard One Liner - %s" % name.title(), "table": "HRD_%s" % k,
                      "depth": 3, "store_col": "C001" if dash else None, "rows": 700 if dash else 120, "export": True, "columns": spec_cols(lab, dash, k)})
    seat_names = ["ST_CD", "Loc Name", "Desg Name", "Dept Name", "Seat Master No.", "Emp Code", "Emp Name", "Report Head Code", "Report Head Name",
                  "Report Mngr. Desg.", "Active"]
    specs.append({"key": "SEAT", "sheet": "ST SEAT WISE RAW", "kind": "detail", "title": "HR Dashboard - ST Seat Wise Raw (HRMS seat master, every location)",
                  "table": "HRD_SEAT", "depth": 1, "store_col": "C001", "rows": 25000, "export": True,
                  "columns": [{"col": "C%03d" % (i + 1), "groups": [], "name": n, "fmt": "text"} for i, n in enumerate(seat_names)]})
    specs.append({"key": "EMP", "sheet": "EMP MASTER", "kind": "detail", "title": "HR Dashboard - Emp Master (HRMS employee view, active and separated)",
                  "table": "HRD_EMP", "depth": 1, "store_col": "C%03d" % (EMP_COLS.index("states") + 1), "rows": 90000, "export": True,
                  "columns": [{"col": "C%03d" % (i + 1), "groups": [], "name": n, "fmt": "text"} for i, n in enumerate(EMP_COLS)]})
    # table HRD_PUNCHD (2026-12-14, Excel layout); the old HRD_PUNCH view stays for the app version still running until this one is deployed
    specs.append({"key": "PUNCH", "sheet": "PUNCH DETAIL", "kind": "detail", "title": "HR Dashboard - Punch Detail (HRMS attendance, month to date, every location)",
                  "table": "HRD_PUNCHD", "depth": 1, "store_col": "C001", "rows": 600000, "export": True,
                  "columns": [{"col": "C%03d" % (i + 1), "groups": [], "name": n, "fmt": "text"}
                              for i, (n, _) in enumerate(PUNCH)]})
    spec = {"source": "HRMS (employee master, seat master, attendance) + retail app Karma uniform checklists, via Snowflake; refreshed daily 07:00 and 13:00 IST (T-1D)",
            "loaded_at": "", "meta_table": "HRD_META", "sheets": specs}
    from territory_layout import apply as territory_layout
    territory_layout(spec)   # REGION -> TERRITORY, RM hidden, REG WISE -> TERRITORY WISE
    for c in [x for x in spec["sheets"] if x["key"] == "REG"][0]["columns"][:2]:   # 13-Dec Excel: TERITORY WISE shows the territory head
        if c["name"] == "RM NAME":
            c["name"] = "TERRITORY HEAD"
            c.pop("omit", None)
    with open(SPEC_OUT, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=1, ensure_ascii=False)
    print("hrd_build.sql + hrd_spec.json written:", len(M), "measures,", sum(len(s["columns"]) for s in specs[:1]), "HR DASHBOARD columns")


if __name__ == "__main__":
    main()
