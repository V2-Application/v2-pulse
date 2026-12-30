"""Tabs / sub tabs of a CENTRAL-REPORTS preset (pulse/modules/mis_preset_library.py) on an in-memory SQLite stand-in for
Snowflake - no real database is read or written. Run: python tests/modules/mis-preset-tabs/check_preset_tabs.py"""
import pathlib
import re
import sqlite3
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
from fastapi import HTTPException   # noqa: E402

from pulse.modules import mis_preset_library as L, report_presets as R   # noqa: E402

DB = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
A = "/api/v1/mis/stmj-explorer"
PRE = {(A, o, n): {"api": A, "owner": o, "owner_name": "User " + o, "name": n, "saved_at": "2026-12-28", "report": "ST-MJ",
                   "page": "/mis/stmj-explorer"} for o, n in (("1", "MAIN"), ("1", "TRF"), ("2", "PUR"), ("2", "DIV"), ("2", "SSN"))}


def _sql(q):
    q = q.replace("V2RETAIL.PULSE.", "").replace(L.NOW_IST, "datetime('now')").replace("%s", "?")
    return re.sub(r"TO_VARCHAR\((\w+)\)", r"\1", q)


def _read(q, params):
    try:
        c = DB.execute(_sql(q), params or [])
    except sqlite3.OperationalError as e:
        raise RuntimeError(str(e).replace("no such table", "Object does not exist")) from e
    return [d[0] for d in c.description], c.fetchall()


L._read = _read
L._connect = lambda compute=False: NS(cursor=lambda: NS(execute=lambda q, p=None: DB.execute(_sql(q), p or [])), close=lambda: None)
L._explorers = lambda: {A: {"api": A, "title": "ST-MJ", "page": "/mis/stmj-explorer", "table": "X"}}
L._all_presets = lambda refresh=False: PRE
R.usage = lambda *a: []
R.unlink = lambda *a: []
R.relink = lambda *a: 0
ME, OTHER = NS(emp_code="1", display_name="Me"), NS(emp_code="2", display_name="Other")


def tab(o, n, label="", sub=False):
    return L.TabIn(label=label, api=A, owner=o, name=n, sub=sub)


def item(ctx):
    return L.tree(ctx)["items"][0]


def labels(ctx):
    return [(t["label"], t["sub"]) for t in item(ctx).get("tabs", [])]


def refused(code, fn):
    try:
        fn()
    except HTTPException as e:
        assert e.status_code == code, e.status_code
        return
    raise AssertionError("not refused")


def main():
    fid = L.create_folder(L.FolderIn(name="F"), ME)["id"]
    L.add_items(fid, L.ItemsIn(items=[{"api": A, "owner": "1", "name": "MAIN"}]), ME)
    iid = item(ME)["id"]
    assert "tabs" not in item(ME) and len(L.get_tabs(iid, ME)["tabs"]) == 1
    body = L.TabsIn(first_label="PR-PO", tabs=[tab("1", "TRF", "TRF IN", True), tab("2", "PUR", "PURCHASE"), tab("2", "DIV", "", True), tab("2", "SSN", "SEASON", True), tab("1", "MAIN")])
    refused(403, lambda: L.set_tabs(iid, body, OTHER))
    refused(422, lambda: L.set_tabs(iid, L.TabsIn(tabs=[tab("2", "NOPE")]), ME))
    assert L.set_tabs(iid, body, ME)["tabs"] == 5      # the preset itself is not added twice
    want = [("PR-PO", False), ("TRF IN", True), ("PURCHASE", False), ("DIV", True), ("SEASON", True)]
    assert labels(ME) == want and labels(OTHER) == want
    assert L.get_tabs(iid, OTHER)["can_edit"] is False
    # a preset its owner deleted: the folder's owner sees it, viewers do not, and its sub tabs do not slip under PR-PO
    gone = PRE.pop((A, "2", "PUR"))
    assert labels(OTHER) == [("PR-PO", False), ("TRF IN", True), ("DIV", False), ("SEASON", True)] and labels(ME) == want
    L.set_tabs(iid, body, ME)                          # still editable with the lost one in it
    PRE[(A, "2", "PUR")] = gone
    # the explorer's rename / delete follow into tabs
    u = L.usage(A, "SSN", OTHER)["filed"]
    assert len(u) == 1 and u[0]["path"].endswith("MAIN (tab SEASON)") and not u[0]["mine"]
    PRE[(A, "1", "TRF2")] = dict(PRE.pop((A, "1", "TRF")), name="TRF2")
    assert L.relink(L.LinkIn(api=A, name="TRF", new_name="TRF2"), ME)["relinked"] == 1
    assert labels(OTHER) == want
    assert L.unlink(L.LinkIn(api=A, name="TRF2"), ME)["removed"] == 1 and len(labels(ME)) == 4
    # no limit on the number of tabs (saved 100 to a statement): all kept, in order
    many = [(A, "2", f"M{n:03}") for n in range(250)]
    PRE.update({k: dict(PRE[(A, "2", "PUR")], name=k[2]) for k in many})
    assert L.set_tabs(iid, L.TabsIn(tabs=[tab("2", k[2], "", n % 5 > 0) for n, k in enumerate(many)]), ME)["tabs"] == 251
    assert labels(OTHER)[1:] == [(k[2], n % 5 > 0) for n, k in enumerate(many)]
    # a failed read must not look like "no tabs" in the editor
    keep = L._read
    L._read = lambda q, p: (_ for _ in ()).throw(RuntimeError("network")) if L.T_TAB in q else keep(q, p)
    refused(503, lambda: L.get_tabs(iid, ME))
    L._read = keep
    L.delete_folder(fid, ME)
    assert DB.execute("select count(*) from MIS_PRESET_LIB_TAB").fetchone()[0] == 0
    print("preset tabs: all checks passed")


if __name__ == "__main__":
    main()
