from hush_hush import AsyncClient, Client


def _used_by_handler(got):
    def handler(req):
        got["value"] = req.headers.get("Authorization")
        req.send_json(200, b'{"used_by": ["repo/a"]}')

    return handler


def test_get_object_used_by_sends_the_api_key(make_server):
    got = {}
    server = make_server(_used_by_handler(got))
    result = Client(server.base_url, api_key="a-token").get_object_used_by("my-object")
    assert got["value"] == "Bearer a-token"
    assert result.used_by == ["repo/a"]


async def test_async_get_object_used_by_sends_the_api_key(make_server):
    got = {}
    server = make_server(_used_by_handler(got))
    await AsyncClient(server.base_url, api_key="a-token").get_object_used_by("my-object")
    assert got["value"] == "Bearer a-token"


def test_used_by_docs_no_longer_claim_it_works_without_a_credential():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    for rel in ("README.md", "docs/llms.txt", "src/hush_hush/client.py"):
        text = (root / rel).read_text()
        assert "used-by works without" not in text, rel
        assert "used-by and health work without" not in text, rel
