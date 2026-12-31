"""CENTRAL-REPORTS ACCESS (30-Dec-2026, Nikhil: "central report under mis workspace require RBAC panel - cover all rights: micro,
macro, actions, layout, design, folder, presets - it can be role level, it can be ecode wise; the new tab shows in my ecode only").

A RULE gives or takes rights from a ROLE or one EMPLOYEE CODE, at one PLACE: all of CENTRAL-REPORTS, a folder (with everything in
it) or one filed preset. Each right in a rule is Allow (true) or Deny (false); one that is not in the rule is not decided there.

WHO WINS (decide / allowed):
  1. the panel's own people (PANEL_USERS) always hold every right, so nobody can lock them out;
  2. a rule on the person's employee code, the closest place first: preset > its folder > the folder above > everything;
  3. the rules on the person's roles: each role is worked out the same way, then ONE Allow is enough. They do not touch the owner
     of a folder inside their own folder (a rule on the employee code does);
  4. no rule = as before this panel: everyone sees and opens everything, only a folder's owner changes it.

WHERE IT IS ENFORCED - on the server, not only on the page:
  - mis_preset_library: which folders / presets are listed, and every change to them;
  - mis_explorer_engine: Excel, Save preset, Save for everyone, Excel template, Rebuild of every report filed in CENTRAL-REPORTS, and
    the rows themselves of a report that has no page of its own in the MIS menu (the added Snowflake tables, /sf-x/).
    A report can be filed in several places: it is refused only when none of them allows it (api_allowed).
  - filters, drill, columns, headings, formats are the viewer's own screen: the explorer locks them (its /meta lists the denied ones).
A right here never gives more than the person's V2Pulse role does: "Save for everyone" still needs an MIS admin.

Storage: V2RETAIL.PULSE.MIS_PRESET_LIB_ACCESS, next to the library's own tables (made on the first save). Changes: audit.event.
API: /api/v1/mis/lib-access (PANEL_USERS only). Page: pulse/mis_ui/pages/lib-access.js."""
import json
import logging
import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..iam.context import Ctx
from ..web import require

log = logging.getLogger("pulse.mis")
PANEL_USERS = frozenset({"RTNR63"})     # who sees the panel and sets the rights (Nikhil: "in my ecode only")
T_ACCESS = "V2RETAIL.PULSE.MIS_PRESET_LIB_ACCESS"
ALL = ("ALL", "")
ONLY = ("ONLY", "")                      # "decided by": given some places only, and this is not one of them
FRESH_S, STALE_S = 30, 300              # rules older than 30 s are read again behind the request, older than 5 min before it
router = APIRouter(prefix="/api/v1/mis/lib-access", tags=["mis"])

# key, label, what it covers. "own" = a folder's owner has it without a rule, "all" = everyone has it without a rule, "rule" = only by a rule
GROUPS = [
    ("See", [("view", "See and open", "The folder or preset is listed and opens. Denied: it is hidden.", "all"),
        ("menu", "Reports in the MIS menu", "The report pages of the menu on the left. Not set: as “See and open” of all CENTRAL-REPORTS;"
                                            " closed for whoever is given some folders only.", "all")]),
    ("Folders", [
        ("folder.create", "New folder", "Make a sub-folder here (on “All of CENTRAL-REPORTS”: a folder at the top too).", "own"),
        ("folder.rename", "Rename folder", "", "own"),
        ("folder.move", "Move folder", "", "own"),
        ("folder.delete", "Delete folder", "With its sub-folders and the presets filed in them.", "own")]),
    ("Presets", [
        ("preset.add", "Add presets", "File presets into the folder.", "own"),
        ("preset.move", "Move preset", "To another folder where the person may add presets.", "own"),
        ("preset.remove", "Take out of folder", "The preset itself stays with whoever saved it.", "own"),
        ("preset.tabs", "Tabs and sub tabs", "Add, rename, order and remove the tabs of a preset.", "own"),
        ("preset.update", "Update the preset itself", "One more owner of the report: Save preset changes the folder owner's preset for everyone who opens it"
                                                      " (else it only makes a copy of their own). For presets saved by the folder's owner.", "rule"),
        ("preset.publish", "Publish to Report library", "", "all")]),
    ("Actions in the report", [
        ("act.filter", "Filter", "Filters button, slicers, column filters, Jump to.", "all"),
        ("act.drill", "Drill and rows", "Tree / Detail, drill path, double-click on a row.", "all"),
        ("act.export", "Download to Excel", "", "all"),
        ("act.rebuild", "Rebuild", "Needs an MIS admin as well.", "all")]),
    ("Layout", [
        ("lay.columns", "Columns", "Show, hide, add, move and freeze columns.", "all"),
        ("lay.size", "Widths and heights", "Column width, row height, Fit, Shrink.", "all"),
        ("lay.group", "Group columns", "Make or remove the [+] groups (in the Format bar, so it needs Format too). Opening one is always allowed.", "all")]),
    ("Design", [
        ("des.heading", "Headings", "Rename columns and headings.", "all"),
        ("des.format", "Format", "Colours, fonts, number formats, highlight rules, totals.", "all"),
        ("des.formula", "Calculated columns", "Add, edit and delete formulas.", "all"),
        ("des.template", "Excel template", "Build the layout from an Excel file.", "all")]),
    ("Save", [
        ("save.own", "Save own preset", "Save, update or delete an own preset, set the one that opens at login.", "all"),
        ("save.all", "Save for everyone", "Needs an MIS admin as well.", "all")]),
]
RIGHTS = {k: {"label": lab, "tip": tip, "base": base, "group": g} for g, rs in GROUPS for k, lab, tip, base in rs}
FOLDER_RIGHTS = [k for k in RIGHTS if k.startswith("folder.") or k == "preset.add"]
ITEM_RIGHTS = [k for k in RIGHTS if k.startswith("preset.") and k != "preset.add"]
REPORT_RIGHTS = [k for k in RIGHTS if k.split(".")[0] in ("act", "lay", "des", "save")]


def _emp(ctx) -> str:
    return str(getattr(ctx, "emp_code", "") or "").strip().upper()


def is_panel_user(ctx) -> bool:
    return _emp(ctx) in PANEL_USERS


# ══ the rules, as saved ══════════════════════════════════════════════════════════════════════
_C = {"at": 0.0, "val": None, "busy": False}
_L = threading.Lock()


def _lib():
    from . import mis_preset_library
    return mis_preset_library


def _load_rules() -> dict:
    """{("USER"|"ROLE", code): {(place type, place id): {right: bool}}}"""
    try:
        _n, rows = _lib()._read(f"SELECT SUBJECT_TYPE, SUBJECT, PLACE_TYPE, PLACE_ID, RIGHTS FROM {T_ACCESS}", [])
    except Exception as e:
        if "does not exist" in str(e).lower():   # nothing has been set yet: the table is made on the first save
            return {}
        raise
    out = {}
    for st, s, pt, pid, raw in rows:
        r = {k: bool(v) for k, v in (json.loads(raw) if raw else {}).items() if k in RIGHTS}
        if r:
            out.setdefault((st, s), {})[(pt, pid or "")] = r
    return out


def kept(c, load, what, refresh=False):
    """load() kept in `c` {"val", "at", "busy"}: read again in the background after FRESH_S, waited for after STALE_S.
    Not readable and never read = an error (nothing is opened up by a failed read)."""
    def quietly():
        try:
            c.update(val=load(), at=time.time())
        except Exception as e:   # noqa: BLE001 - what is known so far stays in force
            log.warning("%s not read again: %s", what, str(e)[:200])
        finally:
            c["busy"] = False

    age = time.time() - c["at"]
    if not refresh and c["val"] is not None and age < STALE_S:
        if age > FRESH_S:
            with _L:
                go = not c["busy"]
                c["busy"] = True
            if go:
                threading.Thread(target=quietly, name="lib-access", daemon=True).start()
        return c["val"]
    try:
        c.update(val=load(), at=time.time())
    except Exception as e:
        if refresh or c["val"] is None:
            raise HTTPException(503, f"The {what} could not be read just now - try again in a minute.") from e
        log.warning("%s not read again: %s", what, str(e)[:200])
        c["at"] = time.time() - FRESH_S   # asked again on a later request, not on every one
    return c["val"]


def rules(refresh=False) -> dict:
    """The rules in force."""
    return kept(_C, _load_rules, "access rights of CENTRAL-REPORTS", refresh)


# ══ who may do what ══════════════════════════════════════════════════════════════════════════
def only_given(places: dict) -> bool:
    """30-Dec-2026 (Nikhil: "I have given rights to the folder ALLOCATION, but V27807 sees everything"): a role or person given "See and
    open" on some folders or presets sees those only - unless "All of CENTRAL-REPORTS" has a "See and open" of its own."""
    return "view" not in places.get(ALL, {}) and any(r.get("view") for p, r in places.items() if p != ALL)


def decide(places: dict, key: str, chain: list):
    """(True / False, the place that decides) for one role or person, or None. chain = the closest place first."""
    for p in chain:
        r = places.get(p)
        if r is not None and key in r:
            return r[key], p
    return (False, ONLY) if key == "view" and only_given(places) else None


def why(rl: dict, emp: str, roles, key: str, chain: list, owner=False):
    """(may they, who decided, place): who = "panel", "USER", a role code, "owner" or "" (no rule)."""
    if emp in PANEL_USERS:
        return True, "panel", None
    d = decide(rl.get(("USER", emp)) or {}, key, chain)
    if d and not (owner and d[1] is ONLY):      # a folder of their own stays theirs
        return d[0], "USER", d[1]
    if not owner:
        got = [(r, decide(rl[("ROLE", r)], key, chain)) for r in sorted(roles) if ("ROLE", r) in rl]
        got = [(r, d) for r, d in got if d]
        if got:
            r, d = next((x for x in got if x[1][0]), got[0])   # one Allow is enough
            return d[0], r, d[1]
    if RIGHTS[key]["base"] == "all":
        return True, "", None
    return (True, "owner", None) if owner and RIGHTS[key]["base"] == "own" else (False, "", None)


class Access:
    """What one person may do in the library as it is now."""

    def __init__(self, ctx, folders, rl=None):
        self.emp, self.roles = _emp(ctx), list(getattr(ctx, "roles", None) or [])
        self.rl = rules() if rl is None else rl
        self.by = {f["id"]: f for f in folders}
        self._ch = {}

    def chain(self, fid, item=None) -> list:
        if fid not in self._ch:
            out, k, seen = [], fid, set()
            while k and k in self.by and k not in seen:
                seen.add(k)
                out.append(("FOLDER", k))
                k = self.by[k]["parent_id"]
            self._ch[fid] = out + [ALL]
        return ([("PRESET", item)] if item else []) + self._ch[fid]

    def owns(self, fid) -> bool:
        return fid in self.by and self.by[fid]["owner"].upper() == self.emp

    def why(self, key, fid=None, item=None):
        if key == "menu":       # one answer for the whole site
            d = why(self.rl, self.emp, self.roles, key, [ALL])
            return d if d[1] else why(self.rl, self.emp, self.roles, "view", [ALL])
        if fid is None and key == "folder.create":
            d = why(self.rl, self.emp, self.roles, key, [ALL], owner=False)
            return d if d[1] else (True, "", None)      # anyone may start a folder of their own at the top, as before
        return why(self.rl, self.emp, self.roles, key, self.chain(fid, item), self.owns(fid))

    def may(self, key, fid=None, item=None) -> bool:
        return self.why(key, fid, item)[0]

    def need(self, key, fid=None, item=None):
        if not self.may(key, fid, item):
            f = self.by.get(fid)
            raise HTTPException(403, f"You do not have the right “{RIGHTS[key]['label']}” "
                                     + (f"in the folder “{f['name']}” (owner: {f['owner_name']})." if f else "in CENTRAL-REPORTS."))

    def folder_seen(self, items) -> dict:
        """{folder id: True = seen, False = only the way to something inside it that is seen}; hidden ones are left out."""
        out = {}
        for fid in self.by:
            if self.may("view", fid):
                out[fid] = True
        inner = list(out) + [i["folder_id"] for i in items if i["folder_id"] in self.by and i["folder_id"] not in out
                             and self.may("view", i["folder_id"], i["id"])]
        for fid in inner:
            for _t, k in self.chain(fid)[:-1]:
                out.setdefault(k, False)
        return out


# ══ a report by its API (the explorers' own endpoints do not know from which folder they were opened) ════════════════
_LB = {"at": 0.0, "val": None}
_PB = {"at": 0.0, "val": frozenset()}


def _library():
    """(folders, [(api, preset owner, preset name, folder id, item id, api as filed)]) - every filed preset and every tab, for a minute."""
    if _LB["val"] is None or time.time() - _LB["at"] > 60:
        L = _lib()
        items, tabs = L._items(), L._tabs()
        out = []
        for i in items:
            for t in [i] + [t for t in tabs.get(i["id"], []) if t["n"] > 0]:
                out.append((_real_api(t["api"], t["name"]), t["owner"], t["name"], i["folder_id"], i["id"], t["api"]))
        _LB.update(val=(L._folders(), out), at=time.time())
    return _LB["val"]


def _real_api(api, name):
    from . import mis_sf_table as sft
    return sft.X_PREFIX + "/" + sft.slug(name) if api == sft.SF_API else api   # an added table filed as itself


def _published() -> frozenset:
    """Presets also published in the Report library: that library has its own audience, a CENTRAL-REPORTS rule does not hide them there."""
    if time.time() - _PB["at"] > 60:
        try:
            with db.tx() as cur:
                cur.execute("select preset_api a, preset_owner o, preset_name n from nav.item where kind = 'preset'"
                            " union select preset_api, preset_owner, preset_name from nav.item_tab")
                _PB["val"] = frozenset((_real_api(r["a"], r["n"]), str(r["o"]), r["n"]) for r in cur.fetchall())
        except Exception as e:   # noqa: BLE001
            log.warning("published presets not read: %s", str(e)[:200])
        _PB["at"] = time.time()
    return _PB["val"]


def forget():
    """The library or the rules changed in this process."""
    _LB["val"] = None


def _touched(ctx, keys) -> dict | None:
    """The rules when any of them can take one of `keys` from this person, else None (the usual case costs nothing)."""
    if is_panel_user(ctx):
        return None
    rl = rules()
    mine = [rl.get(("USER", _emp(ctx)))] + [rl.get(("ROLE", r)) for r in getattr(ctx, "roles", None) or []]
    hit = any(r.get(k) is False for m in mine if m for r in m.values() for k in keys) or "view" in keys and any(only_given(m) for m in mine if m)
    return rl if hit else None


def menu(ctx) -> bool:
    """May this person open the reports of the MIS menu (outside CENTRAL-REPORTS)?"""
    rl = _touched(ctx, ["menu", "view"])
    return rl is None or Access(ctx, [], rl).may("menu")


def openable(ctx):
    """A test for "may this person open this report", for whoever is given some folders only: what those folders have, or the Report
    library. It is also what they may file into a folder - else filing a preset would open its report."""
    if menu(ctx):
        return lambda api, name="": True
    folders, filed = _library()
    a = Access(ctx, folders)
    ok = {x for x, _o, _n, f, i, _r in filed if f in a.by and a.may("view", f, i)} | {p[0] for p in _published()}
    return lambda api, name="": _real_api(api, name) in ok


def denied(ctx, api) -> list:
    """The report rights this person does not have on the report `api`, in any of its places in CENTRAL-REPORTS."""
    rl = _touched(ctx, REPORT_RIGHTS)
    if rl is None:
        return []
    folders, filed = _library()
    a = Access(ctx, folders, rl)
    at = [(f, i) for x, _o, _n, f, i, _r in filed if x == api and f in a.by]
    at = [p for p in at if a.may("view", *p)] or at    # what they cannot see there does not give them more here
    return [k for k in REPORT_RIGHTS if at and not any(a.may(k, *p) for p in at)]


def need_report(ctx, api, key):
    if key in denied(ctx, api):
        raise HTTPException(403, f"You do not have the right “{RIGHTS[key]['label']}” on this report.")


def hidden(ctx, api=None) -> set:
    """{(api, preset owner, preset name)} of other people filed in CENTRAL-REPORTS, but in no place this person may see (an added
    table filed as itself: under its own API and as filed)."""
    rl = _touched(ctx, ["view"])
    if rl is None:
        return set()
    folders, filed = _library()
    a = Access(ctx, folders, rl)
    seen, out = set(), set()
    raw = {}
    for x, o, n, f, i, r in filed:
        if (api is None or api in (x, r)) and f in a.by and o.upper() != a.emp:
            (seen if a.may("view", f, i) else out).add((x, o, n))
            raw.setdefault((x, o, n), set()).add((r, o, n))
    out = out - seen - _published() if out else out
    return out.union(*(raw[k] for k in out)) if out else out


def editable(ctx, api) -> set:
    """MORE OWNERS OF ONE REPORT (31-Dec-2026, Nikhil: "one report owner can be multiple"): {(preset owner, name)} of other people's presets
    of the report `api` this person may update in place ("preset.update"). Only presets saved by the owner of the folder they are filed
    in: else whoever may add presets to a folder could file anybody's preset there and then change it."""
    rl = rules()
    mine = [rl.get(("USER", _emp(ctx)))] + [rl.get(("ROLE", r)) for r in getattr(ctx, "roles", None) or []]
    if not is_panel_user(ctx) and not any(r.get("preset.update") for m in mine if m for r in m.values()):
        return set()
    folders, filed = _library()
    a = Access(ctx, folders, rl)
    return {(o, n) for x, o, n, f, i, r in filed if api in (x, r) and f in a.by and o.upper() == a.by[f]["owner"].upper() != a.emp
            and a.may("view", f, i) and a.may("preset.update", f, i)}


def need_publish(ctx, key):
    """Publish to the Report library: refused when no place of the preset in CENTRAL-REPORTS allows it."""
    if key in hidden(ctx, key[0]):
        raise HTTPException(403, "You do not have access to this preset.")
    rl = _touched(ctx, ["preset.publish"])
    if rl is None:
        return
    folders, filed = _library()
    a = Access(ctx, folders, rl)
    at = [(f, i) for _x, o, n, f, i, r in filed if (r, o, n) == key and f in a.by]
    at = [p for p in at if a.may("view", *p)] or at
    if at and not any(a.may("preset.publish", *p) for p in at):
        raise HTTPException(403, f"You do not have the right “{RIGHTS['preset.publish']['label']}” on this preset.")


def need_open(ctx, api):
    """The rows of a report. Without the MIS menu: only what CENTRAL-REPORTS shows them or the Report library has. With it: an added
    Snowflake table (no page of its own in the menu) is refused when all its places are hidden."""
    from . import mis_sf_table as sft
    if not menu(ctx):
        if not openable(ctx)(api):
            raise HTTPException(403, "You do not have access to this report.")
        return
    if not api.startswith(sft.X_PREFIX + "/"):
        return
    hid = hidden(ctx, api)
    if hid and not any(x == api and (x, o, n) not in hid for x, o, n, _f, _i, _r in _library()[1]):
        raise HTTPException(403, "You do not have access to this report in CENTRAL-REPORTS.")


# ══ the panel ════════════════════════════════════════════════════════════════════════════════
def panel(ctx: Ctx = Depends(require("mis.view"))) -> Ctx:
    if not is_panel_user(ctx):
        raise HTTPException(403, "This page is not open to you.")
    return ctx


class Place(BaseModel):
    type: str = Field(pattern="^(ALL|FOLDER|PRESET)$")
    id: str = Field("", max_length=64)
    rights: dict[str, bool] = {}       # empty = no rule here any more


class RulesIn(BaseModel):
    subject_type: str = Field(pattern="^(USER|ROLE)$")
    subject: str = Field(min_length=1, max_length=40)
    places: list[Place] = Field(max_length=2000)


def _library_out():
    L = _lib()
    folders, items = L._folders(), L._items()
    try:
        exs = L._explorers()
    except Exception:   # noqa: BLE001 - only the report names are missing
        exs = {}
    ids = {f["id"] for f in folders}
    return folders, [{"id": i["id"], "folder_id": i["folder_id"], "name": i["name"], "owner": i["owner"],
                      "report": (exs.get(i["api"]) or {}).get("title") or i["api"]} for i in items if i["folder_id"] in ids]


def _names(codes) -> dict:
    if not codes:
        return {}
    with db.tx() as cur:
        cur.execute("select emp_code, display_name, designation, hr_department, status from iam.users where upper(emp_code) = any(%s)", (sorted(codes),))
        return {r["emp_code"].upper(): dict(r) for r in cur.fetchall()}


@router.get("")
def panel_data(ctx: Ctx = Depends(panel)):
    """Everything the page needs: the rights, the library, the roles and every rule."""
    rl = rules(refresh=True)
    folders, items = _library_out()
    with db.tx() as cur:
        cur.execute("select r.code, r.name, count(distinct u.id) n from iam.role r"
                    " left join iam.user_role ur on ur.role_code = r.code and ur.valid_from <= now() and (ur.valid_to is null or ur.valid_to > now())"
                    " left join iam.users u on u.id = ur.user_id and u.status = 'active' group by 1, 2 order by 2")
        roles = [{"code": r["code"], "name": r["name"], "users": r["n"]} for r in cur.fetchall()]
        cur.execute("select count(*) n from iam.users where status = 'active'")
        total = cur.fetchone()["n"]
    for r in roles:
        if r["code"] == "EMPLOYEE":   # every signed-in person holds it (iam/resolve.py)
            r["users"] = total
    return {"groups": [{"name": g, "rights": [{"k": k, "label": lab, "tip": tip, "base": base} for k, lab, tip, base in rs]} for g, rs in GROUPS],
            "folders": folders, "items": items, "roles": roles, "people": _names({s for t, s in rl if t == "USER"}),
            "rules": [{"subject_type": t, "subject": s, "places": [{"type": p[0], "id": p[1], "rights": r} for p, r in ps.items()]}
                      for (t, s), ps in sorted(rl.items())], "panel_users": sorted(PANEL_USERS)}


@router.get("/people")
def people(q: str, ctx: Ctx = Depends(panel)):
    """Active people by employee code or name."""
    q = q.strip().lower()
    if len(q) < 2:
        return {"people": []}
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    with db.tx() as cur:
        cur.execute("select upper(emp_code) emp_code, display_name, designation, hr_department from iam.users where status = 'active'"
                    " and (lower(emp_code) like %s or lower(display_name) like %s) order by (lower(emp_code) = %s) desc, display_name limit 20",
                    (like, like, q))
        return {"people": cur.fetchall()}


@router.get("/check")
def check(emp: str, ctx: Ctx = Depends(panel)):
    """What one person may do at every place, and which rule decides it."""
    from ..iam.resolve import load_ctx
    with db.tx() as cur:
        cur.execute("select id from iam.users where upper(emp_code) = %s and status = 'active'", (emp.strip().upper(),))
        u = cur.fetchone()
        who = load_ctx(cur, str(u["id"])) if u else None
    if not who:
        raise HTTPException(404, f"There is no active employee {emp.strip().upper()} in V2Pulse.")
    folders, items = _library_out()
    a = Access(who, folders, rules(refresh=True))

    def line(keys, fid=None, item=None):
        out = {}
        for k in keys:
            ok, by, at = a.why(k, fid, item)
            if k == "save.all" and ok and not who.can("mis.admin") or k == "act.rebuild" and ok and not who.can("mis.admin") \
                    or k == "act.export" and ok and not who.can("mis.export"):
                ok, by, at = False, "v2pulse", None       # their V2Pulse role does not have it
            out[k] = {"ok": ok, "by": by, "at": list(at) if at else None}
        return out
    from . import mis_row_access as rowa
    lim = rowa.mine(who)
    return {"emp_code": _emp(who), "name": who.display_name, "roles": who.roles, "panel": is_panel_user(who),
            "rows": " or ".join(rowa.text(r) for r in lim) if lim else "",
            "all": line(RIGHTS), "folders": {f["id"]: line(RIGHTS, f["id"]) for f in folders},
            "items": {i["id"]: line(RIGHTS, i["folder_id"], i["id"]) for i in items}}


def known_subject(kind, code) -> str:
    """The role or employee a rule is for, as V2Pulse writes it - or a 422."""
    subj = code.strip().upper()
    if kind == "USER":
        if subj in PANEL_USERS:
            raise HTTPException(422, f"{subj} manages this panel and always has every right.")
        if not _names({subj}):
            raise HTTPException(422, f"There is no employee {subj} in V2Pulse.")
        return subj
    with db.tx() as cur:
        cur.execute("select 1 from iam.role where code = %s", (subj,))
        if not cur.fetchone():
            raise HTTPException(422, f"There is no role {subj}.")
    return subj


@router.put("/rules")
def save_rules(body: RulesIn, request: Request, ctx: Ctx = Depends(panel)):
    """The changed places of one role or person; the places not sent keep their rule."""
    L = _lib()
    subj = known_subject(body.subject_type, body.subject)
    known = {("ALL", "")} | {("FOLDER", f["id"]) for f in L._folders()} | {("PRESET", i["id"]) for i in L._items()}
    was = rules(refresh=True).get((body.subject_type, subj)) or {}
    sql, changes = [], []
    for p in body.places:
        at = (p.type, p.id if p.type != "ALL" else "")
        bad = [k for k in p.rights if k not in RIGHTS]
        if bad:
            raise HTTPException(422, "Unknown right: " + ", ".join(bad))
        if at not in known and p.rights:
            raise HTTPException(409, "A folder or preset was deleted meanwhile. Refresh the page and set the rights again.")
        if p.rights == was.get(at, {}):
            continue
        changes.append({"place": list(at), "was": was.get(at, {}), "now": p.rights})
        sql.append((f"DELETE FROM {T_ACCESS} WHERE SUBJECT_TYPE = %s AND SUBJECT = %s AND PLACE_TYPE = %s AND PLACE_ID = %s",
                    (body.subject_type, subj, *at)))
        if p.rights:
            sql.append((f"INSERT INTO {T_ACCESS} (SUBJECT_TYPE, SUBJECT, PLACE_TYPE, PLACE_ID, RIGHTS, UPDATED_BY, UPDATED_AT)"
                        f" SELECT %s, %s, %s, %s, %s, %s, {L.NOW_IST}",
                        (body.subject_type, subj, *at, json.dumps(p.rights, sort_keys=True), _emp(ctx))))
    if not changes:
        return {"ok": True, "changed": 0}
    # logged first: a change of rights is never made without its line in the log
    audit.action_now(ctx, "mis.library.access", body.subject_type.lower(), subj, {"changes": changes}, req=request)
    L._write([(f"CREATE TABLE IF NOT EXISTS {T_ACCESS} (SUBJECT_TYPE VARCHAR, SUBJECT VARCHAR, PLACE_TYPE VARCHAR, PLACE_ID VARCHAR,"
               f" RIGHTS VARCHAR, UPDATED_BY VARCHAR, UPDATED_AT TIMESTAMP_NTZ)", None), ("BEGIN", None)] + sql + [("COMMIT", None)])
    rules(refresh=True)
    forget()
    return {"ok": True, "changed": len(changes)}


def drop_places(ids) -> list:
    """The statements that clear the rules of deleted folders / presets (none while no rule was ever saved)."""
    ids = list(ids)
    if not ids or not any(p[1] in set(ids) for ps in rules().values() for p in ps):
        return []
    return [(f"DELETE FROM {T_ACCESS} WHERE PLACE_ID IN ({', '.join(['%s'] * len(ids))})", tuple(ids))]
