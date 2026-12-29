"""Generates 01_v_hr_retail_one_liner.sql: V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER, the store-wise HR one-liner
(sheet "HR RETAIL" of HR DASHBOARD ONE LINER <dd-mm-yyyy>.xlsb, Retail Support > 03-RETAIL HR > Dashboard), built from the
V2 Parivar HRMS copy in V2RETAIL.BRONZE (HRMS_* tables, synced daily by the HRMS -> Snowflake job on DataCenter).

Run:  python snowflake/hr-retail/build_view.py   (rewrites the .sql next to this file)

Definitions (09-Dec-2026, first version - reconcile with Retail HR):
  stores        GOLD.V_MIS_NAV_STORE_STATUS rows with ST_TYPE = 'STORE' (Active / Upcoming / Closed), hierarchy from
                RETAIL_HUB.STORE_HIERARCHY, location type from GOLD.HR_LOCATION_TYPE_MAP.
  employee      HRMS_EMP_MASTER, not deleted; active = IsActive, not resigned, no DateOfLeft (as PULSE.V_HR_EMPLOYEE).
                Store = the employee's HRMS location (STCode). Designation names are upper-cased and trimmed.
                29-Dec-2026 (V64150): store login IDs (Ecode = the store code, no department / designation / DOJ; 484 active)
                are left out - they were counted as employees, as excess and as WRONG DEPARTMENT UPDATED.
  manpower      every block except NAPS counts non-NAPS designations (NAPS has its own block, as in the Excel).
                Budget = HRMS_BGTSEATS_MASTER seats per LOC_CODE x DESIGNATION. Vacant / excess are per designation.
  KYC AVL       non-blank field on the active employee (13 fields: DOJ, bank, A/C, IFSC, addresses, mobile, email,
                Aadhaar, PAN, reporting head, UAN, ESIC). Counts only - no personal data leaves the view.
  TD / MTD      TD = yesterday (IST) for joining / separation; attendance TD = the day before yesterday, as in the Excel
                (yesterday's attendance is still being processed in HRMS). MTD = 1st of that month to TD. Status names are HRMS's.
  separation    inactive action with a leaving date (HRMS_EMP_ACTIVE_INACTIVE_HIST), non-revoked resignation last day
                (HRMS_EMP_SEPARATION) or DateOfLeft - DateOfLeft alone is empty for recent leavers.
  attrition %   separations MTD / active employees.
Blank on purpose (no source in Snowflake yet): BGV (V2 Parivar candidate list is not synced), RETAIL HR name,
store area, handover ageing, store opening-date revision count, other-location punching (punch devices do not map to
store codes reliably), gap remark (typed by hand in the Excel)."""
import os
import re

OUT = os.path.join(os.path.dirname(__file__), "01_v_hr_retail_one_liner.sql")
VIEW = "V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER"

DESGS = ["SM", "BENCH-SM", "ASM", "BENCH-ASM", "LP", "FM", "HEAD CASHIER", "ELECTRICIAN", "INTERNAL", "CASHIER", "LOBM", "LCM",
         "TINNY/WINNY - LOBM", "DC EXECUTIVE", "DC HEAD", "HK", "SG", "CUSTOMER RETURN", "MANAGEMENT TRAINEE", "EXECUTIVE", "CSD",
         "COMMANDO-SM", "COMMANDO-ASM", "COMMANDO-CASHIER", "COMMANDO-LOBM", "COMMANDO-FM", "COMMANDO-DCH", "COMMANDO-DC EXECUTIVE",
         "COMMANDO-HEAD CASHIER"]
NAPS = ["NAPS DC EXECUTIVE", "NAPS TINNY/WINNY - LOBM", "NAPS SG", "NAPS CASHIER", "NAPS HK", "NAPS LOBM", "NAPS HANDLER",
        "NAPS COMMANDO-LOBM", "NAPS COMMANDO-DC EXECUTIVE"]
ALIASES = {"ELETRICIAN": "ELECTRICIAN", "SECURITY GUARD": "SG"}   # spelling variants seen in HRMS
KYC = [("DOJ", 'coalesce(e."DOJ", e."JOINING DATE")::varchar'), ("BANK_NAME", 'e."BANK NAME"'), ("AC_NO", 'e."A/C NO"'),
       ("IFSC", 'e."BANK IFSC CODE"'), ("PERMANENT_ADDRESS", 'e."PERMANENT ADDRESS"'), ("PRESENT_ADDRESS", 'e."PRESENT ADDRESS"'),
       ("MOBILE", 'e."MOBILE"'), ("EMAIL", 'e."EMAIL ADDRESS"'), ("AADHAAR", 'e."AADHAR NO"'), ("PAN", 'e."PAN NO"'),
       ("REPORTING_HEAD", 'e."ReportHeadEcode"'), ("UAN", 'e."UAN NO"'), ("ESIC", 'e."ESICNO"')]
ATT = [("PRESENT", "Present"), ("ABSENT", "Absent"), ("MIS", "MIS"), ("QTR_DAY_ABSENT", "Quarter Day Absent"),
       ("HALF_DAY_ABSENT", "Half Day Absent"), ("GF", "GF")]


def slug(d):
    return re.sub(r"[^A-Z0-9]+", "_", d.upper()).strip("_")


def lit(s):
    return "'%s'" % s.replace("'", "''")


def desg_expr(col):
    s = "upper(trim(%s))" % col
    for a, b in ALIASES.items():
        s = "iff(%s = %s, %s, %s)" % ("upper(trim(%s))" % col, lit(a), lit(b), s)
    return s


def build():
    kyc_present = lambda expr: "nullif(upper(trim(%s)), '') is not null and upper(trim(%s)) not in ('NA', 'N/A', '-', '0', 'NULL')" % (expr, expr)
    emp_kyc = ",\n         ".join("iff(%s, 1, 0) as K_%s" % (kyc_present(x), k) for k, x in KYC)
    kyc_cols = ",\n       ".join("coalesce(k.%s_AVL, 0) as %s_AVL, coalesce(k.%s_NOT_AVL, 0) as %s_NOT_AVL" % (k, k, k, k) for k, _ in KYC)
    kyc_agg = ",\n         ".join("sum(K_%s) as %s_AVL, count(*) - sum(K_%s) as %s_NOT_AVL" % (k, k, k, k) for k, _ in KYC)
    kyc_ttl_avl = " + ".join("coalesce(k.%s_AVL, 0)" % k for k, _ in KYC)
    kyc_ttl_not = " + ".join("coalesce(k.%s_NOT_AVL, 0)" % k for k, _ in KYC)
    att_agg = ",\n         ".join("count_if(a.STATUS = %s and a.D = p.ATT_TD) as %s_TD, count_if(a.STATUS = %s) as %s_MTD" % (lit(s), k, lit(s), k)
                                  for k, s in ATT)
    att_cols = ",\n       ".join("coalesce(at.%s_TD, 0) as %s_TD, coalesce(at.%s_MTD, 0) as %s_MTD" % (k, k, k, k) for k, _ in ATT)
    piv = lambda lst: ",\n         ".join(
        "sum(iff(DESG = %s, BGT, 0)) as %s_BGT, sum(iff(DESG = %s, ACT, 0)) as %s_ACT" % (lit(d), slug(d), lit(d), slug(d)) for d in lst)
    desg_cols = lambda lst: ",\n       ".join(
        "coalesce(dp.%s_BGT, 0) as %s_BGT, coalesce(dp.%s_ACT, 0) as %s_ACT, coalesce(dp.%s_ACT, 0) - coalesce(dp.%s_BGT, 0) as %s_SH_EX"
        % ((slug(d),) * 7) for d in lst)
    ttl = lambda name, parts: ("%s as TTL_%s_BGT, %s as TTL_%s_ACT, (%s) - (%s) as TTL_%s_SH_EX"
                               % (" + ".join("coalesce(dp.%s_BGT, 0)" % slug(x) for x in parts), name,
                                  " + ".join("coalesce(dp.%s_ACT, 0)" % slug(x) for x in parts), name,
                                  " + ".join("coalesce(dp.%s_ACT, 0)" % slug(x) for x in parts),
                                  " + ".join("coalesce(dp.%s_BGT, 0)" % slug(x) for x in parts), name))
    naps_in = ", ".join(lit(d) for d in NAPS)

    return """-- GENERATED by snowflake/hr-retail/build_view.py - edit the generator, not this file.
-- %(view)s: store-wise HR one-liner (sheet HR RETAIL of HR DASHBOARD ONE LINER.xlsb) from the V2 Parivar HRMS copy.
-- Run as DATA_PLATFORM_ADMIN. Idempotent (create or replace).
use role DATA_PLATFORM_ADMIN;

create or replace view %(view)s
  comment = 'V2Pulse: HR RETAIL store one-liner (Retail Support > 03-RETAIL HR > Dashboard). HRMS (BRONZE.HRMS_*), counts only. BGV and manual columns blank. Generated by snowflake/hr-retail/build_view.py'
as
with p0 as (select convert_timezone('Asia/Kolkata', current_timestamp())::date as TODAY),
p as (
  select dateadd(day, -1, TODAY) as TD, date_trunc(month, dateadd(day, -1, TODAY)) as MS,
         dateadd(day, -2, TODAY) as ATT_TD, date_trunc(month, dateadd(day, -2, TODAY)) as ATT_MS
  from p0
),
st as (
  select upper(trim(s.SS_ST_CD)) as ST_CD, s.ST_STATUS, s.OLD_NEW, s.ST_OPEN_DT, s.ATTR_STATE
  from V2RETAIL.GOLD.V_MIS_NAV_STORE_STATUS s
  where s.ST_TYPE = 'STORE' and nullif(trim(s.SS_ST_CD), '') is not null
  qualify row_number() over (partition by upper(trim(s.SS_ST_CD)) order by s.ST_OPEN_DT desc nulls last) = 1
),
h as (
  select upper(trim(STORE_CODE)) as ST_CD, any_value(STORE_NAME) STORE_NAME, any_value(STORE_STATE) STORE_STATE,
         any_value(TERRITORY_CODE) TERRITORY_CODE, any_value(TERRITORY_NAME) TERRITORY_NAME,
         any_value(ZONE_CODE) ZONE_CODE, any_value(ZONE_EMP_NAME) ZONE_EMP_NAME, any_value(REGION_CODE) REGION_CODE,
         any_value(REGION_EMP_NAME) REGION_EMP_NAME, any_value(CLUSTER_CODE) CLUSTER_CODE, any_value(CLUSTER_EMP_NAME) CLUSTER_EMP_NAME
  from V2RETAIL.RETAIL_HUB.STORE_HIERARCHY group by 1
),
-- Retail Hub's territory columns are empty: the territory is the zone code's prefix (T1-Z3 -> T-1, zone Z3), as in the Excel;
-- a zone code without the prefix takes its zone's territory from the other stores
hz as (
  select ST_CD, ZONE_S as ZONE, coalesce(TERR_S, max(TERR_S) over (partition by ZONE_S)) as TERRITORY from (
    select ST_CD, coalesce(regexp_substr(ZONE_CODE, '(Z\\\\d+)$', 1, 1, 'e', 1), ZONE_CODE) as ZONE_S,
           coalesce(nullif(TERRITORY_CODE, ''), 'T-' || regexp_substr(ZONE_CODE, '^T(\\\\d+)-', 1, 1, 'e', 1)) as TERR_S
    from h)
),
loc as (
  select upper(trim("STCode")) as ST_CD, any_value("LocationName") as LOC_NAME
  from V2RETAIL.BRONZE.HRMS_LOCATION_MASTER where coalesce("IsDeleted", false) = false group by 1
),
lt as (select upper(trim(LOC_CD)) as ST_CD, any_value(LOC_TYPE) as LOC_TYPE from V2RETAIL.GOLD.HR_LOCATION_TYPE_MAP group by 1),
emp_all as (
  select e."EmployeeId" as EMP_ID, upper(trim(e."Ecode")) as ECODE, upper(trim(l."STCode")) as ST_CD,
         %(desg)s as DESG,
         upper(trim(dp."DepartmentName")) as DEPT,
         coalesce(e."DOJ", e."JOINING DATE") as DOJ, e."DateOfLeft" as DOL,
         (e."IsActive" and coalesce(e."isresgined", false) = false and e."DateOfLeft" is null) as IS_ACTIVE,
         %(emp_kyc)s
  from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
  join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
  left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER d on d."DesignationId" = e."DesignationId"
  left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER dp on dp."DepartmentId" = e."DepartmentId"
  where e."Ecode" is not null and coalesce(e."IsDeleted", false) = false
    and upper(trim(e."Ecode")) is distinct from upper(trim(l."STCode"))   -- store login IDs (Ecode = store code), not employees
),
emp as (select * from emp_all where IS_ACTIVE and coalesce(DESG, '') not in (%(naps_in)s)),
seat as (
  select upper(trim(LOC_CODE)) as ST_CD, %(bdesg)s as DESG, count(*) as BGT
  from V2RETAIL.BRONZE.HRMS_BGTSEATS_MASTER where ACTIVE group by 1, 2
),
act as (select ST_CD, coalesce(DESG, '(NO DESIGNATION)') as DESG, count(*) as ACT from emp_all where IS_ACTIVE group by 1, 2),
dg as (
  select coalesce(s.ST_CD, a.ST_CD) as ST_CD, coalesce(s.DESG, a.DESG) as DESG, coalesce(s.BGT, 0) as BGT, coalesce(a.ACT, 0) as ACT
  from seat s full outer join act a on a.ST_CD = s.ST_CD and a.DESG = s.DESG
),
mp as (
  select ST_CD,
         sum(iff(DESG in (%(naps_in)s), 0, BGT)) as BGT_SEATS,
         sum(iff(DESG in (%(naps_in)s), 0, ACT)) as EMP_ACT,
         sum(iff(DESG in (%(naps_in)s), 0, greatest(BGT - ACT, 0))) as EMP_VACANT,
         sum(iff(DESG in (%(naps_in)s), 0, greatest(ACT - BGT, 0))) as EMP_EXCESS,
         sum(iff(DESG in (%(naps_in)s), BGT, 0)) as NAPS_BGT,
         sum(iff(DESG in (%(naps_in)s), ACT, 0)) as NAPS_ACT
  from dg group by 1
),
dp as (
  select ST_CD,
         %(piv)s
  from dg group by 1
),
wd as (select ST_CD, count(*) as WRONG_DEPT from emp where coalesce(DEPT, '') <> 'RETAIL OPERATIONS' group by 1),
k as (
  select ST_CD,
         %(kyc_agg)s
  from emp group by 1
),
a as (
  select upper(trim(x."ECode")) as ECODE, x."AttendanceDate" as D, x."Status" as STATUS
  from V2RETAIL.BRONZE.HRMS_ATTENDANCE x, p
  where x."AttendanceDate" between p.ATT_MS and p.ATT_TD
),
at as (
  select e.ST_CD,
         %(att_agg)s
  from a join emp e on e.ECODE = a.ECODE cross join p
  group by 1
),
jn as (
  select x.ST_CD, count_if(x.DOJ = p.TD) as JOINING_TD, count_if(x.DOJ between p.MS and p.TD) as JOINING_MTD
  from emp_all x cross join p
  where coalesce(x.DESG, '') not in (%(naps_in)s)
  group by 1
),
-- a leaver = an inactive action with a leaving date (HRMS_EMP_ACTIVE_INACTIVE_HIST, ActionPerformed 'False'), a non-revoked
-- resignation last day (HRMS_EMP_SEPARATION) or DateOfLeft; one row per employee, latest date
lv as (
  select EMP_ID, max(D) as D from (
    select "EmpId" as EMP_ID, "LeavingDate"::date as D from V2RETAIL.BRONZE.HRMS_EMP_ACTIVE_INACTIVE_HIST
     where "ActionPerformed" = 'False' and coalesce("IsDeleted", false) = false and "LeavingDate" is not null
    union all
    select "EmployeeId", "LastDay"::date from V2RETAIL.BRONZE.HRMS_EMP_SEPARATION
     where coalesce("IsRevoked", false) = false and "LastDay" is not null
    union all
    select "EmployeeId", "DateOfLeft" from V2RETAIL.BRONZE.HRMS_EMP_MASTER where "DateOfLeft" is not null
  ) group by 1
),
sp as (
  select x.ST_CD, count_if(lv.D = p.TD) as SEPARATION_TD, count_if(lv.D between p.MS and p.TD) as SEPARATION_MTD
  from lv join emp_all x on x.EMP_ID = lv.EMP_ID cross join p
  where coalesce(x.DESG, '') not in (%(naps_in)s)
  group by 1
)
select row_number() over (order by hz.TERRITORY nulls last, try_to_number(substr(hz.ZONE, 2)) nulls last, h.CLUSTER_CODE nulls last, st.ST_CD) as ROW_SEQ,
       st.ST_CD, coalesce(h.STORE_NAME, loc.LOC_NAME) as ST_NAME, coalesce(nullif(h.STORE_STATE, ''), st.ATTR_STATE) as STATE,
       null::varchar as STORE_AREA, lt.LOC_TYPE,
       null::varchar as RETAIL_HR_NM,
       hz.TERRITORY, nullif(h.TERRITORY_NAME, '') as TERRITORY_NM, hz.ZONE, h.ZONE_EMP_NAME as ZM_NM,
       h.CLUSTER_CODE as CLUSTER, h.CLUSTER_EMP_NAME as CM_NAME, h.REGION_CODE as REGION, h.REGION_EMP_NAME as RM,
       to_char(st.ST_OPEN_DT, 'MON-YYYY') as NEW_ST_OP_MONTH, st.ST_OPEN_DT as NEW_ST_OP_DATE,
       st.OLD_NEW as ST_STATUS_OLD_NEW, st.ST_STATUS,
       null::number as STORE_OP_DT_REVISED_COUNT, null::number as HANDOVER_AGING,
       coalesce(mp.BGT_SEATS, 0) as BGT_SEATS, coalesce(mp.EMP_ACT, 0) as EMP_ACT,
       coalesce(mp.EMP_VACANT, 0) as EMP_VACANT, coalesce(mp.EMP_EXCESS, 0) as EMP_EXCESS,
       coalesce(wd.WRONG_DEPT, 0) as WRONG_DEPT_UPDATED,
       coalesce(mp.EMP_ACT, 0) - coalesce(wd.WRONG_DEPT, 0) as EMP_AVAILABLE,
       coalesce(mp.EMP_ACT, 0) - coalesce(mp.BGT_SEATS, 0) as MNPR_SHORT_EXCESS,
       %(kyc_cols)s,
       %(kyc_ttl_avl)s as TTL_AVL,
       %(kyc_ttl_not)s as TTL_NOT_AVL,
       coalesce(mp.EMP_ACT, 0) as ATT_MANPOWER_BGT, coalesce(at.PRESENT_TD, 0) as ATT_MANPOWER_ACT,
       div0(coalesce(at.PRESENT_TD, 0), coalesce(mp.EMP_ACT, 0)) as ATT_MANPOWER_COMP_PCT,
       coalesce(at.PRESENT_TD, 0) - coalesce(mp.EMP_ACT, 0) as ATT_MANPOWER_SHT_EXC,
       %(att_cols)s,
       null::number as OTHER_LOC_PUNCH_TD, null::number as OTHER_LOC_PUNCH_MTD,
       coalesce(jn.JOINING_TD, 0) as JOINING_TD, coalesce(jn.JOINING_MTD, 0) as JOINING_MTD,
       null::number as BGV_TD_APPROVED, null::number as BGV_TD_REJECTED, null::number as BGV_TD_HOLD,
       null::number as BGV_MTD_APPROVED, null::number as BGV_MTD_REJECTED, null::number as BGV_MTD_HOLD,
       coalesce(sp.SEPARATION_TD, 0) as SEPARATION_TD, coalesce(sp.SEPARATION_MTD, 0) as SEPARATION_MTD,
       div0(coalesce(sp.SEPARATION_MTD, 0), coalesce(mp.EMP_ACT, 0)) as ATTRITION_PCT_MTD,
       coalesce(mp.NAPS_BGT, 0) as STORE_NAPS_BGT, coalesce(mp.NAPS_ACT, 0) as STORE_NAPS_ACT,
       coalesce(mp.NAPS_ACT, 0) - coalesce(mp.NAPS_BGT, 0) as STORE_NAPS_SH_EX,
       div0(coalesce(mp.NAPS_ACT, 0), coalesce(mp.NAPS_BGT, 0)) as NAPS_COMP_PCT,
       %(naps_cols)s,
       iff(coalesce(mp.NAPS_ACT, 0) = 0, 1, 0) as WITHOUT_NAPS_STORE,
       %(desg_cols)s,
       %(ttl_sm)s,
       %(ttl_asm)s,
       null::varchar as GAP_REMARK,
       p.ATT_TD as ATTENDANCE_TD_DATE, p.TD as TD_DATE,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED   -- IST, as shown on the page
from st cross join p
left join h on h.ST_CD = st.ST_CD
left join hz on hz.ST_CD = st.ST_CD
left join loc on loc.ST_CD = st.ST_CD
left join lt on lt.ST_CD = st.ST_CD
left join mp on mp.ST_CD = st.ST_CD
left join dp on dp.ST_CD = st.ST_CD
left join wd on wd.ST_CD = st.ST_CD
left join k on k.ST_CD = st.ST_CD
left join at on at.ST_CD = st.ST_CD
left join jn on jn.ST_CD = st.ST_CD
left join sp on sp.ST_CD = st.ST_CD;

grant select on view %(view)s to role PULSE_SVC_ROLE;
""" % dict(view=VIEW, desg=desg_expr('d."DesignationName"'), bdesg=desg_expr("DESIGNATION"), emp_kyc=emp_kyc, naps_in=naps_in,
           piv=piv(DESGS + NAPS), kyc_agg=kyc_agg, att_agg=att_agg, kyc_cols=kyc_cols, kyc_ttl_avl=kyc_ttl_avl, kyc_ttl_not=kyc_ttl_not,
           att_cols=att_cols, naps_cols=desg_cols(NAPS), desg_cols=desg_cols(DESGS),
           ttl_sm=ttl("SM", ["SM", "BENCH-SM", "COMMANDO-SM"]), ttl_asm=ttl("ASM", ["ASM", "BENCH-ASM", "COMMANDO-ASM"]))


def select_sql():
    """The view body as a plain SELECT (for testing without creating anything)."""
    s = build()
    body = s.split("\nas\n", 1)[1]
    return body.split(";\n\ngrant", 1)[0]


if __name__ == "__main__":
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(build())
    print("wrote", OUT)
