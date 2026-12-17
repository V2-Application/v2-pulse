"""Push the dataset (Aging days label) + dashboard with the 'Aging by gate entry date' visual on page 3, then test.
Asks for emp code / V2 Parivar password if env PE / PP are not set (password never stored)."""
import getpass
import os

if not os.environ.get("PE"):
    os.environ["PE"] = input("Emp code: ")
if not os.environ.get("PP"):
    os.environ["PP"] = getpass.getpass("V2 Parivar password: ")

import register_ge_grc_pending_pulse as reg  # noqa: E402

reg.dataset()
d = reg.dashboard()
reg.test(d)
print("dashboard", f"{reg.pulse.B}/reports/dynamic/{d}?page=3")
