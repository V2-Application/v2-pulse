"""BD > MASTER / PROJECT / ISSUE TRACKER: the store-wise BD sheets, TERRITORY / ZONE / REGION / STORE wise, 22-Dec-2026.

The page of the SD REPORT (bdsd.py: levels, names, dropdowns, column filters, scope) for 27 more reports on 14 pages: a sheet's PENDING and
DONE are one page with a SHEET dropdown. Page /bd-report/<slug>, data /api/v1/bd-report/<slug>. No new Snowflake object.

  Data     PULSE.V_BDM_* (BD's Excel sheets as they are) + PULSE.V_ORG_STORE_HIERARCHY. Each sheet's own columns and text are kept;
           a state the sheet does not give comes from the store master, the Measurement Master or the SD Master.
  Shifted  in some sheets BD added a column, so the view's names no longer fit its values (LEASE DEED PENDING, MEASUREMENT PENDING / DONE):
           the parts below name the column that really holds each value. When the store code column holds no store codes any more, the
           page says so instead of showing values under wrong headings (_check).
  Twice    LL SOW: DONE is the MOU DONE part of OLD, so OLD is the list and STAGE picks DONE. LL WORK PENDING: DONE and SITE WISE are the same
           rows, read once.
  STORES   different sites (by code; by name where BD has no code yet). The other counts are the sheet's lines."""
import datetime
import re
import time

from fastapi import APIRouter, Depends, HTTPException

from . import bdsd, sopchk
from .bdsd import _one, _use_picks

V = "V2RETAIL.PULSE."
CODE = re.compile(r"[A-Z]{1,3}\d{1,3}")
STATES = dict(bdsd.STATES, **{"JAMMU AND KASHMIR": "JAMMU & KASHMIR", "J & K": "JAMMU & KASHMIR", "ORISSA": "ODISHA", "CHATTISGARH": "CHHATTISGARH", "CHHATISHGARH": "CHHATTISGARH", "TELENGANA": "TELANGANA"})

F = {"sheet": ("sheet", "All sheets", "sheets", _one("SHEET")), "rm": ("rm", "All RMs", "RMs", _one("RM_FULL")),
     "state": ("state", "All states", "states", _one("STATE", STATES)), "status": ("status", "All status", "statuses", _one("STATUS"))}


def _f(key, label, col):
    return (key, "All " + label, label, _one(col))


def _p(sheet, view, **cols):
    """One source sheet: its name on the page, the view, and {our key: the view's column} (code, name, and any key the view calls differently)."""
    return sheet, "V_BDM_" + view, cols


# slug: (folder, title, parts, STORE WISE columns after state / code / name / RM, dropdowns, what the one liners count)
OWNERS = [("OWNER", "OWNER", "text"), ("CO-OWNER", "CO_OWNER", "text")]
ACTIONS = [("PROPOSE ACTION", "PROPOSE_ACTION", "text"), ("ACTION TAKEN", "ACTION_TAKEN", "text")]
GAPS = [("GAP POINTS", "GAP_POINTS", "text"), ("ST OP DATE", "ST_OP_DATE", "date")]
P_D = ("SHEET", ["PENDING", "DONE"])
PAGES = {
    "store-lease-deed-gap": ("MASTER", "STORE LEASE DEED GAP", [
        _p("PENDING", "STORE_LEASE_DEED_GAP__PENDING", code="STORE_NAME", name="GAP_REMARKS", STATE="ST_CD", RM="OWNER", PRIORITY="BD_MANAGER_NM",
           OWNER="CO_OWNER", CO_OWNER="STATE", GAP_REMARKS="REAMRKS", REMARKS="STATUS", STATUS=None, COMPLETION_DATE=None),
        _p("DONE", "STORE_LEASE_DEED_GAP__DONE", code="ST_CD", name="STORE_NAME", RM="BD_MANAGER_NM")],
        [("ST OP DATE", "ST_OP_DT", "date"), ("AGEING", "AGING", "num"), ("PRIORITY", "PRIORITY", "text")] + OWNERS + [("GAP REMARKS", "GAP_REMARKS", "text"),
         ("REMARKS", "REMARKS", "text"), ("STATUS", "STATUS", "text"), ("COMPLETION DATE", "COMPLETION_DATE", "date")],
        ["sheet", "rm", "state", _f("priority", "priorities", "PRIORITY")], P_D),
    "supplementary-gap": ("MASTER", "SUPPLEMENTARY GAP REPORT", [
        _p("PENDING 2023-24", "SUPPLEMENTARY_GAP_REPORT__PENDING_2023_24", code="STORE_CD", name="STORE_NAME", RM="BD_MANAGER_NM", SUPP_STATUS="STATUS"),
        _p("PENDING 2025-26", "SUPPLEMENTARY_GAP_REPORT__PENDING_2025_26", code="STORE_CD", name="STORE_NAME", RM="BD_MANAGER_NM", SUPP_SENT_DATE="SUPP_LEASE_SENT_DATE"),
        _p("DONE", "SUPPLEMENTARY_GAP_REPORT__DONE_DASH", code="STORE_CD", name="STORE_NAME", RM="BD_MANAGER_NM", SUPP_SENT_DATE="SUPP_LEASE_SENT_DATE"),
        _p("DONE 1", "SUPPLEMENTARY_GAP_REPORT__DONE1_DASH", code="STORE_CD", name="STORE_NAME", RM="BD_MANAGER", SUPP_STATUS="STATUS")],
        [("ST OP DATE", "STORE_OPENING_DATE", "date"), ("AGEING", "AGING", "num")] + OWNERS + [("GAP REMARKS", "GAP_REMARKS", "text"), ("SUPP STATUS", "SUPP_STATUS", "text"),
         ("SUPP RECEIVED STATUS", "SUPP_RECEIVED_STATUS", "text"), ("MEASUREMENT STATUS", "MEASUREMENT_STATUS", "text"), ("SUPP SENT DATE", "SUPP_SENT_DATE", "date")]
        + ACTIONS + [("FINAL REMARKS", "FINAL_REMARKS", "text"), ("COMPLETION DATE", "COMPLETION_DATE", "date")],
        ["sheet", "rm", "state", _f("received", "received status", "SUPP_RECEIVED_STATUS")], ("SHEET", ["PENDING 2023-24", "PENDING 2025-26", "DONE", "DONE 1"])),
    "ldd-gap-done": ("MASTER", "LDD GAP REPORT - DONE", [
        _p("DONE", "LDD_GAP_REPORT__DONE_DASH", code="STORE_CD", name="STORE_NAME", RM="BD_MANAGER_NM")],
        OWNERS + [("MOU DONE DATE", "MOU_DONE_DATE", "date"), ("AGEING", "AGING", "num"), ("COMPLETION DATE", "COMPLETION_DATE", "date"), ("DAYS MOU TO LDD", "DAYS_MOU_TO_LDD", "num"),
         ("LDD SPEED", "LDD_SPEED", "text"), ("GAP REMARKS", "GAP_REMARKS", "text")] + ACTIONS + [("STATUS", "STATUS", "text")],
        ["rm", "state", _f("speed", "LDD speeds", "LDD_SPEED")], ("STATUS", ["DONE"])),
    "rent-hold-done": ("MASTER", "RENT HOLD GAP REPORT - DONE", [
        _p("DONE", "RENT_HOLD_GAP_REPORT__DONE_DASH", code="ST_CD", name="STORE", RM="RM_NAME", STATUS="CURRENT_STATUS")],
        [("ST OP DATE", "OP_DATE", "date"), ("RENT HOLD DATE", "RENT_HOLD_DATE", "date"), ("REASON", "REASON", "text"), ("RELEASE DATE", "RELEASE_DATE", "date"),
         ("DAYS ON HOLD", "DAYS_ON_HOLD", "num"), ("SUPP STATUS", "SUPP_STATUS", "text"), ("CURRENT STATUS", "STATUS", "text"), ("REMARKS", "REMARKS", "text")],
        ["rm", "state", "status", _f("reason", "reasons", "REASON")], ("STATUS", ["PENDING", "DONE"])),
    "measurement-gap": ("PROJECT", "MEASUREMENT GAP BEFORE OPENING", [
        _p("PENDING", "MEASUREMENT_GAP_BEFORE_OPENING__PENDING", code="STORE_NAME", name=None, STATE="ST_CODE", RM="BD_MANAGER_NM", MONTH="ST_OP_STATUS",
           OPENING_STATUS="AGING", OPENING_DATE=None, REMARKS="STATUS", STATUS="COMPLETION_DATE", EXPECTED_DATE="REMARKS", COMPLETION_DATE=None),
        _p("DONE", "MEASUREMENT_GAP_BEFORE_OPENING__DONE_DASH", code="ST_CODE", name="STORE_NAME", RM="BD_MANAGER_NM", MONTH="OPENING_MONTH",
           OPENING_STATUS="ST_OP_STATUS", GAP_REMARKS=None, ACTION_TAKEN="GAP_REMARKS", STATUS="ACTION_TAKEN", COMPLETION_DATE="STATUS")],
        OWNERS + [("OPENING MONTH", "MONTH", "month"), ("ST OP STATUS", "OPENING_STATUS", "text"), ("OPENING DATE", "OPENING_DATE", "date"), ("GAP REMARKS", "GAP_REMARKS", "text"),
         ("ACTION TAKEN", "ACTION_TAKEN", "text"), ("REMARKS", "REMARKS", "text"), ("STATUS", "STATUS", "text"), ("EXPECTED DATE", "EXPECTED_DATE", "date"),
         ("COMPLETION DATE", "COMPLETION_DATE", "date")],
        ["sheet", "rm", "state", _f("opening", "opening status", "OPENING_STATUS")], P_D),
    "ele-connection-gap": ("PROJECT", "ELE CONNECTION BEFORE OPENING STORE GAP", [
        _p("PENDING", "ELE_CONNECTION_BEFORE_OPENING_STORE_GAP__PENDING", code="STORE_CD", name="STORE_NAME", RM="BD_MANAGER_NM", CO_OWNER="CO_WNER",
           STATUS="CONNECTION_STATUS", EXPECTED_DATE="EXEPECTED_DATE"),
        _p("DONE", "ELE_CONNECTION_BEFORE_OPENING_STORE_GAP__DONE_DASH", code="STORE_CD", name="STORE_NAME", RM="BD_MANAGER_NM", CO_OWNER="CO_WNER")],
        OWNERS + [("ST OP DATE", "STORE_OPENING_DATE", "date"), ("AGEING", "AGEING", "num"), ("REASON", "REASON", "text")] + ACTIONS
        + [("STATUS", "STATUS", "text"), ("EXPECTED DATE", "EXPECTED_DATE", "date"), ("COMPLETION DATE", "DATE_OF_COMPLETE", "date"), ("DAYS TO CONNECT", "DAYS_TO_CONNECT", "num"),
           ("CONNECTED WHEN", "CONNECTED_WHEN", "text"), ("REMARKS", "REMARKS", "text")],
        ["sheet", _f("coowner", "co-owners", "CO_FULL"), "state"], P_D),
    "site-code-gap": ("PROJECT", "SITE CODE GAP REPORT - DONE", [
        _p("DONE", "SITE_CODE_GAP_REPORT__DONE", code="SITE_CODE", name="STORE_NAME", RM="BD_MANAGER_NM")],
        OWNERS + [("MOU DONE DATE", "MOU_DONE_DATE", "date"), ("AGEING", "AGING", "num"), ("GAP REMARKS", "GAP_REMARKS", "text")] + ACTIONS
        + [("STATUS", "STATUS", "text"), ("COMPLETION DATE", "COMPLETION_DATE", "date")],
        ["rm", "state"], ("STATUS", ["DONE"])),
    "sap-routing-gap": ("PROJECT", "SAP ROUTING GAP REPORT", [
        _p("PENDING", "SAP_ROUTING_GAP_REPORT__PENDING", code="SITE_CODE", name="SITE", RM="RM_ANME"),
        _p("DONE", "SAP_ROUTING_GAP_REPORT__DONE", code="SITE_CODE", name="SITE", RM="RM_ANME")],
        [("STATUS", "STATUS", "text"), ("OPENING DATE", "OPENING_DATE", "date"), ("OPENING MONTH", "OPENING_MONTH", "month"), ("MPRDO NO", "MPRDO_NO", "text"),
         ("UPLOAD ON SAP", "UPLOAD_ON_SAP", "text"), ("COMPLETION %", "COMPLETION", "pct"), ("LAST PENDING ROUTING", "LAST_PENDING_ROUTING", "pct"),
         ("BGT COMPLETION DATE", "LOWEST_PENDING_ROUTING_BGT_COMPLETATION_DATE", "date"), ("ACTION TAKEN", "ACTION_TAKEN", "text"),
         ("REMARKS", "REMARKS", "text"), ("COMPLETION DATE", "COMPLETION_DATE", "date")],
        ["sheet", "rm", "state"], P_D),
    "ll-pending-work-gap": ("PROJECT", "LL PENDING WORK GAP", [
        _p("PENDING", "LL_PENDING_WORK_GAP__PENDING", code="ST_CD", name="ST_NM", RM="BD_RM"),
        _p("DONE", "LL_PENDING_WORK_GAP__DONE_DASH", code="ST_CD", name="ST_NM", RM="ASSIGN_TO_PERSON")],
        GAPS + [("CONCERN DEPT", "CONCERN_DEPT", "text"), ("BGT CLOSE DATE", "BGT_CL_DT", "date"), ("ACT CLOSE DATE", "ACT_CL_DT", "date"), ("AGEING", "AGEING", "num"),
                ("STATUS", "STATUS", "text"), ("CLOSED WHEN", "CLOSED_WHEN", "text"), ("DAYS LATE", "DAYS_LATE", "num"), ("REMARKS", "REMARKS", "text"), ("REMARKS 1", "REMARKS_1", "text")],
        ["sheet", "rm", "state", "status"], P_D),
    "ll-work-pending-gap": ("PROJECT", "ST OPENED BUT LL WORK PENDING GAP", [
        _p("NEW STORE (2)", "ST_OPENED_BUT_LL_WORK_PENDING_GAP__NEW_STORE_2_DASH", code="ST_CD", name="ST_NM", RM="ASSIGN_TO", COMPLETION_DATE="CLOSE_DATE"),
        _p("SITE WISE / DONE", "ST_OPENED_BUT_LL_WORK_PENDING_GAP__SITE_WISE_DASH", code="ST_CD", name="ST_NM", RM="BD_RM")],
        GAPS + [("GAP TYPE", "GAP_TYPE", "text"), ("GAP DATE", "GAP_DATE", "date"), ("STATUS", "STATUS", "text"), ("CLOSE DATE", "COMPLETION_DATE", "date")] + OWNERS
        + [("REMARKS", "REMARKS", "text")],
        ["sheet", "rm", "state", "status", _f("gap", "gap types", "GAP_TYPE")], ("STATUS", ["PENDING", "WIP", "DONE"])),
    "ll-work-pending-summary": ("PROJECT", "ST OPENED BUT LL WORK PENDING GAP - SUMMARY", [
        _p("SUMMARY", "ST_OPENED_BUT_LL_WORK_PENDING_GAP__SUMMARY_DASH", code="ST_CD", name="ST_NAME", RM=None, STATUS="GAP_STATUS")],
        [("ST OP DATE", "ST_OP_DATE", "date"), ("AGEING TODAY", "AGEING_TODAY", "num"), ("AGEING BAND", "AGEING_BAND", "text"), ("PENDING", "PENDING", "sum"), ("WIP", "WIP", "sum"),
         ("DONE", "DONE", "sum"), ("TOTAL", "TTL", "sum"), ("GAP STATUS", "STATUS", "text")],
        ["state", "status", _f("band", "ageing bands", "AGEING_BAND")], None),
    "store-opened-gap": ("PROJECT", "STORE OPENED GAP REPORT", [
        _p("PENDING", "STORE_OPENEND_GAP_REPORT__PENDING", code="ST_CD", name="ST_NM", RM="ASSIGN_TO_PERSON"),
        _p("DONE", "STORE_OPENEND_GAP_REPORT__DONE_DASH", code="ST_CD", name="ST_NM", RM="ASSIGN_TO_PERSON", GAP_DATE="DATE")],
        GAPS + [("PARAMETER", "PERAMETER", "text"), ("CONCERN DEPT", "CONCERN_DEPT", "text"), ("GAP DATE", "GAP_DATE", "date"), ("BGT CLOSE DATE", "BGT_CL_DT", "date"),
                ("ACT CLOSE DATE", "ACT_CL_DT", "date"), ("AGEING", "AGEING", "num"), ("STATUS", "STATUS", "text"), ("CLOSED WHEN", "CLOSED_WHEN", "text"),
                ("DAYS LATE", "DAYS_LATE", "num"), ("REMARKS", "REMARKS", "text")],
        ["sheet", _f("rm", "assigned persons", "RM_FULL"), "state", "status"], P_D),
    "ll-sow-status": ("PROJECT", "PAN INDIA SEP-DEC LL SOW STATUS", [
        _p("OLD", "PAN_INDIA_SEP_DEC_LL_SOW_STATUS__OLD_DASH", code="SITE_CODE", name="SITE", RM="RM_NAME")],
        [("STAGE", "STAGE", "text"), ("OPENING MONTH", "STORE_OPENING_MONTH", "month"), ("SITE TYPE", "CURRENT_SITE_TYPE", "text"), ("RANK", "RANK", "text"), ("RENT PSF", "RENT_PSF", "num"),
         ("FRONT", "FRONT", "text"), ("FLOOR", "FLOOR", "text"), ("AREA FLOOR WISE", "AREA_FLOOR_WISE", "text"), ("TTL AREA", "TTL_AREA", "sum"), ("MONTHLY RENT", "MONTHLY_RENT_RS", "sum"),
         ("PARKING", "PARKING", "text"), ("FIRST PAYMENT DATE", "FIRST_PAYMENT_DATE", "date"), ("POSSESSION DAYS (MOU)", "POSSESSION_DAYS_MOU", "num"),
         ("POSSESSION DATE (MOU)", "POSSESSION_DATE_MOU", "date"), ("DELAY DAYS TODAY", "DELAY_DAYS_TODAY", "num"), ("POSSESSION BAND", "POSSESSION_BAND", "text"),
         ("OPENING WATCH", "OPENING_WATCH", "text")],
        [_f("stage", "stages", "STAGE"), "rm", "state", _f("band", "possession bands", "POSSESSION_BAND")],
        ("STAGE", ["1. SHORTLISTED", "2. MOU SENT", "3. MOU DONE"])),
    "issue-tracker": ("ISSUE TRACKER", "ISSUE TRACKER", [
        ("", "V_BD_ISSUE_TRACKER", dict(code="ST_CD", name="ST_NM", RM="BD_RM", SHEET="SOURCE_SHEET", FILE_DATE="LAST_REFRESHED"))],
        [("ISSUE TYPE", "ISSUE_TYPE", "text"), ("ISSUE RAISED DATE", "ISSUE_RAISED_DATE", "date"), ("AGEING", "AGEING_DAYS", "num"), ("ST OPEN DATE", "ST_OPEN_DATE", "date"),
         ("REMARKS", "REMARKS", "text"), ("SHEET", "SHEET", "text"), ("FILE DATE", "FILE_DATE", "text")],
        ["sheet", "rm", "state", _f("type", "issue types", "ISSUE_TYPE")], None),
}
_SQL = """select r.*, h.STORE_NAME H_NAME, coalesce(nullif(trim(h.STORE_STATE), ''), m.STATE, s.STATE) H_STATE, h.TERRITORY_CODE T_CD, h.TERRITORY_EMP_NAME T_NM, h.ZONE_CODE Z_CD, h.ZONE_EMP_NAME Z_NM,
       h.CLUSTER_CODE C_CD, h.CLUSTER_EMP_NAME C_NM, s.SITE_NAME S_NAME
from V2RETAIL.PULSE.%s r
left join V2RETAIL.PULSE.V_ORG_STORE_HIERARCHY h on h.STORE_CODE = upper(trim(r.%s))
left join (select upper(trim(SITE_CODE)) SITE_CODE, max(SITE_NAME) SITE_NAME, max(STATE) STATE from V2RETAIL.PULSE.V_BD_SD_REPORT_SITE group by 1) s on s.SITE_CODE = upper(trim(r.%s))
left join (select upper(trim(ST_CD)) ST_CD, max(STATE) STATE from V2RETAIL.PULSE.V_BDM_MEASUREMENT_MASTER__OPENED_STR group by 1) m on m.ST_CD = upper(trim(r.%s))"""
DAY0 = datetime.date(1899, 12, 30)


def value(v, fmt):
    """A cell as the page shows it: Excel's date and number texts made dates and numbers, error and link marks blank, other text as it is."""
    t = "" if v is None else str(v).strip()
    if t.upper() in ("", "HL", "#N/A", "#REF!", "#VALUE!"):
        return None
    if fmt in ("date", "month"):
        m = re.match(r"(\d{4})-(\d\d)-(\d\d)", t)
        d = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", t)
        try:
            if m:
                day = datetime.date(*map(int, m.groups()))
            elif d:
                day = datetime.date(int(d[3]), int(d[2]), int(d[1]))
            elif re.fullmatch(r"[34]\d{4}|5\d{4}(\.0)?|[34]\d{4}\.0", t):
                day = DAY0 + datetime.timedelta(int(float(t)))
            else:
                return t
        except ValueError:
            return t
        return day.strftime("%b-%y") if fmt == "month" else day.isoformat()
    if fmt in ("num", "sum", "pct"):
        try:
            x = float(t)
        except ValueError:
            return None
        return x
    return t


def _stores(rows):
    return len({r["SITE_CODE"] if CODE.fullmatch(r["SITE_CODE"] or "") else r["SITE_NAME"] for r in rows})


def _count(col, val):
    return lambda rows: sum(r[col] == val for r in rows)


class StorePack(bdsd.SdPack):
    def __init__(self, slug):
        folder, title, self.parts, cols, filters, count = PAGES[slug]
        self.cols = cols
        sums = [("STORES", _stores)]
        if count:
            sums += [(re.sub(r"^\d\. ", "", v), _count(count[0], v)) for v in count[1]]
        if any(f == "sum" for _, _, f in cols):
            sums += [(n, lambda rs, c=c: bdsd._add(rs, c)) for n, c, f in cols if f == "sum"]
        elif not count or len(count[1]) > 1:
            sums += [("TOTAL", len)]
        store = ([("SHEET", "SHEET", "text", 0)] if len(self.parts) > 1 else [])
        store += [("STATE", "STATE", "text", 0), ("STORE CODE", "SITE_CODE", "text", 0), ("STORE", "SITE_NAME", "text", 0)]   # as the SD REPORT: the state before the store
        store += [("RM NAME", "RM", "text", 0)] if any(p[2].get("RM") for p in self.parts) else []
        store += [(n, c, "num" if f == "sum" else "text" if f == "month" else f, f == "sum") for n, c, f in cols]
        self.adds = any(c[3] for c in store)
        super().__init__("bdr-" + slug, "/api/v1/bd-report/" + slug, "/bd-report/" + slug, title.title(), title, "", "1", sums, store,
                         [F[f] if isinstance(f, str) else f for f in filters], "BD's Excel sheet, copied daily at 10 PM", gap=True, folder="BD/" + folder)
        if not self.adds:
            self.spec["sheets"][-1].update(sub=False, nosub=True)

    def _sites(self, uid):
        slot = int(time.time() // sopchk.META_SECONDS)
        if slot not in self._rows:
            out = []
            for sheet, view, at in self.parts:
                names, raw = self._run("meta", _SQL % ((view,) + (at["code"],) * 3), {}, [view, slot], 5000, uid)
                rows = [dict(zip(names, r)) for r in raw]
                _check(sheet or view, rows, at["code"])
                sr = next((c for c in ("LINE_NO", "SR_NO", "S_NO", "SN") if c in names), None)
                rows.sort(key=lambda r: value(r[sr], "pct") or 0 if sr else 0)
                out += [self._row(sheet, at, r) for r in rows]
            for r in out:
                r["BD_MANAGER_NM"] = r["RM"]
            bdsd._full_names(out)
            if out and "CO_OWNER" in out[0]:
                bdsd._full_names(out, "CO_OWNER", "CO_FULL")
            self._rows = {slot: out}
        return self._rows[slot]

    def _row(self, sheet, at, r):
        def get(key, fmt="text"):
            col = at.get(key, key)
            return value(r.get(col), fmt) if col else None
        d = {k: r[k] for k in ("T_CD", "T_NM", "Z_CD", "Z_NM", "C_CD", "C_NM", "LAST_REFRESHED")}
        d.update({c: get(c, f) for _, c, f in self.cols})
        d.update(SHEET=sheet or get("SHEET"), SITE_CODE=(get("code") or "").upper() or None, SITE_NAME=(get("name") if at.get("name") else None) or r["H_NAME"] or r["S_NAME"],
                 RM=get("RM"), STATE=get("STATE") or r["H_STATE"])
        return d

    def _data(self, s, key, ctx, d=None):
        rows = super()._data(s, key, ctx, d)
        return rows[1:] if key == "STORE" and not self.adds else rows   # nothing to add up store wise: no empty TOTAL line


def _check(sheet, rows, col):
    codes = sum(bool(CODE.fullmatch(str(r[col] or "").strip().upper())) for r in rows)
    if rows and codes < 0.3 * len(rows):
        raise HTTPException(503, "BD changed the columns of the %s sheet: this report has to be adjusted before it can be shown." % sheet)


PACKS = {slug: StorePack(slug) for slug in PAGES}
router = APIRouter(dependencies=[Depends(_use_picks)])
for _pack in PACKS.values():
    router.include_router(_pack.router)


def seed(cur):
    for p in PACKS.values():
        p.seed(cur)
