"""First run only: make local secrets, wait for Flagsmith, create the local admin user, save its API token.

Everything stays on this machine: .env and .token are gitignored. No Flagsmith Cloud account is needed.
"""
import os, secrets, sys, time
import requests

API = os.environ.get("FLAGSMITH_API", "http://localhost:8000/api/v1")
if not os.path.exists(".env"):
    with open(".env", "w") as f:
        f.write(f"DJANGO_SECRET_KEY={secrets.token_urlsafe(40)}\nWAREHOUSE_CREDENTIALS_SECRET={secrets.token_urlsafe(32)}\n"
                f"ADMIN_EMAIL=admin@trailhead.local\nADMIN_PASSWORD={secrets.token_urlsafe(18)}\n")
    print("wrote .env (start the stack now: docker compose up -d) ")
    if "--env-only" in sys.argv:
        sys.exit(0)
env = dict(l.strip().split("=", 1) for l in open(".env") if "=" in l)
for _ in range(120):
    try:
        if requests.get(API.replace("/api/v1", "/health"), timeout=3).ok:
            break
    except requests.RequestException:
        pass
    time.sleep(2)
else:
    sys.exit("Flagsmith did not come up on " + API)
if os.path.exists(".token"):
    print(".token already there"); sys.exit(0)
r = requests.post(f"{API}/auth/users/", json={"email": env["ADMIN_EMAIL"], "password": env["ADMIN_PASSWORD"],
                  "re_password": env["ADMIN_PASSWORD"], "first_name": "Local", "last_name": "Admin", "sign_up_type": "NO_INVITE"})
if r.status_code not in (200, 201):
    r = requests.post(f"{API}/auth/login/", json={"email": env["ADMIN_EMAIL"], "password": env["ADMIN_PASSWORD"]})
r.raise_for_status()
open(".token", "w").write(r.json()["key"])
print("local admin ready, token saved to .token")
