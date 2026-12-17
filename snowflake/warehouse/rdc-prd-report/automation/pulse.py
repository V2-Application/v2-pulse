import os, sys, json, requests
B = "https://v2pulse.v2retail.com"   # 08-12-2026: https (port 8875 now refused)
s = requests.Session()
r = s.post(B + "/auth/local/login", json={"emp_code": os.environ["PE"], "password": os.environ["PP"]})
r.raise_for_status()
s.headers["X-CSRF-Token"] = s.cookies.get("pulse_csrf", "")
def call(method, path, body=None):
    r = s.request(method, B + path, json=body)
    print(method, path, r.status_code)
    try: return r.json()
    except Exception: return r.text[:2000]
if __name__ == "__main__":
    m, p = sys.argv[1], sys.argv[2]
    body = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
    print(json.dumps(call(m, p, body), indent=1, default=str)[:6000])
