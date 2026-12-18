"""share_auto: naming, folder paths, duplicate rules and the filing flow (fake cursor: no Postgres, no Snowflake)."""
import re

import pytest

from pulse.modules import share_auto as sa

ROW = {"sheet_id": "883b02aa11", "dept": "PROJECT", "file_name": "01 PRIORITY STORE ALLOCATION & BALANCE-2026-09-14.xlsx",
       "sheet_name": "DH24", "rel_file": "03-GAP-REPORTS\\18-NT MBQ\\SEP-26\\RAW\\01 PRIORITY STORE ALLOCATION & BALANCE-2026-09-14.xlsx",
       "view_name": "V2RETAIL.PULSE.V_SHA_PRM_01_PRIORITY__DH24_883B02", "data_rows": 493}


@pytest.mark.unit
def test_title_matches_the_12_nov_reports_form():
    assert sa.title("PROJECT TRACKER.xlsx", "Sheet1") == "PROJECT TRACKER - Sheet1"


@pytest.mark.unit
def test_master_code_is_valid_and_unique_per_sheet_id():
    a = sa.master_code("PROJECT", ROW["file_name"], "DH24", "883b02aa")
    b = sa.master_code("PROJECT", ROW["file_name"], "DH24", "c2c4fbaa")
    assert a != b
    for c in (a, b, sa.master_code("PROJECT PLANNING", "x" * 200 + ".xlsx", "Sheet 1" * 10, "abcdef12")):
        assert re.fullmatch(r"^[a-z0-9][a-z0-9_.-]{1,60}$", c), c
    assert a.startswith("prja-") and sa.master_code("PROJECT PLANNING", "a.xlsx", "b", "123456").startswith("plna-")


@pytest.mark.unit
def test_folder_path_drops_file_name_and_adds_planning_root():
    assert sa.folder_path("PROJECT", ROW["rel_file"]) == ["03-GAP-REPORTS", "18-NT MBQ", "SEP-26", "RAW"]
    assert sa.folder_path("PROJECT PLANNING", "03-GAP-REPORTS\\DEC-26\\gap.xlsx") == ["06-PLANNING", "03-GAP-REPORTS", "DEC-26"]
    assert sa.folder_path("PROJECT", "root file.xlsx") == [sa.NO_FOLDER]


@pytest.mark.unit
def test_pending_skips_views_that_already_have_a_master_and_unknown_depts():
    rows = [ROW, dict(ROW, view_name="V2RETAIL.PULSE.V_SHA_B"), dict(ROW, view_name=None),
            dict(ROW, dept="BD", view_name="V2RETAIL.PULSE.V_C")]
    assert sa.pending(rows, {"V2RETAIL.PULSE.V_SHA_B"}, True) == [ROW]
    assert sa.pending(rows, set(), False) == []   # no Project tree: file nothing


@pytest.mark.unit
def test_columns_for_maps_types_like_masters_profile():
    cols = sa.columns_for([{"column_name": "ROW_NO", "data_type": "NUMBER"}, {"column_name": "ST_NAME", "data_type": "TEXT"}])
    assert [(c["name"], c["type"], c["searchable"]) for c in cols] == [("ROW_NO", "number", False), ("ST_NAME", "text", True)]


class FakeCursor:
    """Answers the few queries add_one makes; records inserts."""

    def __init__(self, folders, titles=(), code_taken=False):
        self.folders = dict(folders)          # (parent_id, lower name) -> folder row
        self.titles = {t.lower() for t in titles}
        self.code_taken = code_taken
        self.inserted, self._next = [], None

    def execute(self, sql, params=()):
        s = " ".join(sql.split())
        if s.startswith("select * from nav.folder"):
            self.trees = getattr(self, "trees", []) + [params[1]]
            if "parent_id is null" in s:   # the wrapper top folder (Loss & Prevention)
                self._next = self.folders.get((None, params[2].lower()))
            else:
                self._next = self.folders.get((params[2], params[3].lower()))
        elif s.startswith("select 1 from nav.item"):
            self._next = {"x": 1} if params[1].lower() in self.titles else None
        elif s.startswith("insert into mst.master"):
            self.inserted.append(("master", params))
            self._next = None if self.code_taken else {"id": "m1"}
        elif s.startswith("select coalesce(max(sort_order)"):
            self._next = {"n": 20}
        elif s.startswith("insert into nav.item"):
            self.inserted.append(("item", params))
        else:
            raise AssertionError("unexpected SQL: " + s[:80])

    def fetchone(self):
        return self._next


def _folders(names):
    out, parent = {}, None
    for i, n in enumerate(names):
        f = {"id": "f%d" % i, "path": "/f%d/" % i}
        out[(parent, n.lower())] = f
        parent = f["id"]
    return out


@pytest.mark.unit
def test_add_one_files_master_in_the_share_folder():
    cur = FakeCursor(_folders(sa.folder_path("PROJECT", ROW["rel_file"])))
    assert sa.add_one(cur, ROW, [{"name": "ROW_NO"}]) == "added"
    assert [k for k, _ in cur.inserted] == ["master", "item"]
    master = cur.inserted[0][1]
    assert master[1] == "01 PRIORITY STORE ALLOCATION & BALANCE-2026-09-14 - DH24" and master[3] == "IT_ADMIN" and master[4] == ROW["view_name"]
    assert cur.inserted[1][1][1] == "f3"   # the RAW folder (last in the path)


@pytest.mark.unit
def test_add_one_never_duplicates_a_title_already_in_the_folder():
    name = sa.title(ROW["file_name"], ROW["sheet_name"])
    cur = FakeCursor(_folders(sa.folder_path("PROJECT", ROW["rel_file"])), titles=[name.upper()])
    assert sa.add_one(cur, ROW, []) == "in_folder"
    assert cur.inserted == []


@pytest.mark.unit
def test_add_one_does_not_file_when_the_code_already_exists():
    cur = FakeCursor(_folders(sa.folder_path("PROJECT", ROW["rel_file"])), code_taken=True)
    assert sa.add_one(cur, ROW, []) == "in_folder"
    assert [k for k, _ in cur.inserted] == ["master"]   # insert ... on conflict do nothing: no folder item


def _tick_with(monkeypatch, rows, cols_for_view, results):
    monkeypatch.setattr(sa, "_registry", lambda: rows)
    monkeypatch.setattr(sa, "_have", lambda views: (set(), True))
    meta = {tuple(v.split(".")[1:]): c for v, c in cols_for_view.items()}
    monkeypatch.setattr(sa.masters, "_bulk_meta", lambda ms, ex=None: (meta, {}))
    seen = []

    class Tx:
        def __enter__(self):
            return None

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(sa.db, "tx", lambda *a, **k: Tx())
    monkeypatch.setattr(sa, "add_one", lambda cur, r, cols: (seen.append(r["view_name"]), results(r))[1])
    return sa.tick(), seen


@pytest.mark.unit
def test_tick_cap_counts_added_only(monkeypatch):
    monkeypatch.setattr(sa, "MAX_PER_RUN", 2)
    rows = [dict(ROW, view_name="V2RETAIL.PULSE.V_%d" % i) for i in range(6)]
    cols = {r["view_name"]: [{"column_name": "ROW_NO", "data_type": "NUMBER"}] for r in rows}
    in_folder = {"V2RETAIL.PULSE.V_0", "V2RETAIL.PULSE.V_1", "V2RETAIL.PULSE.V_2"}
    out, seen = _tick_with(monkeypatch, rows, cols, lambda r: "in_folder" if r["view_name"] in in_folder else "added")
    assert out["in_folder"] == 3 and out["added"] == 2 and out["left"] == 1   # 3 skips did not use up the cap


@pytest.mark.unit
def test_tick_never_files_a_view_without_columns(monkeypatch):
    rows = [ROW, dict(ROW, view_name="V2RETAIL.PULSE.V_OK")]
    out, seen = _tick_with(monkeypatch, rows, {"V2RETAIL.PULSE.V_OK": [{"column_name": "A", "data_type": "TEXT"}]},
                           lambda r: "added")
    assert seen == ["V2RETAIL.PULSE.V_OK"] and out["failed"] == 1 and out["added"] == 1


@pytest.mark.unit
def test_tick_adds_nothing_when_column_lookup_fails(monkeypatch):
    monkeypatch.setattr(sa, "_registry", lambda: [ROW])
    monkeypatch.setattr(sa, "_have", lambda views: (set(), True))
    monkeypatch.setattr(sa.masters, "_bulk_meta", lambda ms, ex=None: (None, None))
    out = sa.tick()
    assert out["added"] == 0 and out["failed"] == 1 and out["error"] == "column lookup failed"


LP = {"sheet_id": "a1b2c3d4e5", "dept": "LOSS PREVENTION", "file_name": "SCRAP SALE RATE MASTER.xlsx", "sheet_name": "Sheet1",
      "rel_file": "MASTER\\SCRAP SALE RATE MASTER.xlsx", "view_name": "V2RETAIL.PULSE.V_SHA_LPM_SCRAP_SALE_RATE_MASTER__SHEET1_A1B2C3",
      "data_rows": 40}
# A department filed into another tree, inside a top folder (the support stays; Loss Prevention itself was taken out)
OT = {**LP, "dept": "OTHER TREE"}


@pytest.fixture
def other_tree(monkeypatch):
    monkeypatch.setitem(sa.ROOTS, "OTHER TREE", [])
    monkeypatch.setitem(sa.CODE_PREFIX, "OTHER TREE", "ota")
    monkeypatch.setitem(sa.TREES, "OTHER TREE", "dept:AUDIT")
    monkeypatch.setitem(sa.OWNERS, "OTHER TREE", "AUDIT")
    monkeypatch.setitem(sa.WRAPPER, "OTHER TREE", "Loss & Prevention")
    monkeypatch.setitem(sa.NOTES, "OTHER TREE", "From the other share.")


@pytest.mark.unit
def test_loss_prevention_is_never_auto_filed():
    # 18-Dec-2026: its raw share cells hold DVR passwords and Aadhaar/PAN numbers; its reports come from cleaned V_LP_* views
    assert "LOSS PREVENTION" not in sa.ROOTS
    assert sa.pending([ROW, LP], set(), True) == [ROW]
    assert sa.pending([LP], set(), {"dept:AUDIT", "custom:project"}) == []


@pytest.mark.unit
def test_other_tree_files_inside_its_top_folder(other_tree):
    assert sa.folder_path("OTHER TREE", OT["rel_file"]) == ["MASTER"]
    assert sa.master_code("OTHER TREE", OT["file_name"], "Sheet1", OT["sheet_id"]).startswith("ota-")
    # the top folder is found, MASTER inside it is found, nothing new is made
    cur = FakeCursor(_folders(["Loss & Prevention", "MASTER"]))
    assert sa.add_one(cur, OT, [{"name": "ROW_NO"}]) == "added"
    assert set(cur.trees) == {"dept:AUDIT"}
    master, item = cur.inserted[0][1], cur.inserted[1][1]
    assert master[1] == "SCRAP SALE RATE MASTER - Sheet1" and master[3] == "AUDIT" and "other share" in master[6]
    assert item[1] == "f1"


@pytest.mark.unit
def test_other_tree_without_its_top_folder_uses_the_top_level_folder(other_tree):
    cur = FakeCursor({(None, "master"): {"id": "top-master", "path": "/top-master/"}})
    assert sa.add_one(cur, OT, [{"name": "ROW_NO"}]) == "added"
    assert cur.inserted[1][1][1] == "top-master"


@pytest.mark.unit
def test_pending_needs_each_departments_own_tree(other_tree):
    rows = [ROW, OT]
    assert sa.pending(rows, set(), {"dept:AUDIT"}) == [OT]
    assert sa.pending(rows, set(), {"custom:project"}) == [ROW]
    assert sa.pending(rows, set(), {"custom:project", "dept:AUDIT"}) == rows
