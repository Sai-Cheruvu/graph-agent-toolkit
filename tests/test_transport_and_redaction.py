import pytest

from graph_tools import Broker
from graph_tools.redaction import redact, redact_text
from graph_tools.transport import FakeTransport, GraphError

from .fixtures import FIXTURES


def test_paging_emits_a_next_link_when_more_remain():
    page = FakeTransport(FIXTURES).get("/me/messages", {"$top": 2})
    assert len(page["value"]) == 2
    assert "@odata.nextLink" in page


def test_last_page_has_no_next_link():
    page = FakeTransport(FIXTURES).get("/me/messages", {"$top": 50})
    assert "@odata.nextLink" not in page


def test_unread_filter_is_applied():
    result = Broker(
        granted_scopes={"Mail.Read"}, transport=FakeTransport(FIXTURES)
    ).call("list_messages", top=10, unread_only=True)
    assert {m["id"] for m in result} == {"m1", "m3"}


def test_search_matches_on_body_and_subject():
    result = Broker(
        granted_scopes={"Mail.Read"}, transport=FakeTransport(FIXTURES)
    ).call("search_messages", query="interview")
    assert [m["id"] for m in result] == ["m1"]


def test_throttling_surfaces_as_a_graph_error():
    transport = FakeTransport(FIXTURES, throttle_first=True)
    with pytest.raises(GraphError) as err:
        transport.get("/me/messages", {"$top": 1})
    assert err.value.status == 429


# --- redaction --------------------------------------------------------------

def test_email_addresses_are_masked():
    assert redact_text("write to talent@example-corp.test") == (
        "write to t***@example-corp.test"
    )


def test_phone_numbers_are_removed():
    assert "[phone]" in redact_text("call 0412 345 678 today")


def test_message_bodies_are_not_copied_into_the_audit_log():
    out = redact({"body": "a" * 500, "subject": "Interview"})
    assert out["body"] == "[redacted 500 chars]"
    assert out["subject"] == "Interview"


def test_audit_args_are_redacted():
    b = Broker(
        granted_scopes={"Mail.Send"},
        transport=FakeTransport(FIXTURES),
        allow_writes=True,
    )
    b.call("send_mail", to="person@example.test", subject="hi", body="secret")
    assert b.audit[-1].args["to"] == "p***@example.test"
