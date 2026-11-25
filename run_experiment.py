"""The same traffic without the web server: each simulated customer's ticket goes straight through service.handle.

Usage: .venv/bin/python run_experiment.py <n_users> [prefix]   (log: runs/<prefix>.jsonl)
"""
import json
import logging
import os
import sys
import time
from collections import defaultdict

from service import client, handle

logging.basicConfig(level=logging.WARNING)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
PREFIX = sys.argv[2] if len(sys.argv) > 2 else "user"
fs = client(json.load(open("state.json")))
os.makedirs("runs", exist_ok=True)
tot = defaultdict(lambda: [0, 0])
t0 = time.time()
for i in range(N):
    r = handle(fs, f"{PREFIX}_{i:05d}", f"runs/{PREFIX}.jsonl")
    t = tot[r["variant"]]
    t[0] += 1
    t[1] += r["grade"]["resolved"]
    if (i + 1) % 20 == 0 or i + 1 == N:
        fs.flush_events()
        tallies = "  ".join(f"{v}: {ok}/{n} correct" for v, (n, ok) in sorted(tot.items()))
        print(f"{i + 1}/{N}  {tallies}  ({time.time() - t0:.0f}s)", flush=True)
fs.flush_events()
fs.close()
