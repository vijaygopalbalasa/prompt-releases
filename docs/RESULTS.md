# Results in full

The short version is in the [README](../README.md). This page has every table, the checks behind them, and the run notes.

## When each hypothesis was written down

| Experiment | Hypothesis committed | First customer | Evidence |
|---|---|---|---|
| 8, direct vs rule_first | Nov 25, 19:02 IST (`172987a`, `setup_experiment.py`) | Nov 26, 09:09:47 IST | first row of `runs/official.jsonl` |
| 10, rule_first vs think_first | Nov 26, 14:23:54 IST (`c7315e4`) | Nov 26, 14:24:16 IST | first row of `runs/followup.jsonl` |

The hypothesis text is also stored on each experiment in Flagsmith, where it shows on the results page.

## Experiment 8: direct vs rule_first

Nov 26, 2026, 09:09 to 11:12 IST. 1,200 simulated customers, split by Flagsmith.

![Flagsmith experiment results: rule_first wins with over 99% probability, +79.9% lift](flagsmith-results.png)

| Metric (Flagsmith Experimentation) | direct (574 users) | rule_first (626 users) | Flagsmith's verdict |
|---|---|---|---|
| Ticket resolved correctly (primary, up) | 45.3% | **81.5%** | +79.9% lift, 95% credible interval [+62.3%, +97.4%], over 99% chance to be best |
| Refund overpaid (down) | 44.4% | **13.3%** | -70.2%, interval [-76.7%, -63.6%] |
| Slow reply, over 5 s (the cost) | 0.5% | 93.3% | no interval: control has 3 slow replies, under Flagsmith's minimum of 5 conversions |

Median reply: 2.8 s for `direct`, 7.7 s for `rule_first` (188 output tokens against 67). The winner was rolled out
with the same flag (`ship_winner.py`): the experiment shows "rule_first rolled out to everyone", and 20 new customers
all got `rule_first` (`results/official-ship.txt`).

**Why it won** (`explain.py runs/official.jsonl`, exact decision and amount, per policy case):

| Policy case | direct | rule_first |
|---|---|---|
| R1 damaged: refund plus shipping | 97% | 92% |
| R2 final sale: deny | 82% | 92% |
| R3 used: deny | 54% | 97% |
| R4 gift within 60 days: store credit | 97% | 95% |
| R4 gift after day 60: deny | 0% | 87% |
| R5 opened electronics within 30 days: refund minus 15% | 0% | 82% |
| R5 opened electronics after day 30: deny | 0% | 49% |
| R6 unused within 30 days: refund | 60% | 96% |
| R6 unused, day 31 to 60: store credit | 21% | 70% |
| R6 unused after day 60: deny | 6% | 63% |

The direct agent is fine on the easy cases (damaged items, gifts inside the window) and fails wherever the policy
has a time limit or a fee: it refunds after day 60, forgets the 15% restocking fee, and gives cash instead of store
credit between day 31 and 60. Naming the rule first fixes most of that. It is slightly worse on damaged items (92%
against 97%), and late opened electronics are still a coin flip.

- **Ticket mix.** Weighting the ten policy cases equally gives 41.7% for `direct` against 82.2% for `rule_first`. The
  split was 574 against 626 rather than 600 each; Flagsmith assigns customers by hashing their id, and a gap this size
  is within chance (about 1.5 standard deviations).
- **Right decision for the right reason?** `rule_first` names the policy's rule on 90% of tickets (561 of 626). Of its
  510 resolved tickets, 469 name the right rule and 41 (8%) reach the right decision and amount while naming the wrong
  rule. `direct` names no rule, so this check exists only for `rule_first`.
- **Where the hypothesis came from.** A 30-ticket pilot (`pilot.py`, 50% against 97%). The experiment used fresh customers.

Raw data: `runs/official.jsonl` (every ticket, raw model answer and audit); Flagsmith's numbers in
`results/official-results.txt`; per-case breakdown in `results/official-explain.txt`.

## Experiment 10: rule_first vs think_first

Nov 26, 2026, 14:24 to 17:05 IST. 700 new simulated customers. `rule_first` (already shipped) is the control;
`think_first` is a generic "think it through step by step" prompt with the same policy text, the same amount line and
no output limit.

![Flagsmith follow-up results: control rule_first wins with over 99% probability](flagsmith-followup.png)

| Metric (Flagsmith Experimentation) | rule_first, control (342 users) | think_first (358 users) | Flagsmith's verdict |
|---|---|---|---|
| Ticket resolved correctly (primary, up) | **81.9%** | 57.0% | think_first -30.4%, 95% interval [-37.6%, -23.2%]; rule_first over 99% chance to be best |
| Refund overpaid (down) | **12.9%** | 35.8% | think_first +177.9%, interval [+92.0%, +263.8%] |
| Slow reply, over 5 s (the cost) | 95.6% | 100% | think_first +4.6%, interval [+2.2%, +7.0%] |

Median reply: 8.7 s for `rule_first`, 15.4 s for `think_first` (185 output tokens against 328). The experiment was
completed with `rule_first` rolled out to everyone (`results/followup-ship.txt`).

**The prediction held, the reason did not.** The written hypothesis said naming the rule is what helps. But the two
versions made the wrong decision equally often (50 of 342 against 51 of 358 tickets, about 14.5% each), and
`think_first` walked the rules on its own (its notes name R1 and R2 on 294 of 358 tickets). It lost on the amount: on
98 of its 186 tickets that should pay something, it wrote the amount in cents. Customer `followup_00015` was told
"You'll receive a full refund of $315.95 for the jacket", while the amount the refund system would pay was 31595. Both
prompts carry the same line: give the amount in dollars with cents, never in cents. `rule_first` wrote cents on 2 tickets.

If every amount written in cents is divided by 100 after the fact (not the grader; `explain.py` prints it as a
separate line, added after seeing this data), `think_first` would resolve 84.1% against 82.5%: about the same, at
nearly twice the reply time. So generic thinking decides as well; what it does not do is keep the money field right.
Whether writing the arithmetic first is what keeps it right is not tested here. The next experiment would be
`think_first` plus a check in code that rejects an amount 100 times too big.

Run notes: one request (customer `followup_00664`) failed on a slow Flagsmith reply and stopped the traffic script;
it was resent and the last 35 customers were sent the same way. Flagsmith's counts match the log exactly (342 and 358
users, 280 and 204 resolved, 44 and 128 overpaid). Raw data `runs/followup.jsonl`; `results/followup-results.txt`,
`results/followup-explain.txt`.

## Reading the Flagsmith dashboard

- `Control` is the flag's control value: `direct` in experiment 8, `rule_first` in experiment 10.
- "Current rollout 100%" on a running experiment means every customer is enrolled; the 50/50 below it is the split.
- After `ship_winner.py` the experiment shows "Completed" and "... rolled out to everyone".
- Experiments 1 to 7 on this self-hosted Flagsmith were plumbing tests (setup, a 20-customer smoke test, rollout
  checks). Experiment 9 is a 30-customer run filmed for the video (`runs/camera.jsonl`; the video's ticket close-ups come from it). Only 8 and 10 are reported.
