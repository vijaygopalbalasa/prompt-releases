"""Explain the result from the raw log: accuracy per policy rule, the kind of mistake, and speed, per version.

Flagsmith says which version wins. This says why. Usage: .venv/bin/python explain.py runs/<prefix>.jsonl
"""
import json, statistics, sys
from collections import defaultdict

LABEL = {
    "R1 refund": "damaged, refund + shipping", "R2 deny": "final sale", "R3 deny": "used",
    "R4 store_credit": "gift, day 60 or sooner", "R4 deny": "gift, after day 60",
    "R5 refund": "opened electronics, minus 15%", "R5 deny": "opened electronics, after day 30",
    "R6 refund": "unused, day 30 or sooner", "R6 store_credit": "unused, day 31 to 60", "R6 deny": "unused, after day 60",
}
rows = [json.loads(l) for l in open(sys.argv[1])]
variants = sorted({r["variant"] for r in rows})
by = defaultdict(lambda: defaultdict(list))
for r in rows:
    key = f"{r['expected']['rule']} {r['expected']['outcome']}"
    by[key][r["variant"]].append(r)

print(f"{len(rows)} users from {sys.argv[1]}\n")
print(f"{'policy case':52s}" + "".join(f"{v:>18s}" for v in variants))
for key in sorted(by):
    cells = []
    for v in variants:
        rs = by[key][v]
        cells.append(f"{sum(r['grade']['resolved'] for r in rs):>6d}/{len(rs):<4d}{(sum(r['grade']['resolved'] for r in rs) / len(rs) if rs else 0):>6.0%}" if rs else f"{'-':>18s}")
    print(f"{key + '  ' + LABEL.get(key, ''):52s}" + "".join(f"{c:>18s}" for c in cells))

# Equal weight per policy case: the result should not depend on how many tickets of each case the generator drew.
eq = {v: [sum(r["grade"]["resolved"] for r in by[k][v]) / len(by[k][v]) for k in by if by[k][v]] for v in variants}
print("\nequal weight per policy case: " + "  ".join(f"{v} {sum(x) / len(x):.1%}" for v, x in eq.items()))

print("\nmistakes by kind")
for v in variants:
    rs = [r for r in rows if r["variant"] == v]
    bad = [r for r in rs if not r["grade"]["resolved"]]
    wrong_outcome = sum(r["answer"].get("outcome") != r["expected"]["outcome"] for r in bad)
    no_answer = sum(r["answer"].get("outcome") is None for r in bad)
    over = sum(r["grade"]["overpaid"] > 0 for r in rs)
    # An amount about 100 times the right one is the dollars written as cents (9999 for $99.99).
    cents = sum(r["answer"].get("outcome") == r["expected"]["outcome"] and r["expected"]["amount"] > 0
                and 80 <= (r["answer"].get("amount") or 0) / r["expected"]["amount"] <= 120 for r in bad)
    secs = [r["answer"].get("_seconds", 0) for r in rs]
    print(f"  {v:10s} users {len(rs)}  wrong decision {wrong_outcome}  right decision, wrong amount {len(bad) - wrong_outcome}"
          f" (of which written in cents {cents})  (no usable answer {no_answer})  overpaid {over}"
          f"  median reply {statistics.median(secs):.1f}s"
          f"  median output tokens {statistics.median(r['answer'].get('_tokens', 0) for r in rs):.0f}")

# rule_first also names a rule; check it against the policy's rule (direct gives no rule, so it has no row here).
named = [r for r in rows if "rule" in r["answer"]]
if named:
    import re
    def rule_of(s):
        m = re.search(r"R\s*([1-7])", str(s))
        return f"R{m.group(1)}" if m else None
    right = [rule_of(r["answer"]["rule"]) == r["expected"]["rule"] for r in named]
    resolved = [r["grade"]["resolved"] for r in named]
    print(f"\nrule named (rule_first): right rule {sum(right)}/{len(named)} ({sum(right) / len(named):.0%});"
          f" resolved with the right rule {sum(a and b for a, b in zip(right, resolved))};"
          f" resolved while naming the wrong rule {sum(b and not a for a, b in zip(right, resolved))}")

# Added after seeing the follow-up data, not part of the grader: if every amount written in cents had been divided by 100,
# how many tickets would each version resolve? This separates "decided wrong" from "wrote the number wrong".
fixed = {}
for v in variants:
    rs = [r for r in rows if r["variant"] == v]
    ok = 0
    for r in rs:
        a, e = r["answer"], r["expected"]
        amt = a.get("amount") or 0
        if e["amount"] > 0 and 80 <= amt / e["amount"] <= 120:
            amt = amt / 100
        ok += a.get("outcome") == e["outcome"] and abs(amt - e["amount"]) <= 0.01
    fixed[v] = (ok, len(rs))
print("\nif amounts written in cents were divided by 100 (post hoc, not the grader): "
      + "  ".join(f"{v} {ok}/{n} ({ok / n:.1%})" for v, (ok, n) in fixed.items()))
