"""Build pulse/modules/dwrxlx_spec.json from the DAY-WISE-RXL-TD-MTD-SALES-SUMMARY workbook (13-Dec-2026).

The Planning report "DAY-WISE RXL TD-MTD SALES SUMMARY" shows the user's own workbook as it is (user: "show as is format layout",
"keep excel data as is, do not join from any table"). This script reads the LAYOUT once from a copy of the workbook saved as .xlsx
(openpyxl cannot read .xlsb styles): for every sheet its header rows, merged headings, column number formats, header fills, hidden
columns and the total rows above the data. The page (sopchk Pack, pulse/modules/dwrxlx.py) takes the layout from the spec and the
VALUES - header texts included, so dates in headings follow the file - from each uploaded workbook.

Usage (repo only, not deployed):
    python tools/dwrxl/build_dwrxl_spec.py <workbook.xlsx> pulse/modules/dwrxlx_spec.json
Save the .xlsb as .xlsx in Excel first. Re-run when the workbook's layout (sheets, columns, header rows) changes.
"""
import colorsys
import datetime
import json
import re
import sys

import openpyxl
from openpyxl.utils import get_column_letter

# sheet -> (key, header rows top to bottom, rows shown on top as total rows, first data row, title).
# Header rows are the VISIBLE ones (hidden rows 2-6 and 9 of the main sheet are working rows). Row 13 of the main sheet is the
# formula template row (blank on screen) and is left out, as is each sheet's autofilter button row (the page has its own filters).
SHEETS = [
    ("REG-WISE", "REG", [2, 3, 4], [5, 6, 7], 9, "REG-WISE - region x status TD / MTD growth (as in the workbook)"),
    ("01-DAY-WISE-TD-MTD-RXL", "DAY", [7, 8], [10, 11, 12], 14, "01-DAY-WISE-TD-MTD-RXL - store x day TD / MTD sale vs budget, LYSP, GM, PSF, stock"),
    ("ZONE", "ZONE", [1, 3], [4], 6, "ZONE - zone wise sale / GM PSF TD and MTD vs last year"),
    ("TERITORY", "TER", [1, 3], [4], 6, "TERITORY - territory wise sale / GM PSF TD and MTD vs last year"),
    ("LYSM-SALE", "LYSM_SALE", [3, 4], [5], 7, "LYSM-SALE - last year same month sale by store and day (lakhs)"),
    ("LYSM-GM", "LYSM_GM", [4, 5], [6, 7], 9, "LYSM-GM - last year same month GM by store and day (lakhs)"),
    ("YTLM-RXL", "YTLM", [3, 4, 5], [6, 7], 9, "YTLM-RXL - year till last month sale, GM, sale PSF and area by store and month"),
    ("ST-L30D AVG", "L30D", [3], [1, 2], 4, "ST-L30D AVG - store last 30 days sale qty / value / GM by day"),
]
MAIN = "01-DAY-WISE-TD-MTD-RXL"
ROWS_HINT = {"DAY": 20000}   # only decides the in-memory path in sopchk (rows <= 50,000)


def theme_colors(wb):
    """The workbook theme's 12 colours in Excel's theme-index order (lt1, dk1, lt2, dk2, accent1-6, hlink, folHlink)."""
    xml = wb.loaded_theme.decode("utf-8", "ignore") if isinstance(wb.loaded_theme, bytes) else (wb.loaded_theme or "")
    found = {}
    for name in ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"):
        m = re.search(r"<a:%s>.*?(?:srgbClr val=\"([0-9A-Fa-f]{6})\"|lastClr=\"([0-9A-Fa-f]{6})\")" % name, xml, re.S)
        if m:
            found[name] = (m.group(1) or m.group(2)).upper()
    order = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"]
    default = ["FFFFFF", "000000", "E7E6E6", "44546A", "4472C4", "ED7D31", "A5A5A5", "FFC000", "5B9BD5", "70AD47", "0563C1", "954F72"]
    return [found.get(n, d) for n, d in zip(order, default)]


def tinted(hexrgb, tint):
    r, g, b = (int(hexrgb[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = l * (1 + tint) if tint < 0 else l * (1 - tint) + tint
    r, g, b = colorsys.hls_to_rgb(h, max(0, min(1, l)), s)
    return "%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))


def color(c, theme):
    """#RRGGBB of an openpyxl colour (rgb or theme + tint), None when automatic / none."""
    if c is None:
        return None
    if c.type == "rgb" and isinstance(c.rgb, str) and len(c.rgb) == 8 and c.rgb[:2] != "00":
        return "#" + c.rgb[2:].upper()
    if c.type == "theme" and c.theme is not None and 0 <= c.theme < len(theme):
        return "#" + tinted(theme[c.theme], float(c.tint or 0))
    return None


def fill_of(cell, theme):
    f = cell.fill
    if f is None or f.fill_type != "solid":
        return None
    v = color(f.fgColor, theme)
    return None if v in ("#FFFFFF",) else v


def is_date_fmt(nf):
    nf = (nf or "").split(";")[0]
    nf = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", nf or "").lower()
    return bool(re.search(r"(d|m|y){1,4}", nf)) and not re.search(r"0|#|%", nf) and nf not in ("general", "@")


def kind_of(nf, values):
    """(fmt, decimals) of a data column: pct / date / num / text, from its number format and its values."""
    nums = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    dates = [v for v in values if isinstance(v, (datetime.date, datetime.datetime))]
    texts = [v for v in values if isinstance(v, str) and v.strip() and not v.startswith("#")]
    nf = nf or "General"
    if dates and len(dates) >= len(nums) or (is_date_fmt(nf) and nums):
        return "date", None
    if texts and len(texts) >= len(nums):
        return "text", None
    if not nums:
        return "text", None
    body = nf.split(";")[0]
    m = re.search(r"0\.(0+)", body)
    dp = len(m.group(1)) if m else (0 if re.search(r"[0#]", body) else None)
    if "%" in body:
        return "pct", dp if dp is not None else 0
    return "num", dp


def hdr_text(cell):
    v = cell.value
    if v is None:
        return ""
    if isinstance(v, (datetime.date, datetime.datetime)):
        return fmt_date(v, cell.number_format)
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def fmt_date(v, nf):
    """An Excel date shown with the common parts of its number format (dd, ddd, mmm, mm, yy, yyyy); else DD-Mon-YYYY."""
    nf = re.sub(r'"[^"]*"|\[[^\]]*\]|\\', "", (nf or "").split(";")[0]).lower()
    if not is_date_fmt(nf):
        return v.strftime("%d-%b-%Y")
    out, i = "", 0
    for tok in re.findall(r"dddd|ddd|dd|d|mmmm|mmm|mm|m|yyyy|yy|[^dmy]+", nf):
        out += {"dddd": "%A", "ddd": "%a", "dd": "%d", "d": "%#d", "mmmm": "%B", "mmm": "%b", "mm": "%m", "m": "%#m",
                "yyyy": "%Y", "yy": "%y"}.get(tok, tok.replace("%", "%%"))
    try:
        return v.strftime(out)
    except ValueError:
        return v.strftime(out.replace("%#", "%"))


def merge_map(ws):
    """(row, col) -> (anchor row, anchor col) for every cell inside a merged range."""
    out = {}
    for m in ws.merged_cells.ranges:
        for r in range(m.min_row, m.max_row + 1):
            for c in range(m.min_col, m.max_col + 1):
                out[(r, c)] = (m.min_row, m.min_col)
    return out


def hidden_cols(ws):
    out = set()
    for d in ws.column_dimensions.values():
        if d.hidden and d.min and d.max:
            out.update(range(d.min, d.max + 1))
    return out


def build(path):
    wb = openpyxl.load_workbook(path, data_only=True)   # the values Excel last computed (headings that are formulas, e.g. dates)
    theme = theme_colors(wb)
    sheets = []
    for name, key, hrows, trows, first, title in SHEETS:
        ws = wb[name]
        ncols = ws.max_column
        while ncols > 1 and all(ws.cell(row=r, column=ncols).value in (None, "") for r in hrows + [first, first + 1]):
            ncols -= 1
        mm, hid = merge_map(ws), hidden_cols(ws)
        cols = [{"col": "C001", "name": "ROW", "groups": [], "fmt": "text", "omit": True}]
        sample = list(ws.iter_rows(min_row=first, max_row=min(ws.max_row, first + 400), max_col=ncols))
        for c in range(1, ncols + 1):
            # header cells top to bottom: a cell inside a vertical merge below its anchor is skipped, a horizontal merge
            # continuation carries its anchor's text (the page joins neighbours with the same heading, as the merge)
            levels = []
            for r in hrows:
                a = mm.get((r, c))
                if a and a[0] < r and a[1] == c:
                    levels.append(None)   # vertical continuation
                    continue
                ar, ac = a if a else (r, c)
                levels.append((ar, ac))
            texts = [hdr_text(ws.cell(row=x[0], column=x[1])) if x else None for x in levels]
            k = max((i for i, t in enumerate(texts) if t), default=None)
            if k is None:
                k, texts[0] = 0, ""
            groups = [t or "" for t in texts[:k]]
            cells = [[x[0], x[1]] if x else None for x in levels[:k + 1]]
            ncell = ws.cell(row=levels[k][0], column=levels[k][1]) if levels[k] else ws.cell(row=hrows[k], column=c)
            vals = [row[c - 1].value for row in sample if len(row) >= c]
            nf = next((row[c - 1].number_format for row in sample if len(row) >= c and row[c - 1].value not in (None, "")), "General")
            fmt, dp = kind_of(nf, vals)
            col = {"col": "C%03d" % (c + 1), "name": texts[k] or "", "groups": groups, "fmt": fmt, "x": get_column_letter(c),
                   "h": cells}
            # number formats of the heading cells that hold dates: an uploaded .xlsb gives a date as its serial number
            hf = [ws.cell(row=x[0], column=x[1]).number_format if x and isinstance(ws.cell(row=x[0], column=x[1]).value,
                  (datetime.date, datetime.datetime)) else None for x in levels[:k + 1]]
            if any(hf):
                col["hf"] = hf
            if dp is not None:
                col["dp"] = dp
            if c in hid:
                col["xhide"] = True
            bg = fill_of(ncell, theme)
            if bg:
                col["bg"] = bg
                fg = color(ncell.font.color, theme) if ncell.font is not None else None
                if fg and fg != "#000000":
                    col["fg"] = fg
            gb = [fill_of(ws.cell(row=x[0], column=x[1]), theme) or "" if x else "" for x in levels[:k]]
            if any(gb):
                col["gbg"] = gb
            cols.append(col)
        last = ws.max_row
        sheets.append({"key": key, "sheet": name, "kind": "detail", "title": title, "table": "DWRXLX_" + key,
                       "depth": len(hrows), "rows": ROWS_HINT.get(key, 5000), "export": True, "asis": True, "nosub": True,
                       "hrows": hrows, "top_rows": trows, "data_from": first, "ncols": ncols,
                       "freeze": ws.freeze_panes or "", "template_rows": last, "columns": cols})
    main = next(s for s in sheets if s["sheet"] == MAIN)
    main["dcol"] = next(i for i, c in enumerate(main["columns"]) if c["name"] == "DATE")   # opens filtered to the report date (A1)
    return {"source": "DAY-WISE-RXL-TD-MTD-SALES-SUMMARY workbook (uploaded as is)", "loaded_at": "", "meta_table": "DWRXLX_META",
            "xlsx": {"tot": "#FBE4D5"}, "report_cell": [MAIN, 1, 1], "sheets": sheets}


if __name__ == "__main__":
    spec = build(sys.argv[1])
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        json.dump(spec, fh, ensure_ascii=False, indent=1)
    for s in spec["sheets"]:
        print(s["key"], s["sheet"], len(s["columns"]) - 1, "cols", "depth", s["depth"])
