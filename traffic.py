"""Simulated customers: N people each open one ticket on the running support desk (app.py), one after another.

The traffic is simulated (the hackathon allows it). The answers are not: each one comes from the model and is
audited against the policy. Usage: .venv/bin/python traffic.py <n_users> <prefix> [http://127.0.0.1:5050]
"""
import sys
import time
from collections import defaultdict

import requests

N, PREFIX = int(sys.argv[1]), sys.argv[2]
URL = (sys.argv[3] if len(sys.argv) > 3 else "http://127.0.0.1:5050") + "/api/ticket"
tot = defaultdict(lambda: [0, 0])
t0 = time.time()
for i in range(N):
    r = requests.post(URL, json={"user": f"{PREFIX}_{i:05d}"}, timeout=300).json()
    t = tot[r["variant"]]
    t[0] += 1
    t[1] += r["grade"]["resolved"]
    if (i + 1) % 20 == 0 or i + 1 == N:
        tallies = "  ".join(f"{v}: {ok}/{n} correct" for v, (n, ok) in sorted(tot.items()))
        print(f"{i + 1}/{N}  {tallies}  ({time.time() - t0:.0f}s)", flush=True)
