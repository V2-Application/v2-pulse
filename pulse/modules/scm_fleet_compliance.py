"""SCM > LOG-OPS > FLEET MANAGEMENT: FLEET - Vehicle Online Paper Master (dynamic report a1497f6c-..., dataset
scm_fleet_vehicle_paper), 23-Dec-2026.

The report and its dataset were made through the admin API on 06-Nov (not by a seed). Until 23-Dec they read only the 06-Nov load
of the SCM Excel. Now V2RETAIL.PULSE.V_SCM_VEHICLE_PAPER_MASTER (snowflake/scm-fleet-compliance/) takes the online paper dates
from the Vehicle Log app (transport.v2retail.net, Supabase evlog vehicles / drivers, pulled into BRONZE.SCM_GPS_APP_RAW at 02:30
and 12:00 IST) and keeps the Excel columns the app does not have. Every daily copy has two kinds of rows:
  ROW_TYPE VEHICLE - one per vehicle, APP_STATUS = ACTIVE / INACTIVE / NOT IN APP ('BEFORE APP SYNC' on days before 23-Dec);
  ROW_TYPE ALERT   - the app's Compliance screen row for row: active vehicles' insurance / road tax / fitness / pollution and
                     active drivers' licence with under 30 days left (EXPIRED < 0, URGENT 0-15, WARNING = the app's SOON, 16-29).

This seed (on every deploy, idempotent):
  * adds the new fields to the dataset (by key; the 06-Nov fields are left as they are),
  * once (marker definition.fleet_comp = 1): puts a COMPLIANCE tab first - one stat per paper, the paper x status grid, and a
    bar per box ("INSURANCE - EXPIRED") that filters the list when clicked (V2Pulse stat cards are not clickable; bars are) -
    and gives the old tabs a filter to vehicle rows of active app vehicles, so their numbers stay one row per vehicle.
"""
import json

from .bi_catalog import D, M, V

REPORT_ID = "a1497f6c-b646-403d-8c69-6162f645d478"
DS_CODE = "scm_fleet_vehicle_paper"
MARK = "fleet_comp"

NEW_DIMS = [
    D("row_type", "ROW TYPE", "ROW_TYPE", group="Parameter"),
    D("app_status", "VEHICLE LOG APP STATUS", "APP_STATUS", group="Parameter"),
    D("paper", "PAPER", "PAPER", group="Compliance"),
    D("alert_status", "ALERT STATUS", "ALERT_STATUS", group="Compliance"),
    D("alert_box", "PAPER - STATUS", "ALERT_BOX", group="Compliance"),
    D("driver_name", "DRIVER NAME", "DRIVER_NAME", group="Compliance"),
    D("doc_no", "DOCUMENT NO", "DOC_NO", group="Compliance"),
    D("expiry_date", "EXPIRY DATE", "EXPIRY_DATE", "date", group="Compliance"),
    # 24-Dec-2026 (one insurance card: expired + due in 30 days) - columns of SOURCE, vehicle rows
    D("ins_date", "INSURANCE DATE", "INS_DATE", "date", group="Vehicle"),
    D("ins_status", "INSURANCE STATUS", "INS_STATUS", group="Vehicle"),
]
NEW_MEAS = [
    M("a_all", "ALERTS", "A_ALL", fmt="count"),
    M("a_exp", "EXPIRED", "A_EXP", fmt="count"),
    M("a_urg", "URGENT (0-15 DAYS)", "A_URG", fmt="count"),
    M("a_warn", "SOON (16-29 DAYS)", "A_WARN", fmt="count"),
    M("a_ins", "INSURANCE", "A_INS", fmt="count"),
    M("a_tax", "ROAD TAX", "A_TAX", fmt="count"),
    M("a_fit", "FITNESS TEST", "A_FIT", fmt="count"),
    M("a_puc", "POLLUTION CERT.", "A_PUC", fmt="count"),
    M("a_dl", "DRIVER LICENSE", "A_DL", fmt="count"),
    M("x_days_left", "DAYS LEFT", "DAYS_LEFT", agg="min", fmt="count"),
    # 24-Dec-2026 V64150 ("add a new card which insurance is going to be expire"): vehicles whose insurance validity is 0-30 days
    # away (column of SOURCE below)
    M("f_ins_due30", "INSURANCE DUE IN 30 DAYS", "F_INS_DUE30", fmt="count"),
    # same day ("add a separate insurance due card in compliance tab"): the app's INSURANCE alerts not yet expired (0+ days left)
    M("a_ins_due", "INSURANCE DUE (NOT EXPIRED)", "A_INS_DUE", fmt="count"),
    # same day ("change the INSURANCE DUE IN 30 DAYS card to ... already expired and both card in one card"): expired or due in 30
    # days. f_ins_due30 / a_ins_due stay in the dataset, no card reads them.
    M("f_ins_exp_due30", "INSURANCE EXPIRED / DUE IN 30 DAYS", "F_INS_EXP_DUE30", fmt="count"),
    # 28-Dec-2026 (the Vehicle Log app's Compliance screen got Permit and National Permit cards): ALERT rows of paper PERMIT /
    # NATIONAL PERMIT (columns of SOURCE, from PAPER)
    M("a_per", "PERMIT", "A_PER", fmt="count"),
    M("a_np", "NATIONAL PERMIT", "A_NP", fmt="count"),
]

# 24-Dec-2026: the dataset reads this view (snowflake/scm-fleet-compliance/04_insurance_due_view.sql): the daily copy as
# PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY (owner ACCOUNTADMIN, not changeable here) plus F_INS_DUE30.
OLD_SOURCE = "V2RETAIL.PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY"
SOURCE = "V2RETAIL.PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY_INS"

# The INSURANCE DUE IN 30 DAYS card on the vehicle tabs (PAPER MASTER, DUE IN 30 DAYS, EXPIRED, EXPIRY ALERTS, STATION WISE), after
# PAPER EXPIRED; the 9 cards 3 to a row (they were 8, 4 to a row), the rest of each tab 2 rows lower. Once (marker MARK_INS).
# A card click lists its vehicles with a Download Excel (the report page's card details + pulse-drill.js dr4).
MARK_INS = "fleet_ins30"
INS_PAGES = ("p_main", "p_due", "p_exp", "p_alert", "p_station")
INS_TITLE = "INSURANCE DUE IN 30 DAYS"
INS_AFTER = "f_expired"

VEHICLE_ROWS = [{"dim": "row_type", "op": "in", "values": ["VEHICLE"]},
                {"dim": "app_status", "op": "not_in", "values": ["INACTIVE", "NOT IN APP"]}]

COMP_PAGE = {
    "id": "p_comp", "name": "COMPLIANCE (VEHICLE LOG APP)",
    "filters": [{"dim": "row_type", "op": "in", "values": ["ALERT"]}],
    "slicers": [{"dim": "as_of_date"}, {"dim": "paper"}, {"dim": "alert_status"}, {"dim": "station"}],
    "visuals": [
        V("p_comp_k0", "kpi", "TOTAL ALERTS", 0, 0, 2, 2, measures=["a_all"]),
        V("p_comp_k1", "kpi", "INSURANCE", 2, 0, 2, 2, measures=["a_ins"]),
        V("p_comp_k2", "kpi", "ROAD TAX", 4, 0, 2, 2, measures=["a_tax"]),
        V("p_comp_k3", "kpi", "FITNESS TEST", 6, 0, 2, 2, measures=["a_fit"]),
        V("p_comp_k4", "kpi", "POLLUTION CERT.", 8, 0, 2, 2, measures=["a_puc"]),
        V("p_comp_k5", "kpi", "DRIVER LICENSE", 10, 0, 2, 2, measures=["a_dl"]),
        V("p_comp_m1", "matrix", "PAPER x STATUS (as in the Vehicle Log app: EXPIRED / URGENT 0-15 D / SOON 16-29 D)",
          0, 2, 5, 7, dims=["paper", "alert_status"], measures=["a_all"]),
        V("p_comp_c1", "bar", "CLICK A BAR TO LIST THOSE PAPERS (red = expired, urgent = 0-15 days, soon = 16-29 days)",
          5, 2, 7, 7, dims=["alert_box"], measures=["a_exp", "a_urg", "a_warn"], sort={"by": "alert_box", "dir": "asc"},
          limit=50),
        V("p_comp_t1", "table", "COMPLIANCE ALERTS (most overdue first)", 0, 9, 12, 13,
          dims=["paper", "alert_status", "vehicle_no", "driver_name", "doc_no", "expiry_date", "station"],
          measures=["x_days_left"], sort={"by": "x_days_left", "dir": "asc"}, limit=1000),
    ],
}

COLORS = {"a_all": {"good": "down", "at": [0]}, "a_exp": {"good": "down", "at": [0]},
          "a_urg": {"good": "down", "at": [0]}, "a_warn": {"good": "down", "at": [0, 1000000]},
          "a_ins": {"good": "down", "at": [0]}, "a_tax": {"good": "down", "at": [0]}, "a_fit": {"good": "down", "at": [0]},
          "a_puc": {"good": "down", "at": [0]}, "a_dl": {"good": "down", "at": [0]},
          "f_ins_due30": {"good": "down", "at": [0]}, "f_ins_exp_due30": {"good": "down", "at": [0]},
          "a_per": {"good": "down", "at": [0]}, "a_np": {"good": "down", "at": [0]}}

# 28-Dec-2026: PERMIT and NATIONAL PERMIT cards on the COMPLIANCE tab, after POLLUTION CERT. (as in the app); the 8 cards 4 to a row,
# the rest of the tab 2 rows lower. Once (marker MARK_PERMIT).
MARK_PERMIT = "fleet_permit"
PERMIT_CARDS = [("p_comp_k7", "PERMIT", "a_per"), ("p_comp_k8", "NATIONAL PERMIT", "a_np")]
PERMIT_AFTER = "a_puc"

# One insurance card (same day): on the vehicle tabs the INSURANCE DUE IN 30 DAYS card becomes INSURANCE EXPIRED / DUE IN 30 DAYS
# (f_ins_exp_due30); on the COMPLIANCE tab the extra card p_comp_k6 (added earlier the same day) goes - its INSURANCE card already
# counts expired and due papers - and the 6 cards are one row again, the rest of the tab 2 rows higher. Once (marker MARK_INS_ONE).
MARK_INS_ONE = "fleet_ins_one"
INS_ONE_TITLE = "INSURANCE EXPIRED / DUE IN 30 DAYS"

# 29-Dec-2026 (V64150): V2 MASTER is called PAPER MASTER and is the 1st tab; COMPLIANCE (VEHICLE LOG APP) is called EXPIRY TRACKER
# and is the 2nd. Once (marker MARK_TABS): later changes in the designer stay.
MARK_TABS = "fleet_tabs"
TAB_NAMES = {"p_main": ("V2 MASTER", "PAPER MASTER"), "p_comp": ("COMPLIANCE (VEHICLE LOG APP)", "EXPIRY TRACKER")}
TAB_FIRST = ["p_main", "p_comp"]

# Cards taken off a tab, tab id -> (marker, card ids): only the cards, their numbers stay in the tab's grids, bars and lists. The cards
# left are 4 to a row, the last row's widened to fill it. Each tab once (its marker).
# 30-Dec-2026 (V64150): "in the expiry tab hide the DRIVER LICENSE card"; "in paper master tab hide PHYSICAL PAPER ISSUE, TOOLS NOT
# FILLED card" (the other vehicle tabs keep theirs).
HIDE_CARDS = {"p_comp": ("fleet_no_dl_card", ("p_comp_k5",)),
              "p_main": ("fleet_no_phys_tool_cards", ("p_main_k5", "p_main_k6"))}

DESCRIPTION = ("Fleet vehicle papers. Online paper dates from the Vehicle Log app (transport.v2retail.net), pulled into Snowflake "
               "02:30 and 12:00 IST, daily copy 07:30 IST; rent, avg km, physical papers, tools and NP AUTH from the SCM Excel "
               "V2 MASTER. EXPIRY TRACKER tab = the app's Compliance screen (active vehicles and drivers): EXPIRED, URGENT 0-15 days, "
               "SOON 16-29 days per paper - click a bar to list those papers. Other tabs: active vehicles. "
               "Export CSV: http://datacenter.v2rd.com:8875/masters/view/scm-fleet-vehicle-paper-master")
REFRESH = ("Vehicle Log app (Supabase evlog vehicles / drivers) -> BRONZE.SCM_GPS_APP_RAW at 02:30 and 12:00 IST "
           "(SRM_OPS.SP_SCM_GPS_PULL full); daily copy GOLD.SCM_VEHICLE_PAPER_DAILY 07:30 IST (GOLD.TASK_SCM_FLEET_DAILY). "
           "Rent / physical papers / tools: the SCM Excel loaded into Snowflake (reloaded when SCM updates it).")


def merge_dataset(dims: list, meas: list) -> tuple[list, list, bool]:
    """The dataset's fields with ours added by key; changed = something was added."""
    have_d, have_m = {x["key"] for x in dims}, {x["key"] for x in meas}
    add_d = [x for x in NEW_DIMS if x["key"] not in have_d]
    add_m = [x for x in NEW_MEAS if x["key"] not in have_m]
    return dims + add_d, meas + add_m, bool(add_d or add_m)


def merge_report(defn: dict) -> tuple[dict, bool]:
    """The report definition with the COMPLIANCE tab first and the old tabs on vehicle rows. Once only."""
    if defn.get(MARK):
        return defn, False
    out = json.loads(json.dumps(defn))
    pages = [p for p in out.get("pages") or [] if p.get("id") != COMP_PAGE["id"]]
    for p in pages:
        keep = [f for f in p.get("filters") or [] if f.get("dim") not in ("row_type", "app_status")]
        p["filters"] = VEHICLE_ROWS + keep
    out["pages"] = [json.loads(json.dumps(COMP_PAGE))] + pages
    out["colors"] = {**(out.get("colors") or {}), **COLORS}
    out[MARK] = 1
    return out, True


def add_ins_card(defn: dict) -> tuple[dict, bool]:
    """The INSURANCE DUE IN 30 DAYS card on the vehicle tabs, the cards re-laid 3 to a row. Once only (MARK_INS)."""
    if defn.get(MARK_INS):
        return defn, False
    out = json.loads(json.dumps(defn))
    for p in out.get("pages") or []:
        vs = p.get("visuals") or []
        if p.get("id") not in INS_PAGES or any("f_ins_due30" in (v.get("measures") or []) for v in vs):
            continue
        top = min([v.get("y", 0) for v in vs if v.get("type") != "kpi"] or [0])
        is_card = lambda v: v.get("type") == "kpi" and v.get("y", 0) < top   # noqa: E731  (the cards above the charts / tables)
        cards = sorted([v for v in vs if is_card(v)], key=lambda v: (v.get("y", 0), v.get("x", 0)))
        rest = [v for v in vs if not is_card(v)]
        if not cards:
            continue
        at = next((i + 1 for i, v in enumerate(cards) if INS_AFTER in (v.get("measures") or [])), len(cards))
        cards.insert(at, V("%s_k9" % p["id"], "kpi", INS_TITLE, 0, 0, 4, 2, measures=["f_ins_due30"]))
        for n, v in enumerate(cards):
            v["x"], v["y"], v["w"], v["h"] = (n % 3) * 4, (n // 3) * 2, 4, 2
        rows = (len(cards) + 2) // 3 * 2
        for v in rest:
            v["y"] = v.get("y", 0) - top + rows
        p["visuals"] = cards + rest
    out["colors"] = {**(out.get("colors") or {}), "f_ins_due30": COLORS["f_ins_due30"]}
    out[MARK_INS] = 1
    return out, True


def one_ins_card(defn: dict) -> tuple[dict, bool]:
    """One insurance card: vehicle tabs' card -> expired + due in 30 days; COMPLIANCE extra card out. Once only (MARK_INS_ONE)."""
    if defn.get(MARK_INS_ONE):
        return defn, False
    out = json.loads(json.dumps(defn))
    for p in out.get("pages") or []:
        vs = p.get("visuals") or []
        if p.get("id") in INS_PAGES:
            for v in vs:
                if v.get("type") == "kpi" and v.get("measures") == ["f_ins_due30"]:
                    v["measures"], v["title"] = ["f_ins_exp_due30"], INS_ONE_TITLE
        elif p.get("id") == COMP_PAGE["id"] and any(v.get("id") == "p_comp_k6" for v in vs):
            vs = [v for v in vs if v.get("id") != "p_comp_k6"]
            top = min([v.get("y", 0) for v in vs if v.get("type") != "kpi"] or [0])
            is_card = lambda v: v.get("type") == "kpi" and v.get("y", 0) < top   # noqa: E731
            cards = sorted([v for v in vs if is_card(v)], key=lambda v: (v.get("y", 0), v.get("x", 0)))
            rest = [v for v in vs if not is_card(v)]
            w = max(2, 12 // max(len(cards), 1))
            for n, v in enumerate(cards):
                v["x"], v["y"], v["w"], v["h"] = (n * w) % 12, (n * w) // 12 * 2, w, 2
            rows = ((len(cards) * w + 11) // 12) * 2
            for v in rest:
                v["y"] = v.get("y", 0) - top + rows
            p["visuals"] = cards + rest
    out["colors"] = {**(out.get("colors") or {}), "f_ins_exp_due30": COLORS["f_ins_exp_due30"]}
    out[MARK_INS_ONE] = 1
    return out, True


def add_permit_cards(defn: dict) -> tuple[dict, bool]:
    """PERMIT / NATIONAL PERMIT cards on the COMPLIANCE tab, the cards re-laid 4 to a row. Once only (MARK_PERMIT)."""
    if defn.get(MARK_PERMIT):
        return defn, False
    out = json.loads(json.dumps(defn))
    for p in out.get("pages") or []:
        vs = p.get("visuals") or []
        if p.get("id") != COMP_PAGE["id"]:
            continue
        have = {m for v in vs for m in (v.get("measures") or [])}
        top = min([v.get("y", 0) for v in vs if v.get("type") != "kpi"] or [0])
        is_card = lambda v: v.get("type") == "kpi" and v.get("y", 0) < top   # noqa: E731
        cards = sorted([v for v in vs if is_card(v)], key=lambda v: (v.get("y", 0), v.get("x", 0)))
        rest = [v for v in vs if not is_card(v)]
        add = [V(i, "kpi", t, 0, 0, 3, 2, measures=[m]) for i, t, m in PERMIT_CARDS if m not in have]
        if not cards or not add:
            continue
        at = next((i + 1 for i, v in enumerate(cards) if PERMIT_AFTER in (v.get("measures") or [])), len(cards))
        cards[at:at] = add
        for n, v in enumerate(cards):
            v["x"], v["y"], v["w"], v["h"] = (n % 4) * 3, (n // 4) * 2, 3, 2
        rows = (len(cards) + 3) // 4 * 2
        for v in rest:
            v["y"] = v.get("y", 0) - top + rows
        p["visuals"] = cards + rest
    out["colors"] = {**(out.get("colors") or {}), "a_per": COLORS["a_per"], "a_np": COLORS["a_np"]}
    out[MARK_PERMIT] = 1
    return out, True


def name_tabs(defn: dict) -> tuple[dict, bool]:
    """PAPER MASTER first, EXPIRY TRACKER second, the other tabs in their order. Once only (MARK_TABS)."""
    if defn.get(MARK_TABS):
        return defn, False
    out = json.loads(json.dumps(defn))
    pages = out.get("pages") or []
    for p in pages:
        old, new = TAB_NAMES.get(p.get("id"), (None, None))
        if old and p.get("name") == old:
            p["name"] = new
    out["pages"] = sorted(pages, key=lambda p: TAB_FIRST.index(p["id"]) if p.get("id") in TAB_FIRST else len(TAB_FIRST))
    out[MARK_TABS] = 1
    return out, True


def hide_cards(defn: dict) -> tuple[dict, bool]:
    """HIDE_CARDS off their tabs, the cards left re-laid 4 to a row. Once per tab (its marker)."""
    if all(defn.get(mark) for mark, _ids in HIDE_CARDS.values()):
        return defn, False
    out = json.loads(json.dumps(defn))
    for p in out.get("pages") or []:
        mark, ids = HIDE_CARDS.get(p.get("id"), (None, ()))
        vs = p.get("visuals") or []
        if not mark or out.get(mark) or not any(v.get("id") in ids for v in vs):
            continue
        top = min([v.get("y", 0) for v in vs if v.get("type") != "kpi"] or [0])
        is_card = lambda v: v.get("type") == "kpi" and v.get("y", 0) < top   # noqa: E731
        cards = sorted([v for v in vs if is_card(v) and v.get("id") not in ids], key=lambda v: (v.get("y", 0), v.get("x", 0)))
        rest = [v for v in vs if not is_card(v)]
        for n, v in enumerate(cards):
            row = n // 4
            w = 12 // min(4, len(cards) - row * 4)
            v["x"], v["y"], v["w"], v["h"] = (n % 4) * w, row * 2, w, 2
        rows = (len(cards) + 3) // 4 * 2
        for v in rest:
            v["y"] = v.get("y", 0) - top + rows
        p["visuals"] = cards + rest
    for mark, _ids in HIDE_CARDS.values():
        out[mark] = 1
    return out, True


def seed(cur):
    cur.execute("select dimensions, measures, source_object from bi.dataset where code = %s for update", (DS_CODE,))
    d = cur.fetchone()
    if not d:
        return                                   # not on this database (dev / test): nothing to change
    if d["source_object"] == OLD_SOURCE:         # 24-Dec-2026: the view with F_INS_DUE30 (04_insurance_due_view.sql)
        cur.execute("update bi.dataset set source_object = %s, updated_at = now() where code = %s", (SOURCE, DS_CODE))
    dims, meas, changed = merge_dataset(d["dimensions"] or [], d["measures"] or [])
    if changed:
        cur.execute("update bi.dataset set dimensions = %s, measures = %s, description = %s, refresh_note = %s,"
                    " updated_at = now() where code = %s",
                    (json.dumps(dims), json.dumps(meas),
                     "One row per fleet vehicle per day (AS OF DATE, ROW TYPE VEHICLE): online paper dates from the Vehicle Log "
                     "app, other columns from the SCM Excel V2 MASTER; plus ROW TYPE ALERT rows = the app's Compliance screen "
                     "(papers and driver licences with under 30 days left). Source V2RETAIL.PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY.",
                     REFRESH, DS_CODE))
    cur.execute("select definition from bi.report where id = %s for update", (REPORT_ID,))
    r = cur.fetchone()
    if not r:
        return
    defn, changed = merge_report(r["definition"] or {})
    defn, ins = add_ins_card(defn)
    defn, ins2 = one_ins_card(defn)
    defn, per = add_permit_cards(defn)
    defn, named = name_tabs(defn)
    defn, hid = hide_cards(defn)
    changed = changed or ins or ins2 or per or named or hid
    if changed:
        cur.execute("update bi.report set definition = %s, description = %s, updated_at = now() where id = %s",
                    (json.dumps(defn), DESCRIPTION, REPORT_ID))
