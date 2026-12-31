"""CENTRAL-REPORTS access rules (pulse/modules/mis_lib_access.py) and the library with them, on an in-memory SQLite stand-in for
Snowflake - no real database. Run: python -m pytest tests/modules/mis-lib-access"""
import json
import pathlib
import re
import sqlite3
import sys
import time
from types import SimpleNamespace as NS

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
from fastapi import HTTPException   # noqa: E402

from pulse.modules import mis_lib_access as A, mis_preset_library as L, mis_sf_table as S, report_presets as R   # noqa: E402

X, SF = "/api/v1/mis/stmj-explorer", S.X_PREFIX + "/pulse.t"
PRE = {(a, "1", n): {"api": a, "owner": "1", "owner_name": "One", "name": n, "saved_at": "", "report": "R", "page": "/mis/x"}
       for a, n in ((X, "P1"), (X, "P2"), (SF, "P3"), (X, "P4"))}


def who(code, *roles):
    return NS(emp_code=code, display_name="N" + code, user_id=code, roles=["EMPLOYEE", *roles], can=lambda p: True)


OWNER, V, OTHER, PANEL = who("1"), who("V27807", "MERCH"), who("V9"), who("RTNR63")


def world(monkeypatch, rules=None):
    """top (P1) > sub (P2, tab P4) and side (P3, an added table), all of employee 1."""
    dbx = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)

    def sql(q):
        q = q.replace("V2RETAIL.PULSE.", "").replace(L.NOW_IST, "datetime('now')").replace("%s", "?")
        return re.sub(r"TO_VARCHAR\((\w+)\)", r"\1", q)

    def read(q, p):
        try:
            c = dbx.execute(sql(q), p or [])
        except sqlite3.OperationalError as e:
            raise RuntimeError(str(e).replace("no such table", "Object does not exist")) from e
        return [d[0] for d in c.description], c.fetchall()
    monkeypatch.setattr(L, "_read", read)
    monkeypatch.setattr(L, "_connect", lambda compute=False: NS(cursor=lambda: NS(execute=lambda q, p=None: dbx.execute(sql(q), p or [])), close=lambda: None))
    monkeypatch.setattr(L, "_explorers", lambda: {a: {"api": a, "title": "R", "page": "/mis/x", "table": "T"} for a in (X, SF)})
    monkeypatch.setattr(L, "_all_presets", lambda refresh=False: PRE)
    monkeypatch.setattr(A, "_published", lambda: frozenset())
    monkeypatch.setattr(A.audit, "action_now", lambda *a, **k: LOG.append(a))
    monkeypatch.setattr(A, "_names", lambda codes: {c: {} for c in codes})
    A._C.update(val={}, at=time.time(), busy=False)
    A.forget()
    LOG.clear()
    top = L.create_folder(L.FolderIn(name="top"), OWNER)["id"]
    sub = L.create_folder(L.FolderIn(name="sub", parent_id=top), OWNER)["id"]
    side = L.create_folder(L.FolderIn(name="side"), OWNER)["id"]
    for f, a, n in ((top, X, "P1"), (sub, X, "P2"), (side, SF, "P3")):
        L.add_items(f, L.ItemsIn(items=[{"api": a, "owner": "1", "name": n}]), OWNER)
    it = {i["name"]: i["id"] for i in L.tree(OWNER)["items"]}
    L.set_tabs(it["P2"], L.TabsIn(tabs=[L.TabIn(api=X, owner="1", name="P4")]), OWNER)
    return NS(top=top, sub=sub, side=side, **it)


LOG = []


def rule(subject, place, rights, kind="USER"):
    pt, pid = place if isinstance(place, tuple) else ("FOLDER", place)
    cur = dict(A._C["val"])
    cur.setdefault((kind, subject), {})
    cur[(kind, subject)] = {**cur[(kind, subject)], (pt, pid): rights}
    A._C.update(val=cur, at=time.time())


def denied(fn, code=403):
    try:
        fn()
    except HTTPException as e:
        assert e.status_code == code, e.detail
        return
    raise AssertionError("it was allowed")


def names(ctx, what="items"):
    return sorted(x["name"] for x in L.tree(ctx)[what])


def test_without_a_rule_everything_is_as_before(monkeypatch):
    w = world(monkeypatch)
    t = L.tree(V)
    assert names(V) == ["P1", "P2", "P3"] and all(not f["can"] for f in t["folders"]) and all(not i["deny"] for i in t["items"])
    assert t["can_top"] and [i["can"] for i in t["items"]] == [["preset.publish"]] * 3
    for f in (lambda: L.edit_folder(w.top, L.FolderEdit(name="x"), V), lambda: L.delete_folder(w.top, V), lambda: L.remove_item(w.P1, V),
              lambda: L.create_folder(L.FolderIn(name="n", parent_id=w.top), V), lambda: L.set_tabs(w.P2, L.TabsIn(), V)):
        denied(f)
    assert set(next(f for f in L.tree(OWNER)["folders"] if f["name"] == "top")["can"]) == set(A.FOLDER_RIGHTS)
    assert A.denied(V, X) == [] and A.hidden(V) == set()


def test_hidden_folder_hides_what_is_in_it_and_its_rows(monkeypatch):
    w = world(monkeypatch)
    rule("V27807", w.top, {"view": False})
    rule("V27807", w.side, {"view": False})
    assert names(V) == [] and names(V, "folders") == [] and names(OTHER) == ["P1", "P2", "P3"]
    denied(lambda: A.need_open(V, SF))          # an added table has no other way in
    A.need_open(V, X)                           # a report of the MIS menu still opens there
    A.need_open(OTHER, SF)
    assert (X, "1", "P1") in A.hidden(V, X) and (X, "1", "P4") in A.hidden(V)   # a tab too
    assert not [p for p in L.presets(ctx=V)["presets"]] and len(L.presets(ctx=OTHER)["presets"]) == 4
    denied(lambda: L.get_tabs(w.P2, V))


def test_a_closer_rule_wins_and_shows_the_way_to_it(monkeypatch):
    w = world(monkeypatch)
    rule("V27807", A.ALL, {"view": False})
    rule("V27807", ("PRESET", w.P2), {"view": True})
    t = L.tree(V)
    assert names(V) == ["P2"] and {f["name"]: f["thru"] for f in t["folders"]} == {"top": True, "sub": True}


def test_employee_beats_role_and_one_allow_of_the_roles_is_enough(monkeypatch):
    w = world(monkeypatch)
    rule("EMPLOYEE", A.ALL, {"view": False}, "ROLE")
    assert names(V) == names(OTHER) == [] and names(OWNER) == ["P1", "P2", "P3"]   # a role rule leaves the owner alone
    rule("MERCH", A.ALL, {"view": True}, "ROLE")
    assert names(V) == ["P1", "P2", "P3"] and names(OTHER) == []
    rule("V27807", w.side, {"view": False})
    assert names(V) == ["P1", "P2"]
    rule("1", w.side, {"folder.delete": False, "view": True})
    denied(lambda: L.delete_folder(w.side, OWNER))                                 # a rule on the owner's code counts


def test_given_rights_work_and_the_folder_keeps_its_owner(monkeypatch):
    w = world(monkeypatch)
    rule("V27807", w.top, {"folder.create": True, "folder.rename": True, "preset.add": True, "preset.remove": True, "preset.tabs": True})
    n = L.create_folder(L.FolderIn(name="new", parent_id=w.sub), V)["id"]
    assert next(f for f in L._folders() if f["id"] == n)["owner"] == "1"
    L.edit_folder(n, L.FolderEdit(name="newer"), V)
    L.add_items(n, L.ItemsIn(items=[{"api": X, "owner": "1", "name": "P4"}]), V)
    L.remove_item(w.P1, V)
    L.set_tabs(w.P2, L.TabsIn(), V)
    denied(lambda: L.delete_folder(n, V))
    denied(lambda: L.move_item(w.P2, L.FolderEdit(parent_id=n), V))
    denied(lambda: L.edit_folder(n, L.FolderEdit(move=True, parent_id=w.top), V))
    denied(lambda: L.add_items(w.side, L.ItemsIn(), V))


def test_a_folder_with_something_closed_inside_is_not_deleted(monkeypatch):
    w = world(monkeypatch)
    A.save_rules(A.RulesIn(subject_type="USER", subject="V27807", places=[A.Place(type="ALL", rights={"act.export": True})]), None, PANEL)   # makes the table
    rule("V27807", w.top, {"folder.delete": True})
    rule("V27807", ("PRESET", w.P2), {"view": False})
    denied(lambda: L.delete_folder(w.top, V))
    rule("V27807", ("PRESET", w.P2), {})
    assert L.delete_folder(w.top, V)["deleted"] == 2


def test_report_rights_are_refused_only_when_no_place_allows_them(monkeypatch):
    w = world(monkeypatch)
    rule("V27807", w.top, {"act.export": False})
    assert A.denied(V, X) == ["act.export"]                                        # P1, P2 and its tab: all under top
    denied(lambda: A.need_report(V, X, "act.export"))
    A.need_report(V, X, "save.own")
    assert next(i for i in L.tree(V)["items"] if i["name"] == "P1")["deny"] == ["act.export"] and A.denied(V, SF) == []
    rule("V27807", w.sub, {"act.export": True})
    assert A.denied(V, X) == []


def test_publish_and_published_presets(monkeypatch):
    w = world(monkeypatch)
    rule("V27807", w.top, {"preset.publish": False})
    denied(lambda: A.need_publish(V, (X, "1", "P1")))
    A.need_publish(V, (SF, "1", "P3"))
    A.need_publish(OTHER, (X, "1", "P1"))
    rule("V27807", w.side, {"view": False})
    monkeypatch.setattr(A, "_published", lambda: frozenset({(SF, "1", "P3")}))
    A.need_open(V, SF)                                                             # the Report library has its own audience
    assert "P3" not in names(V)


def test_only_the_panel_user_sets_rules_and_cannot_be_locked_out(monkeypatch):
    w = world(monkeypatch)
    denied(lambda: A.panel(V))
    denied(lambda: A.panel(who("V60755", "PORTAL_ADMIN")))
    assert A.panel(PANEL) is PANEL
    rule("RTNR63", A.ALL, {"view": False})
    rule("EMPLOYEE", A.ALL, {"view": False}, "ROLE")
    assert len(names(PANEL)) == 3
    body = A.RulesIn(subject_type="USER", subject="rtnr63", places=[A.Place(type="ALL", rights={"view": False})])
    denied(lambda: A.save_rules(body, None, PANEL), 422)


def test_saved_rules_are_logged_kept_and_cleared_with_the_folder(monkeypatch):
    w = world(monkeypatch)

    def put(places):
        return A.save_rules(A.RulesIn(subject_type="USER", subject="v27807", places=places), None, PANEL)["changed"]
    P = A.Place
    assert put([P(type="FOLDER", id=w.side, rights={"view": False}), P(type="ALL", rights={"act.export": False})]) == 2
    assert A.rules() == {("USER", "V27807"): {("FOLDER", w.side): {"view": False}, A.ALL: {"act.export": False}}}
    assert LOG[0][1] == "mis.library.access" and LOG[0][3] == "V27807" and len(LOG[0][4]["changes"]) == 2
    assert put([P(type="ALL", rights={"act.export": False})]) == 0 and len(LOG) == 1
    assert put([P(type="ALL")]) == 1 and names(V) == ["P1", "P2"]
    denied(lambda: put([P(type="ALL", rights={"nonsense": True})]), 422)
    denied(lambda: put([P(type="FOLDER", id="gone", rights={"view": True})]), 409)
    L.delete_folder(w.side, OWNER)
    assert A.rules(refresh=True) == {}


def test_rules_that_cannot_be_read_open_nothing(monkeypatch):
    world(monkeypatch)

    def broken(q, p):
        raise RuntimeError("connection lost")
    rule("V27807", A.ALL, {"view": False})
    monkeypatch.setattr(L, "_read", broken)
    A._C["at"] = 0                                     # known, but old: still in force
    assert A.rules()[("USER", "V27807")]
    A._C.update(val=None, at=0)
    denied(A.rules, 503)


def test_every_right_is_enforced_somewhere():
    ui = (pathlib.Path(__file__).resolve().parents[3] / "pulse/mis_ui/pages/stmj-explorer.js").read_text(encoding="utf-8")
    lib = pathlib.Path(L.__file__).read_text(encoding="utf-8")
    for k in A.REPORT_RIGHTS:
        assert f'"{k}"' in ui, k
    for k in A.FOLDER_RIGHTS + [x for x in A.ITEM_RIGHTS if x != "preset.publish"]:
        assert f'"{k}"' in lib, k
    assert json.dumps(sorted(A.RIGHTS)) and R.publish


def test_given_one_folder_means_only_that_folder(monkeypatch):
    """30-Dec-2026: V27807 was given one folder and still saw everything."""
    w = world(monkeypatch)
    full = {k: True for k in A.RIGHTS}
    A._C.update(val={("USER", "V27807"): {("FOLDER", w.sub): full}}, at=time.time())
    t = L.tree(V)
    assert {f["name"] for f in t["folders"]} == {"top", "sub"} and [i["name"] for i in t["items"]] == ["P2"]
    assert next(f for f in t["folders"] if f["name"] == "top")["thru"]          # only the way to it
    assert not A.menu(V) and A.menu(OTHER) and A.menu(PANEL)
    A.need_open(V, X)
    try:
        A.need_open(V, SF)
        raise AssertionError("the report of another folder must be closed")
    except HTTPException as e:
        assert e.status_code == 403
    assert L.add_items(w.sub, L.ItemsIn(items=[{"api": SF, "owner": "1", "name": "P3"}]), V)["added"] == 0   # nor opened by filing it
    mine = L.create_folder(L.FolderIn(name="own"), V)["id"]
    assert mine in {f["id"] for f in L.tree(V)["folders"]}                       # a folder they make is theirs to see


def test_given_folder_with_all_open_keeps_the_rest(monkeypatch):
    w = world(monkeypatch)
    A._C.update(val={("USER", "V27807"): {A.ALL: {"view": True}, ("FOLDER", w.sub): {"view": True}}}, at=time.time())
    assert len(L.tree(V)["folders"]) == 3 and A.menu(V)


# ── more owners of one report (31-Dec-2026, "Update the preset itself") ──
def views_db(monkeypatch, saved_at="t1", **extra):
    """Employee 1's saved presets of the report X, behind a cursor that counts rows."""
    dbx = sqlite3.connect(":memory:", isolation_level=None)
    dbx.create_function("PARSE_JSON", 1, lambda s: s)
    dbx.execute("CREATE TABLE T (EMP_CODE, VIEWS, UPDATED_AT)")
    dbx.execute("INSERT INTO T VALUES ('1', ?, 'u1')", (json.dumps({"default": "P1", "owner_name": "One", "views": [
        {"name": n, "state": {"hid": {}}, "saved_at": saved_at, **extra} for n in ("P1", "P2", "P4")]}),))

    class Cur:
        def execute(self, q, p=None):
            q = re.sub(r"TO_VARCHAR\((\w+)\)", r"\1", q.replace("V2RETAIL.PULSE.", "").replace(L.NOW_IST, "'u2'").replace("%s", "?"))
            self.c = dbx.execute(q, p or ())
            self.rowcount = self.c.rowcount

        def fetchone(self):
            return self.c.fetchone()
    monkeypatch.setattr(L, "_connect", lambda compute=False: NS(cursor=Cur, close=lambda: None))
    monkeypatch.setattr(L.audit, "action_now", lambda *a, **k: LOG.append(a))
    return lambda: json.loads(dbx.execute("SELECT VIEWS FROM T").fetchone()[0])


def put(ctx, name="P1", was="t1", owner="1", state=None):
    return L.update_preset(L.PresetStateIn(api=X, owner=owner, name=name, state=state or {"hid": {"_d_ST_NM": 1}}, was=was), None, ctx)


def test_several_people_may_own_one_report(monkeypatch):
    w = world(monkeypatch)
    now = views_db(monkeypatch)
    assert A.editable(V, X) == set() and A.editable(OTHER, X) == set()
    denied(lambda: put(V))                                                          # as before: nobody but its owner
    rule("V27807", w.sub, {"preset.update": True, "view": True})
    rule("V9", ("PRESET", w.P2), {"preset.update": True})
    assert A.editable(V, X) == A.editable(OTHER, X) == {("1", "P2"), ("1", "P4")}   # the preset and its tab, for both
    denied(lambda: put(V))                                                          # P1 is in another folder
    r = put(V, "P2")
    v = {x["name"]: x for x in now()["views"]}
    assert v["P2"]["state"] == {"hid": {"_d_ST_NM": 1}} and v["P2"]["by"] == "V27807" and v["P2"]["saved_at"] == r["saved_at"]
    assert v["P1"] == {"name": "P1", "state": {"hid": {}}, "saved_at": "t1"} and now()["default"] == "P1"   # the rest is untouched
    assert LOG[-1][1] == "mis.preset.update"
    denied(lambda: put(OTHER, "P2"), 409)                                           # V9 still has the version from before
    assert put(OTHER, "P2", was=r["saved_at"])["ok"]
    rule("V9", ("PRESET", w.P2), {"preset.update": True, "save.own": False})
    rule("V9", A.ALL, {"save.own": False})
    denied(lambda: put(OTHER, "P4"))


def test_updating_by_role_and_never_a_preset_of_a_third_person(monkeypatch):
    w = world(monkeypatch)
    views_db(monkeypatch)
    rule("MERCH", w.top, {"preset.update": True}, "ROLE")
    assert ("1", "P1") in A.editable(V, X) and A.editable(OTHER, X) == set()
    monkeypatch.setitem(PRE, (X, "77", "Z"), dict(PRE[(X, "1", "P1")], owner="77", name="Z"))
    L.add_items(w.top, L.ItemsIn(items=[{"api": X, "owner": "77", "name": "Z"}]), OWNER)
    assert ("77", "Z") not in A.editable(V, X)                                      # filing it does not open it for changes
    assert A.why({}, "1", [], "preset.update", [A.ALL], owner=True)[0] is False


def test_an_old_page_of_the_owner_does_not_undo_another_owner(monkeypatch):
    from pulse.modules import mis_explorer_engine as E, mis_stmj_explorer   # noqa: F401
    ex = next(e for e in E.REGISTRY if e.prefix == X)
    save = next(r.endpoint for r in ex.router.routes if r.path.endswith("/my-views") and "PUT" in r.methods)
    world(monkeypatch)
    old = [{"name": "P1", "state": {"new": 1}, "saved_at": "t2", "by": "V27807", "by_name": "V"}, {"name": "P2", "state": {}, "saved_at": "t1"}]
    wrote = []
    monkeypatch.setattr(ex, "read", lambda q, p=None: ([], [[json.dumps({"views": old})]] if "= %s" in q else []))
    monkeypatch.setattr(ex, "connect", lambda compute=False: NS(cursor=lambda: NS(execute=lambda q, p=None: wrote.append(p)), close=lambda: None))

    def go(*views):
        return save(E.ViewsReq(views=list(views)), OWNER)["views"]
    p2 = {"name": "P2", "state": {"x": 1}, "saved_at": "t9", "was": "t0"}
    denied(lambda: go({"name": "P1", "state": {}, "saved_at": "t1"}, p2), 409)                      # opened before, saves P2
    denied(lambda: go({"name": "P1", "state": {}, "saved_at": "t9", "was": "t1"}), 409)             # opened before, saves P1
    denied(lambda: go({"name": "PX", "was_name": "P1", "state": {}, "saved_at": "t1"}), 409)        # renames it
    assert not wrote
    a, b = go({"name": "P1", "state": {"new": 1}, "saved_at": "t2"}, p2)
    assert a["by"] == "V27807" and b == {"name": "P2", "state": {"x": 1}, "saved_at": "t9"}         # no guard on what only they changed
    assert "by" not in go({"name": "P1", "state": {"z": 1}, "saved_at": "t9", "was": "t2"})[0]
