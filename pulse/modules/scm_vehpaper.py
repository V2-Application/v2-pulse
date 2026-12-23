"""SCM > SCM > LOG-OPS > MASTER > VEHICLE PAPER DETAILS (23-Dec-2026, V64150: "i need all these folders and data in v2pulse ... create a
folder VEHICLE PAPER DETAILS ... all these folders and datas will be in the cloudflare, just hyperlink them to the belongs folders").

The 9 folders of the Logistics share ...\05-MASTER REPORT\03-VEHICLE PAPER DETAILS (01-VEHICLE RC FILE ... 09-GATE PASS) are folders of
the library (deploy/add_scm_vehicle_papers.sql); each holds one entry that opens /scm-vehicle-papers?f=<NN>: that folder's files
(ACTIVE / OLD sub-folders included), searchable, each with an Open link to its copy in Cloudflare R2 (bucket scm, public r2.dev link,
key vehicle-paper-details/<the share's sub-path>). The file list is pulse/modules/scm_vehpaper.json, written by
snowflake/scm-vehicle-paper/build_manifest.py (which checks every link opens); run it again after new papers are uploaded.
Gate: reports.view (the library decides who sees the folder)."""
import json
import os
import re

from fastapi import APIRouter, Depends

from ..iam.context import Ctx
from ..web import require

API, PAGE = "/api/v1/scm-vehicle-papers", "/scm-vehicle-papers"
MANIFEST = os.path.join(os.path.dirname(__file__), "scm_vehpaper.json")
VIEW = require("reports.view")
router = APIRouter(prefix=API)

_VEH = re.compile(r"([A-Z]{2})(\d{1,2})([A-Z]{0,3})(\d{4})")
_CACHE = {}


def _vehicle(name):
    """The vehicle number in a file name (HR55AQ1591.pdf, BR-01-GQ-5267.pdf, DL1LAR2340 - RC.jpg), else ''."""
    s = re.sub(r"[^A-Z0-9]", "", os.path.splitext(name)[0].upper())
    m = _VEH.search(s)
    return "".join(m.groups()) if m else ""


def _load():
    mt = os.path.getmtime(MANIFEST)
    if _CACHE.get("mt") != mt:
        with open(MANIFEST, encoding="utf-8") as fh:
            man = json.load(fh)
        base, pre = man["base"], man["prefix"]
        from urllib.parse import quote
        out = []
        for f in man["folders"]:
            rows = []
            for x in f["files"]:
                parts = x["p"].split("/")
                sub = "/".join(parts[:-1])
                rows.append({"vehicle": _vehicle(parts[-1]), "file": parts[-1], "sub": sub,
                             "status": "OLD" if re.search(r"\bOLD\b", sub, re.I) else ("ACTIVE" if re.search(r"ACTIVE", sub, re.I) else ""),
                             "type": os.path.splitext(parts[-1])[1].lstrip(".").upper(), "size": x["size"], "mtime": x["mtime"],
                             "url": base + "/" + "/".join(quote(p, safe="") for p in (pre + f["name"] + "/" + x["p"]).split("/"))})
            rows.sort(key=lambda r: ({"ACTIVE": 0, "": 1, "OLD": 2}[r["status"]], r["vehicle"] or "~", r["file"]))   # ACTIVE first
            out.append({"key": f["key"], "name": f["name"], "title": re.sub(r"^\d+-", "", f["name"]).strip(), "rows": rows})
        _CACHE.update(mt=mt, data={"built_at": man.get("built_at"), "source": man.get("share"), "folders": out})
    return _CACHE["data"]


@router.get("")
def folders(ctx: Ctx = Depends(VIEW)):
    d = _load()
    return {"built_at": d["built_at"], "source": d["source"],
            "folders": [{"key": f["key"], "name": f["name"], "title": f["title"], "count": len(f["rows"])} for f in d["folders"]]}


@router.get("/{key}")
def files(key: str, ctx: Ctx = Depends(VIEW)):
    for f in _load()["folders"]:
        if f["key"] == key:
            return f
    from fastapi import HTTPException
    raise HTTPException(404, "No such folder")
