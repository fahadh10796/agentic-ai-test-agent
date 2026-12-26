# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-26

### Added

- MCP-shaped tool registry (`publish_event`, `query_db`, `call_enquiry_api`,
  `check_alarm`, `check_metric`) with in-process mock handlers.
- Deterministic planner: goal → ordered plan → tool calls → 12 field-level
  assertions → JSON + Markdown evidence report.
- Three scenarios: `happy` (PASS 12/12), `bad-event` (FAIL 1/12) and
  `missing-event` (silent drop), with CI-friendly exit codes.
- 11 unit tests (stdlib `unittest`), GitHub Actions CI, terminal demo image
  (`docs/demo.svg`) and a static evidence-report page (`docs/index.html`).
