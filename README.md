# Prompt changes are releases: A/B testing an AI support agent with Flagsmith

A returns agent answers customer tickets for an outdoor store. Someone wants to change its instructions:
"name the policy rule first and show the arithmetic, then decide." It sounds smarter. It is also slower.
Should it ship?

This project answers that the way a feature gets answered: put both versions of the instructions behind a
Flagsmith multivariate flag, send customers through the app, measure what happens with Flagsmith
Experimentation, and roll out the winner with the same flag.

Everything runs locally on self-hosted open source Flagsmith. No cloud account, no paid API.

## The experiment

| | |
|---|---|
| Flag | `returns_agent_prompt` (multivariate), 50/50 |
| Control `direct` | read the policy, decide, reply |
| Variant `rule_first` | go through rules R1 to R6 in order, stop at the first match, show the arithmetic, then decide |
| Same for both | the model (Qwen3 4B Instruct, run by Ollama), the policy text, the output format, the settings |
| Hypothesis | Rule-first instructions give more tickets the exact decision and amount, and fewer overpaid refunds, at the cost of slower replies |
| Primary metric | `ticket_resolved`: the decision and the amount match the store's returns policy exactly |
| Guardrail metrics | `refund_overpaid` (the agent gave away more than the policy allows), `slow_reply` (over 5 seconds) |

**How "resolved" is decided.** The store's returns policy (`policy.py`) exists twice: as the text the agent
reads, and as code. After every reply, the refund desk audits the agent's decision against the code, the same
check a finance team runs on issued refunds. Nothing about a result is typed in: whether a ticket counts as
resolved depends only on what the model answered. Every ticket, raw answer and audit is in `runs/`.

**Traffic is simulated** (the hackathon allows it). Each simulated customer gets a freshly generated ticket
(item, price, days since delivery, condition, final sale, gift, damage), sent to the app over HTTP.

## Results

RESULTS_PLACEHOLDER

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
.venv/bin/python explain.py runs/app.jsonl
.venv/bin/python ship_winner.py rule_first
```

The Flagsmith dashboard is at http://localhost:8000 (log in with the email and password in `.env`).

## Limits, plainly

- The customers are simulated and the store is made up. The model's answers are real.
- One small local model. A bigger model may close the gap; that is a reason to run this test, not skip it.
- The audit checks the decision and the amount, not the tone of the reply.
