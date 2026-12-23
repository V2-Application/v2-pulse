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
_REF = re.compile(r"(?<![!A-Za-z_.])\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?(?![A-Za-z_(])")   # not Sheet2!A1, not LOG10(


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
    if not f or "[" in f:
        return f, False
    # text ("Y"), another sheet (Sheet2!A1): the same-row references are still marked, so the formula can be kept as it
    # was (download), but it is not a calculated column
    bad = ["text"] if '"' in f or "!" in f else []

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
    if not sheet and wb.active is not None and wb.active.title == MAP_SHEET:
        sheet = wb.sheetnames[0]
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
        nb, prev = box.get((name_row, c)), None
        for br in bands:
            b = box.get((br, c))
            if b and nb and b == nb:
                continue                                   # the name's own cell, merged down from the bands
            if b is not None and b == prev:
                continue                                   # one heading merged down over two band rows
            prev = b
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
    return {"sheets": [s for s in wb.sheetnames if s != MAP_SHEET], "sheet": ws.title, "nameRow": name_row, "headRows": bands,
            "freeze": fr_col, "columns": cols, "ids": id_map(wb)}


# ── DOWNLOAD (21-Dec-2026, Nikhil: "build from Excel template is good, but when a template is already set, download that
# existing template as well") ── the report's layout as on screen, written as a template the upload reads back the same:
# title row (only when there are more than 3 columns - the reader skips a title that spans the sheet), the heading bands
# (merged, two tiers; a one-tier heading merged down over both band rows), the column names, one first row with the
# calculated columns' formulas and every column's number format, widths, Excel column groups ([+] / [-]), freeze panes.
# Sheet "V2Pulse columns" lists each column's V2Pulse id, so an upload of the edited file matches them exactly.
MAP_SHEET = "V2Pulse columns"
_FORMULA_OK = re.compile(r"^[A-Za-z0-9_+\-*/^%(),.<>=\s{}#!$:\"&;]{1,600}$")   # no ' or | (no DDE / external links)


def squash(s):
    return re.sub(r"[^A-Z0-9]+", "", str(s or "").upper().replace("%", "PCT").replace("&", "AND"))


def build(spec):
    """xlsx bytes. spec: {title, freeze, cols: [{id, name, tiers, width, fold, formula ({#i} = the i-th column), num}]}"""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    cols = [c for c in (spec.get("cols") or [])[:400] if isinstance(c, dict) and str(c.get("name") or "").strip()]
    if not cols:
        raise ValueError("No columns to write.")
    n = len(cols)
    tiers = [[" ".join(str(t).split())[:90] for t in (c.get("tiers") or []) if str(t).strip()][:2] for c in cols]
    depth = max((len(t) for t in tiers), default=0)
    wb = Workbook()
    ws = wb.active
    ws.title = re.sub(r"[\[\]:*?/\\]", " ", str(spec.get("sheet") or "TEMPLATE"))[:31] or "TEMPLATE"
    thin = Side(style="thin", color="000000")
    head = dict(font=Font(name="Calibri", size=8, bold=True), fill=PatternFill("solid", fgColor="DBEEF4"),
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
                border=Border(left=thin, right=thin, top=thin, bottom=thin))

    def style(cell):
        for k, v in head.items():
            setattr(cell, k, v)
    top = 1
    if n > 3:
        ws.cell(1, 1, " ".join(str(spec.get("title") or "REPORT TEMPLATE").split())[:120]).font = Font(name="Calibri", size=11, bold=True)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
        top = 2
    name_row = top + depth
    # heading bands: level 0 on the first band row; a column with one tier when others have two: merged down over both
    for lvl in range(depth):
        r, c = top + lvl, 0
        while c < n:
            t = tiers[c]
            if lvl >= len(t):
                c += 1
                continue
            key = t[:lvl + 1]
            e = c
            while e + 1 < n and tiers[e + 1][:lvl + 1] == key and (len(tiers[e + 1]) > lvl + 1) == (len(t) > lvl + 1):
                e += 1
            down = r + (depth - lvl - 1 if len(t) == lvl + 1 else 0)
            ws.cell(r, c + 1, t[lvl])
            for cc in range(c + 1, e + 2):
                for rr in range(r, down + 1):
                    style(ws.cell(rr, cc))
            if e > c or down > r:
                ws.merge_cells(start_row=r, start_column=c + 1, end_row=down, end_column=e + 1)
            c = e + 1
    data_row = name_row + 1
    for i, col in enumerate(cols):
        letter = _idx_to_letter(i + 1)
        cell = ws.cell(name_row, i + 1, " ".join(str(col["name"]).split())[:120])
        style(cell)
        f = col.get("formula")
        dc = ws.cell(data_row, i + 1)
        if f and _FORMULA_OK.match(str(f)):
            dc.value = "=" + re.sub(r"\{#(\d+)\}", lambda m: _idx_to_letter(int(m.group(1)) + 1) + str(data_row), str(f))
        if col.get("num") and isinstance(col["num"], str) and len(col["num"]) < 60:
            dc.number_format = col["num"]
        w = col.get("width")
        if isinstance(w, (int, float)) and w > 0:
            ws.column_dimensions[letter].width = round(max(2.0, (w - 5) / 7), 1)
        if col.get("fold"):
            ws.column_dimensions[letter].outline_level = 1
    ws.row_dimensions[name_row].height = 33
    fz = int(spec.get("freeze") or 0)
    if 0 < fz < n:
        ws.freeze_panes = f"{_idx_to_letter(fz + 1)}{data_row}"
    else:
        ws.freeze_panes = f"A{data_row}"
    mp = wb.create_sheet(MAP_SHEET)
    mp.append(["Column", "Heading", "Name", "V2Pulse id"])
    for i, col in enumerate(cols):
        mp.append([_idx_to_letter(i + 1), " / ".join(tiers[i]), " ".join(str(col["name"]).split()), str(col.get("id") or "")])
    mp.sheet_state = "visible"
    wb.active = 0
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def id_map(wb):
    """{squashed heading + name: V2Pulse id} from the template's "V2Pulse columns" sheet (a downloaded template)."""
    if MAP_SHEET not in wb.sheetnames:
        return {}
    out = {}
    for row in wb[MAP_SHEET].iter_rows(min_row=2, max_col=4, values_only=True):
        _c, h, nm, cid = (list(row) + [None] * 4)[:4]
        if nm and cid and re.match(r"^[A-Za-z0-9_]{1,80}$", str(cid)):
            out[squash(" ".join([x for x in str(h or "").split(" / ") if x] + [str(nm)]))] = str(cid)
    return out
