from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


Role = Literal["teen", "parent", "coach"]


class ToolInvocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    caller_id: str = Field(..., min_length=1)
    role: Role
    args: dict[str, Any] = Field(default_factory=dict)


class ToolErrorDetail(BaseModel):
    code: Literal["forbidden", "not_found", "invalid_request", "needs_clarification"]
    message: str


class ToolResponse(BaseModel):
    ok: bool
    data: Optional[dict[str, Any]] = None
    error: Optional[ToolErrorDetail] = None


# --- Tool-specific argument schemas ---


class ListStudentsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = None


class GetRoadmapArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: str = Field(..., min_length=1)


class ListSessionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: str = Field(..., min_length=1)
    status: Optional[Literal["upcoming", "past"]] = None


class GetProgressArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    student_id: str = Field(..., min_length=1)
    from_date: Optional[str] = Field(default=None, alias="from")
    to_date: Optional[str] = Field(default=None, alias="to")


class SearchFaqsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1)


class RescheduleSessionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=1)
    new_datetime: str = Field(..., min_length=1)


class EscalateToCoachArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)


class LogFeedbackArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
