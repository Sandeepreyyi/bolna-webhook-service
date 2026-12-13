
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, AwareDatetime, ConfigDict


class CallStatus(str, Enum):
    INITIATED = "initiated"
    RINGING = "ringing"
    IN_PROGRESS = "in-progress"
    COMPLETED = "completed"
    FAILED = "failed"


class CallWebhookRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=255)
    call_id: str = Field(min_length=1, max_length=255)
    status: CallStatus
    timestamp: AwareDatetime
    metadata: dict[str, Any] = Field(default_factory=dict,examples=[{}])

class CallWebhookResponse(BaseModel):
    message: str
    event_id: str
    call_id: str
    status: CallStatus | None = None

class CallWebhookErrorResponse(BaseModel):
    message: str

class CallResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    call_id: str
    status: CallStatus
    latest_event_timestamp: AwareDatetime
