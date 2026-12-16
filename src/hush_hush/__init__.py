"""Official Python SDK for hush-hush."""

from ._generated.models.audit_action import AuditAction
from ._generated.models.audit_log_entry import AuditLogEntry
from ._generated.models.health import Health
from ._generated.models.object_metadata import ObjectMetadata
from ._generated.models.used_by import UsedBy
from .client import (
    API_KEY_ENV_VAR,
    AsyncClient,
    Client,
)
from .errors import APIError

# The old name, kept so existing imports keep working.
AuditLogEntryAction = AuditAction

__all__ = [
    "API_KEY_ENV_VAR",
    "APIError",
    "AsyncClient",
    "AuditAction",
    "AuditLogEntry",
    "AuditLogEntryAction",
    "Client",
    "Health",
    "ObjectMetadata",
    "UsedBy",
]
