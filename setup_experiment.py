"""Create the project, the flag, the metrics and the experiment on a self-hosted Flagsmith, through its admin API.

Flag `returns_agent_prompt` (multivariate): control "direct", variant "rule_first", 50/50.
Metrics (occurrence per user):
  ticket_resolved   up    the decision and amount matched the policy exactly (primary)
  refund_overpaid   down  the agent gave away more money than the policy allows
  slow_reply        down  the answer took longer than 5 seconds (the price of the variant)
Usage: FLAGSMITH_TOKEN_FILE=<path to admin token> .venv/bin/python setup_experiment.py
Writes state.json (ids and the local environment key; gitignored).
The follow-up (rule_first as control against think_first): .venv/bin/python setup_experiment.py --follow-up
"""
import json, os, sys, time
import requests

BASE = os.environ.get("FLAGSMITH_API", "http://localhost:8000/api/v1")
TOKEN = open(os.environ.get("FLAGSMITH_TOKEN_FILE", ".token")).read().strip()
S = requests.Session()
S.headers.update({"Authorization": f"Token {TOKEN}", "Content-Type": "application/json"})


def call(method, path, body=None):
    r = S.request(method, BASE + path, data=json.dumps(body) if body is not None else None)
    print(f"{method} {path} -> {r.status_code}")
    if r.status_code not in (200, 201, 202, 204):
        print(r.text[:2000]); sys.exit(1)
    return r.json() if r.content else None


FOLLOW_UP = "--follow-up" in sys.argv
CONTROL, VARIANT = ("rule_first", "think_first") if FOLLOW_UP else ("direct", "rule_first")
NAME = "Generic step-by-step thinking vs rule-first" if FOLLOW_UP else "Rule-first instructions vs direct answer"
HYPOTHESIS = ("Naming the matching rule is what helps, not just reasoning first: a generic think-step-by-step prompt with "
              "the same room to reason resolves fewer tickets exactly than rule_first, and overpays more refunds."
              if FOLLOW_UP else
              "If the returns agent names the matching policy rule and shows its arithmetic before deciding, "
              "more tickets get the exact decision and amount, and fewer refunds are overpaid, at the cost of slower replies.")

# Self-hosted open source allows one project per organisation, so each experiment run gets its own.
stamp = time.strftime("%m%d-%H%M")
org = call("POST", "/organisations/", {"name": f"Trailhead Outfitters {stamp}"})
project = call("POST", "/projects/", {"name": "Support desk", "organisation": org["id"]})
envs = call("GET", f"/environments/?project={project['id']}")
envs = envs["results"] if isinstance(envs, dict) else envs
env = next((e for e in envs if e["name"] == "Production"), None) or call("POST", "/environments/", {"name": "Production", "project": project["id"]})
env_key = env["api_key"]

feature = call("POST", f"/projects/{project['id']}/features/", {
    "name": "returns_agent_prompt", "type": "MULTIVARIATE", "default_enabled": True, "initial_value": CONTROL,
    "description": "Which instructions the returns agent runs with (agent.py PROMPTS). Control: " + CONTROL + ", variant: " + VARIANT + "."})
mv = call("POST", f"/projects/{project['id']}/features/{feature['id']}/mv-options/", {
    "feature": feature["id"], "type": "unicode", "string_value": VARIANT, "default_percentage_allocation": 0, "key": VARIANT})
call("POST", f"/environments/{env_key}/warehouse-connections/", {
    "warehouse_type": "postgres", "name": "Flagsmith database", "config": {"source": "flagsmith_database"}})

metrics = {}
for name, event, direction, desc in [
    ("Ticket resolved correctly", "ticket_resolved", "up", "Decision and amount matched the returns policy exactly"),
    ("Refund overpaid", "refund_overpaid", "down", "The agent gave more money than the policy allows"),
    ("Slow reply (over 5 s)", "slow_reply", "down", "The answer took longer than 5 seconds"),
]:
    m = call("POST", f"/environments/{env_key}/experiment-metrics/", {
        "name": name, "description": desc, "aggregation": "occurrence", "direction": direction,
        "definition": {"version": 1, "event": event}})
    metrics[event] = m["id"]

exp = call("POST", f"/environments/{env_key}/experiments/", {
    "feature": feature["id"],
    "name": NAME,
    "hypothesis": HYPOTHESIS,
    "metrics": [
        {"metric": str(metrics["ticket_resolved"]), "expected_direction": "increase"},
        {"metric": str(metrics["refund_overpaid"]), "expected_direction": "decrease"},
        {"metric": str(metrics["slow_reply"]), "expected_direction": "increase"},
    ],
    "experiment_rollout": {
        "enabled": True, "rollout_percentage": 100,
        "feature_state_value": {"type": "string", "value": CONTROL},
        "multivariate_feature_state_values": [{"multivariate_feature_option": mv["id"], "percentage_allocation": 50}],
    },
})
if exp.get("status") != "running":
    exp = call("POST", f"/environments/{env_key}/experiments/{exp['id']}/start/") or exp
state = {"org": org["id"], "project": project["id"], "env_key": env_key, "feature": feature["id"],
         "mv_option": mv["id"], "control": CONTROL, "variant": VARIANT, "metrics": metrics, "experiment": exp["id"]}
json.dump(state, open("state.json", "w"), indent=2)
print("experiment", exp["id"], exp.get("status"), "-> state.json")
