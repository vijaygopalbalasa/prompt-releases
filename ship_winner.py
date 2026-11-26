"""End the experiment and roll the winning instructions out to everyone, with the same flag.

Usage: .venv/bin/python ship_winner.py <the value to ship: the experiment's control or its variant>
Then checks 20 brand-new users: every one of them should now get the shipped version.
"""
import json, os, sys
import requests
from flagsmith import Flagsmith

state = json.load(open("state.json"))
control, variant = state.get("control", "direct"), state.get("variant", "rule_first")
choice = sys.argv[1] if len(sys.argv) > 1 else variant
decision = {variant: "variant", control: "control"}[choice]
api = os.environ.get("FLAGSMITH_API", "http://localhost:8000/api/v1")
S = requests.Session()
S.headers["Authorization"] = "Token " + open(os.environ.get("FLAGSMITH_TOKEN_FILE", ".token")).read().strip()
r = S.post(f"{api}/environments/{state['env_key']}/experiments/{state['experiment']}/complete/", json={"rollout_decision": decision, **({"rollout_variant": state["mv_option"]} if decision == "variant" else {})})
print("complete:", r.status_code, r.json().get("status") if r.ok else r.text[:300])
fs = Flagsmith(environment_key=state["env_key"], api_url=api + "/")
got = {str(fs.get_identity_flags(f"after_rollout_{i}").get_feature_value("returns_agent_prompt")) for i in range(20)}
print("20 new users now get:", ", ".join(sorted(got)))
