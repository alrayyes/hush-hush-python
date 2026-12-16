import json
from urllib.parse import parse_qs

from hush_hush import AsyncClient, AuditAction, Client


def test_query_audit_log_filters(make_server):
    got_query = {}

    def handler(req):
        got_query["value"] = req.path.split("?", 1)[1] if "?" in req.path else ""
        entries = [
            {
                "id": 1,
                "object_id": "obj-1",
                "action": "read",
                "timestamp": "1970-01-01T00:00:00Z",
                "ip": "203.0.113.1",
            }
        ]
        req.send_json(200, json.dumps(entries).encode())

    server = make_server(handler)
    client = Client(server.base_url)
    entries = client.query_audit_log(object_id="obj-1")
    assert len(entries) == 1
    assert entries[0].object_id == "obj-1"
    # Unasked, the client sends the server's own defaults: 50 entries, oldest first.
    assert parse_qs(got_query["value"]) == {
        "object_id": ["obj-1"],
        "limit": ["50"],
        "order": ["asc"],
    }


def test_query_audit_log_sends_the_paging_and_sorting_parameters(make_server):
    got_query = {}
    client = Client(make_server(_audit_handler(got_query)).base_url)

    client.query_audit_log(
        actor="deploy-bot",
        limit=500,
        after=0,
        before=900,
        cursor=42,
        sort="action",
        order="desc",
    )

    assert parse_qs(got_query["value"]) == {
        "actor": ["deploy-bot"],
        "limit": ["500"],
        "after": ["0"],
        "before": ["900"],
        "cursor": ["42"],
        "sort": ["action"],
        "order": ["desc"],
    }


async def test_async_query_audit_log_sends_the_paging_parameters(make_server):
    got_query = {}
    client = AsyncClient(make_server(_audit_handler(got_query)).base_url)

    await client.query_audit_log(limit=2, after=7, actor="ci", sort="actor", cursor=3, before=9)

    assert parse_qs(got_query["value"]) == {
        "actor": ["ci"],
        "limit": ["2"],
        "after": ["7"],
        "before": ["9"],
        "cursor": ["3"],
        "sort": ["actor"],
        "order": ["asc"],
    }


def _audit_handler(got_query):
    def handler(req):
        got_query["value"] = req.path.split("?", 1)[1] if "?" in req.path else ""
        req.send_json(200, b"[]")

    return handler


def test_query_audit_log_order_desc_is_sent(make_server):
    got_query = {}
    server = make_server(_audit_handler(got_query))
    Client(server.base_url).query_audit_log(order="desc")
    assert parse_qs(got_query["value"])["order"] == ["desc"]


def test_query_audit_log_order_defaults_to_asc(make_server):
    got_query = {}
    server = make_server(_audit_handler(got_query))
    Client(server.base_url).query_audit_log()
    assert parse_qs(got_query["value"])["order"] == ["asc"]


async def test_async_query_audit_log_order_desc_is_sent(make_server):
    got_query = {}
    server = make_server(_audit_handler(got_query))
    await AsyncClient(server.base_url).query_audit_log(order="desc")
    assert parse_qs(got_query["value"])["order"] == ["desc"]


async def test_async_query_audit_log_order_defaults_to_asc(make_server):
    got_query = {}
    server = make_server(_audit_handler(got_query))
    await AsyncClient(server.base_url).query_audit_log()
    assert parse_qs(got_query["value"])["order"] == ["asc"]


def _auth_handler(got):
    def handler(req):
        got["value"] = req.headers.get("Authorization")
        req.send_json(200, b"[]")

    return handler


def test_query_audit_log_sends_the_api_key(make_server):
    got = {}
    server = make_server(_auth_handler(got))
    Client(server.base_url, api_key="a-token").query_audit_log()
    assert got["value"] == "Bearer a-token"


async def test_async_query_audit_log_sends_the_api_key(make_server):
    got = {}
    server = make_server(_auth_handler(got))
    await AsyncClient(server.base_url, api_key="a-token").query_audit_log()
    assert got["value"] == "Bearer a-token"


def test_query_audit_log_sends_action_and_not_action_repeated(make_server):
    got_query = {}

    def handler(req):
        got_query["value"] = req.path.split("?", 1)[1] if "?" in req.path else ""
        req.send_json(200, b"[]")

    server = make_server(handler)
    client = Client(server.base_url)
    client.query_audit_log(action=[AuditAction.CREATE, "update"], not_action=[AuditAction.READ])
    query = parse_qs(got_query["value"])
    assert query["action"] == ["create", "update"]
    assert query["not_action"] == ["read"]


async def test_async_query_audit_log_sends_action_and_not_action_repeated(make_server):
    got_query = {}
    client = AsyncClient(make_server(_audit_handler(got_query)).base_url)

    await client.query_audit_log(action=["create", "update"], not_action=[AuditAction.READ])

    query = parse_qs(got_query["value"])
    assert query["action"] == ["create", "update"]
    assert query["not_action"] == ["read"]


def test_query_audit_log_omits_action_filters_when_unset(make_server):
    got_query = {}

    def handler(req):
        got_query["value"] = req.path.split("?", 1)[1] if "?" in req.path else ""
        req.send_json(200, b"[]")

    server = make_server(handler)
    client = Client(server.base_url)
    for kwargs in ({}, {"action": [], "not_action": None}, {"action": None, "not_action": []}):
        client.query_audit_log(**kwargs)
        query = parse_qs(got_query["value"])
        assert "action" not in query
        assert "not_action" not in query
