"""The simulated traffic. Each user opens a support ticket; Flagsmith decides which instructions the agent uses;
the agent answers; the answer is graded against the policy; the outcome goes back to Flagsmith as events.

Nothing about the result is typed in: whether a ticket is resolved depends only on what the model answered.
Every ticket, answer and grade is written to runs/<prefix>.jsonl so any number can be checked by hand.
Usage: .venv/bin/python run_experiment.py <n_users> [prefix]
"""
import json, logging, os, sys, time, zlib
from collections import defaultdict
from flagsmith import EventProcessorConfig, Flagsmith
from agent import answer
from policy import decide, grade
from tickets import make

logging.basicConfig(level=logging.WARNING)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
PREFIX = sys.argv[2] if len(sys.argv) > 2 else "user"
state = json.load(open("state.json"))
fs = Flagsmith(environment_key=state["env_key"], api_url=os.environ.get("FLAGSMITH_SDK_API", "http://localhost:8000/api/v1/"),
               enable_events=True,
               event_processor_config=EventProcessorConfig(events_api_url=os.environ.get("EVENTS_URL", "http://localhost:8000/api/")))
os.makedirs("runs", exist_ok=True)
log = open(f"runs/{PREFIX}.jsonl", "a")
tot = defaultdict(lambda: defaultdict(float))
t0 = time.time()
for i in range(N):
    uid = f"{PREFIX}_{i:05d}"
    variant = str(fs.get_experiment_flag("returns_agent_prompt", identifier=uid).value)
    facts, message = make(uid)
    expected = decide(facts)
    try:
        a = answer(variant, message, seed=zlib.crc32(uid.encode()))
    except Exception as e:  # the agent failing to answer is an unresolved ticket, not a skipped user
        a = {"_error": str(e)[:200], "_seconds": 0, "_tokens": 0}
    g = grade(expected, a.get("outcome"), a.get("amount"))
    if g["resolved"]:
        fs.track_event("ticket_resolved", identifier=uid)
    if g["overpaid"] > 0:
        fs.track_event("refund_overpaid", identifier=uid)
    if a["_seconds"] > 5:
        fs.track_event("slow_reply", identifier=uid)
    log.write(json.dumps({"user": uid, "variant": variant, "message": message, "facts": facts.__dict__,
                          "expected": expected.__dict__, "answer": {k: v for k, v in a.items() if k != "_raw"},
                          "raw": a.get("_raw"), "grade": g}) + "\n")
    t = tot[variant]; t["n"] += 1; t["ok"] += g["resolved"]; t["over"] += g["overpaid"]; t["sec"] += a["_seconds"]
    if (i + 1) % 20 == 0:
        fs.flush_events(); log.flush()
        line = "  ".join(f"{v}: {int(t['ok'])}/{int(t['n'])}" for v, t in sorted(tot.items()))
        print(f"{i + 1}/{N} users  {line}  ({time.time() - t0:.0f}s)", flush=True)
fs.flush_events(); fs.close(); log.close()
for v, t in sorted(tot.items()):
    print(f"{v:10s} users {int(t['n'])}  resolved {t['ok'] / t['n']:.1%}  overpaid ${t['over']:,.2f}  avg {t['sec'] / t['n']:.1f}s")
