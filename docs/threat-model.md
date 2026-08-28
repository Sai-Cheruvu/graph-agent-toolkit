# Threat model

The question this repository answers is narrow: **what can the agent do that
nobody intended?**

## Assumptions

- The model can be induced to attempt any tool call. Prompt injection in a
  message body is expected, not exceptional — the agent reads untrusted mail.
- The token is valid. This is not defending against a stolen credential; Entra
  and Graph do that.
- The audit log is readable by more people than the mailbox is.

## Controls

| Threat | Control | Test |
|---|---|---|
| Injected instruction triggers a tool the agent was never meant to have | Scopes checked per call against the token's real claims | `test_denies_a_tool_whose_scopes_are_missing` |
| Agent sends mail during what was meant to be a read-only session | Writes off by default, enabled per session | `test_write_tool_is_blocked_by_default` |
| Over-broad consent granted at app registration | Tools hidden from the model unless their scopes are present | `test_schemas_hide_tools_the_token_cannot_use` |
| Model is shown a write tool it must not use | Write schemas withheld in read-only mode | `test_schemas_hide_write_tools_in_read_only_mode` |
| Audit log becomes a second copy of the mailbox | Bodies replaced with a length, addresses and phone numbers masked | `test_message_bodies_are_not_copied_into_the_audit_log` |
| Silent failure hides an attempted breach | Denials and blocks are recorded, not just raised | `test_denial_is_recorded_in_the_audit_log` |

## Deliberate gaps

- **No rate limiting.** An agent that calls `list_messages` in a loop is a cost
  problem, not a security one, and belongs in the telemetry layer.
- **No content inspection of tool output.** A malicious instruction inside a
  message body is still returned to the model. The defence is that the model
  cannot act on it beyond the scopes it holds — containment, not prevention.
- **No per-recipient allowlist on `send_mail`.** Worth adding before any real
  deployment with writes enabled.

The last two are the ones to fix first if this were going anywhere near
production.
