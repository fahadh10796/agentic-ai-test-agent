# Agentic AI Test Agent

[![CI](https://github.com/fahadh10796/agentic-ai-test-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/fahadh10796/agentic-ai-test-agent/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**An AI-agent-style test runner that verifies an event-driven billing flow end
to end** — it takes a plain-language goal, plans the checks, calls tools
through an MCP-shaped tool registry, asserts field by field, and writes an
evidence report (JSON + Markdown).

**No API key, no broker, no database, no third-party packages** — Python 3.10+
standard library only, with in-process mocks standing in for the real systems.
One command runs it.

## Results (verified run, 2026-12-26)

| Check | Command | Result |
|---|---|---|
| Happy-path demo | `python3 main.py` | **PASS — 12/12 assertions**, exit `0` |
| Bad-event scenario | `python3 main.py --scenario bad-event` | **FAIL — 1/12 assertions**, exit `1` (by design) |
| Missing-event scenario | `python3 main.py --scenario missing-event` | **FAIL — 2/12 assertions**, exit `1` (silent drop caught) |
| Unit tests | `python3 -m unittest discover -s tests` | **11 tests, OK** |

![Terminal demo — sample run with mock tools](docs/demo.svg)

*Sample run captured from `python3 main.py` (mock tools, generic data). A
static evidence-report page from the same kind of run is in
[`docs/index.html`](docs/index.html) (GitHub Pages-ready).*

## Quickstart

```bash
python3 main.py
```

That is the whole setup. Optional variants:

```bash
python3 -m agent run --goal "verify balance adjustment event is processed end to end"
python3 main.py --scenario bad-event       # invalid payload, alarm fires
python3 main.py --scenario missing-event   # silent drop, no alarm
python3 -m unittest discover -s tests -v   # 11 tests
```

> Suggested GitHub topics: `agentic-ai` `mcp` `sdet` `test-automation`
> `python` `kafka` `event-driven` `qa-automation`

## Architecture

```mermaid
flowchart LR
    Goal["Test goal<br/>(plain language)"] --> Agent["TestAgent<br/>plan → act → assert"]
    Agent --> Registry["Tool registry<br/>(MCP-shaped)"]
    Registry --> Publish["publish_event<br/>(mock Kafka)"]
    Registry --> Query["query_db<br/>(mock DB)"]
    Registry --> API["call_enquiry_api<br/>(mock REST)"]
    Registry --> Alarm["check_alarm"]
    Registry --> Metric["check_metric"]
    Publish --> System["Mock downstream<br/>validate → store"]
    System --> Query
    System --> API
    Agent --> Report["Evidence report<br/>report.json + report.md"]
```

## Features

- **Goal → plan → act → assert → report**, plan printed before any tool call.
- **MCP-shaped tool registry** — each tool advertises `name`, `description`
  and a JSON-Schema `input_schema`, the shape an LLM/MCP client consumes.
- **12 field-level assertions** across DB record, enquiry API, alarms, metrics.
- **Evidence first** — every tool call's input/output in `output/report.json`
  and `output/report.md`.
- **CI-friendly exit codes** — `0` PASS, `1` FAIL.
- **Failure scenarios included** — invalid payload and silent drop produce
  failure evidence, not a crash.

## WHAT

Given a goal such as *"verify balance adjustment event is processed end to
end"*, the agent:

1. **Plans** — turns the goal into an ordered, checkable plan.
2. **Acts** — calls tools from the registry: `publish_event` (mock Kafka
   producer), `query_db` (mock database), `call_enquiry_api` (mock REST API),
   `check_alarm`, `check_metric`.
3. **Verifies** — 12 field-level assertions across the database record, the
   enquiry API response, alarms and metrics.
4. **Reports evidence** — every tool call's input/output and every assertion's
   expected vs actual, as `output/report.json` and `output/report.md`.

## WHY

In async, event-driven systems a broker acknowledgement only proves the event
was *accepted* — not that it was validated, stored, or visible to a support
user through the enquiry API. The dangerous failures are silent: an invalid
event rejected downstream, or an event dropped with no alarm at all. This
project shows the verification pattern an SDET uses for that — unique
correlation ID, polling instead of sleeping, confirmation through the public
API, alarm/metric checks — packaged as an agent with tools, which is also
exactly the shape an LLM-driven agent needs.

## HOW — example output (real run)

```text
Goal:     verify balance adjustment event is processed end to end
Scenario: happy
Plan:
  1. Publish a balance adjustment event with a unique event_id
  2. Poll the database until the event is stored (or attempts run out)
  3. Confirm the same event through the enquiry API
  4. Check that no critical alarm is active
  5. Check the processed-events metric moved
  6. Assert every field matches what was published
Assertions:
  [PASS] publish accepted by broker: expected=True actual=True
  [PASS] event stored in database: expected=True actual=True
  [PASS] db.customer_id: expected='CUST-1001' actual='CUST-1001'
  [PASS] db.event_type: expected='balance_adjustment' actual='balance_adjustment'
  [PASS] db.amount: expected=250.0 actual=250.0
  [PASS] db.currency: expected='USD' actual='USD'
  [PASS] db.status: expected='processed' actual='processed'
  [PASS] enquiry API status code: expected=200 actual=200
  [PASS] enquiry.customer_id: expected='CUST-1001' actual='CUST-1001'
  [PASS] enquiry.amount: expected=250.0 actual=250.0
  [PASS] no critical alarms: expected=0 actual=0
  [PASS] events_processed_total >= 1: expected=True actual=True
Verdict: PASS (12/12 assertions passed)
Evidence: output/report.json and output/report.md
```

### Failure scenarios (failure evidence, not a crash)

Both `--scenario bad-event` and `--scenario missing-event` finish with
`Verdict: FAIL`, a per-assertion expected-vs-actual list, full tool-call
evidence in `output/`, and exit code `1`. The `missing-event` case is the
point of the project: *publish accepted* and *no alarms* both PASS, yet the
end-to-end assertions FAIL — only end-to-end verification catches a silent drop.

### Tests

```bash
python3 -m unittest discover -s tests -v
```

11 tests: MCP tool shape, registry validation, all three scenarios,
JSON/Markdown evidence, and CLI exit codes. CI (GitHub Actions) runs the tests
plus the demo on Python 3.10 and 3.12 for every push and pull request.

## Project structure

```text
agent/
  __init__.py    public exports
  __main__.py    CLI (python3 -m agent run ...)
  agent.py       TestAgent: plan, tool calls, field-level assertions
  tools.py       MCP-shaped Tool/ToolRegistry + mock downstream system
  report.py      evidence report: JSON + Markdown rendering
main.py          convenience entry point
examples/        example goals and scenario commands
docs/
  demo.svg       terminal image from a real sample run
  index.html     static evidence-report page (GitHub Pages-ready)
tests/           unittest suite (stdlib only)
```

## What this proves

- End-to-end verification of an async flow the way a support user sees it —
  through the enquiry API — not just "publish succeeded".
- Agent/tool design: a reviewable plan, a typed tool registry, and
  deterministic assertions as the safety net under any future LLM planner.
- Failure thinking: the two failure modes that matter (rejected downstream,
  silently dropped) are first-class scenarios with diagnosable evidence.

## Design decisions

- **MCP-shaped tools, mock handlers.** The registry mirrors how MCP advertises
  tools (`name`, `description`, `input_schema`), so swapping a mock handler
  for a real MCP client call changes nothing in the agent.
- **Deterministic planner, no LLM required.** The plan is explicit and
  reviewable; an LLM could later *choose* among the same tools without
  changing the verification logic. Determinism also makes CI runs stable.
- **Poll, never sleep-and-hope.** The DB check polls with a bounded number of
  attempts and records every attempt as evidence.
- **Unique `event_id` per run** (`evt-<8 hex>`) so evidence is traceable and
  reruns never collide with old data.
- **Assertions never crash the run.** A missing record produces FAIL
  assertions with `actual=None`, so the report always shows the full picture
  instead of a stack trace.
- **Evidence first.** Inputs, outputs, expected and actual are all in the
  report — a failure should be diagnosable from the report alone.
- **Stdlib only.** Zero install friction; `requirements.txt` documents that.

## What I learned

- The broker ack is the weakest signal in the chain; the enquiry API and the
  alarm/metric checks are what turn "accepted" into "verified".
- Keeping assertions deterministic while making the *planner* swappable is the
  clean seam between classic test automation and agentic testing.
- A report designed for diagnosis (expected vs actual, every tool call) is
  worth more than a green tick — especially for the silent-drop case.

## Caveats and limits (honest)

- **Mocks, not real systems.** Kafka, the database, the enquiry API, alarms
  and metrics are in-process mocks; no broker, database or network is used,
  and no API key is needed. All data is generic and synthetic — this is a
  sanitised portfolio project, not production code from any employer.
- **No LLM in the loop yet.** Planning is deterministic and rule-based; the
  MCP-shaped registry is the integration point, not a live MCP connection.
- One goal/scenario family (balance adjustment) — breadth comes from the
  companion projects, not from many goals here.

## Roadmap

- A **real MCP server** exposing the same five tools over stdio/HTTP, with the
  agent (or an LLM) as the MCP client.
- **Real Kafka** producer/consumer checks: schema-registry validation,
  consumer-lag and dead-letter-topic assertions, replay/idempotency checks.
- Real enquiry API calls with auth, retries with backoff, and contract
  (schema) assertions on responses.
- **LLM-driven planning** for new goals, constrained to the registered tools,
  with the deterministic assertions kept as the safety net.
- Parallel scenario execution, HTML report, trend history.
- Secrets via environment/secret manager, structured logging, and
  OpenTelemetry traces correlated by `event_id`.

## Built with

Python 3.10+ standard library only (`json`, `argparse`, `unittest`,
`dataclasses`) · GitHub Actions CI · Mermaid diagrams. No third-party
dependencies.

## Contributing and changelog

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).

## Author

Jasim Fahadh — Senior SDET / QA Automation Engineer (8+ years), Chennai.
Python, Robot Framework, Kafka, Kubernetes, telecom BSS, MCP-based agents.

## License

MIT — see [LICENSE](LICENSE).
