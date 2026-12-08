"""Dashboards for the Retail Operations > RETAIL NAVIGATION > MASTERS folders: one dashboard per master, filed next to that master's table reports.

  ARTICLE MASTER     articles by file, segment, MC, brand, status, MRP type, range, vendor, creation month   (all 5 files, 1.8 M articles)
  PLANNOGRAM MASTER  store fixture/accessory BOM: budget MBQ vs store stock, short and excess                   (ST BOM SUMMARY sheet, store scope)
  ESIC MASTER        headcount by company, department, designation, state, gender, joining month       (HR / EXEC / PLATFORM only)
  FESTIVAL MASTER    LYSP calendar: festival / lagan store-days and temperature by date, zone, region                      (DAY_WISE sheet, store scope)
  SEAT MASTER        budget seats vs employees by department, sub department, designation, location           (SEAT MASTER + EMP. MASTER, store scope)
  SIS RATE MASTER    SIS counters, square feet and budget rent by zone, region, counter type, location         (DETAILS sheet, store scope)

Source: the same V2RETAIL.PULSE.V_BI_* views as the table reports. Article, ESIC, Festival and Seat read dashboard views V_BI_MST_* (union / numeric casts; the ESIC one has no names, IDs, bank or Aadhaar columns)."""
import logging
import uuid

from .bi_catalog import D, M, V

TREE_CODE = "RETAIL_OPS"
BASE = ["RETAIL NAVIGATION", "MASTERS"]
CATEGORY = "Retail navigation"
AUDIENCE = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF", "FINANCE", "ZONAL_HEAD", "REGIONAL_HEAD"]
HR_ONLY = ["HR", "EXEC", "PLATFORM"]


def _kpis(*items):
    w = 12 // len(items)
    return [V("k%d" % (i + 1), "kpi", t, i * w, 0, w, 2, measures=[m]) for i, (t, m) in enumerate(items)]


def _ds(code, name, desc, view, scope, dims, measures, audience=AUDIENCE):
    return dict(code=code, name=name, description=desc, view=view, snapshot_dim=None, scope=scope, cache=3600, audience=audience,
                refresh="Master data: changes when the master file is reloaded.", dimensions=dims, measures=measures)


def _dash(folder, code, name, dataset, desc, pages, audience=AUDIENCE):
    return dict(folder=folder, name=name, category=CATEGORY, dataset=dataset, audience=audience, report_code=code, description=desc,
                definition={"version": 1, "filters": [], "pages": pages})


# ---------------------------------------------------------------- ARTICLE MASTER
_A = "Article"
ART_DS = _ds("mst_article", "Article master", "All five article master files (GM, KIDS, LADIES, MENS, UNUSED) by file, segment, MC, brand and status.", "V_BI_MST_ARTICLE", None,
             [D("file", "Master file", "MASTER_FILE", group=_A), D("segment", "Segment", "SEGMENT", group=_A), D("mc", "Report MC", "REPORT_MC_DESC", group=_A),
              D("brand", "Brand", "BRAND", group=_A), D("art_typ", "Article type", "ART_TYP", group=_A), D("gen_stat", "Generic article status", "GEN_ART_STAT", group=_A),
              D("var_stat", "Variant article status", "VAR_ART_STAT", group=_A), D("mrp_typ", "MRP type", "MRP_TYP", group=_A),
              D("mvgr_seg", "MVGR segment", "MVGR_SEG", group=_A), D("rng_seg", "Range segment", "RNG_SEG", group=_A), D("buying", "Buying type", "BUYING_TYPE", group=_A),
              D("vendor", "Vendor code", "VND_CD", group=_A), D("cr_month", "Created month", "ART_CR_MONTH", "date", "Time", "month")],
             [M("articles", "Articles", "ART", agg="count", time_agg="sum"), M("gen_arts", "Generic articles", "GEN_ART", agg="count_distinct", time_agg="sum"),
              M("vendors", "Vendors", "VND_CD", agg="count_distinct", time_agg="sum"), M("mcs", "MCs", "REPORT_MC_DESC", agg="count_distinct", time_agg="sum"),
              M("avg_mrp", "Average MRP", "MRP_1", agg="avg", fmt="inr"), M("avg_cost", "Average cost", "COST", agg="avg", fmt="inr")])
_AM = ["articles", "gen_arts", "vendors", "avg_mrp", "avg_cost"]
_AS = [{"dim": "file"}, {"dim": "segment"}, {"dim": "gen_stat"}, {"dim": "mrp_typ"}]
ART_DASH = _dash("ARTICLE MASTER", "artmst-dashboard", "Article master — dashboard", "mst_article",
                 "Article master in numbers: articles, generic articles, vendors and average MRP / cost by file, segment, MC, brand, status and creation month.", [
    {"id": "p1", "name": "Overview", "slicers": _AS,
     "visuals": _kpis(("Articles", "articles"), ("Generic articles", "gen_arts"), ("Vendors", "vendors"), ("Average MRP", "avg_mrp")) + [
         V("c1", "column", "Articles by master file", 0, 2, 6, 6, dims=["file"], measures=["articles", "gen_arts"], sort={"by": "articles", "dir": "desc"}),
         V("b1", "bar", "Top 15 MCs by articles", 6, 2, 6, 6, dims=["mc"], measures=["articles"], sort={"by": "articles", "dir": "desc"}, limit=15),
         V("t1", "table", "Segments", 0, 8, 12, 6, dims=["file", "segment"], measures=_AM, sort={"by": "articles", "dir": "desc"}, limit=50)]},
    {"id": "p2", "name": "Status and type", "slicers": _AS,
     "visuals": [V("c1", "column", "Generic article status", 0, 0, 4, 6, dims=["gen_stat"], measures=["articles"], limit=12),
                 V("c2", "column", "Article type", 4, 0, 4, 6, dims=["art_typ"], measures=["articles"], limit=12),
                 V("c3", "column", "MRP type", 8, 0, 4, 6, dims=["mrp_typ"], measures=["articles"], limit=12),
                 V("t1", "table", "Range and MVGR segment", 0, 6, 12, 8, dims=["rng_seg", "mvgr_seg"], measures=_AM, sort={"by": "articles", "dir": "desc"}, limit=100)]},
    {"id": "p3", "name": "MC and brand", "slicers": _AS + [{"dim": "buying"}],
     "visuals": [V("t1", "table", "Report MCs", 0, 0, 12, 8, dims=["mc"], measures=_AM, sort={"by": "articles", "dir": "desc"}, limit=500),
                 V("t2", "table", "Brands", 0, 8, 12, 8, dims=["brand"], measures=_AM, sort={"by": "articles", "dir": "desc"}, limit=200)]},
    {"id": "p4", "name": "Vendors", "slicers": _AS,
     "visuals": [V("t1", "table", "Vendors", 0, 0, 12, 12, dims=["vendor"], measures=["articles", "gen_arts", "mcs", "avg_mrp", "avg_cost"],
                   sort={"by": "articles", "dir": "desc"}, limit=500)]},
    {"id": "p5", "name": "Created month", "slicers": _AS,
     "visuals": [V("l1", "line", "Articles created by month", 0, 0, 12, 6, dims=["cr_month"], measures=["articles"], sort={"by": "cr_month", "dir": "asc"}),
                 V("t1", "table", "By created month", 0, 6, 12, 8, dims=["cr_month"], measures=_AM, sort={"by": "cr_month", "dir": "desc"}, limit=120)]}])

# ---------------------------------------------------------------- PLANNOGRAM MASTER
_S = "Store"
PLNG_DS = _ds("mst_plng_bom", "Planogram store BOM", "Store fixture and accessory BOM (ST BOM SUMMARY): budget MBQ, store stock, short and excess.",
              "V_BI_PLNG_ST_BOM_SUMMARY", "ST_CD",
              [D("store", "Store code", "ST_CD", group=_S), D("store_name", "Store", "ST_NM", group=_S), D("status", "Store status", "STATUS", group=_S),
               D("dc", "Tag DC", "TAG_DC", group=_S), D("father", "Father attribute", "FATHER_ATTRIBUTES_NEW", group="Item"),
               D("article", "Article", "ARTICLE", group="Item"), D("child", "Child attribute", "CHILD_ATTRIBUTES", group="Item")],
              [M("bgt_mbq", "Budget MBQ", "BGT_MBQ", time_agg="sum"), M("st_stk", "Store stock", "ST_STK", time_agg="sum"),
               M("mrst_stk", "MRST stock", "MRST_STK", time_agg="sum"), M("short", "Short (MBQ vs stock)", "MBQ_VS_ST_STK_SHORT", time_agg="sum"),
               M("excess", "Excess", "EXCESS", time_agg="sum"), M("stores", "Stores", "ST_CD", agg="count_distinct", time_agg="sum"),
               M("fill", "Stock vs MBQ", agg="ratio", num="st_stk", den="bgt_mbq", fmt="pct")])
_PM = ["bgt_mbq", "st_stk", "fill", "short", "excess"]
_PS = [{"dim": "dc"}, {"dim": "status"}, {"dim": "father"}]
PLNG_DASH = _dash("PLANNOGRAM MASTER", "plng-dashboard", "Planogram master — dashboard", "mst_plng_bom",
                  "Store fixture and accessory BOM: budget MBQ against store stock, with short and excess by DC, store and item.", [
    {"id": "p1", "name": "Overview", "slicers": _PS,
     "visuals": _kpis(("Budget MBQ", "bgt_mbq"), ("Store stock", "st_stk"), ("Short", "short"), ("Excess", "excess")) + [
         V("c1", "column", "MBQ vs stock by DC", 0, 2, 6, 6, dims=["dc"], measures=["bgt_mbq", "st_stk"], sort={"by": "bgt_mbq", "dir": "desc"}),
         V("b1", "bar", "Top 15 items by short", 6, 2, 6, 6, dims=["father"], measures=["short"], sort={"by": "short", "dir": "desc"}, limit=15),
         V("t1", "table", "Items", 0, 8, 12, 8, dims=["father", "article"], measures=_PM, sort={"by": "short", "dir": "desc"}, limit=200)]},
    {"id": "p2", "name": "Stores", "slicers": _PS,
     "visuals": [V("t1", "table", "All stores", 0, 0, 12, 12, dims=["store", "store_name", "dc", "status"], measures=_PM + ["mrst_stk"],
                   sort={"by": "short", "dir": "desc"}, limit=500)]}])

# ---------------------------------------------------------------- ESIC MASTER (personal data: aggregates only, HR / EXEC / PLATFORM)
_E = "Employee"
ESIC_DS = _ds("mst_esic", "ESIC employee master", "Employee master headcount (no names or IDs exposed: aggregates only).",
              "V_BI_MST_ESIC", None,
              [D("company", "Company", "COMPANY", group=_E), D("dept", "Department", "DEPARTMENT", group=_E), D("desg", "Designation", "DESIGNATION", group=_E),
               D("role", "Role", "ROLE_NAME", group=_E), D("state", "State", "STATES", group=_E), D("sex", "Gender", "SEX", group=_E),
               D("active", "Active", "IS_ACTIVE", group=_E), D("is_store", "Store employee", "IS_STORE", group=_E), D("status", "Employee status", "EMPSTATUS", group=_E),
               D("doj_month", "Joining month", "DOJ_MONTH", "date", "Time", "month")],
              [M("emps", "Employees", "EMPS", time_agg="sum"), M("depts", "Departments", "DEPARTMENT", agg="count_distinct", time_agg="sum"),
               M("desgs", "Designations", "DESIGNATION", agg="count_distinct", time_agg="sum"), M("states", "States", "STATES", agg="count_distinct", time_agg="sum")], audience=HR_ONLY)
_EM = ["emps", "depts", "desgs"]
_ES = [{"dim": "company"}, {"dim": "active"}, {"dim": "state"}, {"dim": "dept"}]
ESIC_DASH = _dash("ESIC MASTER", "esic-dashboard", "ESIC master — dashboard", "mst_esic",
                  "Headcount by company, department, designation, state, gender and joining month (aggregates only; HR / EXEC / PLATFORM).", [
    {"id": "p1", "name": "Overview", "slicers": _ES,
     "visuals": _kpis(("Employees", "emps"), ("Departments", "depts"), ("Designations", "desgs"), ("States", "states")) + [
         V("c1", "column", "Employees by company", 0, 2, 6, 6, dims=["company"], measures=["emps"], sort={"by": "emps", "dir": "desc"}, limit=12),
         V("b1", "bar", "Top 15 departments", 6, 2, 6, 6, dims=["dept"], measures=["emps"], sort={"by": "emps", "dir": "desc"}, limit=15),
         V("t1", "table", "Departments", 0, 8, 12, 8, dims=["dept"], measures=_EM, sort={"by": "emps", "dir": "desc"}, limit=100)]},
    {"id": "p2", "name": "Designation and role", "slicers": _ES,
     "visuals": [V("c1", "column", "Gender", 0, 0, 4, 6, dims=["sex"], measures=["emps"], limit=5),
                 V("c2", "column", "Store / office", 4, 0, 4, 6, dims=["is_store"], measures=["emps"], limit=5),
                 V("c3", "column", "Employee status", 8, 0, 4, 6, dims=["status"], measures=["emps"], limit=10),
                 V("t1", "table", "Designations", 0, 6, 12, 10, dims=["desg"], measures=_EM, sort={"by": "emps", "dir": "desc"}, limit=300)]},
    {"id": "p3", "name": "States", "slicers": _ES,
     "visuals": [V("t1", "table", "States", 0, 0, 12, 10, dims=["state"], measures=_EM, sort={"by": "emps", "dir": "desc"}, limit=60)]},
    {"id": "p4", "name": "Joining month", "slicers": _ES,
     "visuals": [V("l1", "line", "Joiners by month", 0, 0, 12, 6, dims=["doj_month"], measures=["emps"], sort={"by": "doj_month", "dir": "asc"}),
                 V("t1", "table", "By joining month", 0, 6, 12, 8, dims=["doj_month"], measures=_EM, sort={"by": "doj_month", "dir": "desc"}, limit=240)]}],
    audience=HR_ONLY)

# ---------------------------------------------------------------- FESTIVAL MASTER (LYSP day-wise; the sheet's sale value columns are empty, so: the calendar)
FEST_DS = _ds("mst_lysp_day", "LYSP day-wise", "Festival LYSP day-wise calendar: store-days, festival days, lagan days and temperature by store and date.",
              "V_BI_MST_LYSP_DAY", "ST_CD",
              [D("date", "Date", "DATE", "date", "Time", "day"), D("month", "Month", "MTH", group="Time"), D("weekday", "Day of week", "DAY_WEEK", group="Time"),
               D("zone", "Zone", "ZONE", group=_S), D("region", "Region", "REG", group=_S), D("cluster", "Cluster", "CLUSTER", group=_S),
               D("state", "State", "STATE_NM", group=_S), D("store", "Store code", "ST_CD", group=_S), D("store_name", "Store", "ST_NM", group=_S),
               D("st_status", "Store status", "ST_STATS_TD", group=_S), D("fest", "Festival", "FEST_IMP_NM_1", group="Festival"),
               D("before_fest", "Days before festival", "IMP_DAY_BEFR_FEST", group="Festival"), D("lagan", "Lagan", "LAGAN_IMP", group="Festival"),
               D("community", "Community", "COMMUNITY", group="Festival")],
              [M("store_days", "Store-days", "STORE_DAYS", time_agg="sum"), M("fest_days", "Festival store-days", "FEST_DAYS", time_agg="sum"),
               M("lagan_days", "Lagan store-days", "LAGAN_DAYS", time_agg="sum"), M("fest_share", "Festival share of days", agg="ratio", num="fest_days", den="store_days", fmt="pct"),
               M("temp", "Average temperature", "TEMP", agg="avg"), M("stores", "Stores", "ST_CD", agg="count_distinct", time_agg="sum"),
               M("bgt", "Budget sale", "BGT_SALE", fmt="inr", time_agg="sum"), M("ly", "LY sale", "LY_SALE", fmt="inr", time_agg="sum")])
_FM = ["store_days", "fest_days", "fest_share", "lagan_days", "temp"]
_FS = [{"dim": "zone"}, {"dim": "region"}, {"dim": "fest"}, {"dim": "st_status"}]
FEST_DASH = _dash("FESTIVAL MASTER", "lysp-dashboard", "Festival master — dashboard", "mst_lysp_day",
                  "LYSP festival calendar: festival and lagan days, temperature and stores by date, festival, zone, region and store.", [
    {"id": "p1", "name": "Overview", "slicers": _FS,
     "visuals": _kpis(("Stores", "stores"), ("Festival store-days", "fest_days"), ("Lagan store-days", "lagan_days"), ("Average temperature", "temp")) + [
         V("l1", "line", "Festival and lagan store-days by date", 0, 2, 12, 6, dims=["date"], measures=["fest_days", "lagan_days"], sort={"by": "date", "dir": "asc"}),
         V("t1", "table", "Zones", 0, 8, 12, 6, dims=["zone"], measures=_FM + ["stores"], sort={"by": "fest_days", "dir": "desc"}, limit=20)]},
    {"id": "p2", "name": "Festivals", "slicers": _FS,
     "visuals": [V("b1", "bar", "Store-days by festival", 0, 0, 12, 6, dims=["fest"], measures=["fest_days"], sort={"by": "fest_days", "dir": "desc"}, limit=25),
                 V("t1", "table", "Festival and days before", 0, 6, 12, 8, dims=["fest", "before_fest"], measures=["fest_days", "stores", "temp"],
                   sort={"by": "fest_days", "dir": "desc"}, limit=300)]},
    {"id": "p3", "name": "Months", "slicers": _FS,
     "visuals": [V("t1", "table", "Months", 0, 0, 12, 8, dims=["month"], measures=_FM, limit=24),
                 V("t2", "table", "Regions", 0, 8, 12, 8, dims=["zone", "region"], measures=_FM + ["stores"], sort={"by": "fest_days", "dir": "desc"}, limit=100)]},
    {"id": "p4", "name": "Stores", "slicers": _FS,
     "visuals": [V("t1", "table", "All stores", 0, 0, 12, 12, dims=["store", "store_name", "zone", "region"], measures=_FM,
                   sort={"by": "fest_days", "dir": "desc"}, limit=500)]}])

# ---------------------------------------------------------------- SEAT MASTER (budget seats vs employees)
SEAT_DS = _ds("mst_seat", "Seat master", "Budget seats (SEAT MASTER sheet) against employees (EMP. MASTER sheet) by location, department and designation.",
              "V_BI_MST_SEAT", "LOC",
              [D("loc", "Location", "LOC", group=_S), D("loc_type", "Location type", "LOC_TYPE", group=_S), D("dept", "Department", "DEPT", group="Seat"),
               D("sub_dept", "Sub department", "SUB_DEPT", group="Seat"), D("desg", "Designation", "DESIGNATION", group="Seat")],
              [M("seats", "Budget seats", "SEATS", time_agg="sum"), M("emps", "Employees", "EMPS", time_agg="sum"),
               M("fill", "Seats filled", agg="ratio", num="emps", den="seats", fmt="pct"), M("locs", "Locations", "LOC", agg="count_distinct", time_agg="sum")])
_SM = ["seats", "emps", "fill"]
_SS = [{"dim": "loc_type"}, {"dim": "dept"}, {"dim": "sub_dept"}]
SEAT_DASH = _dash("SEAT MASTER", "seat-dashboard", "Seat master — dashboard", "mst_seat",
                  "Budget seats against employees in place by location type, department, sub department, designation and location.", [
    {"id": "p1", "name": "Overview", "slicers": _SS,
     "visuals": _kpis(("Budget seats", "seats"), ("Employees", "emps"), ("Seats filled", "fill"), ("Locations", "locs")) + [
         V("c1", "column", "Seats vs employees by location type", 0, 2, 6, 6, dims=["loc_type"], measures=["seats", "emps"], sort={"by": "seats", "dir": "desc"}),
         V("b1", "bar", "Seats vs employees by department", 6, 2, 6, 6, dims=["dept"], measures=["seats", "emps"], sort={"by": "seats", "dir": "desc"}, limit=20),
         V("t1", "table", "Departments", 0, 8, 12, 8, dims=["dept", "sub_dept"], measures=_SM, sort={"by": "seats", "dir": "desc"}, limit=200)]},
    {"id": "p2", "name": "Designations", "slicers": _SS,
     "visuals": [V("t1", "table", "Designations", 0, 0, 12, 12, dims=["dept", "desg"], measures=_SM, sort={"by": "seats", "dir": "desc"}, limit=500)]},
    {"id": "p3", "name": "Locations", "slicers": _SS,
     "visuals": [V("t1", "table", "All locations", 0, 0, 12, 12, dims=["loc", "loc_type"], measures=_SM, sort={"by": "seats", "dir": "desc"}, limit=1000)]}])

# ---------------------------------------------------------------- SIS RATE MASTER
SIS_DS = _ds("mst_sis", "SIS rate master", "SIS counters (DETAILS sheet): counters, square feet and budget rent by store, counter type and location.",
             "V_BI_SIS_DETAILS", "ST_CD",
             [D("zone", "Zone", "ZONE", group=_S), D("region", "Region", "REGION", group=_S), D("area", "Area", "AREA", group=_S),
              D("store", "Store code", "ST_CD", group=_S), D("store_name", "Store", "ST_NM", group=_S),
              D("ctype", "Counter type", "COUNTER_TYPE", group="Counter"), D("cname", "Counter name", "COUNTER_NAME", group="Counter"),
              D("vendor", "Vendor code", "VENDER_CODE", group="Counter"), D("location", "Location", "LOCATION", group="Counter")],
             [M("counters", "Counters", "NO_OF_COUNTER", time_agg="sum"), M("sqft", "Square feet", "SQ_FT", time_agg="sum"),
              M("rent", "Budget rent", "BGT_RENT", fmt="inr", time_agg="sum"), M("rent_psf", "Rent per sq ft", agg="ratio", num="rent", den="sqft", fmt="inr"),
              M("stores", "Stores", "ST_CD", agg="count_distinct", time_agg="sum")])
_IM = ["counters", "sqft", "rent", "rent_psf"]
_IS = [{"dim": "zone"}, {"dim": "region"}, {"dim": "ctype"}, {"dim": "location"}]
SIS_DASH = _dash("SIS RATE MASTER", "sis-dashboard", "SIS rate master — dashboard", "mst_sis",
                 "SIS counters, square feet and budget rent by zone, region, counter type, counter, location and store.", [
    {"id": "p1", "name": "Overview", "slicers": _IS,
     "visuals": _kpis(("Counters", "counters"), ("Square feet", "sqft"), ("Budget rent", "rent"), ("Stores", "stores")) + [
         V("c1", "column", "Budget rent by zone", 0, 2, 6, 6, dims=["zone"], measures=["rent"], sort={"by": "rent", "dir": "desc"}),
         V("b1", "bar", "Counters by counter type", 6, 2, 6, 6, dims=["ctype"], measures=["counters"], sort={"by": "counters", "dir": "desc"}, limit=15),
         V("t1", "table", "Regions", 0, 8, 12, 6, dims=["zone", "region"], measures=_IM + ["stores"], sort={"by": "rent", "dir": "desc"}, limit=100)]},
    {"id": "p2", "name": "Counters", "slicers": _IS,
     "visuals": [V("t1", "table", "Counters", 0, 0, 12, 12, dims=["ctype", "cname", "vendor"], measures=_IM + ["stores"], sort={"by": "rent", "dir": "desc"}, limit=500)]},
    {"id": "p3", "name": "Stores", "slicers": _IS,
     "visuals": [V("t1", "table", "All stores", 0, 0, 12, 12, dims=["store", "store_name", "zone", "region"], measures=_IM,
                   sort={"by": "rent", "dir": "desc"}, limit=500)]}])

DATASETS = [ART_DS, PLNG_DS, ESIC_DS, FEST_DS, SEAT_DS, SIS_DS]
REPORTS = [ART_DASH, PLNG_DASH, ESIC_DASH, FEST_DASH, SEAT_DASH, SIS_DASH]


def _child(cur, tree, name, parent):
    cur.execute("select id, path from nav.folder where tree = %s and section = 'reports' and parent_id is not distinct from %s"
                " and lower(name) = lower(%s) and not is_archived", (tree, parent["id"] if parent else None, name))
    return cur.fetchone()


def _create(cur, tree, name, parent, desc):
    fid = uuid.uuid4()
    path = (parent["path"] if parent else "/") + str(fid) + "/"
    cur.execute("select coalesce(max(sort_order), 0) + 10 n from nav.folder where tree = %s and section = 'reports'"
                " and parent_id is not distinct from %s", (tree, parent["id"] if parent else None))
    cur.execute("insert into nav.folder (id, tree, parent_id, name, description, path, sort_order) values (%s,%s,%s,%s,%s,%s,%s)"
                " returning id, path", (fid, tree, parent["id"] if parent else None, name, desc, path, cur.fetchone()["n"]))
    return cur.fetchone()


def seed(cur, rid):
    """A dashboard link in each MASTERS sub-folder. A failure is logged and rolled back to a savepoint, so it can never stop V2Pulse from starting."""
    cur.execute("savepoint masterdash_seed")
    try:
        _seed(cur, rid)
        cur.execute("release savepoint masterdash_seed")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint masterdash_seed")
        logging.getLogger("pulse").warning("masterdash seed skipped: %s", e)


def _seed(cur, rid):
    cur.execute("select 1 from iam.org_node where node_type = 'dept' and code = %s", (TREE_CODE,))
    if not cur.fetchone():
        return
    tree = "dept:" + TREE_CODE
    for dash in REPORTS:
        # audience is re-applied on every start so the ESIC dashboard cannot drift wider than HR / EXEC / PLATFORM
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags)"
                    " values (%s,%s,%s,'department',%s,'Data Platform','link',%s,%s,%s) on conflict (code) do update set url = excluded.url,"
                    " name = excluded.name, description = excluded.description, audience_roles = excluded.audience_roles",
                    (dash["report_code"], dash["name"], dash["description"], TREE_CODE, "/reports/dynamic/%s" % rid(dash), dash["audience"],
                     [dash["folder"].title(), "dashboard"]))
        f = None
        for name in BASE + [dash["folder"]]:
            f = _child(cur, tree, name, f) or _create(cur, tree, name, f, "")
        cur.execute("select id from rpt.report where code = %s", (dash["report_code"],))
        rpt = cur.fetchone()["id"]
        cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rpt))
        if not cur.fetchone():
            # sort 5: the dashboard is listed first in the folder, above the sheet reports
            cur.execute("insert into nav.item (id, folder_id, kind, report_id, sort_order) values (%s,%s,'report',%s,5)", (uuid.uuid4(), f["id"], rpt))
