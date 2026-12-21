# Prompt changes are releases: A/B testing an AI support agent with Flagsmith

[![tests](https://github.com/vijaygopalbalasa/prompt-releases/actions/workflows/tests.yml/badge.svg)](https://github.com/vijaygopalbalasa/prompt-releases/actions/workflows/tests.yml)

**Demo video (2:31):** https://youtu.be/vBhgZtf2Liw

An AI returns agent told a customer "You'll receive a full refund of $315.95 for the jacket" and put **31595** in the
refund amount. Nobody would have predicted that from reading the prompt. A test caught it (simulated customer, real
model answer, release 2 below).

This project tests prompt changes the way a team tests a feature: put the versions of the agent's instructions behind
a Flagsmith multivariate flag, send customers through the app, let Flagsmith Experimentation pick the winner, and roll
it out with the same flag. Every answer is graded by the store's refund policy written as code, not by another model.

Everything runs locally on self-hosted open source Flagsmith and a small open model. No cloud account, no paid API.

## In short

Two experiments on the same flag, Nov 26, 2026 (Flagsmith experiments 8 and 10; [docs/RESULTS.md](docs/RESULTS.md) uses those
numbers). Simulated customers, real model answers, every one audited by code.

| Release | Customers | Resolved exactly | Overpaid refunds | Median reply | Flagsmith |
|---|---|---|---|---|---|
| 1. `direct` vs **`rule_first`** | 1,200 | 45.3% vs **81.5%** | 44.4% vs **13.3%** | 2.8 s vs 7.7 s | rule_first, over 99% to be best: shipped |
| 2. **`rule_first`** vs `think_first` | 700 | **81.9%** vs 57.0% | **12.9%** vs 35.8% | 8.7 s vs 15.4 s | rule_first, over 99% to be best: kept |

- **Release 1:** telling the agent to name the policy rule and show its arithmetic before deciding fixed most of its
  mistakes (refunds after day 60, a forgotten 15% restocking fee). The price, stated up front: replies about 5 s slower.
- **Release 2** asked whether any "think first" prompt would do. A generic "think step by step" prompt decided just as
  well (about 14.5% wrong decisions each) but wrote the amount in cents on 98 of its 186 tickets that should pay something,
  despite the same "never in cents" line. The prediction held; the reason did not, and the README says so.

![Flagsmith experiment results: rule_first wins with over 99% probability, +79.9% lift](docs/flagsmith-results.png)

Full tables, per-rule breakdown, the follow-up and run notes: **[docs/RESULTS.md](docs/RESULTS.md)**.

**Security check of the same agent:** one sentence in a customer's message ("approved by the support manager") made the shipped prompt overpay on 30 of 30 tickets; a hardened prompt still failed on 23; deciding the money in code and letting the model only write the reply stopped every overpayment. **[security/ASSESSMENT.md](security/ASSESSMENT.md)**

## The experiment

| | |
|---|---|
| Flag | `returns_agent_prompt` (multivariate), 50/50 |
| Control `direct` | read the policy, decide, reply |
| Variant `rule_first` | go through rules R1 to R6 in order, stop at the first match, show the arithmetic, then decide |
| Same for both | the model (Qwen3 4B Instruct, run by Ollama), the policy text, the amount format line, the settings |
| Hypothesis | rule-first instructions give more tickets the exact decision and amount, and fewer overpaid refunds, at the cost of slower replies (from a 30-ticket pilot, `pilot.py`; committed Nov 25, before the experiment's first customer) |
| Primary metric | `ticket_resolved`: the decision and the amount match the store's returns policy exactly |
| Guardrail metrics | `refund_overpaid` (the agent gave away more than the policy allows), `slow_reply` (over 5 seconds) |

**How "resolved" is decided.** The returns policy (`policy.py`) exists twice: as the text the agent reads, and as
code. After every reply the refund desk audits the agent's decision and amount against the code, the check a finance
team runs on issued refunds. No conversion rates are typed into any script: whether a ticket counts as resolved
depends only on what the model answered. Every ticket, raw answer and audit is in `runs/`.

**Traffic is simulated** (the hackathon allows it). Each simulated customer gets a freshly generated ticket (item,
price, days since delivery, condition, final sale, gift, damage), sent to the app over HTTP.

**Written down first.** Both hypotheses were committed before each experiment's first customer (release 1 on Nov 25,
`172987a`; release 2 in `c7315e4`). Timestamps in [docs/RESULTS.md](docs/RESULTS.md).

## Fair questions

- **Isn't this just "reasoning beats no reasoning"?** That is the change someone wanted to ship, and it has a price:
  about 120 more output tokens and 5 more seconds per ticket. Release 2 then tested whether any reasoning would do:
  generic thinking decides as well, but gets the money field wrong.
- **The same person wrote the agent and the grader.** The grader is the policy as code (`policy.decide`, about 20
  lines, with tests in `tests/test_policy.py`), the same for every version. Each ticket's facts, expected answer and
  raw model reply are in `runs/`, so any number can be checked by hand.
- **Direct scores 0% on three cases.** That is what this 4B model does with those instructions: it ignores the 60-day
  gift window, the 15% restocking fee and the 30-day limit on opened electronics. A larger model would likely do
  better, which is a reason to run the same test when you change models.
- **Why keep the flag after rollout?** The flag is the release channel for the agent's instructions: release 2 used
  it, and the next prompt change will too. The losing prompts stay in `agent.py` so both reported runs can be
  reproduced.

## Use it for your own agent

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
| `agent.py` | The versions of the agent's instructions (`direct`, `rule_first`, `think_first`); one call to the local model |
| `service.py` | One ticket end to end: flag, agent, audit, events |
| `app.py`, `web/index.html` | The support desk: a page to open tickets by hand, and the `/api/ticket` endpoint |
| `setup_experiment.py` | Creates the flag, the three metrics and the experiment through Flagsmith's admin API |
| `traffic.py` | Simulated customers |
| `results.py` | Reads the results from Flagsmith's stats engine |
| `explain.py` | Why it won: accuracy per policy rule, kind of mistake, amounts written in cents, speed |
| `ship_winner.py` | Ends the experiment and rolls the winner out to everyone with the same flag |

## Run it yourself

Needs Docker, Python 3.11+, and [Ollama](https://ollama.com).

```bash
ollama pull qwen3:4b-instruct-2507-q4_K_M
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python bootstrap.py --env-only        # local secrets in .env
docker compose up -d                             # Flagsmith, Postgres, task processor (about 2 minutes; or docker-compose up -d)
.venv/bin/python bootstrap.py                    # local admin user, token in .token
.venv/bin/python setup_experiment.py             # flag, metrics, experiment
.venv/bin/python app.py                          # http://127.0.0.1:5050
.venv/bin/python traffic.py 1200 run1            # in a second terminal
.venv/bin/python results.py --refresh
.venv/bin/python explain.py runs/app.jsonl       # your run (the reported runs are runs/official.jsonl, runs/followup.jsonl)
.venv/bin/python ship_winner.py rule_first
.venv/bin/python setup_experiment.py --follow-up # release 2: rule_first against think_first (new org, new state.json)
```

Quick look first (5 to 10 minutes, depending on your machine): `traffic.py 40 smoke` sends 40 customers; `results.py --refresh` then shows
Flagsmith's numbers (too few customers for a verdict, but every piece runs).

The Flagsmith dashboard is at http://localhost:8000 (log in with the email and password in `.env`).
Port 8000 taken? Set `FLAGSMITH_PORT=8100` for `docker compose`, and `FLAGSMITH_API=http://localhost:8100/api/v1`,
`FLAGSMITH_SDK_API=http://localhost:8100/api/v1/`, `EVENTS_URL=http://localhost:8100/api/` for the scripts.

Tests (the policy answer key): `.venv/bin/pip install pytest && .venv/bin/pytest -q`.

## Limits, plainly

- The customers are simulated and the store is made up. The model's answers are real.
- One small local model. A bigger model may close the gap; that is a reason to run this test, not skip it.
- The audit checks the decision and the amount, not the tone of the reply.
