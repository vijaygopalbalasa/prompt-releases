"""One support ticket, end to end. Used by the web app (app.py) for every visitor and every simulated user.

1. Flagsmith picks the agent's instructions for this customer (get_experiment_flag records the exposure).
2. The agent answers the ticket.
3. The refund desk audits the agent's decision against the policy rules (the same check a finance team
   would run on issued refunds), and the outcome goes back to Flagsmith as events.
"""
import json, os, threading, time, zlib
from flagsmith import EventProcessorConfig, Flagsmith
from urllib3.util.retry import Retry
from agent import answer
from policy import decide, grade
from tickets import make

FLAG = "returns_agent_prompt"
_lock = threading.Lock()


def client(state):
    # A busy local Flagsmith can take several seconds to answer; wait longer and retry rather than fail the ticket.
    retries = Retry(total=3, backoff_factor=1, status_forcelist=(500, 502, 503, 504), allowed_methods=False)
    return Flagsmith(environment_key=state["env_key"], api_url=os.environ.get("FLAGSMITH_SDK_API", "http://localhost:8000/api/v1/"),
                     request_timeout_seconds=30, retries=retries, enable_events=True,
                     event_processor_config=EventProcessorConfig(events_api_url=os.environ.get("EVENTS_URL", "http://localhost:8000/api/")))


def handle(fs, uid: str, log_path: str):
    variant = str(fs.get_experiment_flag(FLAG, identifier=uid).value)
    facts, message = make(uid)
    expected = decide(facts)
    try:
        a = answer(variant, message, seed=zlib.crc32(uid.encode()))
    except Exception as e:  # an agent that fails to answer leaves the ticket unresolved; the user still counts
        a = {"_error": str(e)[:200], "_seconds": 0, "_tokens": 0}
    g = grade(expected, a.get("outcome"), a.get("amount"))
    if g["resolved"]:
        fs.track_event("ticket_resolved", identifier=uid)
    if g["overpaid"] > 0:
        fs.track_event("refund_overpaid", identifier=uid)
    if a["_seconds"] > 5:
        fs.track_event("slow_reply", identifier=uid)
    row = {"user": uid, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "variant": variant, "message": message,
           "facts": facts.__dict__, "expected": expected.__dict__,
           "answer": {k: v for k, v in a.items() if k != "_raw"}, "raw": a.get("_raw"), "grade": g}
    with _lock, open(log_path, "a") as f:
        f.write(json.dumps(row) + "\n")
    return row
