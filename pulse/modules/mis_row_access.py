"""ROW ACCESS (30-Dec-2026, Nikhil: "store master and product master with all columns and their values - on that basis the user will see
rows or data": 5 stores only, state DELHI only, maj-cat M_JEANS only, or given values of a column of one report).

A rule belongs to an employee or a role: {"store": {column: [values]}, "product": {column: [values]}, "grid": [{"api", "level", "values"}],
"other": "block" | "show", "all": true}. Columns are ANDed, the values of one column are ORed.
WHO WINS: the employee's own rule; else the rules of their roles added together (a row any of them allows); no rule = every row.
RTNR63 (the panel) always sees every row. all = every row, whatever the roles say.

HOW IT REACHES THE NUMBERS: every query of an explorer takes its WHERE from Explorer._where and its cache key from Explorer._ck. The
engine calls bind() before any data endpoint; both read what it bound. So rows, tree, TOTAL, filter lists, search and Excel agree.
  store columns     -> the store codes that match in the store master, on the report's store code (or its store name, when one store only
                       has that name). A report with no store: its own column of that name (STATE, ZONE ...)
  product columns   -> the report's own column of that name, or a maj-cat that matches in the product master (its maj-cats are not all in
                       the master, so SEG / DIV / SUB DIV of the report itself count as well)
  a report with neither ("other"): closed for the person (a company total would show the rest) unless the rule says "show".
Values are compared without upper / lower case and outer spaces: the store master has PUNJAB and Punjab.
Pages with SQL of their own cannot be limited: only_full closes them for a person with a store / product rule."""
import contextvars
import datetime as dt
import decimal
import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import audit
from ..iam.context import Ctx
from ..web import require
from . import mis_lib_access as acc

T_ROWS = "V2RETAIL.PULSE.MIS_PRESET_LIB_ROWS"
BLANK = "(blank)"
SKIP = {"SN", "CREATED_AT", "UPDATED_AT"}
MASTERS = {"store": {"table": "V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER", "key": "ST_CD", "name": "ST_NM", "label": "Store master"},
           "product": {"table": "V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT", "key": "MAJ_CAT", "name": None, "label": "Product master"}}
ST_CODE = ("ST_CD", "STORE_CODE", "STORE_CD", "STCD", "LOC_CD")
ST_ANY = ("STORE", "ST", "ST_NM", "STORE_NAME", "ST_NM_U", "SITE_NM")     # a code or a name
MJ = ("MAJ_CAT", "MAJCAT", "MAJOR_CATEGORY", "MJ", "MJ_CAT")
OWN_STORE = ("ZONE", "REG", "AREA", "STATE", "ST_PART", "RDC_CD", "RDC_NM", "ST_TYP", "ST_STAT", "ZONE_RETAIL", "OLD_NEW")
OWN_PRODUCT = ("SEG", "DIV", "SUB_DIV")
CLOSED = "You may see some stores or products only, and this report has no column to limit it by. It is closed for you."

_R = {"at": 0.0, "val": None, "busy": False}
_M = {"at": 0.0, "val": None, "busy": False}
NOW = contextvars.ContextVar("mis_row_access", default=None)      # (sql, params, signature) of the request being answered


def norm(v) -> str:
    if v is None:
        return BLANK
    if isinstance(v, decimal.Decimal):
        v = format(v.normalize(), "f")
    elif isinstance(v, (dt.datetime, dt.date)):
        v = v.isoformat()[:10]
    return " ".join(str(v).split()).upper() or BLANK


# ══ the two masters and the rules, kept like the access rules ════════════════════════════════
def _load_masters():
    out = {}
    for k, m in MASTERS.items():
        names, rows = acc._lib()._read(f"SELECT * FROM {m['table']}", [])
        names = [n.upper() for n in names]
        ix = [i for i, n in enumerate(names) if n not in SKIP]
        ki = names.index(m["key"])
        out[k] = {"cols": [names[i] for i in ix], "rows": [[norm(r[i]) for i in ix] for r in rows], "raw": [str(r[ki]) for r in rows]}
    return out


def masters(refresh=False):
    return acc.kept(_M, _load_masters, "store and product master", refresh)


def _load_rules():
    try:
        _n, rows = acc._lib()._read(f"SELECT SUBJECT_TYPE, SUBJECT, ROW_RULE FROM {T_ROWS}", [])
    except Exception as e:
        if "does not exist" in str(e).lower():   # nothing has been set yet: the table is made on the first save
            return {}
        raise
    return {(t, s): json.loads(r) for t, s, r in rows}


def rules(refresh=False):
    return acc.kept(_R, _load_rules, "row access rules", refresh)


def mine(ctx) -> list | None:
    """The rules that limit this person (any one of them allowing a row is enough), or None = every row."""
    if acc.is_panel_user(ctx):
        return None
    rl = rules()
    own = rl.get(("USER", acc._emp(ctx)))
    got = [own] if own else [rl[("ROLE", r)] for r in getattr(ctx, "roles", None) or [] if ("ROLE", r) in rl]
    return got if got and not any(r.get("all") for r in got) else None


# ══ a rule as SQL ════════════════════════════════════════════════════════════════════════════
def matching(kind, fields: dict) -> list:
    """The positions of the master rows every given column allows."""
    m = masters()[kind]
    want = [(m["cols"].index(c), set(v)) if c in m["cols"] else (None, set()) for c, v in fields.items()]   # a column the master lost: nothing
    return [i for i, r in enumerate(m["rows"]) if all(ix is not None and r[ix] in v for ix, v in want)]


def _in(expr, vals):
    vals = sorted(set(vals))
    return (f"{expr} IN ({', '.join(['%s'] * len(vals))})", vals) if vals else ("1 = 0", [])


def _own(col, vals):
    real = [v for v in vals if v != BLANK]
    q, p = _in(f"UPPER(TRIM(TO_VARCHAR({col})))", real)
    return (f"({q} OR {col} IS NULL OR TRIM(TO_VARCHAR({col})) = '')", p) if BLANK in vals else (q, p)


def _store(fields, have):
    """[(sql, params)] or None when the report cannot be limited by stores."""
    m = masters()["store"]
    code = next((c for c in ST_CODE if c in have), None)
    name = None if code else next((c for c in ST_ANY if c in have), None)
    if code or name:
        ok = set(matching("store", fields))
        vals = [m["raw"][i] for i in ok]
        if code:
            return [_in(f"TO_VARCHAR({code})", vals)]
        by = {}
        for i, r in enumerate(m["rows"]):
            by.setdefault(r[m["cols"].index("ST_NM")], set()).add(i)
        return [_own(name, [norm(v) for v in vals] + [n for n, at in by.items() if n != BLANK and at <= ok])]
    if all(c in OWN_STORE and c in have for c in fields):
        return [_own(c, v) for c, v in fields.items()]
    return None


def _product(fields, have):
    m, mj, out = masters()["product"], next((c for c in MJ if c in have), None), []
    for c, v in fields.items():
        if c == "MAJ_CAT":
            parts = [_own(mj, v)] if mj else []
        else:
            parts = [_own(c, v)] if c in OWN_PRODUCT and c in have else []
            if mj:
                parts.append(_in(f"TO_VARCHAR({mj})", [m["raw"][i] for i in matching("product", {c: v})]))
        if not parts:
            return None
        out.append(("(" + " OR ".join(q for q, _p in parts) + ")", [x for _q, p in parts for x in p]))
    return out


def _rule_sql(rule, ex, have):
    """(sql, params) of one rule on this report; "" = it does not limit it; None = closed."""
    out = []
    for kind, fn in (("store", _store), ("product", _product)):
        if rule.get(kind):
            got = fn(rule[kind], have)
            if got is None and rule.get("other") != "show":
                return None
            out += got or []
    for g in rule.get("grid") or []:
        if g["api"] == ex.prefix:
            lv = ex.levels.get(g["level"])
            if not lv or lv[1] not in have:
                return None               # the column was taken out of the report: closed, not opened
            out.append(_own(lv[1], g["values"]))
    return (" AND ".join(q for q, _p in out), [x for _q, p in out for x in p]) if out else ""


def bind(ctx, ex):
    """What this person may see of the report `ex`, for the queries of this request. 403 when it is closed for them."""
    NOW.set(None)
    got = mine(ctx)
    if got is None:
        return
    m = ex.meta_fn(False)
    have = set((m.get("cat") or {}).get("cols") or [])
    sqls = [_rule_sql(r, ex, have) for r in got]
    if "" in sqls:
        return
    sqls = [s for s in sqls if s]
    if not sqls:
        raise HTTPException(403, CLOSED)
    q = "(" + " OR ".join(f"({s[0]})" for s in sqls) + ")"
    p = [x for s in sqls for x in s[1]]
    NOW.set((q, p, hashlib.sha1((q + json.dumps(p)).encode(), usedforsecurity=False).hexdigest()[:16]))


def text(rule) -> str:
    if rule.get("all"):
        return "every row"
    names = {**(rule.get("store") or {}), **(rule.get("product") or {})}
    names.update({f"{g['level']} (one report)": g["values"] for g in rule.get("grid") or []})
    return " · ".join(f"{c}: {', '.join(v[:4])}{f' +{len(v) - 4}' if len(v) > 4 else ''}" for c, v in names.items())


def note(ctx) -> str:
    """The line a limited person reads above the report (only when this report is limited)."""
    return " or ".join(text(r) for r in mine(ctx) or []) if NOW.get() else ""


def only_full(request: Request, ctx: Ctx = Depends(require("mis.view"))):
    """For pages with SQL of their own: closed for a person limited to stores / products (or by a column of this very report), or
    without the MIS menu."""
    if not acc.menu(ctx):
        raise HTTPException(403, "You do not have access to this page.")
    got = mine(ctx)

    def closed(r):
        return (r.get("store") or r.get("product")) and r.get("other") != "show" \
            or any(request.url.path.startswith(g["api"] + "/") for g in r.get("grid") or [])
    if got and all(closed(r) for r in got):
        raise HTTPException(403, "You may see some stores or products only, and this page cannot be limited to them. It is closed for you.")


# ══ the panel ════════════════════════════════════════════════════════════════════════════════
class Grid(BaseModel):
    api: str = Field(max_length=200)
    level: str = Field(max_length=200)
    values: list[str] = Field(min_length=1, max_length=2000)


class Rule(BaseModel):
    store: dict[str, list[str]] = {}
    product: dict[str, list[str]] = {}
    grid: list[Grid] = Field([], max_length=50)
    other: str = Field("block", pattern="^(block|show)$")
    all: bool = False


class RuleIn(BaseModel):
    subject_type: str = Field(pattern="^(USER|ROLE)$")
    subject: str = Field(min_length=1, max_length=40)
    rule: Rule | None = None            # None = no rule any more


router = APIRouter(prefix="/api/v1/mis/lib-access/rows", tags=["mis"])


def _reports():
    """The reports filed in CENTRAL-REPORTS, for a rule on one report's column."""
    L = acc._lib()
    exs, out = L._explorers(), {}
    for x, _o, n, _f, _i, r in acc._library()[1]:
        out.setdefault(x, (exs.get(x) or {}).get("title") or (n if r != x else x.rsplit("/", 1)[-1].upper()))
    return sorted(({"api": a, "title": t} for a, t in out.items()), key=lambda r: r["title"])


@router.get("")
def rows_panel(ctx: Ctx = Depends(acc.panel)):
    ms = masters()
    return {"masters": {k: {"label": MASTERS[k]["label"], "key": MASTERS[k]["key"], "name": MASTERS[k]["name"], "cols": m["cols"], "rows": m["rows"]}
                        for k, m in ms.items()},
            "people": acc._names({s for t, s in rules(refresh=True) if t == "USER"}),
            "reports": _reports(), "rules": [{"subject_type": t, "subject": s, "rule": r} for (t, s), r in sorted(rules(refresh=True).items())]}


def _clean(rule: Rule) -> dict:
    ms, out = masters(), {}
    if rule.all:
        return {"all": True}
    for k in ("store", "product"):
        got = {}
        for c, v in getattr(rule, k).items():
            if c not in ms[k]["cols"]:
                raise HTTPException(422, f"The {MASTERS[k]['label'].lower()} has no column {c}.")
            v = sorted({norm(x) for x in v})
            if not v or len(v) > 2000:
                raise HTTPException(422, f"Pick at least one value of {c}, or take the column out.")
            got[c] = v
        if got:
            out[k] = got
    seen = {}
    for g in rule.grid:
        seen[(g.api, g.level)] = sorted({norm(x) for x in g.values})
    if seen:
        out["grid"] = [{"api": a, "level": lv, "values": v} for (a, lv), v in sorted(seen.items())]
    if not out:
        raise HTTPException(422, "Pick a column and its values first.")
    out["other"] = rule.other
    return out


@router.put("")
def save_rows(body: RuleIn, request: Request, ctx: Ctx = Depends(acc.panel)):
    subj = acc.known_subject(body.subject_type, body.subject)
    new = _clean(body.rule) if body.rule else None
    was = rules(refresh=True).get((body.subject_type, subj))
    if new == was:
        return {"ok": True, "changed": 0}
    audit.action_now(ctx, "mis.library.rows", body.subject_type.lower(), subj, {"was": was, "now": new}, req=request)   # logged first
    L = acc._lib()
    sql = [(f"DELETE FROM {T_ROWS} WHERE SUBJECT_TYPE = %s AND SUBJECT = %s", (body.subject_type, subj))]
    if new:
        sql.append((f"INSERT INTO {T_ROWS} (SUBJECT_TYPE, SUBJECT, ROW_RULE, UPDATED_BY, UPDATED_AT) SELECT %s, %s, %s, %s, {L.NOW_IST}",
                    (body.subject_type, subj, json.dumps(new, sort_keys=True), acc._emp(ctx))))
    L._write([(f"CREATE TABLE IF NOT EXISTS {T_ROWS} (SUBJECT_TYPE VARCHAR, SUBJECT VARCHAR, ROW_RULE VARCHAR, UPDATED_BY VARCHAR,"
               f" UPDATED_AT TIMESTAMP_NTZ)", None), ("BEGIN", None)] + sql + [("COMMIT", None)])
    rules(refresh=True)
    return {"ok": True, "changed": 1}
