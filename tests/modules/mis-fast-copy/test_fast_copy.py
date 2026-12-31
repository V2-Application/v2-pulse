"""Fast copy of a Snowflake table (pulse/modules/mis_fast_copy.py): which queries may use it - no database.
Run: python -m pytest tests/modules/mis-fast-copy"""
import json
import pathlib
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

import pytest   # noqa: E402

from pulse.modules import mis_fast_copy as fc   # noqa: E402
from pulse.modules import mis_fast_copy_store as store   # noqa: E402
from pulse.modules import mis_sf_meta as meta   # noqa: E402

SPEC = {"src": '(SELECT * FROM "V2RETAIL"."R"."T")', "full": '(SELECT t.*, 1 AS Y_SQFT FROM (SELECT * FROM "V2RETAIL"."R"."T") t)', "base": '"V2RETAIL"."R"."T"',
        "cols": {"ST_CD"}, "area": None}
INFO = {"trimmed": ["ST_CD"], "stamps": ["LOAD_TS"], "area": True, "sig": {"R.T": "v1"}, "build_id": "v1", "file": "x.duckdb", "tz": "UTC"}


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    """What would be written about each copy; no Postgres."""
    said = []
    monkeypatch.setattr(store, "_load", lambda: store.Config())
    monkeypatch.setattr(store, "mark", lambda n, **f: said.append((n, f)))
    monkeypatch.setattr(store, "heartbeat", lambda *a: None)
    monkeypatch.setattr(store, "requests", lambda: set())
    monkeypatch.setattr(store, "deletes", lambda: set())
    monkeypatch.setattr(store, "requested", lambda n: None)
    monkeypatch.setattr(store, "unstick", lambda: None)
    monkeypatch.setattr(meta, "_pg", lambda *a: (_ for _ in ()).throw(meta.Unshared("no Postgres")))
    return said


def tr(sql, params=(), info=INFO):
    return fc.translate(sql, list(params), SPEC, info)


def test_a_plain_query_is_translated():
    q = tr(f'SELECT SUM(A)::FLOAT FROM {SPEC["src"]} WHERE TRIM(TO_VARCHAR("ST_CD")) IN (%s) AND TRIM(TO_VARCHAR("DIV")) IN (%s)', ["A", "B"])
    assert q == 'SELECT SUM(A)::DOUBLE FROM fast_t WHERE "ST_CD" IN (?) AND TRIM(TO_VARCHAR("DIV")) IN (?)'
    assert tr(f"SELECT SUM(Y_SQFT) FROM {SPEC['full']}") == "SELECT SUM(Y_SQFT) FROM fast_t"


@pytest.mark.parametrize("sql,params", [
    ("SELECT 1 FROM V2RETAIL.PULSE.CFG", ()),                                             # another table
    (f"SELECT 1 FROM {SPEC['src']} t JOIN V2RETAIL.R.OTHER o ON o.A = t.A", ()),          # joined to another table
    (f"SELECT LISTAGG(A) FROM {SPEC['src']}", ()),                                        # a function not checked
    (f"SELECT TO_VARCHAR(D, 'YYYYMM') FROM {SPEC['src']}", ()),                           # a date format
    (f'SELECT TO_VARCHAR("LOAD_TS") FROM {SPEC["src"]}', ()),                             # a time as text
    (f"SELECT A FROM {SPEC['src']} WHERE A ILIKE %s", ("a\\b",)),                         # LIKE escapes differ
    (f"SELECT A FROM {SPEC['src']} WHERE A = %s", ()),                                    # parameters do not fit
])
def test_anything_uncertain_goes_to_snowflake(sql, params):
    assert tr(sql, params) is None


def test_a_table_without_an_area_table_uses_its_copy():
    # its "full" source is the plain one: 25-Dec-2026, every such table went to Snowflake
    spec, sql = dict(SPEC, full=SPEC["src"]), f"SELECT A FROM {SPEC['src']}"
    assert fc.translate(sql, [], spec, dict(INFO, area=False)) == "SELECT A FROM fast_t"
    assert tr(f"SELECT Y_SQFT FROM {SPEC['full']}", info=dict(INFO, area=False)) is None   # the area is needed and not in the copy


def test_a_helper_table_in_the_copy_is_joined_there():
    # 26-Dec-2026: the MR-ST layout joins the plan table: every view with such a column went to Snowflake
    sql = f"SELECT SUM(x.Q) FROM {SPEC['src']} b LEFT JOIN V2RETAIL.P.X x ON x.ST_CD = b.ST_CD LEFT JOIN (SELECT ST_CD FROM V2RETAIL.R.T_ALL) j ON j.ST_CD = b.ST_CD"
    have = dict(INFO, sides={"V2RETAIL.P.X": "fast_s0", "V2RETAIL.R.T_ALL": "fast_s1"})
    assert tr(sql, info=have) == ("SELECT SUM(x.Q) FROM fast_t b LEFT JOIN fast_s0 x ON x.ST_CD = b.ST_CD"
                                  " LEFT JOIN (SELECT ST_CD FROM fast_s1) j ON j.ST_CD = b.ST_CD")
    assert tr(sql) is None                                                                  # an older copy without them
    assert tr(sql.replace("P.X x", "P.X_Y x"), info=have) is None                            # another table with a longer name
    assert tr(f"SELECT GREATEST(A, 0) FROM {SPEC['src']}", info=have) == "SELECT SF_GREATEST(A, 0) FROM fast_t"
    assert tr(f"SELECT GREATEST(A, 0) FROM {SPEC['src']}") is None


def test_names_in_the_text_do_not_matter():
    assert tr(f"SELECT 'V2RETAIL. LISTAGG(' FROM {SPEC['src']}") is not None


def _ex(build="v1"):
    return types.SimpleNamespace(fast_spec=SPEC, meta_fn=lambda _r: {"ready": {"build_id": build}})


@pytest.fixture
def on(monkeypatch):
    cur = types.SimpleNamespace(execute=lambda q, p=None: None, description=[("N",)], fetchall=lambda: [("copy",)], close=lambda: None)
    monkeypatch.setattr(fc, "names", lambda: {"R.T"})
    monkeypatch.setattr(fc, "_current", lambda n: {"info": INFO, "conn": types.SimpleNamespace(cursor=lambda: cur)})
    monkeypatch.setattr(fc, "_live_sig", lambda *a: {"R.T": "v1"})


def ask(ex):
    return fc.reader(ex, "V2RETAIL.R.T", lambda s, p: (["N"], [("snowflake",)]))(f"SELECT COUNT(*) FROM {SPEC['src']}")[1][0][0]


def test_the_copy_answers_only_while_it_is_the_live_version(on, monkeypatch):
    assert ask(_ex()) == "copy"
    assert ask(_ex(build="v2")) == "snowflake"
    monkeypatch.setattr(fc, "_live_sig", lambda *a: {"R.T": "v2"})
    assert ask(_ex()) == "snowflake"
    monkeypatch.setattr(fc, "_live_sig", lambda *a: None)
    assert ask(_ex()) == "snowflake"


def test_off_and_broken_mean_snowflake(on, monkeypatch):
    def boom(n):
        raise OSError("disk")
    monkeypatch.setattr(fc, "_current", boom)
    assert ask(_ex()) == "snowflake"
    monkeypatch.setattr(fc, "names", lambda: set())
    assert ask(_ex()) == "snowflake"


def test_a_missing_copy_is_not_an_error(monkeypatch, tmp_path):
    monkeypatch.setattr(fc, "_dir", lambda: tmp_path)
    fc._OPEN.clear()
    assert fc._current("V2RETAIL.R.T") is None
    (tmp_path / "r.t.json").write_text(json.dumps(dict(INFO, file="gone.duckdb")))
    fc._OPEN.clear()
    assert fc._current("V2RETAIL.R.T") is None


def test_build_then_read_gives_the_table_back(monkeypatch, tmp_path):
    """The whole way with a made-up table: download (batches of different number types), build, swap, read, new version."""
    pa = pytest.importorskip("pyarrow")
    pytest.importorskip("duckdb")
    import datetime as dt
    from decimal import Decimal
    ts = pa.array([dt.datetime(2026, 12, 24, 0, 0, tzinfo=dt.timezone.utc)], pa.timestamp("us", tz="UTC"))
    parts = [pa.table({"ST_CD": ["B"], "A": pa.array([1], pa.int8()), "V": pa.array([Decimal("1.50")], pa.decimal128(5, 2)), "LOAD_TS": ts}),
             pa.table({"ST_CD": ["A"], "A": pa.array([70000], pa.int32()), "V": pa.array([None], pa.decimal128(9, 2)), "LOAD_TS": ts})]

    class Cur:
        def execute(self, q, p=None):
            return self

        def fetchall(self):
            return [("TIMEZONE", "America/Los_Angeles")]

        def get_result_batches(self):
            return [types.SimpleNamespace(to_arrow=lambda x=x: x) for x in parts]
    connect = lambda compute=False: types.SimpleNamespace(cursor=Cur, close=lambda: None)   # noqa: E731
    ver = {"v": "v1", "age": 60}

    def read(sql, params=None):
        return (["X"], [("R.T", ver["v"], ver["age"], ver.get("type", "BASE TABLE"))]) if "INFORMATION_SCHEMA" in sql else (["N"], [("snowflake",)])
    monkeypatch.setattr(fc, "_dir", lambda: tmp_path)
    monkeypatch.setattr(fc, "names", lambda: {"R.T"})
    monkeypatch.setattr(fc, "MIN_FREE_GB", 0)
    fc._OPEN.clear(), fc._SIG.clear()
    ex = _ex()
    assert fc.build(ex, "V2RETAIL.R.T", read, connect)["rows"] == 2
    assert fc.build(ex, "V2RETAIL.R.T", read, connect) == {"table": "V2RETAIL.R.T", "up_to_date": True}
    monkeypatch.setattr(fc, "_live_sig", lambda *a: {"R.T": ver["v"]})
    ask_ = fc.reader(ex, "V2RETAIL.R.T", read)
    assert ask_(f"SELECT ST_CD, GREATEST(V, 0) FROM {SPEC['src']} ORDER BY 1")[1] == [("A", None), ("B", 1.5)]   # empty stays empty
    names, rows = ask_(f"SELECT ST_CD, IFF(A > %s, NVL(V, -1), V) AS V, Y_SQFT, LOAD_TS FROM {SPEC['full']} ORDER BY ST_CD", [5])
    assert names == ["ST_CD", "V", "Y_SQFT", "LOAD_TS"] and [r[:3] for r in rows] == [("A", -1.0, 1), ("B", 1.5, 1)]
    assert rows[0][3].isoformat() == "2026-12-23T16:00:00-08:00"
    ver.update(v="v2", age=1)
    assert "waiting" in fc.build(ex, "V2RETAIL.R.T", read, connect)
    assert ask_(f"SELECT COUNT(*) FROM {SPEC['src']}")[1] == [("snowflake",)]
    ver["age"] = 60
    assert fc.build(ex, "V2RETAIL.R.T", read, connect)["rows"] == 2 and not list(tmp_path.glob("*.work"))
    # a view: its "last altered" does not move with its data
    ver.update(v="v3", type="VIEW")
    with pytest.raises(RuntimeError, match="not a table"):
        fc.build(ex, "V2RETAIL.R.T", read, connect)
    # switched off while the copy is made: nothing new is put in use, nothing is left behind
    ver.update(type="BASE TABLE")
    before = (tmp_path / "r.t.json").read_text()
    real = fc._say
    monkeypatch.setattr(fc, "_say", lambda n, text, pct=None: (monkeypatch.setattr(fc, "names", set) if text == "finishing" else None, real(n, text, pct)))
    with pytest.raises(fc.Stopped):
        fc.build(ex, "V2RETAIL.R.T", read, connect)
    assert (tmp_path / "r.t.json").read_text() == before and not list(tmp_path.glob("*.work"))
    # OFF: the web process lets go of the file, so it can be deleted (Windows)
    assert fc._OPEN["r.t"]["conn"]
    fc.tidy()
    assert "r.t" not in fc._OPEN and fc._remove("r.t") and not list(tmp_path.glob("*.duckdb*"))


def test_a_joined_column_is_read_from_the_copy(on):
    ex = _ex()
    ex.fast_spec = dict(SPEC, joined=f"(SELECT t.*, h.X FROM {SPEC['src']} t LEFT JOIN V2RETAIL.R.H h ON 1 = 1)", more=["V2RETAIL.R.H"])
    got = fc.reader(ex, "V2RETAIL.R.T", lambda s, p=None: (["N"], [("snowflake",)]))(f"SELECT X FROM {ex.fast_spec['joined']}")
    assert got[1][0][0] == "copy"


def test_the_version_covers_every_table_the_copy_is_made_from():
    assert fc._others(dict(SPEC, area="D.R.A", more=["D.R.H"])) == ["D.R.A", "D.R.H"] and fc._others(SPEC) == []


def test_the_page_is_told_where_the_rows_came_from(on, monkeypatch):
    stamp, cur = "2026-12-23 16:50:04.408 -0800", fc._current("V2RETAIL.R.T")
    monkeypatch.setattr(fc, "_current", lambda n: dict(cur, info=dict(cur["info"], build_id=stamp)))
    ask(_ex(stamp))
    assert fc.answered_by() == {"name": "DuckDB", "at": "24-Dec 06:20 IST"}
    ask(_ex("v2"))
    assert fc.answered_by() == {"name": "Snowflake", "at": None}


def test_the_job_history_shows_how_the_last_copy_ended(monkeypatch):
    import time
    from pulse.modules import mis_sf_table as sft
    monkeypatch.setattr(fc, "names", lambda: {"R.T"})
    monkeypatch.setattr(sft, "explorer", lambda n: None)

    def boom(*a, **k):
        fc._STATE["at"] = "main: 7 of 481 parts downloaded"
        raise OSError("GET https://x/y?sig=SECRET failed")
    monkeypatch.setattr(fc, "build", boom)
    assert fc.tick()["started"]
    for _ in range(100):
        if not fc._RUN.locked():
            break
        time.sleep(.02)
    last = fc.tick()["last"][0]
    assert last["error"] == "OSError: GET https://x/y?... failed" and last["stopped_at"] == "main: 7 of 481 parts downloaded"


def test_new_limits_reach_an_open_copy(monkeypatch):
    duckdb = pytest.importorskip("duckdb")
    c = duckdb.connect()
    fc._OPEN.clear()
    fc._OPEN["r.t"] = {"conn": c}
    monkeypatch.setattr(fc, "names", lambda: {"R.T"})
    monkeypatch.setattr(fc, "_limits", lambda: (2, 3))
    fc.tidy()
    assert c.execute("SELECT current_setting('threads')").fetchone()[0] == 3
    fc._OPEN.clear()


def test_one_run_also_does_what_is_asked_meanwhile(monkeypatch):
    on, asked, order = {"R.A"}, set(), []

    def one(name):
        order.append(name)
        if len(order) == 1:
            on.add("R.B"), asked.add("R.A")   # switched on / "Refresh now" while the first table is copied
        else:
            asked.discard(name.split(".", 1)[1])
        return {"table": name}
    monkeypatch.setattr(fc, "names", lambda: set(on))
    monkeypatch.setattr(store, "requests", lambda: set(asked))
    monkeypatch.setattr(fc, "_one", one)
    fc.refresh()
    assert order == ["V2RETAIL.R.A", "V2RETAIL.R.A", "V2RETAIL.R.B"]


def test_a_failure_is_shown_on_the_page_without_the_access_key(monkeypatch, no_database, tmp_path):
    from pulse.modules import mis_sf_table as sft
    monkeypatch.setattr(sft, "explorer", lambda n: None)
    monkeypatch.setattr(fc, "_dir", lambda: tmp_path)

    def boom(*a, **k):
        raise OSError("GET https://x/y?sig=SECRET failed")
    monkeypatch.setattr(fc, "build", boom)
    fc._one("V2RETAIL.R.T")
    name, f = no_database[-1]
    assert f["state"] == "failed" and "SECRET" not in f["error"] and "https://x/y?..." in f["error"]


def test_the_last_known_settings_stay_when_postgres_does_not_answer(monkeypatch):
    good = store.Config(True, frozenset({"R.T"}), 3, 4)
    monkeypatch.setattr(store, "_C", {"at": 0.0, "val": store.Config()})
    assert not store.config().on                                  # never read: nothing is on
    monkeypatch.setattr(store, "_load", lambda: good)
    store.forget()
    assert store.config() == good

    def down():
        raise OSError("no database")
    monkeypatch.setattr(store, "_load", down)
    store.forget()
    assert store.config() == good


# ── the layouts' worked-out columns (28-Dec-2026: "storing data in duckdb still showing loading, why?") ──
def _layout_ex():
    """An explorer whose column M_X needs helper H_X and M_P the plan helper H_P."""
    ex = _ex()
    need = {"M_X": {"H_X"}, "M_P": {"H_P"}}
    inner = lambda ready, keys=None: SPEC["src"]   # noqa: E731

    def source(ready, keys=None):
        hs = sorted(set().union(*(need[k] for k in keys or [] if k in need)))
        return f"(SELECT b.*, {', '.join('SUM(1) OVER () AS ' + h for h in hs)} FROM {SPEC['src']} b JOIN V2RETAIL.R.PLAN p ON 1 = 1)" if hs else SPEC["src"]
    ex.source = fc.noted(ex, source, inner, need)
    return ex


@pytest.fixture
def wide(on, monkeypatch):
    import time
    info = dict(INFO, wide=["H_P", "H_X"], plan=["H_P"], plan_at=time.time())
    monkeypatch.setattr(fc, "_current", lambda n: {"info": info, "conn": None})
    conf = {"v": store.Config(plan_min=60)}
    monkeypatch.setattr(store, "config", lambda: conf["v"])
    return info, conf


def why(ex, key):
    try:
        return fc.check(ex, "V2RETAIL.R.T", None, f"SELECT {key} FROM {ex.source({}, [key])}", [])[1:]
    except fc.Miss as e:
        return str(e)


def test_the_copy_holds_the_layout_columns_ready(wide):
    assert why(_layout_ex(), "M_X") == ("SELECT M_X FROM fast_t", False)     # no join, no window: a plain read


def test_a_copy_without_the_columns_does_not_answer(wide):
    wide[0]["wide"] = []
    assert why(_layout_ex(), "M_X") == "layout" and why(_layout_ex(), "A") == ("SELECT A FROM fast_t", False)


def test_plan_columns_only_while_young_enough(wide):
    info, conf = wide
    assert why(_layout_ex(), "M_P") == ("SELECT M_P FROM fast_t", True)
    info["plan_at"] -= 3601
    assert why(_layout_ex(), "M_P") == "plan_old" and why(_layout_ex(), "M_X")[1] is False   # the other columns are not affected
    conf["v"] = store.Config()
    assert why(_layout_ex(), "M_P") == "plan_off"


def test_the_noted_texts_do_not_grow_without_end():
    need = {f"M{i}": {f"H{i}"} for i in range(300)}
    ex = types.SimpleNamespace()
    src = fc.noted(ex, lambda r, k=None: "T" + k[0], lambda r, k=None: "S", need)
    for i in range(300):
        src({}, [f"M{i}"])
    assert len(ex.copy_texts) == 200


def test_plan_columns_are_taken_again_only_when_their_tables_changed(monkeypatch, tmp_path):
    import time
    ver = {"plan": "p1"}
    monkeypatch.setattr(fc, "signature", lambda read, name, others=(): ({"R.T": "v1"}, 60) if name.endswith("R.T") else ({"R.PLAN": ver["plan"]}, 1))
    monkeypatch.setattr(fc, "_dir", lambda: tmp_path)
    monkeypatch.setattr(store, "config", lambda: store.Config(plan_min=60))
    ex = _ex()
    ex.fast_spec, ex.copy_wide = dict(SPEC, plan=["V2RETAIL.R.PLAN"]), lambda s: (s, {"H"}, {"H"})
    (tmp_path / "x.duckdb").write_text("")
    young = time.time() - 60
    old = dict(INFO, v=fc.FORMAT, wide=["H"], plan=["H"], plan_at=young, plan_sig={"R.PLAN": "p1"})
    put = lambda **k: (tmp_path / "r.t.json").write_text(json.dumps(dict(old, **k)))   # noqa: E731
    get = lambda: json.loads((tmp_path / "r.t.json").read_text())["plan_at"]   # noqa: E731
    put()
    assert fc.build(ex, "V2RETAIL.R.T", None, None)["up_to_date"] and get() == young
    put(plan_at=time.time() - 1900)
    assert fc.build(ex, "V2RETAIL.R.T", None, None)["plan"] == "unchanged" and time.time() - get() < 60
    monkeypatch.setattr(fc, "_say", lambda *a: (_ for _ in ()).throw(RuntimeError("a new copy")))
    ver["plan"] = "p2"
    put(plan_at=time.time() - 1900)
    with pytest.raises(RuntimeError, match="a new copy"):
        fc.build(ex, "V2RETAIL.R.T", None, None)
    put(v=1, plan_at=time.time())   # made before the layout columns were kept
    with pytest.raises(RuntimeError, match="a new copy"):
        fc.build(ex, "V2RETAIL.R.T", None, None)


def test_the_first_visitor_waits_for_the_version(monkeypatch):
    import time
    monkeypatch.setattr(fc, "signature", lambda *a: (time.sleep(.1), ({"R.T": "v1"}, 60))[1])
    fc._SIG.clear()
    assert fc._live_sig(None, "V2RETAIL.R.T", [], 3) == {"R.T": "v1"}
    fc._SIG.clear()
    assert fc._live_sig(None, "V2RETAIL.R.T", []) is None


# ── ST-GRID-REPORT (28-Dec-2026: 57 s a page) ──
GSPEC = {"page": (["S", "G", "V"], ["S", "G"])}
GQ = ("SELECT *, COUNT(*) OVER () AS _N FROM (SELECT S, G, V, SUM(Q) AS Q, 100 * SUM(Q) / SUM(SUM(Q)) OVER (PARTITION BY S, G) AS P FROM fast_t"
      " WHERE Q > ? GROUP BY S, G, V) ORDER BY {} LIMIT 7 OFFSET {}")


@pytest.fixture
def grid():
    duckdb = pytest.importorskip("duckdb")
    c = duckdb.connect()
    c.execute("CREATE TABLE fast_t AS SELECT 'S' || (i % 5) AS S, 'G''' || (i % 3) AS G, 'V' || (i % 11) AS V, (i * 7919 % 1000)::DOUBLE AS Q FROM range(3000) t(i)")
    return c


@pytest.mark.parametrize("order", ["S, G, V", "Q DESC NULLS LAST, S, G, V", "P, S, G, V"])
@pytest.mark.parametrize("off", [0, 14, 161])
def test_a_page_in_two_steps_is_the_page(grid, order, off):
    q = GQ.format(order, off)
    names, rows = fc._page(grid.cursor(), q, [100], GSPEC)
    full = grid.execute(q, [100])
    assert names == [d[0] for d in full.description]
    assert rows == full.fetchall() and rows[0][-1] == 165


@pytest.mark.parametrize("order", ["S, G, V", "Q DESC NULLS LAST, S, G, V"])
def test_the_count_apart_gives_the_same_page_and_is_kept_for_the_copy(grid, monkeypatch, order):
    monkeypatch.setattr(fc, "_COUNTS", type(fc._COUNTS)())
    page = lambda least, off, file, **k: fc._page(grid.cursor(), GQ.format(order, off), [least], {**GSPEC, **k}, file)   # noqa: E731
    for off in (0, 14, 161):
        assert page(100, off, "a", count_apart=True) == page(100, off, "a")
    assert len(fc._COUNTS) == 1
    n = lambda *a: page(*a, count_apart=True)[1][0][-1]   # noqa: E731
    grid.execute("DELETE FROM fast_t WHERE S = 'S0'")
    assert n(100, 7, "a") == 165 and n(100, 0, "b") == 132 and n(100, 0, None) == 132   # another copy: counted again
    assert n(990, 0, "a") < 165                                                          # other rows asked: counted again


def test_a_page_by_store_reads_the_stores_of_the_page_alone(grid, monkeypatch):
    """29-Dec-2026: sorted by the first column, any page from either end, filtered or not, is the page of the whole report."""
    monkeypatch.setattr(fc, "_COUNTS", type(fc._COUNTS)())
    read, lead = [], fc._lead_page
    monkeypatch.setattr(fc, "_lead_page", lambda *a: read.append(lead(*a)) or read[-1])
    spec = {**GSPEC, "count_apart": True}
    for least in (100, 900):
        for way in ("ASC", "DESC"):
            for off in range(0, 200, 7):
                q = GQ.format(f'"S" {way} NULLS LAST, S, G, V', off)
                want, got = grid.execute(q, [least]).fetchall(), fc._page(grid.cursor(), q, [least], spec, "f")
                assert (got[1] if got else []) == want
    assert len(fc._COUNTS) == 2 and any(r and len(r[1]) == 2 for r in read) and any(r and len(r[1]) == 3 for r in read)   # one store, two at a border
    read.clear()
    q = GQ.format("Q DESC NULLS LAST, S, G, V", 0)
    assert fc._page(grid.cursor(), q, [100], spec, "f")[1] == grid.execute(q, [100]).fetchall() and read == [None]
    q = GQ.format('"S" ASC NULLS LAST, S, G, V', 0).replace(" ORDER BY", " WHERE Q > 2000 ORDER BY")   # a filter on a figure: other rows count
    assert fc._page(grid.cursor(), q, [100], spec, "f")[1] == grid.execute(q, [100]).fetchall() and read[-1] is None


def test_distinct_sums_of_a_total_from_the_different_rows():
    c = pytest.importorskip("duckdb").connect()
    c.execute("CREATE TABLE fast_t AS SELECT 'S' || (i % 9) AS S, (i % 50)::DOUBLE AS K, CASE WHEN i % 50 % 7 = 0 THEN NULL ELSE (i % 50 % 11 * 1000)::DOUBLE END AS M,"
              " (i % 13)::DOUBLE AS Q FROM range(5000) t(i)")
    c.execute("CREATE MACRO iff(a, b, d) AS CASE WHEN a THEN b ELSE d END")
    k = "CAST(K AS BIGINT) * 100000000000"
    d = f"SUM(DISTINCT {k} + CAST(M AS BIGINT)) - SUM(DISTINCT IFF(M IS NULL, NULL, {k}))"
    sel = f'SELECT SUM(Q) AS "Q", {d} AS "M", COUNT(*) AS "N" FROM fast_t'
    for tail, p in (("", []), (" WHERE S IN (?, ?)", ["S1", "S2"]), (" WHERE S = ?", ["none"]), (" WHERE (S) IN (SELECT S FROM (SELECT S, SUM(Q) AS X FROM fast_t GROUP BY S) WHERE X > ?)", [3300])):
        q = fc._distinct_apart(c, sel + tail, p, {"K", "M"})
        assert "DISTINCT" not in q and c.execute(q, p).fetchall() == c.execute(sel + tail, p).fetchall()
    q = sel.replace("SUM(Q)", "SUM(SUM(Q)) OVER ()")   # the one row of a total: a share's whole is the total itself
    assert "DISTINCT" not in (r := fc._distinct_apart(c, q, [], {"K", "M"})) and c.execute(r).fetchall() == c.execute(q).fetchall()
    assert fc._distinct_apart(c, sel + " GROUP BY S", [], {"K", "M"}) == sel + " GROUP BY S"
    assert fc._distinct_apart(c, sel, [], {"K"}) == sel   # not a column of the copy's own


def test_shares_of_a_larger_and_a_smaller_whole_in_one_page(grid):
    q = GQ.format("Q DESC, S, G, V", 7).replace("AS P FROM", "AS P, SUM(SUM(Q)) OVER (PARTITION BY S) AS W FROM")
    assert fc._page(grid.cursor(), q, [100], {"page": (["S", "G", "V"], ["S"])})[1] == grid.execute(q, [100]).fetchall()
    assert fc._page(grid.cursor(), q, [100], GSPEC) is None                                # W needs more than the S x G groups


def test_other_queries_are_run_as_they_are(grid):
    q = GQ.format("S, G, V", 0)
    c = grid.cursor()
    assert fc._page(c, q, [100], {}) is None                                               # not such a report
    assert fc._page(c, q.replace("PARTITION BY S, G)", "PARTITION BY S)"), [100], GSPEC) is None   # a share of more than is read
    assert fc._page(c, q.replace("PARTITION BY S, G)", ")"), [100], GSPEC) is None
    assert fc._page(c, q.replace("GROUP BY S, G, V", "GROUP BY S, V, G"), [100], GSPEC) is None    # other levels
    assert fc._page(c, q.replace("LIMIT 7", "LIMIT 100000"), [100], GSPEC) is None          # an Excel
    assert fc._page(c, GQ.format("S, G, V", 9999), [100], GSPEC) is None                    # past the end


def test_a_report_without_a_table_goes_by_the_tables_it_reads():
    asked = []
    read = lambda sql, p: (asked.append(p), ([], [("R.A", "v1", 5, "BASE TABLE")]))[1]   # noqa: E731
    assert fc.signature(read, next(iter(fc.VIRTUAL)), ["V2RETAIL.R.A"]) == ({"R.A": "v1"}, 5) and asked == [["R", "A"]]
    assert fc._ist("2026-12-27 21:05:09.425 -0800|SIZE,CLR") == "28-Dec 10:35 IST"


# ── a restart of the server in the middle of a copy (28-Dec-2026) ──
class Cursor:
    """A Snowflake cursor whose result comes in parts; `stop` = the part at which the server is restarted."""
    def __init__(self, stop=None):
        self.asked, self.stop = [], stop

    def execute(self, sql):
        self.asked.append(sql)

    def get_result_batches(self):
        pa = pytest.importorskip("pyarrow")

        def part(i):
            if i == self.stop:
                raise KeyboardInterrupt
            return types.SimpleNamespace(to_arrow=lambda: pa.table({"A": list(range(i * 10, i * 10 + 10))}))
        return [types.SimpleNamespace(to_arrow=lambda i=i: part(i).to_arrow()) for i in range(4)]


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(fc, "_say", lambda *a: None)


def test_a_finished_download_is_used_again_after_a_restart(quiet, tmp_path):
    f, cur = tmp_path / "main", Cursor()
    assert fc._download(cur, "SELECT 1", f, "T", key="v1") == 40 == fc._download(cur, "SELECT 1", f, "T", key="v1") and len(cur.asked) == 1
    fc._download(cur, "SELECT 1", f, "T", key="v2")          # the table has changed
    fc._download(cur, "SELECT 2", f, "T", key="v2")          # other columns
    assert len(cur.asked) == 3
    next(f.glob("*.parquet")).unlink()                        # a part is missing
    fc._download(cur, "SELECT 2", f, "T", key="v2")
    assert len(cur.asked) == 4 and len(list(f.glob("*.parquet"))) == 4


def test_an_unfinished_download_starts_again(quiet, tmp_path):
    f, cur = tmp_path / "main", Cursor()
    with pytest.raises(KeyboardInterrupt):
        fc._download(Cursor(stop=2), "SELECT 1", f, "T", key="v1")
    assert not (f / "done.json").exists()
    assert fc._download(cur, "SELECT 1", f, "T", key="v1") == 40 and len(cur.asked) == 1 and len(list(f.glob("*.parquet"))) == 4


@pytest.mark.parametrize("fails", [False, True])
def test_the_request_stays_until_the_copy_is_over(monkeypatch, fails):
    from pulse.modules import mis_sf_table as sft
    seen = []

    def build(*a, force):
        seen.append(("build", force))
        if fails:
            raise RuntimeError("no")
        return {}
    monkeypatch.setattr(sft, "explorer", lambda n: None)
    monkeypatch.setattr(fc, "build", build)
    monkeypatch.setattr(store, "requested", lambda n: "15:08")
    monkeypatch.setattr(store, "request_done", lambda n, at: seen.append(("done", at)))
    fc._one("V2RETAIL.R.T")
    assert seen == [("build", True), ("done", "15:08")]       # a failed one too: it must not be tried without end


def test_a_month_heading_sorts_by_its_date():
    pytest.importorskip("duckdb")
    import duckdb
    q = tr(f"SELECT M FROM {SPEC['src']} ORDER BY TRY_TO_DATE(\"M\", 'MON-YY') ASC NULLS LAST")
    c = duckdb.connect()
    c.execute("CREATE TABLE fast_t AS SELECT * FROM (VALUES ('JAN-27'), ('x'), ('DEC-26'), ('JUN-27')) t(M)")
    assert [r[0] for r in c.execute(q).fetchall()] == ["DEC-26", "JAN-27", "JUN-27", "x"]
    assert tr(f"SELECT TRY_TO_DATE(M, 'YYYY') FROM {SPEC['src']}") is None      # any other date format: Snowflake


def test_a_planning_report_uses_the_copy_of_its_view_s_table(on, monkeypatch):
    # 29-Dec-2026: PLANNING ROLLING GAP ST-MJ reads a view of one stored table; its own build_id moves every 15 minutes
    monkeypatch.setattr(fc, "REPORTS", {})
    ex = types.SimpleNamespace(read=lambda s, p: (["N"], [("snowflake",)]), meta_fn=lambda _r: {"ready": {"build_id": "5@@t99"}})
    fc.attach(ex, "V2RETAIL.R.T", "V2RETAIL.R.V_T")
    assert fc.REPORTS == {"V2RETAIL.R.T": [ex]}
    ask = lambda q: ex.read(q, [])[1][0][0]   # noqa: E731
    assert ask("SELECT COUNT(*) FROM V2RETAIL.R.V_T") == "copy"
    assert ask("SELECT 1 FROM V2RETAIL.R.V_T t JOIN V2RETAIL.R.OTHER o ON o.A = t.A") == "snowflake"
    assert ask("SELECT CONFIG FROM V2RETAIL.R.CFG") == "snowflake"
    monkeypatch.setattr(fc, "_live_sig", lambda *a: {"R.T": "v2"})               # the table was rebuilt
    assert ask("SELECT COUNT(*) FROM V2RETAIL.R.V_T") == "snowflake"


def test_the_rolling_gap_reports_share_one_copy():
    exs = fc.reports()["V2RETAIL.PULSE.PLN_ROLLING_LYSP"]
    assert [e.prefix.rsplit("/", 1)[-1] for e in exs] == ["pln-roll-lysp", "pln-roll-lysp-1l"]
    assert fc.explorer("V2RETAIL.PULSE.PLN_ROLLING_LYSP") is exs[0]


# 29-Dec-2026: a page of any grouped report in two steps (Rolling Gap by store and maj-cat: 28.99 lakh rows)
RQ = ('SELECT *, COUNT(*) OVER () AS _N, SUM("T_MAIN") OVER () AS "_T_MAIN" FROM (SELECT S, M, MAX(Z) AS Z, SUM(A) AS "A", SUM(B) / NULLIF(COUNT(DISTINCT M), 0) AS "B1",'
      ' COUNT(DISTINCT Z) AS "NZ", SUM(A) AS "T_MAIN" FROM fast_t WHERE A > ? GROUP BY S, M){} ORDER BY {} NULLS LAST, S, M LIMIT 7 OFFSET {}')


@pytest.fixture
def rolling():
    import duckdb
    c = duckdb.connect()
    c.execute("CREATE TABLE fast_t AS SELECT 'S' || (i % 13) AS S, CASE WHEN i % 11 = 0 THEN NULL ELSE i % 11 END AS M, 'Z' || (i % 3) AS Z, (i * 7919) % 1000 AS A, i % 17 AS B FROM range(3000) t(i)")
    fc._COUNTS.clear()
    return c


@pytest.mark.parametrize("where,extra", [("", []), (' WHERE "A" > ?', [9000])])
@pytest.mark.parametrize("order", ['"A" DESC', '"B1" ASC', '"NZ" DESC', "M ASC"])
@pytest.mark.parametrize("off", [0, 35])
def test_a_grouped_page_in_two_steps_is_the_page(rolling, where, extra, order, off):
    q = RQ.format(where, order, off)
    r = rolling.execute(q, [5, *extra])
    want = ([d[0] for d in r.description], r.fetchall())
    for _ in range(2):   # the second time with the kept count
        assert fc._group_page(rolling.cursor(), q, [5, *extra], "f") == want
    assert want[1]


def test_what_the_two_steps_cannot_do_is_run_as_it_is(rolling):
    q = RQ.format("", '"A" DESC', 0)
    assert fc._group_page(rolling, q.replace("SUM(A) AS \"A\"", "SUM(SUM(A)) OVER () AS \"A\""), [5], "f") is None
    assert fc._group_page(rolling, "SELECT S FROM fast_t", [], "f") is None
    assert fc._group_page(rolling, q.replace("GROUP BY S, M", "GROUP BY GROUPING SETS ((S), (M))"), [5], "f") is None


def test_the_kept_count_belongs_to_one_copy_and_one_filter(rolling):
    q = RQ.format("", '"A" DESC', 0)
    n = fc._group_page(rolling, q, [5], "f")[1][0][-2]
    rolling.execute("DELETE FROM fast_t WHERE S = 'S1'")
    assert fc._group_page(rolling, q, [5], "new copy")[1][0][-2] < n
    assert fc._group_page(rolling, q, [990], "new copy")[1][0][-2] < n
