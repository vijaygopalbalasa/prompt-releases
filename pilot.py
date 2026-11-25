"""Pilot, not part of the experiment: run both prompts on the same N tickets to check the plumbing and timing."""
import sys, zlib
from collections import defaultdict
from agent import answer
from policy import decide, grade
from tickets import make
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
stats = defaultdict(lambda: {"n": 0, "ok": 0, "over": 0.0, "sec": 0.0})
for i in range(N):
    f, msg = make(f"pilot_{i}")
    exp = decide(f)
    for v in ("direct", "rule_first"):
        a = answer(v, msg, seed=zlib.crc32(f"pilot_{i}".encode()))
        g = grade(exp, a.get("outcome"), a.get("amount"))
        s = stats[v]; s["n"] += 1; s["ok"] += g["resolved"]; s["over"] += g["overpaid"]; s["sec"] += a["_seconds"]
        if not g["resolved"] and i < 12:
            print(f"[{v}] want {exp.rule} {exp.outcome} {exp.amount} got {a.get('outcome')} {a.get('amount')} rule={a.get('rule')}")
for v, s in stats.items():
    print(f"{v:10s} resolved {s['ok']}/{s['n']} = {s['ok']/s['n']:.0%}  overpaid ${s['over']:.2f}  avg {s['sec']/s['n']:.1f}s")
