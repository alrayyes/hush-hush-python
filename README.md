# hush-hush-python

[![ci](https://github.com/alrayyes/hush-hush-python/actions/workflows/ci.yml/badge.svg)](https://github.com/alrayyes/hush-hush-python/actions/workflows/ci.yml)
[![Codecov](https://codecov.io/gh/alrayyes/hush-hush-python/graph/badge.svg)](https://codecov.io/gh/alrayyes/hush-hush-python)
[![PyPI](https://img.shields.io/pypi/v/hush-hush)](https://pypi.org/project/hush-hush/)
[![release](https://img.shields.io/github/v/release/alrayyes/hush-hush-python)](https://github.com/alrayyes/hush-hush-python/releases)
[![license](https://img.shields.io/github/license/alrayyes/hush-hush-python)](LICENSE)

The official Python SDK for [hush-hush](https://github.com/alrayyes/hush-hush),
generated from its OpenAPI spec and kept in sync with it automatically.

## Install

```sh
pip install hush-hush
```

Requires Python 3.11 or newer.

## Quickstart

```python
from hush_hush import AuditAction, Client

client = Client("https://hush-hush.example.com", api_key="your-api-key")  # or set HUSH_HUSH_API_KEY

# Create is a write operation — it needs the credential above.
client.create_object("my-first-secret", b"already-sealed-ciphertext")

# Get needs a credential too: the API key, or a consumer read token for a
# consumer in the object's used_by. Only the private key decrypts it.
value = client.get_object("my-first-secret")
print(f"got {len(value)} bytes of sealed ciphertext")

# The audit log records every read and write; querying it needs the API
# key, like a write does. Entries come oldest first; pass order="desc" for
# newest first. One call returns one page (50 entries by default, 500 at
# most), so ask for the next one until a page comes back empty.
page = client.query_audit_log(order="desc", limit=500)
while page:
    for entry in page:
        print(entry.action, entry.object_id, entry.timestamp)
    page = client.query_audit_log(order="desc", limit=500, before=page[-1].id)

# Keep or drop entries by action. not_action=[AuditAction.READ] is everything
# except reads; with both given, an entry must match action and not not_action.
writes = client.query_audit_log(not_action=[AuditAction.READ])
```

`AsyncClient` offers the same methods (`await client.get_object(...)`) for
async code. The API key is required for write operations
(create/update/delete), get, used-by and reading the audit log. A consumer
read token also works for get and used-by. `caller`, accepted by most
methods, is optional. See the [full API
reference](https://alrayyes.github.io/hush-hush-python/) for everything else.
The latest green run's test and coverage reports are at
<https://apis.ryankes.eu/hush-hush-python/reports/>.

## Versioning

This SDK's version tracks hush-hush's OpenAPI spec, not this repo's own
commit history — see [CONTRIBUTING.md](CONTRIBUTING.md) for how a spec
change becomes a release.

## License

[MIT](LICENSE)
