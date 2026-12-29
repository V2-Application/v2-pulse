"""An empty number is 0 on screen (sx-format.js) and in the Excel (mis_xl_format.py); text, totals and columns set to "empty" are not."""
import json
import pathlib
import shutil
import subprocess

import pytest

from pulse.modules.mis_xl_format import ColumnXL, clean_formats

ROOT = pathlib.Path(__file__).resolve().parents[3]
FORMATS = {"D": {"num": {"blank": "dash"}}, "E": {"num": {"blank": "empty"}}}


def _xl():
    kinds = {"V": "v", "Q": "q", "P": "p", "X": "x", "DD": "d", "T": "t", "F": "f", "D": "q", "E": "q"}
    return ColumnXL(None, clean_formats(FORMATS), kinds, "L", {})


def test_the_excel():
    xl = _xl()
    assert [xl.value(k, None) for k in ("V", "Q", "P", "X", "DD")] == [0.0] * 5
    assert [xl.value(k, None) for k in ("T", "F", "E")] == [None] * 3 and xl.value("D", None) == "–"
    assert xl.value("Q", None, keep=True) is None and xl.value("Q", "GAP") is None and xl.value("V", 200000) == 2 and xl.value("Q", 0) == 0
    xl.keep = {"Q"}
    assert xl.value("Q", None) is None and xl.value("Q", 5) == 5 and xl.blank("V") == "zero" and xl.blank("Q") is None


@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_the_screen():
    js = """
const fs = require('fs');
const nil = () => new Proxy({ style: {}, classList: { toggle() {}, add() {}, remove() {} } }, { get: (o, k) => k in o ? o[k] : () => nil(), set: (o, k, v) => { o[k] = v; return true; } });
global.window = global; global.document = { head: nil(), body: nil(), getElementById: () => null, addEventListener() {}, removeEventListener() {}, createElement: nil, createElementNS: nil };
global.MIS = window.MIS = nil();
new Function(fs.readFileSync(process.argv[1], 'utf8'))();
const FX = window.SXF.create({ formats: JSON.parse(process.argv[2]), byKey: k => null, list: () => [], viewerUnit: () => 'L', redraw() {} });
const cell = (m, v, tot, keep) => { const td = nil(); FX.cell(td, m, v, {}, null, tot, null, keep); return td.textContent; };
console.log(JSON.stringify({
  zero: ['v', 'q', 'p', 'x'].map(f => cell({ k: 'A', f }, null)), text: ['t', 'f'].map(f => cell({ k: 'A', f }, null)),
  chosen: ['D', 'E'].map(k => cell({ k, f: 'q' }, null)), total: cell({ k: 'A', f: 'q' }, null, true), keep: cell({ k: 'A', f: 'q' }, null, false, true),
  own: cell({ k: 'B_1', f: 'x', blank: {} }, null), notyet: cell({ k: 'A', f: 'q' }, undefined), real: [cell({ k: 'A', f: 'q' }, 5), cell({ k: 'A', f: 'q' }, 0, true)] }));
"""
    r = subprocess.run(["node", "-e", js, str(ROOT / "pulse/mis_ui/pages/sx-format.js"), json.dumps(FORMATS)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-1500:]
    assert json.loads(r.stdout) == {"zero": ["0.00", "0", "0.0%", "0.00"], "text": ["", ""], "chosen": ["–", ""], "total": "", "keep": "", "own": "", "notyet": "",
                                    "real": ["5", "0"]}


@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_a_figure_over_several_grids_stays_empty():
    """ST-GRID / DC-GRID reports: a row without the GRID, and not filtered to one."""
    js = """
const src = require('fs').readFileSync(process.argv[1], 'utf8'), at = src.indexOf('function overGrids(keys) {'), end = src.indexOf('function overGridsN', at);
const run = (LV, f, keys) => new Function('LV', 'F', src.slice(at, end) + '; return overGrids;')(LV, () => f)(keys);
const G = { GRID: {}, GRID_VALUE: {} };
console.log(JSON.stringify([run(G, {}, ['ST_CD']), run(G, {}, []), run(G, { GRID: ['SIZE', 'CLR'] }, ['ST_CD']), run(G, { GRID: ['SIZE'] }, ['ST_CD']),
  run(G, {}, ['ST_CD', 'GRID']), run({ ST_CD: {} }, {}, ['ST_CD'])]));
"""
    r = subprocess.run(["node", "-e", js, str(ROOT / "pulse/mis_ui/pages/stmj-explorer.js")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-1500:]
    assert json.loads(r.stdout) == [True, True, True, False, False, False]
