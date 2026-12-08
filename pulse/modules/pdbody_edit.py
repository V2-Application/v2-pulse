"""PD body edits (03-12-2026, V65022): BODY FABRIC CONSUMPTION - PD (dynamic report 40330b25, dataset pd_body_fab_cons).

The PD team corrects a body's details in V2Pulse (front end: static/assets/pulse-pdbody.js, the body popup -> Edit).
Asked by Shubham 03-12-2026: "REQUIRE EDIT OF BODY & MODIFICATION"; edits are shown only in V2Pulse - the source (Precise,
loaded nightly into PULSE.PRECISE_BODY_ARTICLE_FULL) is NOT changed. Editors: EDITORS below + V2Pulse admins (mis.admin).

Storage (Snowflake, created by Desktop\\reports\\pd_nomfab\\pd04.py):
  PULSE.PD_BODY_EDIT      one row per body x field = the value shown instead of Precise (VALUE NULL = shown blank)
  PULSE.PD_BODY_EDIT_LOG  every save / reset (who, when, old -> new)
  PULSE.V_PD_BODY_FAB_CONS_SRC lays the edits over Precise; the hourly task re-stores PULSE.PD_BODY_FAB_CONS_T from it, and
  each save re-stores that one body at once (PULSE.SP_PD_BODY_FAB_CONS_ONE, runs as owner). Writes run as PULSE_SVC_ROLE.
After a save the dataset's cache key moves (bi.dataset.updated_at) and its Pulse Mart copy is marked unchecked, so the next
load reads Snowflake. Every save is audited (pd.body.edit).
"""
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/pd-body-edits")
VIEW = require("reports.view")
DATASET = "pd_body_fab_cons"
EDIT = "V2RETAIL.PULSE.PD_BODY_EDIT"
ELOG = "V2RETAIL.PULSE.PD_BODY_EDIT_LOG"
TABLE = "V2RETAIL.PULSE.PD_BODY_FAB_CONS_T"
SP = "V2RETAIL.PULSE.SP_PD_BODY_FAB_CONS_ONE"
NOW_IST = "convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz"
BODY_RE = re.compile(r"^\d{10}$")
# employee codes that may edit (03-12-2026 Shubham: "Arun Mahapatra" = V2S192 MR. ARUNA KUMAR MAHAPATRA, B&M / PRD-OPS)
EDITORS = {"V2S192"}

_TEXT = [("MACRO_BODY_DESC", "MICRO BODY DESCRIPTION"), ("BODY_STYLE", "BODY STYLE")] + [
    (f, f) for f in ("M_NECK_TYPE", "M_NECK_STYLE", "M_COLLAR_TYPE", "M_COLLAR_STYLE", "M_SLEEVES_MAIN_STYLE", "M_SLEEVE_FOLD",
                     "M_PLACKET", "M_BLT_TYPE", "M_BLT_STYLE", "M_BTM_FOLD", "M_POCKET", "M_NO_OF_POCKET", "M_EXTRA_POCKET",
                     "M_LENGTH", "M_FIT")]
_NUM = [("CUTTING_VAL", "CUTTING_VAL"), ("STITCHING_SAM", "STITCHING_SAM"), ("SAM_VAL", "SAM_VAL"), ("ST_VAL", "ST. VAL"),
        ("IRONING_SAM", "IRONING_SAM"), ("FINISHING_SAM", "FINISHING_SAM"), ("FINISHING_COST", "FINISHING COST"),
        ("TOTAL_CMP_COST", "TOTAL CMP COST")]
_WID = [(f"W_{w}", f"WIDTH {w}") for w in "15 16 17 18 19 42 43 44 46 48 50 53 54 55 56 57 58 59 60 61 62 63 64 65 66 67 68 69 70 71 72 73 74 76 78 82 92 94 96".split()]
FIELDS = ([{"id": f, "label": l, "type": "text", "group": "BODY DETAILS"} for f, l in _TEXT]
          + [{"id": f, "label": l, "type": "number", "group": "CMP COST"} for f, l in _NUM]
          + [{"id": f, "label": l, "type": "number", "group": "WIDTH IN INCH"} for f, l in _WID])
BY_ID = {f["id"]: f for f in FIELDS}
TEXT_MAX = 200


class EditIn(BaseModel):
    body: str = Field(min_length=10, max_length=10)
    field: str = Field(min_length=1, max_length=40)
    value: str | None = Field(None, max_length=500)
    reset: bool = False        # True = drop the edit, show the Precise value again


def can_edit(ctx: Ctx) -> bool:
    return ctx.can("mis.admin") or (ctx.emp_code or "").strip().upper() in EDITORS


def _visible(ctx: Ctx) -> None:
    """404 unless the caller can open the dataset behind the report (same rule as /bi/query)."""
    from .bi import _dataset
    with db.tx() as cur:
        _dataset(cur, DATASET, ctx)


def _rows(sql, binds):
    return gateway._execute(sql, binds, 500, "pd-body-edit")[0]


@router.get("/{body}")
def info(body: str, ctx: Ctx = Depends(VIEW)):
    """One body: the editable fields with the value shown now, which of them are edited (by whom), can this user edit."""
    if not BODY_RE.match(body):
        raise HTTPException(422, "Unknown body article.")
    _visible(ctx)
    cols = ", ".join(f["id"] for f in FIELDS)
    try:
        cur_rows = _rows(f"select {cols} from {TABLE} where BODY_ARTICLE = %(b)s", {"b": body})
        ed = _rows(f"select FIELD, VALUE, UPDATED_BY_NAME, to_varchar(UPDATED_AT, 'DD-Mon-YYYY HH24:MI') AS AT"
                   f" from {EDIT} where BODY_ARTICLE = %(b)s", {"b": body})
    except Exception:  # noqa: BLE001
        raise HTTPException(502, "Could not read this body. Try again.")
    row = {k.upper(): v for k, v in (cur_rows[0] if cur_rows else {}).items()}
    edits = {str(e.get("field")).upper(): {"value": e.get("value"), "by": e.get("updated_by_name"), "at": e.get("at")} for e in ed}
    return {"body": body, "can_edit": can_edit(ctx), "found": bool(cur_rows),
            "fields": [{**f, "value": None if row.get(f["id"]) is None else str(row.get(f["id"])), "edit": edits.get(f["id"])}
                       for f in FIELDS]}


@router.put("")
def save(inp: EditIn, request: Request, ctx: Ctx = Depends(VIEW)):
    if not can_edit(ctx):
        audit.action_now(ctx, "pd.body.edit", "dataset", DATASET, {"body": inp.body, "field": inp.field}, outcome="denied", req=request)
        raise HTTPException(403, "Only the PD team can edit bodies. Ask your V2Pulse administrator.")
    _visible(ctx)
    f = BY_ID.get(inp.field.upper())
    if not f or not BODY_RE.match(inp.body):
        raise HTTPException(422, "Unknown body or field.")
    val = None if inp.value is None else " ".join(inp.value.split())
    if val == "":
        val = None
    if val is not None and f["type"] == "number":
        try:
            num = float(val)
        except ValueError:
            raise HTTPException(422, f"{f['label']} must be a number.")
        if not (0 <= num < 1e9):
            raise HTTPException(422, f"{f['label']} must be 0 or more.")
        val = ("%.3f" % num).rstrip("0").rstrip(".")
    elif val is not None:
        val = val[:TEXT_MAX].upper()
    name = (ctx.display_name or "")[:120]
    emp = (ctx.emp_code or "")[:20]
    b = {"b": inp.body, "f": f["id"], "v": val, "e": emp, "n": name}
    try:
        found = _rows(f"select {f['id']} AS OLD from {TABLE} where BODY_ARTICLE = %(b)s", b)
        if not found:
            raise HTTPException(404, "This body is not in the report.")
        old = found[0].get("old")
        if inp.reset:
            gateway._execute(f"delete from {EDIT} where BODY_ARTICLE = %(b)s and FIELD = %(f)s", b, 1, "pd-body-edit")
        else:
            gateway._execute(
                f"merge into {EDIT} t using (select %(b)s as B, %(f)s as F, %(v)s as V, %(e)s as E, %(n)s as N) s"
                f" on t.BODY_ARTICLE = s.B and t.FIELD = s.F"
                f" when matched then update set VALUE = s.V, UPDATED_BY = s.E, UPDATED_BY_NAME = s.N, UPDATED_AT = {NOW_IST}"
                f" when not matched then insert (BODY_ARTICLE, FIELD, VALUE, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
                f" values (s.B, s.F, s.V, s.E, s.N, {NOW_IST})", b, 1, "pd-body-edit")
        gateway._execute(
            f"insert into {ELOG} (BODY_ARTICLE, FIELD, OLD_VALUE, NEW_VALUE, ACTION, UPDATED_BY, UPDATED_BY_NAME, UPDATED_AT)"
            f" select %(b)s, %(f)s, %(o)s, %(v)s, %(a)s, %(e)s, %(n)s, {NOW_IST}",
            {**b, "o": None if old is None else str(old), "a": "RESET" if inp.reset else "SAVE"}, 1, "pd-body-edit")
        gateway._execute(f"call {SP}(%(b)s)", b, 1, "pd-body-edit")
        now = _rows(f"select {f['id']} AS NOW from {TABLE} where BODY_ARTICLE = %(b)s", b)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        audit.action_now(ctx, "pd.body.edit", "dataset", DATASET, {"body": inp.body, "field": f["id"], "error": str(e)[:300]},
                         outcome="failed", req=request)
        raise HTTPException(502, "Could not save. Try again.")
    with db.tx() as cur:   # new cache key for the report's queries
        cur.execute("update bi.dataset set updated_at = now() where code = %s", (DATASET,))
    try:                   # the Mart copy (if this dataset has one) is not trusted until the sync job re-checks it
        with db.tx() as cur:
            cur.execute("update mart.dataset set checked_at = null where code = %s", (DATASET,))
    except Exception:  # noqa: BLE001
        pass
    audit.action_now(ctx, "pd.body.edit", "dataset", DATASET,
                     {"body": inp.body, "field": f["id"], "reset": inp.reset, "old": None if old is None else str(old)[:80],
                      "new": None if val is None else val[:80]}, req=request)
    shown = now[0].get("now") if now else None
    return {"ok": True, "body": inp.body, "field": f["id"], "value": None if shown is None else str(shown), "by": name,
            "reset": inp.reset}
