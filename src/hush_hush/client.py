"""Sync and async hush-hush clients."""

from __future__ import annotations

import base64
import os
from collections.abc import Sequence
from datetime import datetime
from typing import Literal

import httpx2

from ._generated.api.audit_log import query_audit_log as _query_audit_log
from ._generated.api.health import health as _health
from ._generated.api.objects import create_object as _create_object
from ._generated.api.objects import delete_object as _delete_object
from ._generated.api.objects import get_object as _get_object
from ._generated.api.objects import get_object_used_by as _get_object_used_by
from ._generated.api.objects import update_object as _update_object
from ._generated.client import AuthenticatedClient as _AuthenticatedClient
from ._generated.client import Client as _GeneratedClient
from ._generated.models.audit_action import AuditAction
from ._generated.models.audit_log_entry import AuditLogEntry
from ._generated.models.create_object_request import CreateObjectRequest as _CreateObjectRequestBody
from ._generated.models.health import Health
from ._generated.models.object_metadata import ObjectMetadata
from ._generated.models.query_audit_log_order import QueryAuditLogOrder
from ._generated.models.query_audit_log_sort import QueryAuditLogSort
from ._generated.models.update_object_request import UpdateObjectRequest as _UpdateObjectRequestBody
from ._generated.models.used_by import UsedBy
from ._generated.types import UNSET
from .errors import APIError
from .retry import AsyncRetryTransport, RetryTransport

API_KEY_ENV_VAR = "HUSH_HUSH_API_KEY"
"""Environment variable `Client`/`AsyncClient` fall back to when `api_key`
isn't passed explicitly."""

DEFAULT_TIMEOUT = 30.0
"""Default per-request timeout, in seconds, used when `timeout` isn't
passed explicitly."""

__all__ = [
    "API_KEY_ENV_VAR",
    "APIError",
    "AsyncClient",
    "AuditLogEntry",
    "Client",
    "Health",
    "ObjectMetadata",
    "UsedBy",
]


def _resolve_api_key(api_key: str | None) -> str | None:
    return api_key if api_key is not None else os.environ.get(API_KEY_ENV_VAR)


def _raise_for_status(response: httpx2.Response, ok_status: int) -> None:
    """Raises APIError if response's status isn't the one success status
    this operation documents. hush-hush's read paths only ever document one
    success status each, so this doesn't need to handle a set of them.
    """
    if response.status_code != ok_status:
        raise APIError(response)


class Client:
    """Synchronous hush-hush client.

    A single instance handles both read and write calls. Writes
    (create/update/delete) and the audit log need a write token. Get and
    used-by need a write token or a consumer read token for a consumer in the
    object's used_by. Health works without a credential.

    Args:
        base_url: Base URL of the hush-hush instance to call, e.g.
            `"https://hush-hush.example.com"`.
        api_key: Bearer credential, a write token or a consumer read token.
            Falls back to the `HUSH_HUSH_API_KEY` environment variable when
            not given.
        timeout: Per-request timeout, in seconds.
        max_retries: How many times a request is retried after a network
            failure or a 5xx/429 response before the error is raised to the
            caller. Any other 4xx is never retried.
    """

    def __init__(
        self,
        base_url: str,
        *,
        api_key: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 3,
    ) -> None:
        resolved_key = _resolve_api_key(api_key)
        transport = RetryTransport(httpx2.HTTPTransport(), max_retries=max_retries)
        httpx_args = {"transport": transport}
        if resolved_key:
            self._client = _AuthenticatedClient(
                base_url=base_url,
                token=resolved_key,
                timeout=httpx2.Timeout(timeout),
                httpx_args=httpx_args,
            )
        else:
            self._client = _GeneratedClient(
                base_url=base_url, timeout=httpx2.Timeout(timeout), httpx_args=httpx_args
            )

    def health(self) -> Health:
        """Checks whether hush-hush is up. Needs no credential.

        Returns:
            The server's health status.

        Raises:
            APIError: If the server responds with anything other than 200.
        """
        response = _health.sync_detailed(client=self._client)
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, Health)
        return response.parsed

    def create_object(
        self,
        slug: str,
        value: bytes,
        *,
        used_by: list[str] | None = None,
        caller: str | None = None,
    ) -> ObjectMetadata:
        """Stores an already-sealed value under a new, caller-chosen slug.
        Requires a credential (see `api_key`/`HUSH_HUSH_API_KEY`).

        Args:
            slug: The new object's slug. Must match hush-hush's slug pattern
                (lowercase alphanumeric, `-`/`_`).
            value: The already-sealed (encrypted) value. This SDK never
                encrypts or decrypts anything — hush-hush stores whatever
                bytes it's given as opaque ciphertext.
            used_by: Consumers (repos or hosts) recorded as depending on
                this object. Set once, at creation; unaffected by later
                value updates.
            caller: Recorded in the audit log as the calling program's
                self-reported identity. Not verified by the server.

        Returns:
            The created object's metadata.

        Raises:
            APIError: If the server responds with anything other than 201
                (for example, 401 for a missing/invalid credential, or 409
                if an object already exists under that slug).
        """
        body = _CreateObjectRequestBody(
            slug=slug, value=base64.b64encode(value).decode("ascii"), used_by=used_by or UNSET
        )
        response = _create_object.sync_detailed(
            client=self._client, body=body, x_caller=caller or UNSET
        )
        _raise_for_status(response, 201)
        assert isinstance(response.parsed, ObjectMetadata)
        return response.parsed

    def get_object(self, slug: str, *, caller: str | None = None) -> bytes:
        """Fetches an object's sealed ciphertext exactly as stored — this
        SDK never decrypts it, the same as the server.
        Needs a write token, or a consumer read token for a consumer in the
        object's used_by.

        Args:
            slug: The object's slug.
            caller: Recorded in the audit log as the calling program's
                self-reported identity. Not verified by the server.

        Returns:
            The object's raw sealed ciphertext.

        Raises:
            APIError: If the server responds with anything other than 200
                (for example, 404 if no object exists under that slug).
        """
        response = _get_object.sync_detailed(
            slug=slug, client=self._client, x_caller=caller or UNSET
        )
        _raise_for_status(response, 200)
        return response.content

    def update_object(
        self, slug: str, value: bytes, *, caller: str | None = None
    ) -> ObjectMetadata:
        """Replaces the stored ciphertext for an existing object. The
        object's slug and used-by metadata are unchanged. Requires a
        credential.

        Args:
            slug: The existing object's slug.
            value: The new already-sealed (encrypted) value.
            caller: Recorded in the audit log as the calling program's
                self-reported identity. Not verified by the server.

        Returns:
            The updated object's metadata.

        Raises:
            APIError: If the server responds with anything other than 200
                (for example, 401 or 404).
        """
        body = _UpdateObjectRequestBody(value=base64.b64encode(value).decode("ascii"))
        response = _update_object.sync_detailed(
            slug=slug, client=self._client, body=body, x_caller=caller or UNSET
        )
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, ObjectMetadata)
        return response.parsed

    def delete_object(self, slug: str, *, caller: str | None = None) -> None:
        """Permanently removes an object. A subsequent get by this slug
        returns a 404 APIError. Requires a credential.

        Args:
            slug: The object's slug.
            caller: Recorded in the audit log as the calling program's
                self-reported identity. Not verified by the server.

        Raises:
            APIError: If the server responds with anything other than 204
                (for example, 401 or 404).
        """
        response = _delete_object.sync_detailed(
            slug=slug, client=self._client, x_caller=caller or UNSET
        )
        _raise_for_status(response, 204)

    def get_object_used_by(self, slug: str) -> UsedBy:
        """Returns the recorded list of consumers for an object — the "what
        depends on this" mapping set at creation. Needs a credential: a write
        token, or a consumer read token for a consumer in the object's used_by.

        Args:
            slug: The object's slug.

        Returns:
            The object's recorded consumers.

        Raises:
            APIError: If the server responds with anything other than 200
                (for example, 404 if no object exists under that slug).
        """
        response = _get_object_used_by.sync_detailed(slug=slug, client=self._client)
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, UsedBy)
        return response.parsed

    def query_audit_log(
        self,
        *,
        object_id: str | None = None,
        caller: str | None = None,
        from_: datetime | None = None,
        to: datetime | None = None,
        order: Literal["asc", "desc"] = "asc",
        actor: str | None = None,
        sort: Literal["object_id", "action", "actor"] | None = None,
        limit: int = 50,
        after: int | None = None,
        before: int | None = None,
        cursor: int | None = None,
        action: Sequence[AuditAction] | None = None,
        not_action: Sequence[AuditAction] | None = None,
    ) -> list[AuditLogEntry]:
        """Queries the audit log — every create, read, update, and delete
        call is recorded here. Needs a write token (``api_key``). Filters
        combine with AND when more than one is given.

        One call returns one page, 50 entries unless ``limit`` asks for more.
        A page as long as ``limit`` may not be the last one. To read on, pass
        the ``id`` of its last entry: as ``after`` when oldest first, as
        ``before`` when ``order="desc"``, and as ``cursor`` (in either order)
        when ``sort`` is set. A page shorter than ``limit`` is the last.

        Args:
            object_id: Restrict to entries for this object id.
            caller: Restrict to entries recorded with this caller identity.
            from_: Restrict to entries at or after this time.
            to: Restrict to entries at or before this time.
            order: "asc" (the default) returns oldest entries first, "desc"
                newest first. Only "asc" and "desc" are accepted, and a type
                checker rejects anything else.
            actor: Restrict to entries made by this identity.
            sort: Order by "object_id", "action" or "actor" instead of by id,
                entries that tie in id order.
            limit: The most entries to return, from 1 to 500.
            after: Restrict to entries whose id is greater than this.
            before: Restrict to entries whose id is less than this.
            cursor: With ``sort``, return the entries that follow the entry
                with this id.
            action: Keep only entries with one of these actions.
            not_action: Drop entries with any of these actions.
                ``not_action=[AuditAction.READ]`` is everything except
                reads. With both given, an entry must match ``action`` and
                not match ``not_action``, so naming one action in both gives
                an empty result, not an error.

        Returns:
            One page of matching audit log entries, in the requested order.

        Raises:
            APIError: If the server responds with anything other than 200.
        """
        response = _query_audit_log.sync_detailed(
            client=self._client,
            object_id=object_id or UNSET,
            caller=caller or UNSET,
            from_=from_ or UNSET,
            to=to or UNSET,
            order=QueryAuditLogOrder(order),
            actor=actor or UNSET,
            sort=QueryAuditLogSort(sort) if sort else UNSET,
            limit=limit,
            after=UNSET if after is None else after,
            before=UNSET if before is None else before,
            cursor=UNSET if cursor is None else cursor,
            action=[AuditAction(a) for a in action] if action else UNSET,
            not_action=[AuditAction(a) for a in not_action] if not_action else UNSET,
        )
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, list)
        return response.parsed


class AsyncClient:
    """Asynchronous hush-hush client — see [Client][hush_hush.Client] for
    the shared behavior every method here has an `await`-able equivalent of.
    """

    def __init__(
        self,
        base_url: str,
        *,
        api_key: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 3,
    ) -> None:
        resolved_key = _resolve_api_key(api_key)
        transport = AsyncRetryTransport(httpx2.AsyncHTTPTransport(), max_retries=max_retries)
        httpx_args = {"transport": transport}
        if resolved_key:
            self._client = _AuthenticatedClient(
                base_url=base_url,
                token=resolved_key,
                timeout=httpx2.Timeout(timeout),
                httpx_args=httpx_args,
            )
        else:
            self._client = _GeneratedClient(
                base_url=base_url, timeout=httpx2.Timeout(timeout), httpx_args=httpx_args
            )

    async def health(self) -> Health:
        """See [Client.health][hush_hush.Client.health]."""
        response = await _health.asyncio_detailed(client=self._client)
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, Health)
        return response.parsed

    async def create_object(
        self,
        slug: str,
        value: bytes,
        *,
        used_by: list[str] | None = None,
        caller: str | None = None,
    ) -> ObjectMetadata:
        """See [Client.create_object][hush_hush.Client.create_object]."""
        body = _CreateObjectRequestBody(
            slug=slug, value=base64.b64encode(value).decode("ascii"), used_by=used_by or UNSET
        )
        response = await _create_object.asyncio_detailed(
            client=self._client, body=body, x_caller=caller or UNSET
        )
        _raise_for_status(response, 201)
        assert isinstance(response.parsed, ObjectMetadata)
        return response.parsed

    async def get_object(self, slug: str, *, caller: str | None = None) -> bytes:
        """See [Client.get_object][hush_hush.Client.get_object]."""
        response = await _get_object.asyncio_detailed(
            slug=slug, client=self._client, x_caller=caller or UNSET
        )
        _raise_for_status(response, 200)
        return response.content

    async def update_object(
        self, slug: str, value: bytes, *, caller: str | None = None
    ) -> ObjectMetadata:
        """See [Client.update_object][hush_hush.Client.update_object]."""
        body = _UpdateObjectRequestBody(value=base64.b64encode(value).decode("ascii"))
        response = await _update_object.asyncio_detailed(
            slug=slug, client=self._client, body=body, x_caller=caller or UNSET
        )
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, ObjectMetadata)
        return response.parsed

    async def delete_object(self, slug: str, *, caller: str | None = None) -> None:
        """See [Client.delete_object][hush_hush.Client.delete_object]."""
        response = await _delete_object.asyncio_detailed(
            slug=slug, client=self._client, x_caller=caller or UNSET
        )
        _raise_for_status(response, 204)

    async def get_object_used_by(self, slug: str) -> UsedBy:
        """See [Client.get_object_used_by][hush_hush.Client.get_object_used_by]."""
        response = await _get_object_used_by.asyncio_detailed(slug=slug, client=self._client)
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, UsedBy)
        return response.parsed

    async def query_audit_log(
        self,
        *,
        object_id: str | None = None,
        caller: str | None = None,
        from_: datetime | None = None,
        to: datetime | None = None,
        order: Literal["asc", "desc"] = "asc",
        actor: str | None = None,
        sort: Literal["object_id", "action", "actor"] | None = None,
        limit: int = 50,
        after: int | None = None,
        before: int | None = None,
        cursor: int | None = None,
        action: Sequence[AuditAction] | None = None,
        not_action: Sequence[AuditAction] | None = None,
    ) -> list[AuditLogEntry]:
        """See [Client.query_audit_log][hush_hush.Client.query_audit_log]."""
        response = await _query_audit_log.asyncio_detailed(
            client=self._client,
            object_id=object_id or UNSET,
            caller=caller or UNSET,
            from_=from_ or UNSET,
            to=to or UNSET,
            order=QueryAuditLogOrder(order),
            actor=actor or UNSET,
            sort=QueryAuditLogSort(sort) if sort else UNSET,
            limit=limit,
            after=UNSET if after is None else after,
            before=UNSET if before is None else before,
            cursor=UNSET if cursor is None else cursor,
            action=[AuditAction(a) for a in action] if action else UNSET,
            not_action=[AuditAction(a) for a in not_action] if not_action else UNSET,
        )
        _raise_for_status(response, 200)
        assert isinstance(response.parsed, list)
        return response.parsed
