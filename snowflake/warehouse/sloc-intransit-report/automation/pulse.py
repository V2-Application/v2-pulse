"""V2Pulse API client. Login with env PE (emp code) / PP (V2 Parivar password; never stored)."""
import os, sys, json, requests
B = "https://v2pulse.v2retail.com"   # 08-12-2026: https (port 8875 now refused); 19-11-2026 was http :8875
s = requests.Session()
import time
for _i in range(12):   # V2 Parivar sometimes answers 503 "not responding" for a minute
    _r = s.post(B + "/auth/parivar/login", json={"emp_code": os.environ["PE"], "password": os.environ["PP"]})
    if _r.status_code != 503:
        break
    time.sleep(20)
if _r.status_code != 200:
    _r = s.post(B + "/auth/local/login", json={"emp_code": os.environ["PE"], "password": os.environ["PP"]})
_r.raise_for_status()
for _c in s.cookies:   # server marks cookies Secure but is served over http -> requests would not send them
    _c.secure = False
s.headers["X-CSRF-Token"] = s.cookies.get("pulse_csrf", "")


def call(method, path, body=None):
    r = s.request(method, B + path, json=body)
    print(method, path, r.status_code)
    try:
        return r.json()
    except Exception:
        return r.text[:2000]


if __name__ == "__main__":
    m, p = sys.argv[1], sys.argv[2]
    body = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
    print(json.dumps(call(m, p, body), indent=1, default=str)[:6000])
