# graph-agent-toolkit

Microsoft Graph as agent tools, with least privilege enforced in code rather
than trusted to the prompt.

Wiring an LLM to Microsoft 365 is easy and that is the problem. The usual
integration hands the agent an application token with `Mail.ReadWrite` and
`Files.ReadWrite.All` and relies on the system prompt to keep it polite. A
prompt is not an access control.

This toolkit inverts it. Every tool declares the Graph scopes it needs and
whether it mutates state. A broker checks the declaration against the scopes
the token actually carries, before the call is made. Writes are dry-run by
default and have to be switched on explicitly, per session.

```python
from graph_tools import Broker, registry

broker = Broker(granted_scopes={"Mail.Read", "Calendars.Read"})

broker.call("list_messages", top=5)          # allowed
broker.call("send_mail", to="x@y.com", ...)  # ScopeDenied: needs Mail.Send
```

## What it enforces

| Rule | Where |
|---|---|
| A tool cannot run without its declared scopes | `Broker.call` |
| A mutating tool cannot run in dry-run mode | `Broker.call` |
| Write tools must be enabled per session, explicitly | `Broker(allow_writes=True)` |
| Every call is logged with scopes, args and outcome | `Broker.audit` |
| Message bodies and addresses are redacted in logs | `redaction.py` |

## Tools

| Tool | Scopes | Mutates |
|---|---|---|
| `list_messages` | `Mail.Read` | no |
| `search_messages` | `Mail.Read` | no |
| `get_message` | `Mail.Read` | no |
| `list_events` | `Calendars.Read` | no |
| `find_free_slots` | `Calendars.Read` | no |
| `search_files` | `Files.Read.All` | no |
| `send_mail` | `Mail.Send` | **yes** |
| `create_event` | `Calendars.ReadWrite` | **yes** |
| `reply_to_message` | `Mail.Send` | **yes** |

Read tools outnumber write tools deliberately. Most useful agent work over a
mailbox is reading, and an agent that cannot write cannot write the wrong
thing.

## Running the tests

```bash
pip install -r requirements.txt
python -m pytest -q
```

The suite runs against a fake Graph transport, so it needs no tenant, no app
registration and no network. The transport implements the small slice of Graph
these tools use — paging via `@odata.nextLink`, `$filter`, `$search`, and the
throttling response Graph actually returns.

## Against a real tenant

```bash
export GRAPH_TENANT_ID=... GRAPH_CLIENT_ID=... GRAPH_CLIENT_SECRET=...
python -m graph_tools.cli list_messages --top 5
```

Authentication is MSAL client credentials. The broker reads the granted scopes
from the token's `roles` claim rather than from configuration, so the enforced
set is what the tenant actually issued, not what the code hoped for.

## Notes

No tenant data, no employer data, and no real addresses appear in this
repository. The fixtures are invented.

MIT licensed.
