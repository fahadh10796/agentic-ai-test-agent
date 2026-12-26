"""The test agent: plan from a goal, call tools, assert field by field.

The flow mirrors how an SDET verifies an async, event-driven system:
publish with a unique ID, poll the store instead of sleeping, confirm
through the public API, then check alarms and metrics. A broker
acknowledgement alone is never treated as proof of processing.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from .report import Assertion, Report, Step
from .tools import ToolRegistry, build_registry

DEFAULT_GOAL = "verify balance adjustment event is processed end to end"

# Generic sample data only.
SAMPLE_EVENT = {
    "customer_id": "CUST-1001",
    "event_type": "balance_adjustment",
    "amount": 250.00,
    "currency": "USD",
    "occurred_at": "2026-01-01T00:00:00Z",
}


class TestAgent:
    """Plans and executes one end-to-end verification against the tools."""

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        scenario: str = "happy",
        poll_attempts: int = 3,
        poll_interval_seconds: float = 0.0,
    ) -> None:
        self.scenario = scenario
        self.registry = registry or build_registry(scenario)
        self.poll_attempts = poll_attempts
        self.poll_interval_seconds = poll_interval_seconds

    def plan(self, goal: str) -> list[str]:
        """Turn a plain-language goal into an ordered, checkable plan."""
        return [
            "Publish a balance adjustment event with a unique event_id",
            "Poll the database until the event is stored (or attempts run out)",
            "Confirm the same event through the enquiry API",
            "Check that no critical alarm is active",
            "Check the processed-events metric moved",
            "Assert every field matches what was published",
        ]

    def run(self, goal: str = DEFAULT_GOAL) -> Report:
        report = Report(goal=goal, scenario=self.scenario, plan=self.plan(goal))

        event = {"event_id": f"evt-{uuid.uuid4().hex[:8]}", **SAMPLE_EVENT}
        if self.scenario == "bad-event":
            # A genuinely invalid payload, so the failure evidence shows
            # *why* downstream validation rejected it.
            event["amount"] = -250.00

        published = self._call(
            report,
            "Publish balance adjustment event",
            "publish_event",
            {"topic": "billing.events", "event": event},
        )

        db_result = self._poll_db(report, event["event_id"])

        enquiry = self._call(
            report,
            "Confirm event via enquiry API",
            "call_enquiry_api",
            {"customer_id": event["customer_id"], "event_id": event["event_id"]},
        )

        alarms = self._call(
            report,
            "Check for critical alarms",
            "check_alarm",
            {"severity": "critical"},
        )

        metric = self._call(
            report,
            "Check processed-events metric",
            "check_metric",
            {"name": "events_processed_total"},
        )

        self._assert_all(report, event, published, db_result, enquiry, alarms, metric)
        return report

    # -- internals ---------------------------------------------------------

    def _call(
        self, report: Report, action: str, tool: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        output = self.registry.call(tool, arguments)
        report.steps.append(
            Step(
                step=len(report.steps) + 1,
                action=action,
                tool=tool,
                input=arguments,
                output=output,
            )
        )
        return output

    def _poll_db(self, report: Report, event_id: str) -> dict[str, Any]:
        """Poll for the async write; record every attempt as evidence."""
        result: dict[str, Any] = {"found": False, "record": None}
        for attempt in range(1, self.poll_attempts + 1):
            result = self._call(
                report,
                f"Poll database for stored event (attempt {attempt}/{self.poll_attempts})",
                "query_db",
                {"event_id": event_id},
            )
            if result["found"]:
                break
            if self.poll_interval_seconds:
                time.sleep(self.poll_interval_seconds)
        return result

    def _assert_all(
        self,
        report: Report,
        event: dict[str, Any],
        published: dict[str, Any],
        db_result: dict[str, Any],
        enquiry: dict[str, Any],
        alarms: dict[str, Any],
        metric: dict[str, Any],
    ) -> None:
        record = db_result.get("record") or {}
        body = enquiry.get("body") or {}

        def check(name: str, expected: Any, actual: Any) -> None:
            report.assertions.append(
                Assertion(
                    name=name,
                    expected=expected,
                    actual=actual,
                    passed=expected == actual,
                )
            )

        check("publish accepted by broker", True, published.get("accepted"))
        check("event stored in database", True, db_result.get("found"))
        check("db.customer_id", event["customer_id"], record.get("customer_id"))
        check("db.event_type", event["event_type"], record.get("event_type"))
        check("db.amount", event["amount"], record.get("amount"))
        check("db.currency", event["currency"], record.get("currency"))
        check("db.status", "processed", record.get("status"))
        check("enquiry API status code", 200, enquiry.get("status_code"))
        check("enquiry.customer_id", event["customer_id"], body.get("customer_id"))
        check("enquiry.amount", event["amount"], body.get("amount"))
        check("no critical alarms", 0, alarms.get("count"))
        check("events_processed_total >= 1", True, (metric.get("value") or 0) >= 1)
