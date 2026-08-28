"""The broker: the only path from an agent to Microsoft Graph.

Enforcement happens here rather than in the tools, so a new tool cannot forget
to check. Adding a tool means declaring its scopes; there is no code path that
reaches Graph without passing through `Broker.call`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from .redaction import redact
from .registry import Registry, registry as default_registry
from .transport import FakeTransport, Transport


class ScopeDenied(PermissionError):
    """The tool needs scopes the token does not carry."""


class WriteBlocked(PermissionError):
    """The tool mutates state and writes are not enabled for this session."""


@dataclass
class AuditEntry:
    tool: str
    granted: list[str]
    required: list[str]
    mutates: bool
    outcome: str
    detail: str = ""
    args: dict[str, Any] = field(default_factory=dict)
    duration_ms: float = 0.0


@dataclass
class Broker:
    granted_scopes: set[str]
    transport: Transport | None = None
    allow_writes: bool = False
    registry: Registry = field(default_factory=lambda: default_registry)
    audit: list[AuditEntry] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.transport is None:
            self.transport = FakeTransport({})

    @classmethod
    def from_token_claims(cls, claims: dict[str, Any], **kwargs: Any) -> "Broker":
        """Build a broker from the scopes the tenant actually issued.

        Application permissions arrive in `roles`; delegated permissions arrive
        in `scp` as a space-separated string. Reading the token rather than a
        config file means the enforced set matches what was really granted, and
        a consent that was never approved fails closed.
        """
        granted = set(claims.get("roles") or [])
        granted |= set((claims.get("scp") or "").split())
        return cls(granted_scopes=granted, **kwargs)

    def available(self) -> list[str]:
        return sorted(
            t.name
            for t in self.registry.readable_with(self.granted_scopes)
            if self.allow_writes or not t.mutates
        )

    def schemas(self) -> list[dict[str, Any]]:
        return self.registry.schemas(self.granted_scopes, self.allow_writes)

    def call(self, name: str, **kwargs: Any) -> Any:
        tool = self.registry.get(name)
        started = time.perf_counter()

        def record(outcome: str, detail: str = "") -> AuditEntry:
            entry = AuditEntry(
                tool=name,
                granted=sorted(self.granted_scopes),
                required=sorted(tool.scopes),
                mutates=tool.mutates,
                outcome=outcome,
                detail=detail,
                args=redact(kwargs),
                duration_ms=round((time.perf_counter() - started) * 1000, 2),
            )
            self.audit.append(entry)
            return entry

        missing = tool.scopes - self.granted_scopes
        if missing:
            record("denied", f"missing {sorted(missing)}")
            raise ScopeDenied(
                f"{name} requires {sorted(tool.scopes)}; token is missing {sorted(missing)}"
            )

        if tool.mutates and not self.allow_writes:
            record("blocked", "writes disabled for this session")
            raise WriteBlocked(
                f"{name} mutates state; construct Broker(allow_writes=True) to permit it"
            )

        result = tool.fn(self.transport, **kwargs)
        record("ok")
        return result
