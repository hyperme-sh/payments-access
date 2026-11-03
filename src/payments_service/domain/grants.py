"""In-memory access grant *record*. Not SociACL see-grant minting."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class AccessGrantRecord:
    tenant_id: UUID
    resource: str
    access_until: datetime
    tx_ref: str
    verified_at: datetime


@dataclass
class AccessGrantStore:
    """v0 memory only. Does not persist. Does not mint SociACL."""

    _rows: dict[tuple[UUID, str], AccessGrantRecord] = field(default_factory=dict)

    def record(self, grant: AccessGrantRecord) -> AccessGrantRecord:
        self._rows[(grant.tenant_id, grant.resource)] = grant
        return grant

    def get(self, tenant_id: UUID, resource: str) -> AccessGrantRecord | None:
        return self._rows.get((tenant_id, resource))
