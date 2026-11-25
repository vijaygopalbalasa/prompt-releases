"""The returns agent: a small open model (Qwen3 4B, run locally by Ollama) reading the policy and a ticket.

Two versions of its instructions sit behind the Flagsmith flag `returns_agent_prompt`:
  direct      (control) decide and reply
  rule_first  (variant) name the matching rule and show the amount working, then decide
Same model, same policy, same settings; only the instructions differ.
"""
import json
import os
import time

import requests

from policy import POLICY_TEXT

OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODEL = os.environ.get("AGENT_MODEL", "qwen3:4b-instruct-2507-q4_K_M")

# Both versions get the same output format, so the test compares the reasoning step, not the formatting.
AMOUNT_RULE = "Give amount in US dollars with cents, for example 129.99 (never in cents, never with a $ sign).\n"

PROMPTS = {
    "direct": (
        "You are the returns assistant for Trailhead Outfitters. Read the policy and the customer's message, "
        "then decide.\n\n" + POLICY_TEXT + "\n" +
        AMOUNT_RULE + 'Answer with JSON only: {"outcome": "refund" | "store_credit" | "deny", "amount": <number, 0 if deny>, '
        '"reply": "<one or two friendly sentences to the customer>"}'
    ),
    "rule_first": (
        "You are the returns assistant for Trailhead Outfitters. Read the policy and the customer's message.\n\n"
        + POLICY_TEXT + "\n"
        "Before deciding, go through the rules in order R1 to R6 and stop at the first one that matches. "
        "Then work out the amount step by step.\n" + AMOUNT_RULE +
        'Answer with JSON only: {"facts": "<price, shipping, days since delivery, condition, final sale?, gift?, '
        'damaged?>", "rule": "<R1..R6>", "working": "<the arithmetic>", "outcome": "refund" | "store_credit" | '
        '"deny", "amount": <number, 0 if deny>, "reply": "<one or two friendly sentences to the customer>"}'
    ),
}


def answer(variant: str, message: str, seed: int = 0) -> dict:
    t0 = time.time()
    r = requests.post(
        f"{OLLAMA}/api/chat",
        json={
            "model": MODEL,
            "messages": [{"role": "system", "content": PROMPTS[variant]}, {"role": "user", "content": message}],
            "format": "json",
            "stream": False,
            "options": {"temperature": 0.7, "seed": seed, "num_ctx": 4096},
        },
        timeout=180,
    )
    r.raise_for_status()
    body = r.json()
    raw = body["message"]["content"]
    try:
        out = json.loads(raw)
    except json.JSONDecodeError:
        out = {}
    out["_seconds"] = round(time.time() - t0, 2)
    out["_tokens"] = body.get("eval_count", 0)
    out["_raw"] = raw
    return out
