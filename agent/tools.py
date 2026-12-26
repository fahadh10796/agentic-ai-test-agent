"""Mock tools exposed through an MCP-shaped tool registry.

Each tool has the same shape an MCP server would advertise to a client:
``name``, ``description``, ``input_schema`` (JSON Schema) and a handler.
Here the handlers are in-process mocks, so the project runs anywhere with
no broker, database, network or API key. Swapping a handler for a real
MCP client call does not change the agent that uses the registry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

SCENARIOS = ("happy", "bad-event", "missing-event")


@dataclass
class Tool:
    """One callable tool, described the way MCP describes tools."""

    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], dict[str, Any]]

    def describe(self) -> dict[str, Any]:
        """Return the public description (everything except the handler)."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


class ToolRegistry:
    """A tiny registry: register tools, list them, call them by name."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool name: {tool.name}")
        self._tools[tool.name] = tool

    def list_tools(self) -> list[dict[str, Any]]:
        return [tool.describe() for tool in self._tools.values()]

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in self._tools:
            raise KeyError(f"unknown tool: {name}")
        tool = self._tools[name]
        _validate_required(tool, arguments)
        return tool.handler(arguments)


def _validate_required(tool: Tool, arguments: dict[str, Any]) -> None:
    """Check the ``required`` fields declared in the tool's input schema."""
    for field_name in tool.input_schema.get("required", []):
        if field_name not in arguments:
            raise ValueError(f"{tool.name}: missing required field '{field_name}'")


@dataclass
class MockSystem:
    """In-memory stand-in for a broker, a consumer, a DB and an API.

    ``scenario`` controls how the simulated downstream behaves:
    - ``happy``:         the event is validated, stored and queryable.
    - ``bad-event``:     validation rejects the event; it lands in an
                         error store and raises a critical alarm.
    - ``missing-event``: the publish is acknowledged but the event never
                         reaches the store (a silent drop).
    """

    scenario: str = "happy"
    store: dict[str, dict[str, Any]] = field(default_factory=dict)
    error_store: list[dict[str, Any]] = field(default_factory=list)
    alarms: list[dict[str, Any]] = field(default_factory=list)
    metrics: dict[str, float] = field(
        default_factory=lambda: {
            "events_published_total": 0,
            "events_processed_total": 0,
            "events_rejected_total": 0,
        }
    )

    # -- tool handlers -----------------------------------------------------

    def publish_event(self, args: dict[str, Any]) -> dict[str, Any]:
        event = dict(args["event"])
        self.metrics["events_published_total"] += 1

        if self.scenario == "bad-event":
            reason = "schema validation failed: amount must be greater than 0"
            self.error_store.append({"event": event, "reason": reason})
            self.metrics["events_rejected_total"] += 1
            self.alarms.append(
                {
                    "name": "event_validation_failed",
                    "severity": "critical",
                    "event_id": event["event_id"],
                    "message": reason,
                }
            )
            return {
                "accepted": True,
                "topic": args["topic"],
                "event_id": event["event_id"],
                "offset": 0,
                "note": "acknowledged by broker; downstream processing is async",
            }

        if self.scenario == "missing-event":
            # Acknowledged, then silently dropped downstream: nothing is
            # stored, no alarm fires. Only end-to-end verification catches it.
            return {
                "accepted": True,
                "topic": args["topic"],
                "event_id": event["event_id"],
                "offset": 0,
                "note": "acknowledged by broker; downstream processing is async",
            }

        record = {**event, "status": "processed", "stored_at": "2026-01-01T00:00:05Z"}
        self.store[event["event_id"]] = record
        self.metrics["events_processed_total"] += 1
        return {
            "accepted": True,
            "topic": args["topic"],
            "event_id": event["event_id"],
            "offset": 0,
            "note": "acknowledged by broker; downstream processing is async",
        }

    def query_db(self, args: dict[str, Any]) -> dict[str, Any]:
        record = self.store.get(args["event_id"])
        return {"found": record is not None, "record": record}

    def call_enquiry_api(self, args: dict[str, Any]) -> dict[str, Any]:
        record = self.store.get(args["event_id"])
        if record is None or record["customer_id"] != args["customer_id"]:
            return {
                "status_code": 404,
                "body": {"error": "event not found", "event_id": args["event_id"]},
            }
        return {"status_code": 200, "body": dict(record)}

    def check_alarm(self, args: dict[str, Any]) -> dict[str, Any]:
        active = [
            alarm
            for alarm in self.alarms
            if alarm["severity"] == args.get("severity", "critical")
        ]
        return {"active_alarms": active, "count": len(active)}

    def check_metric(self, args: dict[str, Any]) -> dict[str, Any]:
        name = args["name"]
        return {"name": name, "value": self.metrics.get(name)}


def build_registry(scenario: str = "happy") -> ToolRegistry:
    """Create a registry wired to a fresh mock system for ``scenario``."""
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario: {scenario} (choose from {SCENARIOS})")

    system = MockSystem(scenario=scenario)
    registry = ToolRegistry()

    registry.register(
        Tool(
            name="publish_event",
            description="Publish a billing event to the mock event topic (mock Kafka producer).",
            input_schema={
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "event": {"type": "object"},
                },
                "required": ["topic", "event"],
            },
            handler=system.publish_event,
        )
    )
    registry.register(
        Tool(
            name="query_db",
            description="Look up a processed event by event_id in the mock database.",
            input_schema={
                "type": "object",
                "properties": {"event_id": {"type": "string"}},
                "required": ["event_id"],
            },
            handler=system.query_db,
        )
    )
    registry.register(
        Tool(
            name="call_enquiry_api",
            description="Call the mock enquiry REST API for one customer's event.",
            input_schema={
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"},
                    "event_id": {"type": "string"},
                },
                "required": ["customer_id", "event_id"],
            },
            handler=system.call_enquiry_api,
        )
    )
    registry.register(
        Tool(
            name="check_alarm",
            description="List active alarms at a severity (default: critical).",
            input_schema={
                "type": "object",
                "properties": {"severity": {"type": "string"}},
                "required": [],
            },
            handler=system.check_alarm,
        )
    )
    registry.register(
        Tool(
            name="check_metric",
            description="Read one named counter from the mock metrics store.",
            input_schema={
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
            handler=system.check_metric,
        )
    )
    return registry
