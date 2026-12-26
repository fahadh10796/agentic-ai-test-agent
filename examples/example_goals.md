# Example runs

Happy path — the event is published, stored and visible via the API:

```bash
python3 -m agent run --goal "verify balance adjustment event is processed end to end"
```

Invalid payload — downstream validation rejects it and raises an alarm:

```bash
python3 -m agent run --goal "verify balance adjustment event is processed end to end" --scenario bad-event
```

Silent drop — the publish is acknowledged but the event never lands.
No alarm fires; only the end-to-end assertions catch it:

```bash
python3 -m agent run --goal "verify balance adjustment event is processed end to end" --scenario missing-event
```

Each run writes `output/report.json` and `output/report.md` and exits
with code `0` on PASS, `1` on FAIL, so it can gate a CI job.
