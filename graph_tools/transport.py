"""Graph transport: a real HTTP client and a fake used by the tests."""

from __future__ import annotations

import json
import time
from typing import Any, Protocol
from urllib.parse import parse_qs, urlparse


class Transport(Protocol):
    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]: ...
    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]: ...


class GraphError(RuntimeError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"graph {status}: {message}")
        self.status = status


class HttpTransport:
    """Live Microsoft Graph transport with throttle handling.

    Graph answers 429 with a Retry-After header far more often than its docs
    suggest, particularly on `$search`. Honouring that header is the difference
    between an agent that degrades and one that fails a user's request.
    """

    BASE = "https://graph.microsoft.com/v1.0"

    def __init__(self, token_provider, max_retries: int = 3) -> None:
        self._token = token_provider
        self.max_retries = max_retries

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        import requests

        url = path if path.startswith("http") else f"{self.BASE}{path}"
        for attempt in range(self.max_retries + 1):
            resp = requests.request(
                method,
                url,
                headers={
                    "Authorization": f"Bearer {self._token()}",
                    "Content-Type": "application/json",
                },
                timeout=30,
                **kwargs,
            )
            if resp.status_code == 429 and attempt < self.max_retries:
                time.sleep(float(resp.headers.get("Retry-After", 2)))
                continue
            if resp.status_code >= 400:
                raise GraphError(resp.status_code, resp.text[:400])
            return resp.json() if resp.content else {}
        raise GraphError(429, "throttled after retries")

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request("GET", path, params=params or {})

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", path, data=json.dumps(body))


class FakeTransport:
    """In-memory Graph stand-in covering the slice these tools use.

    Implements paging via `@odata.nextLink`, `$top`, `$filter` on `from` and
    `isRead`, `$search`, and a scripted 429 so throttle handling is exercised
    in tests rather than in production.
    """

    def __init__(self, fixtures: dict[str, list[dict[str, Any]]], throttle_first: bool = False) -> None:
        self.fixtures = fixtures
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self._throttle_pending = throttle_first

    def _collection(self, path: str) -> list[dict[str, Any]]:
        if "/messages" in path:
            return self.fixtures.get("messages", [])
        if "/events" in path or "calendarView" in path:
            return self.fixtures.get("events", [])
        if "/drive" in path or "search(q=" in path:
            return self.fixtures.get("files", [])
        raise GraphError(404, f"no fixture for {path}")

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = params or {}
        self.calls.append(("GET", path, params))

        if self._throttle_pending:
            self._throttle_pending = False
            raise GraphError(429, "throttled")

        items = list(self._collection(path))

        search = params.get("$search")
        if search:
            needle = str(search).strip('"').lower()
            items = [
                i for i in items
                if needle in json.dumps(i).lower()
            ]

        filt = params.get("$filter", "")
        if "isRead eq false" in filt:
            items = [i for i in items if not i.get("isRead", False)]
        if "from/emailAddress/address eq" in filt:
            addr = filt.split("eq")[-1].strip().strip("'")
            items = [
                i for i in items
                if i.get("from", {}).get("emailAddress", {}).get("address") == addr
            ]

        skip = int(parse_qs(urlparse(path).query).get("$skip", [0])[0])
        top = int(params.get("$top", 10))
        page = items[skip : skip + top]
        result: dict[str, Any] = {"value": page}
        if skip + top < len(items):
            result["@odata.nextLink"] = f"{path.split('?')[0]}?$skip={skip + top}"
        return result

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("POST", path, body))
        return {"id": "created-1", "status": "accepted"}
