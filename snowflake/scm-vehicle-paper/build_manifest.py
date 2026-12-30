r"""SCM > LOG-OPS > MASTER > VEHICLE PAPER DETAILS (23-Dec-2026, V64150): the file list behind the library's 9 folders.

The Logistics share \\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\05-MASTER REPORT\03-VEHICLE PAPER DETAILS (its top-level
"00- OLD" left out) was uploaded on 22-Dec-2026 to Cloudflare R2, bucket scm (account "Akash@v2kart.com's Account"), under
vehicle-paper-details/<the share's own sub-path>; the bucket's public r2.dev link was switched on 23-Dec-2026.

This reads the share, checks every file opens on the public link (HEAD 200) and writes pulse/modules/scm_vehpaper.json, which
/api/v1/scm-vehicle-papers serves. Run it again after new papers are uploaded to the bucket (same keys as the share):
    python snowflake/scm-vehicle-paper/build_manifest.py
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SHARE = r"\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\05-MASTER REPORT\03-VEHICLE PAPER DETAILS"
BASE = "https://pub-e089280a32b24f03916b649d854b17d8.r2.dev"
PREFIX = "vehicle-paper-details/"
SKIP = {"00- OLD"}
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "pulse", "modules", "scm_vehpaper.json")


def url(key):
    return BASE + "/" + "/".join(urllib.parse.quote(p, safe="") for p in key.split("/"))


def head(key):
    # r2.dev refuses Python's default client name (403), so a browser-style one
    req = urllib.request.Request(url(key), method="HEAD", headers={"User-Agent": "Mozilla/5.0 (link check)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:  # noqa: BLE001
        return 0


def main():
    folders, keys = [], []
    for name in sorted(os.listdir(SHARE)):
        top = os.path.join(SHARE, name)
        if name in SKIP or not os.path.isdir(top):
            continue
        files = []
        for root, _dirs, fnames in os.walk(top):
            for fn in sorted(fnames):
                if fn.lower() in ("thumbs.db", "desktop.ini") or fn.startswith("~$"):
                    continue
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, top).replace("\\", "/")
                st = os.stat(full)
                key = PREFIX + name + "/" + rel
                files.append({"p": rel, "size": st.st_size,
                              "mtime": dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"), "key": key})
                keys.append(key)
        folders.append({"key": name.split("-", 1)[0], "name": name, "files": files})

    with ThreadPoolExecutor(16) as ex:
        codes = dict(zip(keys, ex.map(head, keys)))
    bad = [k for k, c in codes.items() if c != 200]
    for f in folders:
        for x in f["files"]:
            x["ok"] = codes[x["key"]] == 200
            del x["key"]
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"base": BASE, "prefix": PREFIX, "share": SHARE, "built_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
                   "folders": folders}, fh, ensure_ascii=False, indent=1)
    print("folders %d, files %d, not opening %d" % (len(folders), len(keys), len(bad)))
    for k in bad[:30]:
        print("  NOT OPENING (%s): %s" % (codes[k], k))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
