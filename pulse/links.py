"""19-Nov-2026: V2Pulse is served only on v2pulse.v2retail.com; the DataCenter host names are blocked (web.py).
Report SQL still builds drill links as http://datacenter.v2rd.com:8875/..., so result cells holding such a link
are turned into a V2Pulse path (/masters/view/...), which opens on whatever V2Pulse address the viewer is on."""
import re

_DC_8875 = re.compile(r"^https?://(?:datacenter(?:\.v2rd\.com)?|192\.168\.151\.27|v2pulse\.v2retail\.com):(?:8875|8881)(?=/|$)", re.I)


def local(v):
    if isinstance(v, str) and v[:4].lower() == "http":
        return _DC_8875.sub("", v, count=1) or "/"
    return v


def local_result(result: dict) -> dict:
    """Same result with every DataCenter :8875 link cell made relative."""
    rows = result.get("rows")
    if not rows:
        return result
    return {**result, "rows": [{k: local(v) for k, v in r.items()} if isinstance(r, dict)
                               else [local(v) for v in r] if isinstance(r, (list, tuple)) else r for r in rows]}
