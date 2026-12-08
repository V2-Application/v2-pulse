"""Screenshot the page in headless Edge without a server: cockpit.html + cockpit.js inlined into a file, fetch() stubbed with
the responses check_api.py saved in tests/out. One PNG per scenario, desktop and phone width."""
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
PAGE = HERE.parents[2] / "pulse" / "bm"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

cockpit = json.loads((OUT / "cockpit.json").read_text(encoding="utf-8"))
items = {k: json.loads((OUT / f"drill_{k}_item.json").read_text(encoding="utf-8")) for k in ("PO_RED", "VND_OTD", "AGED_180", "TNA_GAP")}
acts = json.loads((OUT / "actions.json").read_text(encoding="utf-8"))
# pretend one action is open on the first PO and the cockpit counts include it
po0 = items["PO_RED"]["rows"][0]
po0["action"] = {"id": 1, "owner_code": "V10002", "owner_name": "RAVI KUMAR", "due_date": "2026-11-20", "note": "Chase vendor", "overdue": True}
cockpit["data"]["actions"] = {"open": 3, "overdue": 1, "due_week": 2, "done_week": 1, "by_kpi": {"PO_RED": {"open": 2, "overdue": 1}, "TNA_GAP": {"open": 1, "overdue": 0}}}

STUB = """<script>
window.__D = %s;
window.fetch = function (u) {
  const url = new URL(u, 'http://x');
  const p = url.pathname, q = url.searchParams, D = window.__D;
  let body;
  if (p === '/api/v1/bm/cockpit') body = D.cockpit;
  else if (p === '/api/v1/bm/cockpit/drill') {
    const k = D.cockpit.data.kpis.find(x => x.kpi === q.get('kpi'));
    if (q.get('lvl') === 'ITEM') body = { data: D.items[q.get('kpi')] || { rows: [] } };
    else body = { data: { rows: (q.get('lvl') === 'DIV' ? k.divs : k.divs.map(r => ({ ...r, code: r.code + '_MJ', mj: r.code + '_MJ', div: q.get('div') }))).map(r => ({ ...r, action: null })) } };
  } else if (p === '/api/v1/bm/actions') body = D.acts;
  else if (p === '/api/v1/bm/owners') body = { data: [{ emp_code: 'V10002', display_name: 'RAVI KUMAR', designation: 'Merchandiser', hr_department: 'B&M' }] };
  return Promise.resolve({ status: 200, ok: true, json: () => Promise.resolve(JSON.parse(JSON.stringify(body))) });
};
</script>"""

SCEN = {
    "main": "",
    "drill_div": "document.querySelector('.tile[data-kpi=PO_RED]').click();",
    "drill_item": "document.querySelector('.tile[data-kpi=PO_RED]').click(); setTimeout(()=>{document.querySelector('tr.drill').click(); setTimeout(()=>{document.querySelector('tr.drill').click();},150)},150);",
    "vendor_item": "document.querySelector('.tile[data-kpi=VND_OTD]').click(); setTimeout(()=>{document.querySelector('tr.drill').click(); setTimeout(()=>{document.querySelector('tr.drill').click();},150)},150);",
    "assign": "document.querySelector('.tile[data-kpi=TNA_GAP]').click(); setTimeout(()=>{document.querySelector('button[data-assign]').click(); const o=document.getElementById('aowner'); o.value='ravi'; o.dispatchEvent(new Event('input')); },200);",
    "actions": "document.getElementById('actBtn').click();",
    "stkpr": "document.querySelector('.tile[data-kpi=STK_VS_PR]').click(); setTimeout(()=>{document.querySelector('tr.drill').click();},200);",
}


def build(name, js):
    html = (PAGE / "cockpit.html").read_text(encoding="utf-8")
    script = (PAGE / "cockpit.js").read_text(encoding="utf-8")
    data = json.dumps({"cockpit": cockpit, "items": items, "acts": acts})
    run = f"<script>setTimeout(function(){{ {js} }}, 300);</script>" if js else ""
    html = html.replace('<script src="/bm/cockpit.js"></script>', STUB % data + "<script>" + script + "</script>" + run)
    f = OUT / f"render_{name}.html"
    f.write_text(html, encoding="utf-8")
    return f


for name, js in SCEN.items():
    f = build(name, js)
    for w, h, tag in ((1440, 1500, "d"), (390, 1700, "m")):
        if tag == "m" and name not in ("main", "drill_item", "assign"):
            continue
        png = OUT / f"{name}_{tag}.png"
        target = f
        if tag == "m":   # headless Edge never lays out below ~500 px: frame the page at phone width instead
            target = OUT / f"frame_{name}.html"
            target.write_text(f'<!doctype html><body style="margin:0;background:#888"><iframe src="{f.name}" style="width:{w}px;height:{h}px;border:0;background:#fff"></iframe>', encoding="utf-8")
            w = 520
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", f"--window-size={w},{h}",
                        "--virtual-time-budget=4000", f"--screenshot={png}", target.as_uri()], capture_output=True, timeout=90)
        print(png.name, png.exists() and png.stat().st_size)
sys.exit(0)
