import pytest

from graph_tools import Broker, ScopeDenied, WriteBlocked
from graph_tools.transport import FakeTransport, GraphError

from .fixtures import FIXTURES


def broker(scopes, **kwargs):
    return Broker(
        granted_scopes=set(scopes),
        transport=FakeTransport(FIXTURES),
        **kwargs,
    )


# --- scope enforcement ------------------------------------------------------

def test_allows_a_tool_whose_scopes_are_granted():
    result = broker({"Mail.Read"}).call("list_messages", top=2)
    assert len(result) == 2


def test_denies_a_tool_whose_scopes_are_missing():
    with pytest.raises(ScopeDenied) as err:
        broker({"Mail.Read"}).call("list_events")
    assert "Calendars.Read" in str(err.value)


def test_denial_is_recorded_in_the_audit_log():
    b = broker({"Mail.Read"})
    with pytest.raises(ScopeDenied):
        b.call("list_events")
    assert b.audit[-1].outcome == "denied"
    assert b.audit[-1].tool == "list_events"


# --- write protection -------------------------------------------------------

def test_write_tool_is_blocked_by_default():
    with pytest.raises(WriteBlocked):
        broker({"Mail.Send"}).call(
            "send_mail", to="a@b.test", subject="hi", body="hello"
        )


def test_write_tool_runs_when_writes_are_enabled():
    b = broker({"Mail.Send"}, allow_writes=True)
    assert b.call("send_mail", to="a@b.test", subject="hi", body="hello")["status"] == "accepted"


def test_write_still_requires_its_scope_even_when_writes_are_enabled():
    with pytest.raises(ScopeDenied):
        broker({"Mail.Read"}, allow_writes=True).call(
            "send_mail", to="a@b.test", subject="hi", body="hello"
        )


# --- what the model is shown ------------------------------------------------

def test_schemas_hide_write_tools_in_read_only_mode():
    names = {s["function"]["name"] for s in broker({"Mail.Read", "Mail.Send"}).schemas()}
    assert "list_messages" in names
    assert "send_mail" not in names


def test_schemas_hide_tools_the_token_cannot_use():
    names = {s["function"]["name"] for s in broker({"Mail.Read"}).schemas()}
    assert "list_events" not in names
    assert "search_files" not in names


def test_available_matches_schemas():
    b = broker({"Mail.Read", "Calendars.Read"})
    assert set(b.available()) == {
        s["function"]["name"] for s in b.schemas()
    }


# --- token claims -----------------------------------------------------------

def test_scopes_are_read_from_application_roles():
    b = Broker.from_token_claims({"roles": ["Mail.Read", "Files.Read.All"]})
    assert "Mail.Read" in b.granted_scopes


def test_scopes_are_read_from_delegated_scp():
    b = Broker.from_token_claims({"scp": "Mail.Read Calendars.Read"})
    assert b.granted_scopes == {"Mail.Read", "Calendars.Read"}


def test_a_token_with_no_scopes_exposes_no_tools():
    assert Broker.from_token_claims({}).available() == []


def test_schema_is_stable_across_calls():
    b = broker({"Mail.Read"})
    first = b.registry.get("search_messages").schema()
    second = b.registry.get("search_messages").schema()
    assert first == second
    assert first["function"]["parameters"]["required"] == ["query"]
