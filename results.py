"""Ask Flagsmith for the experiment's results and print them (the numbers come from Flagsmith's stats engine).

Usage: .venv/bin/python results.py [--refresh]   (Flagsmith allows one refresh per 5 minutes per experiment)
"""
import json, os, sys, time
import requests

state = json.load(open("state.json"))
B = f"{os.environ.get('FLAGSMITH_API', 'http://localhost:8000/api/v1')}/environments/{state['env_key']}/experiments/{state['experiment']}"
S = requests.Session()
S.headers["Authorization"] = "Token " + open(os.environ.get("FLAGSMITH_TOKEN_FILE", ".token")).read().strip()
before = (S.get(B + "/results/").json().get("results") or {}).get("as_of")
if "--refresh" in sys.argv:
    r = S.post(B + "/results/refresh/")
    if r.status_code == 202:
        t0 = time.time()
        while time.time() - t0 < 90:
            res = S.get(B + "/results/").json().get("results") or {}
            if res.get("as_of") and res["as_of"] != before:
                break
            time.sleep(1)
    else:
        print("refresh:", r.status_code, r.text[:160])
exp = S.get(B + "/").json()
res = S.get(B + "/results/").json().get("results")
print(f"\n{exp['name']}  [{exp['status']}]")
print("Hypothesis:", exp.get("hypothesis"))
if not res or not res.get("payload"):
    sys.exit("no results yet")
names = {}
for m in S.get(f"{B.rsplit('/experiments', 1)[0]}/experiment-metrics/").json().get("results", []):
    names[str(m["id"])] = m["name"]
print("as of", res["as_of"])
for m in res["payload"]["metrics"]:
    print(f"\n{names.get(str(m.get('metric_id', m.get('metric'))), m.get('metric_name', 'metric'))}")
    for arm, s in m["variants"].items():
        print(f"  {arm:10s} users {s['n']:5d}  with event {s['sum']:5.0f}  rate {s['sum'] / s['n']:.1%}")
    for arm, inf in (m.get("inference") or {}).items():
        if inf:
            print(f"  {arm} vs {state.get('control', 'direct')}: lift {inf['lift']:+.1%}, 95% interval [{inf['ci_low']:+.1%}, {inf['ci_high']:+.1%}], chance it beats control {inf['chance_to_win']:.1%}")
        else:
            print(f"  {arm}: still collecting data")
