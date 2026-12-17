"""ZSTODO5 picklist engine - port of ZMM_STO_DO_SPLIT_ROU5 (PRD version, TR S4DK928022).

Plans STO lines, bin picks (TO items) and DO chunks. Posts nothing.
Differences from PRD (deliberate, safe for single-DC files which is normal usage):
  * stock pool, stock cap and section map are kept per source DC
    (PRD mixes DCs by article when one file holds several DCs).
"""
from __future__ import annotations

from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field


@dataclass
class Quant:
    werks: str
    matnr: str
    lgtyp: str
    lgpla: str
    lgber: str
    verme: float
    seq: str = ""       # ZWM_BIN_SORTING.SORT (HHT walk order); blank = no entry
    wdatu: str = ""     # LQUA-WDATU GR date YYYYMMDD of the quant; blank = no date


def norm_wdatu(v) -> str:
    """LQUA-WDATU -> 'YYYYMMDD', or '' when missing / 00000000."""
    v = str(v or "").strip().replace("-", "")[:8]
    return v if len(v) == 8 and v.isdigit() and int(v) > 0 else ""


def fifo_key(q):
    """FIFO bin order for expiry categories: no GR date first, then oldest GR date, then bin sequence."""
    return (q.wdatu != "", q.wdatu, q.seq, q.lgpla)


@dataclass
class StoLine:
    ebelp: int
    matnr: str
    req_qty: float      # uploaded (collected)
    qty: float          # after stock cap = STO qty
    picked: float = 0   # allocated to bins
    planned: float = 0  # on DOs that survive P_QTY
    srno: int = 0       # first serial no of this line in the upload


@dataclass
class Sto:
    no: int
    lifnr: str
    store: str
    plant: str          # hub when hub routing, else store
    alloc_d: str
    alloc_n: str
    sale_d: str
    abatch: str
    lines: list = field(default_factory=list)

    @property
    def key(self):
        return (self.lifnr, self.store, self.alloc_d, self.alloc_n, self.sale_d, self.abatch)


@dataclass
class Pick:
    sto_no: int
    ebelp: int
    matnr: str
    lgtyp: str
    lgpla: str
    lgber: str
    qty: float
    pass_no: int
    section: str        # merged section, then chunk name
    raw_section: str = ""
    dropped: bool = False
    seq: str = ""
    wdatu: str = ""
    fifo: bool = False


def _fmt(n):
    return int(n) if float(n).is_integer() else round(n, 3)


def cap_to_stock(rows, quants):
    """5.2 collect upload rows, cap each line to remaining stock of (DC, article) in file order."""
    stock = defaultdict(float)
    for q in quants:
        stock[(q.werks, q.matnr)] += q.verme
    collected, first = OrderedDict(), {}
    for r in sorted(rows, key=lambda r: r["srno"]):
        k = (r["lifnr"], r["werks"], r["alloc_d"], r["alloc_n"], r["sale_d"], r["abatch"], r["matnr"])
        collected[k] = collected.get(k, 0) + r["qty"]
        first.setdefault(k, r["srno"])
    out, dropped = [], []
    for k, qty in collected.items():
        sk = (k[0], k[6])
        avail = stock[sk]
        if avail <= 0:
            dropped.append((k, qty, first[k]))
            continue
        take = min(qty, avail)
        stock[sk] -= take
        out.append((k, qty, take, first[k]))
    return out, dropped


def build_stos(capped, hub_map, hub_routing):
    stos = OrderedDict()
    for k, req, qty, srno in sorted(capped, key=lambda x: (x[0][0], x[0][1], x[0][2], x[0][3], x[0][6])):
        skey = k[:6]
        if skey not in stos:
            plant = hub_map.get(k[1], k[1]) if hub_routing else k[1]
            stos[skey] = Sto(len(stos) + 1, k[0], k[1], plant, k[2], k[3], k[4], k[5])
        sto = stos[skey]
        sto.lines.append(StoLine(10 * (len(sto.lines) + 1), k[6], req, qty, srno=srno))
    return list(stos.values())


def allocate(sto, pool, pack, msa_map, by_bin, fifo_arts=frozenset()):
    """5.3 two-pass allocation; mutates the shared pool of this DC.
    FIFO articles (expiry categories): bins in fifo_key order and no pack rule (oldest bin is never skipped)."""
    if by_bin:
        pool.sort(key=lambda q: (q.lgpla, q.matnr))
    else:
        pool.sort(key=lambda q: (-q.verme, q.lgpla, q.matnr))
    need = {l.ebelp: l.qty for l in sto.lines}
    picks = []
    for pass_no in (1, 2):
        for line in sto.lines:
            if need[line.ebelp] <= 0:
                continue
            is_fifo = line.matnr in fifo_arts
            pk = (pack.get(line.matnr) or 1) if pass_no == 1 and not is_fifo else 1
            cands = sorted((q for q in pool if q.matnr == line.matnr), key=fifo_key) if is_fifo else pool
            for q in cands:
                if q.matnr != line.matnr or q.verme <= 0:
                    continue
                n = need[line.ebelp]
                done = False
                if n < q.verme:
                    if n >= pk or pass_no == 2:
                        take, done = n, True
                    else:
                        take = 0
                elif n == q.verme:
                    take, done = n, True
                else:
                    take = q.verme if q.verme % pk == 0 else (q.verme // pk) * pk
                q.verme -= take
                need[line.ebelp] -= take
                if take > 0:
                    sec = msa_map.get(q.lgpla[:2], q.lgpla[:2])
                    picks.append(Pick(sto.no, line.ebelp, line.matnr, q.lgtyp, q.lgpla,
                                      q.lgber, take, pass_no, sec, sec, seq=q.seq, wdatu=q.wdatu, fifo=is_fifo))
                    line.picked += take
                if done:
                    break
            pool[:] = [q for q in pool if q.verme != 0]
    return picks


def split_sections(picks, p_max, p_qty, allow_pct=150):
    """5.5 + 5.6 chunking. Returns (kept OrderedDict name->[Pick], dropped dict)."""
    max_allow = p_max * allow_pct / 100
    by_sec = OrderedDict()
    for p in picks:
        by_sec.setdefault(p.section, []).append(p)
    out = OrderedDict()
    flag = False                        # PRD quirk: survives across sections
    for sec, rows in sorted(by_sec.items()):
        total = sum(r.qty for r in rows)
        if total < p_max:
            out[sec] = rows
            continue
        cnt, cum, remaining, threshold = 0, 0.0, total, p_max
        for r in sorted(rows, key=lambda r: (r.lgpla, r.matnr)):
            if not flag:
                cnt += 1
            name = f"{sec}{cnt:02d}"
            out.setdefault(name, []).append(r)
            r.section = name
            cum += r.qty
            flag = True
            if remaining <= max_allow:
                threshold = max_allow
            if cum >= threshold:
                remaining -= cum
                cum, flag, threshold = 0.0, False, p_max
    kept, dropped = OrderedDict(), OrderedDict()
    for k, v in out.items():
        (kept if sum(r.qty for r in v) >= p_qty else dropped)[k] = v
    for v in dropped.values():
        for r in v:
            r.dropped = True
    return kept, dropped


def plan(rows, quants, pack, msa_maps, hub_map, hub_routing=True, by_bin=False,
         p_qty=10, p_max=400, fifo_arts=frozenset()):
    """Full plan. rows = validated upload rows (dicts). Returns plain dicts for the UI/export."""
    pools = defaultdict(list)
    for q in quants:
        pools[q.werks].append(Quant(**vars(q)))
    capped, nostock = cap_to_stock(rows, [q for p in pools.values() for q in p])
    stos = build_stos(capped, hub_map, hub_routing)

    deliveries, picks_out = [], []
    do_no = 0
    for sto in stos:
        picks = allocate(sto, pools[sto.lifnr], pack, msa_maps.get(sto.lifnr, {}), by_bin, fifo_arts)
        kept, dropped = split_sections(picks, p_max, p_qty)
        line_by_ebelp = {l.ebelp: l for l in sto.lines}
        for name, prs in list(kept.items()) + list(dropped.items()):
            is_dropped = name in dropped
            if not is_dropped:
                do_no += 1
            items = OrderedDict()
            for p in prs:
                items[p.ebelp] = items.get(p.ebelp, 0) + p.qty
                if not is_dropped:
                    line_by_ebelp[p.ebelp].planned += p.qty
            d = dict(do_ref=f"DO-{do_no:04d}" if not is_dropped else "-", sto_no=sto.no,
                     lifnr=sto.lifnr, store=sto.store, plant=sto.plant, section=name,
                     raw_section=prs[0].raw_section, qty=_fmt(sum(p.qty for p in prs)),
                     articles=len(items), bins=len({p.lgpla for p in prs}), to_items=len(prs),
                     status="Dropped (< min qty)" if is_dropped else "Planned",
                     alloc_d=sto.alloc_d, alloc_n=sto.alloc_n)
            deliveries.append(d)
            for p in sorted(prs, key=lambda p: (p.seq, p.lgpla, p.matnr)):
                picks_out.append(dict(do_ref=d["do_ref"], sto_no=sto.no, lifnr=sto.lifnr,
                                      store=sto.store, plant=sto.plant, section=name,
                                      raw_section=p.raw_section, alloc_d=sto.alloc_d,
                                      alloc_n=sto.alloc_n, sale_d=sto.sale_d, abatch=sto.abatch,
                                      src_srno=line_by_ebelp[p.ebelp].srno,
                                      ebelp=p.ebelp, matnr=p.matnr, lgtyp=p.lgtyp, lgpla=p.lgpla,
                                      lgber=p.lgber, qty=_fmt(p.qty), pass_no=p.pass_no, bin_seq=p.seq,
                                      gr_date=(f"{p.wdatu[6:8]}.{p.wdatu[4:6]}.{p.wdatu[0:4]}" if p.wdatu else ""),
                                      pick_rule=("FIFO" + ("" if p.wdatu else " (no GR date)")) if p.fifo else "BIN ORDER",
                                      dest=f"V04 / <{d['do_ref']}>", dropped=is_dropped))

    sto_lines, short = [], []
    for sto in stos:
        for l in sto.lines:
            row = dict(sto_no=sto.no, lifnr=sto.lifnr, store=sto.store, plant=sto.plant,
                       alloc_d=sto.alloc_d, alloc_n=sto.alloc_n, sale_d=sto.sale_d,
                       abatch=sto.abatch, ebelp=l.ebelp, matnr=l.matnr,
                       req_qty=_fmt(l.req_qty), sto_qty=_fmt(l.qty), picked=_fmt(l.picked),
                       planned=_fmt(l.planned), open_qty=_fmt(l.qty - l.planned))
            sto_lines.append(row)
            if l.req_qty - l.planned > 0:
                reason = []
                if l.qty < l.req_qty:
                    reason.append("stock cap")
                if l.picked < l.qty:
                    reason.append("bins short")
                if l.planned < l.picked:
                    reason.append("section under min qty")
                short.append(dict(row, short_qty=_fmt(l.req_qty - l.planned), reason=", ".join(reason)))
    for k, qty, _srno in nostock:
        short.append(dict(sto_no="-", lifnr=k[0], store=k[1], plant="-", alloc_d=k[2], alloc_n=k[3],
                          sale_d=k[4], abatch=k[5], ebelp="-", matnr=k[6], req_qty=_fmt(qty),
                          sto_qty=0, picked=0, planned=0, open_qty=0, short_qty=_fmt(qty),
                          reason="no stock - line not on STO"))

    planned_dos = [d for d in deliveries if d["status"] == "Planned"]
    summary = dict(
        stos=len(stos), deliveries=len(planned_dos),
        to_items=sum(d["to_items"] for d in planned_dos),
        dropped_chunks=len(deliveries) - len(planned_dos),
        req_qty=_fmt(sum(r["qty"] for r in rows)),
        sto_qty=_fmt(sum(l["sto_qty"] for l in sto_lines)),
        planned_qty=_fmt(sum(d["qty"] for d in planned_dos)),
        stores=len({s.store for s in stos}),
    )
    summary["short_qty"] = _fmt(summary["req_qty"] - summary["planned_qty"])
    summary["fill_pct"] = round(100 * summary["planned_qty"] / summary["req_qty"], 1) if summary["req_qty"] else 0
    stos_out = [dict(sto_no=s.no, lifnr=s.lifnr, store=s.store, plant=s.plant, alloc_d=s.alloc_d,
                     alloc_n=s.alloc_n, sale_d=s.sale_d, abatch=s.abatch, lines=len(s.lines),
                     sto_qty=_fmt(sum(l.qty for l in s.lines)),
                     planned=_fmt(sum(l.planned for l in s.lines)),
                     dos=sum(1 for d in planned_dos if d["sto_no"] == s.no)) for s in stos]
    return dict(summary=summary, stos=stos_out, sto_lines=sto_lines, deliveries=deliveries,
                picks=picks_out, short=short)
