"""Build pulse/modules/plnprj_spec.json from the PLANNING- PROJECT TRACKER- 2026-27 workbook (31-Dec-2026, V65022 / Mohit Kumar).

Planning > PROJECT/TASK TRACKER > PLANNING - PROJECT TRACKER 2026-27 shows the planning team's tracker workbook as it is (user: "make
the exact same report ... inside this report there should be an excel uploader, the excel is uploaded daily and it updates the data
displayed below, format should be same"). Same machinery as DAY-WISE RXL (tools/dwrxl/build_dwrxl_spec.py, whose helpers this
reuses): this script reads the LAYOUT once from a copy of the workbook saved as .xlsx; the page (pulse/modules/plnprj.py) takes the
layout from the spec and the VALUES from each uploaded workbook.

Beyond the DAY-WISE RXL spec, per column: "dbg" / "dfg" / "db" = the data cells' fill, font colour and bold as in the workbook (grey
S.NO .. PRIORITY, green AGEING / TAT ...), "cw" = the Excel column width in px, and the workbook's narrow yellow spacer columns
(H, K, P, W, AI, AU, BG, BS) hidden with a yellow bar ("sep") on the column after them.

The workbook's used range runs to row 1,048,386 (formatting only): save a SMALL copy first - in Excel copy A1:CC60 of PROJECTS -FINAL
into a new workbook (Paste all + Paste column widths, sheet named PROJECTS -FINAL) and save it as .xlsx.

Usage (repo only, not deployed):
    python tools/plnprj/build_plnprj_spec.py <small copy.xlsx> pulse/modules/plnprj_spec.json
Re-run when the workbook's layout (sheets, columns, header rows) changes.
"""
import json
import os
import sys
from collections import Counter

import openpyxl
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dwrxl"))
from build_dwrxl_spec import color, fill_of, hdr_text, hidden_cols, kind_of, merge_map, theme_colors  # noqa: E402

# sheet -> (key, header rows top to bottom, rows shown on top as total rows, first data row, title). Only PROJECTS -FINAL (user:
# "only work for projects final, not for summary"). Row 1 is the title, row 2 a spacer, row 3 (STEP-1 .. STEP-4) is hidden in the
# workbook; row 6 is the example row frozen under the headings (shown as the first row, as in the workbook).
SHEETS = [
    ("PROJECTS -FINAL", "PRJ", [4, 5], [], 6, "PLANNING - PROJECT TRACKER 2026-27"),
]
MAIN = "PROJECTS -FINAL"
SPACER = 1.2      # columns narrower than this (Excel width) are the workbook's yellow spacer columns
PX = 6.2          # px per Excel width unit (the page's font is smaller than Excel's default 11 pt)


def _mode(items):
    items = [i for i in items if i is not None]
    return Counter(items).most_common(1)[0][0] if items else None


def build(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    theme = theme_colors(wb)
    sheets = []
    for name, key, hrows, trows, first, title in SHEETS:
        ws = wb[name]
        ncols = ws.max_column
        while ncols > 1 and all(ws.cell(row=r, column=ncols).value in (None, "") for r in hrows + list(range(first, first + 12))):
            ncols -= 1
        mm, hid = merge_map(ws), hidden_cols(ws)   # the workbook hides M:O (PROJ AGEING DAYS .. OVER AGEING STATUS)
        last = first
        for r in range(first, ws.max_row + 1):
            if any(ws.cell(row=r, column=c).value not in (None, "") for c in range(1, ncols + 1)):
                last = r
        sample = list(ws.iter_rows(min_row=first, max_row=last, max_col=ncols))
        cols = [{"col": "C001", "name": "ROW", "groups": [], "fmt": "text", "omit": True}]
        spacer_before = False
        for c in range(1, ncols + 1):
            levels = []
            for r in hrows:
                a = mm.get((r, c))
                if a and a[0] < r and a[1] == c:
                    levels.append(None)
                    continue
                levels.append(a if a else (r, c))
            texts = [hdr_text(ws.cell(row=x[0], column=x[1])) if x else None for x in levels]
            k = max((i for i, t in enumerate(texts) if t), default=None)
            if k is None:
                k, texts[0] = 0, ""
            ncell = ws.cell(row=levels[k][0], column=levels[k][1]) if levels[k] else ws.cell(row=hrows[k], column=c)
            vals = [row[c - 1].value for row in sample if len(row) >= c]
            nf = next((row[c - 1].number_format for row in sample if len(row) >= c and row[c - 1].value not in (None, "")), "General")
            fmt, dp = kind_of(nf, vals)
            col = {"col": "C%03d" % (c + 1), "name": texts[k] or "", "groups": [t or "" for t in texts[:k]], "fmt": fmt,
                   "x": get_column_letter(c), "h": [[x[0], x[1]] if x else None for x in levels[:k + 1]]}
            if dp is not None:
                col["dp"] = dp
            width = ws.column_dimensions[get_column_letter(c)].width or 0
            spacer = width < SPACER and not any(v not in (None, "", " ") for v in vals)
            if c in hid or spacer:
                col["xhide"] = True
            elif spacer_before:
                col["sep"] = "#FFFF00"
            spacer_before = spacer or (spacer_before and c in hid)
            if width >= 20:
                col["cw"] = round(width * PX)
            bg = fill_of(ncell, theme)
            if bg:
                col["bg"] = bg
                fg = color(ncell.font.color, theme) if ncell.font is not None else None
                if fg and fg != "#000000":
                    col["fg"] = fg
            gb = [fill_of(ws.cell(row=x[0], column=x[1]), theme) or "" if x else "" for x in levels[:k]]
            if any(gb):
                col["gbg"] = gb
            # the data cells' own look (the rows below the example row, where the workbook's format is settled)
            body = [row[c - 1] for row in sample[1:] if len(row) >= c] or [row[c - 1] for row in sample if len(row) >= c]
            dbg = _mode([fill_of(x, theme) for x in body])
            if dbg and dbg != "#FFFF00":
                col["dbg"] = dbg
            dfg = _mode([color(x.font.color, theme) if x.font is not None else None for x in body])
            if dfg and dfg not in ("#000000",):
                col["dfg"] = dfg
            if body and sum(1 for x in body if x.font is not None and x.font.b) * 2 > len(body):
                col["db"] = True
            cols.append(col)
        sheets.append({"key": key, "sheet": name, "kind": "detail", "title": title, "table": "PLNPRJ_" + key,
                       "depth": len(hrows), "rows": 2000, "export": True, "asis": True, "nosub": True,
                       "hrows": hrows, "top_rows": trows, "data_from": first, "ncols": ncols,
                       "freeze": "", "template_rows": last, "columns": cols})
    sheets[0]["link_title"] = "PLANNING - PROJECT TRACKER 2026-27"
    return {"source": "PLANNING- PROJECT TRACKER- 2026-27 workbook (uploaded as is)", "book": "PLANNING- PROJECT TRACKER- 2026-27",
            "loaded_at": "", "meta_table": "PLNPRJ_META", "main": "PRJ", "audit": "planning.prj_tracker.upload", "stop_gap": 3000,
            "xlsx": {"tot": "#FCE4D6"}, "sheets": sheets}


if __name__ == "__main__":
    spec = build(sys.argv[1])
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        json.dump(spec, fh, ensure_ascii=False, indent=1)
    for s in spec["sheets"]:
        print(s["key"], s["sheet"], len(s["columns"]) - 1, "cols", "depth", s["depth"], "data", s["data_from"], "-", s["template_rows"])
