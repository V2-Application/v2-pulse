"""Push the compact (smaller box) GATE ENTRY GRC PENDING dashboard layout to Pulse and test every visual.
Asks for emp code / V2 Parivar password if env PE / PP are not set (password never stored)."""
import getpass
import os

if not os.environ.get("PE"):
    os.environ["PE"] = input("Emp code: ")
if not os.environ.get("PP"):
    os.environ["PP"] = getpass.getpass("V2 Parivar password: ")

import register_ge_grc_pending_pulse as reg  # noqa: E402

d = reg.dashboard()
reg.test(d)
print("dashboard", f"{reg.pulse.B}/reports/dynamic/{d}")
