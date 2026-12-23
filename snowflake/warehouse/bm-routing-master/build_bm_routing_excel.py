"""BM ROUTING MASTER (Pulse master bm-routing-master, PULSE.V_MST_BM_ROUTING_MASTER) -> Excel-styled xlsx + full-page HTML."""
import json, sys, html
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

rows = json.load(open(sys.argv[1]))
cols = ["SEQ","LOB","DEPT","SUB_DEPT","ROUTING_TYPE","MACRO_ROUTING","MICRO_ROUTING"]

wb = Workbook(); ws = wb.active; ws.title = "BM ROUTING MASTER"
thin = Side(style="thin", color="BFBFBF"); bd = Border(left=thin, right=thin, top=thin, bottom=thin)
ws.append(cols)
for c in ws[1]:
    c.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor="217346"); c.border = bd
    c.alignment = Alignment(horizontal="center", vertical="center")
for r in rows:
    ws.append([int(r["SEQ"])] + [r[k] for k in cols[1:]])
band = PatternFill("solid", fgColor="E2EFDA")
for i, row in enumerate(ws.iter_rows(min_row=2), start=2):
    for c in row:
        c.font = Font(name="Calibri", size=11); c.border = bd
        if i % 2 == 0: c.fill = band
    row[0].alignment = Alignment(horizontal="center")
for j, k in enumerate(cols, 1):
    w = max(len(k), *(len(str(r[k])) for r in rows)) + 4
    ws.column_dimensions[get_column_letter(j)].width = w
ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
wb.save("BM_ROUTING_MASTER.xlsx")

# full-page Excel-look HTML
letters = [get_column_letter(i) for i in range(1, len(cols)+1)]
th = "".join(f"<th>{l}</th>" for l in letters)
hdr = "".join(f"<td class='h'>{c}</td>" for c in cols)
body = "".join(
    f"<tr><th class='rn'>{n}</th>" + "".join(
        f"<td class='{'num' if k=='SEQ' else ''}'>{html.escape(str(r[k]))}</td>" for k in cols) + "</tr>"
    for n, r in enumerate(rows, start=2))
page = open("template.html", encoding="utf-8").read() \
    .replace("{{LETTERS}}", th).replace("{{HDR}}", hdr).replace("{{BODY}}", body) \
    .replace("{{N}}", str(len(rows)))
open("bm_routing_master.html", "w", encoding="utf-8").write(page)
print("ok", len(rows))
