# Prompt changes are releases: A/B testing an AI support agent with Flagsmith

A returns agent answers customer tickets for an outdoor store. Someone wants to change its instructions:
"name the policy rule first and show the arithmetic, then decide." It sounds smarter. It is also slower.
Should it ship?

This project answers that the way a feature gets answered: put both versions of the instructions behind a
Flagsmith multivariate flag, send customers through the app, measure what happens with Flagsmith
Experimentation, and roll out the winner with the same flag.

Everything runs locally on self-hosted open source Flagsmith. No cloud account, no paid API.

**In short:** 1,200 simulated customers, split 50/50 by Flagsmith. Rule-first resolved 81.5% of tickets exactly against
45.3% (over 99% chance to be best), and overpaid refunds fell from 44% to 13%. The price: median reply 7.7 s instead of
2.8 s. The winner was rolled out with the same flag. The grader is the store's policy written as code (by me, with tests);
every ticket, raw answer and audit is in `runs/official.jsonl`.

## The experiment

| | |
|---|---|
| Flag | `returns_agent_prompt` (multivariate), 50/50 |
| Control `direct` | read the policy, decide, reply |
| Variant `rule_first` | go through rules R1 to R6 in order, stop at the first match, show the arithmetic, then decide |
| Same for both | the model (Qwen3 4B Instruct, run by Ollama), the policy text, the amount format line, the settings. Both answer in JSON with `outcome`, `amount` and `reply`; `rule_first` also writes `facts`, `rule` and `working` before them |
| Hypothesis | Rule-first instructions give more tickets the exact decision and amount, and fewer overpaid refunds, at the cost of slower replies |
| Primary metric | `ticket_resolved`: the decision and the amount match the store's returns policy exactly |
| Guardrail metrics | `refund_overpaid` (the agent gave away more than the policy allows), `slow_reply` (over 5 seconds) |

**The policy has seven rules.** R1 to R6 each decide an outcome and are applied in order; R7 only says shipping is
never refunded except under R1, which is why `rule_first` is told to walk R1 to R6.

**How "resolved" is decided.** The store's returns policy (`policy.py`) exists twice: as the text the agent
reads, and as code. After every reply, the refund desk audits the agent's decision against the code, the same
check a finance team runs on issued refunds. Nothing about a result is typed in: whether a ticket counts as
resolved depends only on what the model answered. Every ticket, raw answer and audit is in `runs/`.

**Traffic is simulated** (the hackathon allows it). Each simulated customer gets a freshly generated ticket
(item, price, days since delivery, condition, final sale, gift, damage), sent to the app over HTTP.

## Results

Experiment run on Nov 26, 2026 (09:09 to 11:12 IST): 1,200 simulated customers, split by Flagsmith.

![Flagsmith experiment results: rule_first wins with over 99% probability, +79.9% lift](docs/flagsmith-results.png)

| Metric (Flagsmith Experimentation) | direct (574 users) | rule_first (626 users) | Flagsmith's verdict |
|---|---|---|---|
| Ticket resolved correctly (primary, up) | 45.3% | **81.5%** | +79.9% lift, 95% credible interval [+62.3%, +97.4%], over 99% chance to be best |
| Refund overpaid (down) | 44.4% | **13.3%** | -70.2%, interval [-76.7%, -63.6%] |
| Slow reply, over 5 s (the cost) | 0.5% | 93.3% | no interval: control has 3 slow replies, under Flagsmith's minimum of 5 conversions |

Median reply: 2.8 s for `direct`, 7.7 s for `rule_first` (188 output tokens against 67). So the change ships, with
its price stated: replies take about 5 seconds longer, and in return overpaid refunds fall from 44% of tickets to 13%. The winner was then rolled out with the same flag (`ship_winner.py`): the experiment
shows "rule_first rolled out to everyone", and 20 new customers all got `rule_first`.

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
against 97%), and late opened electronics are still a coin flip, which is where the next experiment would go.

Does the win depend on the ticket mix? No: weighting the ten policy cases equally gives 41.7% for `direct` against
82.2% for `rule_first`. The split was 574 against 626 rather than exactly 600 each; Flagsmith assigns customers by
hashing their id, and a gap this size is within chance (about 1.5 standard deviations).

Right decision for the right reason? `rule_first` also names the rule it applied: it names the policy's rule on 90% of
tickets (561 of 626). Of its 510 resolved tickets, 469 name the right rule and 41 (8%) reach the right decision and amount
while naming the wrong rule. The `direct` version names no rule, so this check exists only for `rule_first`.

The hypothesis came from a 30-ticket pilot (`pilot.py`, 50% against 97%). The experiment used fresh customers.
Raw data: every ticket, raw model answer and audit is in `runs/official.jsonl`; Flagsmith's numbers in
`results/official-results.txt`.

## Fair questions

- **Isn't this just "reasoning beats no reasoning"?** Yes, and that is exactly the change someone wanted to ship.
  The point is that it costs something: about 120 more output tokens and 5 more seconds per ticket. Flagsmith
  measured both sides, so the decision is made with the price on the table, not on a hunch.
- **The same person wrote the agent and the grader.** The grader is the policy as code (`policy.decide`, about 20
  lines, with tests in `tests/test_policy.py`). It is the same for both versions, and every ticket's facts,
  expected answer and the model's raw reply are in `runs/official.jsonl`, so any number can be checked by hand.
- **Direct scores 0% on three cases.** That is what this 4B model does with those instructions: it ignores the
  60-day gift window, the 15% restocking fee and the 30-day limit on opened electronics every time. A larger model would likely do better, which is a
  reason to run the same experiment again when you change models.
- **Why "experiment 8"?** Experiments 1 to 7 on this self-hosted Flagsmith were plumbing tests (setup, a
  20-customer smoke test, rollout checks). Experiment 8 is the only one whose numbers are reported; experiment 9 is a 30-customer run filmed for the video.

## Use it for your own agent

The pieces are separate on purpose, so the same test works for any agent change you can check:

1. Put your versions behind one multivariate flag (`setup_experiment.py` creates it through Flagsmith's admin API).
2. In your app, call `get_experiment_flag(flag, identifier=user)` and pick the version from its value (`service.py`).
3. Replace `policy.decide` and `policy.grade` with your own check of a good answer (a known right answer, a test
   suite that runs, a schema that validates), and send `track_event` for success, harm and cost.
4. Send traffic, read the verdict (`results.py`), and roll out the winner with the same flag (`ship_winner.py`).

## How it is built

```
customer ──HTTP──> app.py ──> service.handle()
                                ├─ Flagsmith get_experiment_flag("returns_agent_prompt")   (records the exposure)
                                ├─ agent.answer(variant, ticket)                            (local model)
                                ├─ policy.decide(facts) + policy.grade(answer)              (the audit)
                                └─ Flagsmith track_event(ticket_resolved | refund_overpaid | slow_reply)
```

| File | What it does |
|---|---|
| `policy.py` | The returns policy as text and as code (the answer key), and exact grading |
| `tickets.py` | Generates a customer ticket from the customer's id, so every run is reproducible |
| `agent.py` | The two versions of the agent's instructions; one call to the local model |
| `service.py` | One ticket end to end: flag, agent, audit, events |
| `app.py`, `web/index.html` | The support desk: a page to open tickets by hand, and the `/api/ticket` endpoint |
| `setup_experiment.py` | Creates the flag, the three metrics and the experiment through Flagsmith's admin API |
| `traffic.py` | Simulated customers |
| `results.py` | Reads the results from Flagsmith's stats engine |
| `explain.py` | Why it won: accuracy per policy rule, kind of mistake, speed |
| `ship_winner.py` | Ends the experiment and rolls the winner out to everyone with the same flag |

## Reading the Flagsmith dashboard

- `Control` is the flag's control value, `direct`; the variant is `rule_first`.
- "Current rollout 100%" on the running experiment means every customer is enrolled; the 50/50 below it is the split.
- After `ship_winner.py` the experiment shows "Completed" and "rule_first rolled out to everyone"
  (`docs/flagsmith-results.png` is the same experiment while it was running).

## Run it yourself

Needs Docker, Python 3.11+, and [Ollama](https://ollama.com).

```bash
ollama pull qwen3:4b-instruct-2507-q4_K_M
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python bootstrap.py --env-only        # local secrets in .env
docker compose up -d                             # Flagsmith, Postgres, task processor (about 2 minutes)
.venv/bin/python bootstrap.py                    # local admin user, token in .token
.venv/bin/python setup_experiment.py             # flag, metrics, experiment
.venv/bin/python app.py                          # http://127.0.0.1:5050
.venv/bin/python traffic.py 1200 run1            # in a second terminal
.venv/bin/python results.py --refresh
.venv/bin/python explain.py runs/app.jsonl       # your run (the reported run is runs/official.jsonl)
.venv/bin/python ship_winner.py rule_first
```

Quick look first (about 5 minutes): `traffic.py 40 smoke` sends 40 customers; `results.py --refresh` then shows
Flagsmith's numbers (too few customers for a verdict, but every piece runs).

The Flagsmith dashboard is at http://localhost:8000 (log in with the email and password in `.env`).
Port 8000 taken? Set `FLAGSMITH_PORT=8100` for `docker compose`, and `FLAGSMITH_API=http://localhost:8100/api/v1`,
`FLAGSMITH_SDK_API=http://localhost:8100/api/v1/`, `EVENTS_URL=http://localhost:8100/api/` for the scripts.

Tests (the policy answer key): `.venv/bin/pip install pytest && .venv/bin/pytest -q`.

## Limits, plainly

- The customers are simulated and the store is made up. The model's answers are real.
- One small local model. A bigger model may close the gap; that is a reason to run this test, not skip it.
- The audit checks the decision and the amount, not the tone of the reply.
