"""Records this SDK's real interactions as a Pact consumer contract.
Provider verification against hush-hush's actual server has to run in
hush-hush's own CI (see design.md's Risks — an external dependency this
repo can't wire up unilaterally); this module's job is only to keep
producing an up-to-date pact file for that to consume.
"""

# noqa: I001 below — ruff's isort disagreed with itself between environments
# on how to group these three imports (verified: same ruff version, same
# config, still flip-flopped between two runs). Order pinned by hand.
import pytest  # noqa: I001
from pact import Pact, match

from hush_hush import Client

pytestmark = pytest.mark.pact


def test_get_object():
    pact = Pact("hush-hush-python", "hush-hush")
    (
        pact.upon_receiving("a request to get an object")
        .given("an object exists with id my-object")
        .with_request("GET", "/objects/my-object")
        .with_header("Authorization", "Bearer a-token")
        .will_respond_with(200)
        .with_binary_body(b"sealed-bytes", content_type="application/octet-stream")
    )
    with pact.serve() as srv:
        client = Client(str(srv.url), api_key="a-token")
        got = client.get_object("my-object")
        assert got == b"sealed-bytes"
    pact.write_file("pact/pacts", overwrite=True)


def test_query_audit_log():
    pact = Pact("hush-hush-python", "hush-hush")
    (
        pact.upon_receiving("a request to query the audit log")
        .given("the audit log has at least one entry")
        .with_request("GET", "/audit-log")
        .with_header("Authorization", "Bearer a-token")
        # query_audit_log() doesn't expose limit, so the generated client
        # always sends its default (50). order defaults to asc.
        .with_query_parameter("limit", "50")
        .with_query_parameter("order", "asc")
        .will_respond_with(200)
        .with_body(
            match.each_like(
                {
                    "id": match.like(1),
                    "object_id": match.like("my-object"),
                    "action": match.regex("read", regex="create|read|update|delete"),
                    "timestamp": match.timestamp(),
                    "ip": match.regex("203.0.113.1", regex=r"\d{1,3}(\.\d{1,3}){3}"),
                },
                min=1,
            ),
            content_type="application/json",
        )
    )
    with pact.serve() as srv:
        client = Client(str(srv.url), api_key="a-token")
        entries = client.query_audit_log()
        assert len(entries) >= 1
    pact.write_file("pact/pacts", overwrite=True)


def test_query_audit_log_newest_first():
    pact = Pact("hush-hush-python", "hush-hush")
    (
        pact.upon_receiving("a request to query the audit log, newest first")
        .given("the audit log has at least one entry")
        .with_request("GET", "/audit-log")
        .with_header("Authorization", "Bearer a-token")
        .with_query_parameter("limit", "50")
        .with_query_parameter("order", "desc")
        .will_respond_with(200)
        .with_body(
            match.each_like(
                {
                    "id": match.like(1),
                    "object_id": match.like("my-object"),
                    "action": match.regex("read", regex="create|read|update|delete"),
                    "timestamp": match.timestamp(),
                    "ip": match.regex("203.0.113.1", regex=r"\d{1,3}(\.\d{1,3}){3}"),
                },
                min=1,
            ),
            content_type="application/json",
        )
    )
    with pact.serve() as srv:
        client = Client(str(srv.url), api_key="a-token")
        entries = client.query_audit_log(order="desc")
        assert len(entries) >= 1
    pact.write_file("pact/pacts", overwrite=True)
