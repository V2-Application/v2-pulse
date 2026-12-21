"""REPORT TEMPLATE (21-Dec-2026, Nikhil: "user will upload template then map columns - right now users first design on Excel,
then design in V2Pulse, it is time consuming"): reads the heading block of an Excel template so the explorer page can lay a
report out like it. Used by POST <explorer>/template (mis_explorer_engine); the page maps the columns and saves the layout
(admin: for everyone, others: as their own preset).

What is read from the sheet (no data, only the shape):
  the column-name row (found by itself, or the row the user gives), the heading bands above it (merged cells; a title row that
  spans the whole sheet is skipped; at most the two bands nearest the names are kept - V2Pulse shows two heading tiers),
  each column's width, Excel column grouping (outline level -> folded under [+]), hidden columns, freeze panes, and from the
  first row under the names: the number format and a formula. A formula is handed over with its same-row cell references
  as {@<column letter>} (D6:F6 -> {@D},{@E},{@F}), so the page can turn it into a calculated column once the columns are
  mapped; one it cannot use (another sheet, another row, text) comes back with ok = False."""
import io
import re

MAX_BYTES = 10 * 1024 * 1024
_FN = {"IF", "IFERROR", "AND", "OR", "NOT", "ROUND", "ROUNDUP", "ROUNDDOWN", "INT", "ABS", "SQRT", "POWER", "MOD", "MIN", "MAX",
       "SUM", "AVERAGE"}
_REF = re.compile(r"\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?")


def _txt(v):
    """A heading cell's text: one line, single spaces; a formula or a number is not a heading."""
    if v is None or isinstance(v, bool):
        return ""
    if isinstance(v, (int, float)):
        return ""
    s = " ".join(str(v).split())
    return "" if s.startswith("=") else s


def numfmt(code):
    """An Excel number format as V2Pulse column formatting (mis_xl_format num): decimals, %, grouping, negatives in brackets.
    None for General / text / dates (the report's own format stays)."""
    if not code or code == "General" or "@" in code:
        return None
    first = code.split(";")[0]
    plain = re.sub(r'\\.', "", re.sub(r'"[^"]*"', "", re.sub(r"\[[^\]]*\]", "", first)))
    if re.search(r"[dmyhs]", plain, re.I) and not re.search(r"[0#]", plain):
        return None                                          # a date / time
    num = {"dec": len((re.search(r"\.(0+)", plain) or [None, ""])[1])}
    if "%" in plain:
        num["cat"] = "pct"
    num["sep"] = "in" if "," in plain else "none"
    parts = code.split(";")
    if len(parts) > 1 and "(" in parts[1]:
        num["neg"] = "paren"
    return num


def _letter_to_idx(s):
    n = 0
    for ch in s:
        n = n * 26 + ord(ch) - 64
    return n


def _idx_to_letter(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def formula(text, row):
    """(expression with {@<letter>} for this row's cells, ok). ok is False for anything a calculated column cannot hold."""
    f = str(text or "").lstrip("=").strip()
    if not f or "!" in f or '"' in f or "[" in f:
        return f, False
    bad = []

    def ref(m):
        c0, r0, c1, r1 = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        if r0 != row or (r1 and int(r1) != row):
            bad.append(m.group(0))
            return m.group(0)
        if not c1:
            return "{@" + c0 + "}"
        a, b = sorted((_letter_to_idx(c0), _letter_to_idx(c1)))
        if b - a > 60:
            bad.append(m.group(0))
            return m.group(0)
        return ",".join("{@" + _idx_to_letter(i) + "}" for i in range(a, b + 1))

    # a name followed by "(" is a function; anything else that looks like a cell reference is one
    out = _REF.sub(ref, f)
    fns = {x.upper() for x in re.findall(r"([A-Za-z][A-Za-z0-9_.]*)\s*\(", out)}
    if bad or fns - _FN or re.search(r"[A-Za-z_]", re.sub(r"\{@[A-Z]+\}|[A-Za-z][A-Za-z0-9_.]*\s*\(", "", out)):
        return out, False
    return out, True


def parse(data, sheet=None, name_row=None):
    """{sheets, sheet, nameRow, headRows, freeze, columns: [{col, idx, name, tiers, width, fold, hidden, num, formula, fok}]}"""
    import openpyxl
    if len(data) > MAX_BYTES:
        raise ValueError("The template is larger than 10 MB.")
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=False)
    except Exception as e:  # noqa: BLE001
        raise ValueError(f"Not a readable Excel workbook (.xlsx / .xlsm): {str(e)[:160]}")
    ws = wb[sheet] if sheet and sheet in wb.sheetnames else wb.active
    maxr, maxc = min(ws.max_row or 1, 60), min(ws.max_column or 1, 400)
    box = {}                                               # (row, col) -> its merged range (r0, c0, r1, c1)
    for mr in ws.merged_cells.ranges:
        if mr.min_row > maxr or mr.min_col > maxc:
            continue
        for r in range(mr.min_row, min(mr.max_row, maxr) + 1):
            for c in range(mr.min_col, min(mr.max_col, maxc) + 1):
                box[(r, c)] = (mr.min_row, mr.min_col, mr.max_row, mr.max_col)
    raw = {}
    for row in ws.iter_rows(min_row=1, max_row=maxr, max_col=maxc):
        for cell in row:
            if cell.value is not None:
                raw[(cell.row, cell.column)] = cell

    def val(r, c):
        b = box.get((r, c))
        cell = raw.get((b[0], b[1]) if b else (r, c))
        return cell.value if cell is not None else None

    # the column-name row: the freeze pane's last heading row, else the row with the most different heading texts
    fr_row, fr_col = 0, 0
    if ws.freeze_panes:
        m = re.match(r"([A-Z]+)(\d+)", str(ws.freeze_panes))
        if m:
            fr_col, fr_row = _letter_to_idx(m.group(1)) - 1, int(m.group(2)) - 1

    def distinct(r):
        return len({_txt(val(r, c)) for c in range(1, maxc + 1)} - {""})
    if not name_row:
        if fr_row and distinct(fr_row) >= 2:
            name_row = fr_row
        else:
            best = max(range(1, min(maxr, 30) + 1), key=lambda r: (distinct(r), r), default=1)
            name_row = best
    name_row = max(1, min(int(name_row), maxr))
    used = [c for c in range(1, maxc + 1) if _txt(val(name_row, c))]
    if not used:
        raise ValueError(f"Row {name_row} of sheet {ws.title} has no column names - pick the row that holds them.")
    lo, hi = used[0], used[-1]
    # the heading bands: the rows right above the names that hold text over the used columns
    bands = []
    r = name_row - 1
    while r >= 1 and any(_txt(val(r, c)) for c in range(lo, hi + 1)):
        b = {box.get((r, c)) for c in range(lo, hi + 1)}
        whole = len(b) == 1 and None not in b and (hi - lo) > 2          # one merged cell over everything = the title
        if not whole:
            bands.insert(0, r)
        r -= 1
    bands = bands[-2:]
    dims = {}
    for _k, d in ws.column_dimensions.items():
        for c in range((d.min or 0), (d.max or 0) + 1):
            if lo <= c <= hi:
                dims[c] = d
    data_row = name_row + 1
    cols = []
    for c in range(lo, hi + 1):
        name = _txt(val(name_row, c))
        if not name:
            continue                                       # a spacer column
        tiers = []
        nb = box.get((name_row, c))
        for br in bands:
            b = box.get((br, c))
            if b and nb and b == nb:
                continue                                   # the name's own cell, merged down from the bands
            t = _txt(val(br, c))
            if t:
                tiers.append(t)
        d = dims.get(c)
        width = round(d.width * 7 + 5) if d is not None and d.width else None
        cell = raw.get((data_row, c)) or ws.cell(data_row, c)   # a formatted empty cell still carries its number format
        f, fok = (None, False)
        if cell is not None and isinstance(cell.value, str) and cell.value.startswith("="):
            f, fok = formula(cell.value, data_row)
        cols.append({"col": _idx_to_letter(c), "idx": c, "name": name, "tiers": tiers[-2:], "width": width,
                     "fold": bool(d is not None and (d.outline_level or 0) > 0), "hidden": bool(d is not None and d.hidden),
                     "num": numfmt(cell.number_format) if cell is not None else None, "formula": f, "fok": fok})
    return {"sheets": wb.sheetnames, "sheet": ws.title, "nameRow": name_row, "headRows": bands, "freeze": fr_col,
            "columns": cols}
