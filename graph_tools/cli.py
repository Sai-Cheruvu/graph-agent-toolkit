"""Small CLI for running a tool against a live tenant."""

from __future__ import annotations

import argparse
import json
import sys

from .auth import acquire_token, decode_claims
from .broker import Broker
from .transport import HttpTransport


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="graph_tools")
    parser.add_argument("tool")
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--query")
    parser.add_argument("--allow-writes", action="store_true")
    args = parser.parse_args(argv)

    token = acquire_token()
    broker = Broker.from_token_claims(
        decode_claims(token),
        transport=HttpTransport(lambda: token),
        allow_writes=args.allow_writes,
    )

    kwargs = {"top": args.top}
    if args.query:
        kwargs["query"] = args.query
        kwargs.pop("top", None)

    result = broker.call(args.tool, **kwargs)
    print(json.dumps(result, indent=2, default=str))
    for entry in broker.audit:
        print(f"  audit: {entry.tool} {entry.outcome} {entry.duration_ms} ms", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
