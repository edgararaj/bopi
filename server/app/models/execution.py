from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field


class OperationStatus(BaseModel):
    index: int
    action: str
    status: Literal["pending", "running", "completed", "failed", "skipped"]
    attempts: int = 0
    error: str | None = None


class ExecutionState(BaseModel):
    id: str
    flow_name: str
    parameters: dict[str, str] = Field(default_factory=dict)
    status: Literal["accepted", "running", "completed", "failed", "cancelled"]
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    current_operation_index: int = -1
    completed_operations: list[int] = Field(default_factory=list)
    operation_statuses: list[OperationStatus] = Field(default_factory=list)
    browser_url: str | None = None
    page_title: str | None = None
    navigation_events: list[str] = Field(default_factory=list)
    recovery_attempts: int = 0
    failure_reason: str | None = None
    outputs: dict[str, object] = Field(default_factory=dict)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
