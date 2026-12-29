"""The Detail download over 10 lakh rows (29-Dec-2026, Nikhil: Rolling Gap by store and maj-cat has 28,99,571 rows and Excel's sheet
holds 10,48,576): the rows go over several sheets of one file.

xlsxwriter makes the workbook with its headings, widths and formats and ONE sample row; here that row is replaced by the real ones.
They are written a column at a time by pyarrow (outside Python's lock, so the site stays responsive) and sent while they are made:
nothing waits for the whole file, neither the server's memory nor the proxy in front of it."""
import re
import time
import zipfile

SHEET_ROWS, MAX_ROWS = 1_000_000, 5_000_000
STALE_S = 180
_BUSY = {"at": 0.0}
_BAD = "[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]"


def busy() -> bool:
    return time.time() - _BUSY["at"] < STALE_S


def sheets(n, cols):
    """(how many sheets, rows in each): 10 lakh rows, fewer when the sheet is so wide that its file part would pass 2 GB."""
    per = min(SHEET_ROWS, 30_000_000 // max(1, cols))
    return -(-n // per), per


class _Out:
    """Where the zip writes to: what has come in is taken out again after every batch."""
    def __init__(self):
        self.parts = []

    def write(self, b):
        self.parts.append(bytes(b))
        return len(b)

    def flush(self):
        pass

    def take(self):
        b, self.parts = b"".join(self.parts), []
        return b


def _col(j):
    s, j = "", j + 1
    while j:
        j, r = divmod(j - 1, 26)
        s = chr(65 + r) + s
    return s


def _cells(arr, j, style, factor, blank, value, nums):
    """One column's cells as text: '<c r="A' + row number + '" s="1"><v>12.5</v></c>', empty text where the cell stays empty.
    factor None = a store / product column (text stays text), else a value column: divided by it, blank = "zero" / "dash" / None."""
    import pyarrow as pa
    import pyarrow.compute as pc
    head = f'<c r="{_col(j)}'
    st = f' s="{style}"' if style else ""
    whole = pa.types.is_integer(arr.type) or pa.types.is_floating(arr.type) or pa.types.is_decimal(arr.type) and arr.type.scale == 0
    if factor is not None and not (whole or pa.types.is_decimal(arr.type)):   # a value column that came as text: as the small download reads it
        arr, whole = pa.array([value(v) for v in arr.to_pylist()], pa.float64()), True
    if factor is not None or whole:
        x = pc.cast(arr, pa.float64(), safe=False)
        x = pc.if_else(pc.is_finite(x), x, None)
        if factor is not None:
            x = pc.fill_null(x, 0.0) if blank == "zero" else x
            x = pc.divide(x, factor) if factor != 1 else x
        t = pc.binary_join_element_wise(head, nums, f'"{st}><v>', pc.cast(x, pa.string()), "</v></c>", "")
        dash = f'"{st} t="inlineStr"><is><t>–</t></is></c>'
        return pc.if_else(pc.is_valid(t), t, pc.binary_join_element_wise(head, nums, dash, "")) if factor is not None and blank == "dash" else pc.fill_null(t, "")
    s = pc.utf8_slice_codeunits(pc.replace_substring_regex(pc.cast(arr, pa.string()), _BAD, ""), 0, 32000)
    s = pc.if_else(pc.equal(s, ""), None, s)
    for a, b in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;")):
        s = pc.replace_substring(s, a, b)
    return pc.fill_null(pc.binary_join_element_wise(head, nums, f'"{st} t="inlineStr"><is><t xml:space="preserve">', s, "</t></is></c>", ""), "")


def _rows(batch, first, cols, value):
    """A record batch as sheet rows, the first one at row number `first`. cols = [(column in the batch, place on the sheet, style, factor, blank)]."""
    import pyarrow as pa
    import pyarrow.compute as pc
    nums = pc.cast(pa.array(range(first, first + batch.num_rows), pa.int64()), pa.string())
    cells = [_cells(batch.column(i), j, style, factor, blank, value, nums) for i, j, style, factor, blank in cols]
    t = pc.binary_join_element_wise('<row r="', nums, '">', *cells, "</row>", "")
    return b"".join(x.encode("utf-8") for x in t.to_pylist())


def stream(template, batches, cols, first, per, value, close):
    """The finished file in pieces. template = the workbook (bytes) whose first sheet ends with the sample row, at row number `first`, and whose
    other sheets are empty; batches = the rows as pyarrow tables / record batches; close() is called at the end, also after an error."""
    out = _Out()
    _BUSY["at"] = time.time()
    try:
        src = zipfile.ZipFile(template)
        xml = src.read("xl/worksheets/sheet1.xml").decode("utf-8")
        at = xml.index(f'<row r="{first}"')
        head, sample, tail = xml[:at], xml[at:xml.index("</sheetData>", at)], xml[xml.index("</sheetData>", at):]
        style = {m[1]: m[2] for m in re.finditer(r'<c r="([A-Z]+)\d+"(?: s="(\d+)")?', sample)}
        cols = [(i, j, style.get(_col(j)), factor, blank) for i, j, factor, blank in cols]
        names = sorted((x for x in src.namelist() if x.startswith("xl/worksheets/sheet")), key=lambda x: int(re.sub(r"\D", "", x)))

        def flow():
            for b in batches:
                for r in b.to_batches(max_chunksize=20_000) if hasattr(b, "to_batches") else [b]:
                    for k in range(0, r.num_rows, 20_000):
                        yield r.slice(k, 20_000)
        rows, left = flow(), None
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            for x in src.namelist():
                if x not in names:
                    z.writestr(x, src.read(x))
            for i, x in enumerate(names):
                with z.open(x, "w") as f:
                    f.write(re.sub(r'<dimension ref="[^"]*"/>', "", head if not i else head.replace(' tabSelected="1"', "")).encode("utf-8"))
                    done = 0
                    while done < per:
                        b = left if left is not None else next(rows, None)
                        left = None
                        if b is None:
                            break
                        if b.num_rows > per - done:
                            b, left = b.slice(0, per - done), b.slice(per - done)
                        f.write(_rows(b, first + done, cols, value))
                        done += b.num_rows
                        _BUSY["at"] = time.time()
                        yield out.take()
                    f.write(tail.encode("utf-8"))
                yield out.take()
        yield out.take()
    finally:
        _BUSY["at"] = 0.0
        close()
