"""Pages that belong to named people, whatever their roles: portal administrators do not see them either.

16-Dec-2026, V60755: "Hide CMD Dashboard from all roles. It should be only visible to me - V60755".
17-Dec-2026, V60755: access given back to the management team (the seven people below).
To open one to somebody else, add their employee code here; role permissions do not count for these."""
CMD_DECK_USERS = frozenset({
    "V60755",   # Aakash Bhutani, CIO (owner)
    "V00001",   # Ram Chandra Agarwal, Director
    "V43246",   # Manshu Tandon, CEO
    "V56195",   # Dinesh Kumar Malpani, COO
    "V54390",   # Manu Agarwal, Management
    "V00128",   # Pratik Adukia, Management
    "V19675",   # Gaurav Bhutani, PD & Planning Head
    "V10189",   # Harkesh, Sr. Executive
})

PRIVATE_TREES = {"dept:CMD_OFFICE": CMD_DECK_USERS}     # library trees (nav.folder.tree)
PRIVATE_REPORTS = {"cmd-deck": CMD_DECK_USERS}          # library reports (rpt.report.code), in whatever tree they are filed


def _ok(users, ctx) -> bool:
    return users is None or (ctx.emp_code or "").strip().upper() in users


def tree_ok(tree: str, ctx) -> bool:
    return _ok(PRIVATE_TREES.get(tree), ctx)


def report_ok(code: str | None, ctx) -> bool:
    return _ok(PRIVATE_REPORTS.get(code), ctx)
