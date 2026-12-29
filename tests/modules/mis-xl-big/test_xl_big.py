"""The download over 10 lakh rows (pulse/modules/mis_xl_big.py) - no database. Run: python -m pytest tests/modules/mis-xl-big"""
import decimal
import io
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

import openpyxl   # noqa: E402
import pyarrow as pa   # noqa: E402
import pytest   # noqa: E402
import xlsxwriter   # noqa: E402

from pulse.modules import mis_xl_big as big   # noqa: E402
from pulse.modules.mis_xl_format import _num   # noqa: E402

D = decimal.Decimal
ROWS = pa.table({"T": ["a", "A & B <c>", None, "", " x ", "bad\x01"], "I": pa.array([1, 2, None, 4, 5, 6], pa.int64()),
                 "V": [1.5, float("nan"), None, 100000000.25, -2.0, float("inf")], "C": [D("1.25"), None, D("3.00"), D("4.10"), D("5.00"), D("6.00")],
                 "X": ["7", "n/a", None, "2.5", "", "1"]})


def made(per, cols, close=lambda: None, batches=None):
    b = io.BytesIO()
    wb = xlsxwriter.Workbook(b, {"in_memory": True, "constant_memory": True})
    ws, f = wb.add_worksheet("one"), wb.add_format({"num_format": "0.00"})
    for j in range(len(cols)):
        ws.write(0, j, f"H{j}")
        ws.write(1, j, "x", f) if cols[j][2] is None else ws.write_number(1, j, 1, f)
    ws.freeze_panes(1, 1)
    for i in range(1, big.sheets(6, 1)[0] if per is None else -(-6 // per)):
        wb.add_worksheet(f"one {i + 1}")
    wb.close()
    out = b"".join(big.stream(b, batches or ROWS.to_batches(max_chunksize=4), cols, 2, per, _num, close))
    return openpyxl.load_workbook(io.BytesIO(out))


def test_every_row_once_over_the_sheets():
    wb = made(4, [(0, 0, None, None), (1, 1, 1.0, None), (2, 2, 100.0, "zero"), (3, 3, 1.0, None), (4, 4, 1.0, "dash")])
    assert wb.sheetnames == ["one", "one 2"]
    rows = [[c.value for c in r] for w in wb for r in w.iter_rows(min_row=2)]
    assert rows == [["a", 1, 0.015, 1.25, 7], ["A & B <c>", 2, 0, None, "–"], [None, None, 0, 3, "–"], [None, 4, 1000000.0025, 4.1, 2.5],
                    [" x ", 5, -0.02, 5, "–"], ["bad", 6, 0, 6, 1]]
    for w in wb:
        assert [c.value for c in w[1]] == ["H0", "H1", "H2", "H3", "H4"] and w.freeze_panes == "B2" and w["B2"].number_format == "0.00"


def test_closed_and_free_again_after_an_error():
    said = []

    def broken():
        yield ROWS.to_batches()[0]
        assert big.busy()
        raise OSError("gone")
    with pytest.raises(OSError):
        made(4, [(0, 0, None, None)], lambda: said.append(1), broken())
    assert said == [1] and not big.busy()


def test_how_many_sheets():
    assert big.sheets(2_899_571, 26) == (3, 1_000_000)
    assert big.sheets(1_000_001, 60) == (3, 500_000)   # a wide sheet holds fewer rows
