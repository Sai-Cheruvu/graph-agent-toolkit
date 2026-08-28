"""Tool declarations.

Each tool states the Graph scopes it needs and whether it mutates state. The
declaration is data, not a docstring: the broker reads it, and the JSON Schema
handed to the model is generated from the same object, so the two cannot drift
apart.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .transport import Transport


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    scopes: frozenset[str]
    mutates: bool
    parameters: dict[str, Any]
    required: tuple[str, ...]
    fn: Callable[..., Any]

    def schema(self) -> dict[str, Any]:
        # Built fresh each call and never mutating `self.parameters` — an
        # earlier version popped a marker key out of the shared dict, so the
        # second call to schema() produced a different schema from the first.
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {k: dict(v) for k, v in self.parameters.items()},
                    "required": list(self.required),
                    "additionalProperties": False,
                },
            },
        }


@dataclass
class Registry:
    tools: dict[str, Tool] = field(default_factory=dict)

    def add(self, tool: Tool) -> None:
        self.tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        if name not in self.tools:
            raise KeyError(f"unknown tool {name!r}")
        return self.tools[name]

    def readable_with(self, granted: set[str]) -> list[Tool]:
        return [t for t in self.tools.values() if t.scopes <= granted]

    def schemas(self, granted: set[str], allow_writes: bool) -> list[dict[str, Any]]:
        return [
            t.schema()
            for t in self.readable_with(granted)
            if allow_writes or not t.mutates
        ]


registry = Registry()


def tool(
    name: str,
    description: str,
    scopes: set[str],
    mutates: bool,
    parameters: dict,
    required: tuple[str, ...] = (),
):
    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        registry.add(
            Tool(
                name=name,
                description=description,
                scopes=frozenset(scopes),
                mutates=mutates,
                parameters=parameters,
                required=required,
                fn=fn,
            )
        )
        return fn

    return decorator


# --- read tools -------------------------------------------------------------

@tool("list_messages", "List recent messages in the signed-in mailbox.",
      {"Mail.Read"}, False,
      {"top": {"type": "integer", "description": "How many to return, max 50"},
       "unread_only": {"type": "boolean"}})
def list_messages(transport: Transport, top: int = 10, unread_only: bool = False):
    params: dict[str, Any] = {"$top": min(top, 50)}
    if unread_only:
        params["$filter"] = "isRead eq false"
    return transport.get("/me/messages", params)["value"]


@tool("search_messages", "Full-text search across the mailbox.",
      {"Mail.Read"}, False,
      {"query": {"type": "string"}, "top": {"type": "integer"}},
      required=("query",))
def search_messages(transport: Transport, query: str, top: int = 10):
    return transport.get("/me/messages", {"$search": f'"{query}"', "$top": top})["value"]


@tool("get_message", "Fetch one message by id.", {"Mail.Read"}, False,
      {"message_id": {"type": "string"}}, required=("message_id",))
def get_message(transport: Transport, message_id: str):
    items = transport.get("/me/messages", {"$top": 50})["value"]
    for item in items:
        if item.get("id") == message_id:
            return item
    return None


@tool("list_events", "List calendar events.", {"Calendars.Read"}, False,
      {"top": {"type": "integer"}})
def list_events(transport: Transport, top: int = 10):
    return transport.get("/me/events", {"$top": top})["value"]


@tool("find_free_slots", "Hours with no scheduled event, from the next N events.",
      {"Calendars.Read"}, False, {"top": {"type": "integer"}})
def find_free_slots(transport: Transport, top: int = 20):
    events = transport.get("/me/events", {"$top": top})["value"]
    busy = {e.get("start", {}).get("dateTime", "")[:13] for e in events}
    return sorted(h for h in busy if h)


@tool("search_files", "Search OneDrive and SharePoint files.",
      {"Files.Read.All"}, False, {"query": {"type": "string"}},
      required=("query",))
def search_files(transport: Transport, query: str):
    return transport.get(f"/me/drive/root/search(q='{query}')", {"$top": 25})["value"]


# --- write tools ------------------------------------------------------------

@tool("send_mail", "Send a new message.", {"Mail.Send"}, True,
      {"to": {"type": "string"}, "subject": {"type": "string"},
       "body": {"type": "string"}}, required=("to", "subject", "body"))
def send_mail(transport: Transport, to: str, subject: str, body: str):
    return transport.post("/me/sendMail", {
        "message": {
            "subject": subject,
            "body": {"contentType": "Text", "content": body},
            "toRecipients": [{"emailAddress": {"address": to}}],
        }
    })


@tool("reply_to_message", "Reply to an existing message.", {"Mail.Send"}, True,
      {"message_id": {"type": "string"}, "body": {"type": "string"}},
      required=("message_id", "body"))
def reply_to_message(transport: Transport, message_id: str, body: str):
    return transport.post(f"/me/messages/{message_id}/reply", {"comment": body})


@tool("create_event", "Create a calendar event.", {"Calendars.ReadWrite"}, True,
      {"subject": {"type": "string"}, "start": {"type": "string"},
       "end": {"type": "string"}}, required=("subject", "start", "end"))
def create_event(transport: Transport, subject: str, start: str, end: str):
    return transport.post("/me/events", {
        "subject": subject,
        "start": {"dateTime": start, "timeZone": "Australia/Melbourne"},
        "end": {"dateTime": end, "timeZone": "Australia/Melbourne"},
    })
