from __future__ import annotations

from typing import Any, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth import CallerContext, authenticate_caller
from app.config import Settings, get_settings
from app.data_store import DataStore
from app.exceptions import InvalidRequestError, NotFoundError, ToolError
from app.schemas import (
    EscalateToCoachArgs,
    GetProgressArgs,
    GetRoadmapArgs,
    ListSessionsArgs,
    ListStudentsArgs,
    LogFeedbackArgs,
    RescheduleSessionArgs,
    SearchFaqsArgs,
    ToolInvocationRequest,
)
from app.tools.actions import escalate_to_coach, log_feedback
from app.tools.faqs import search_faqs
from app.tools.progress import get_progress
from app.tools.roadmap import get_roadmap
from app.tools.sessions import list_sessions, reschedule_session
from app.tools.students import list_students

ToolHandler = Callable[[DataStore, CallerContext, Any], dict[str, Any]]

TOOL_REGISTRY: dict[str, tuple[type[BaseModel], ToolHandler]] = {
    "list_students": (ListStudentsArgs, list_students),
    "get_roadmap": (GetRoadmapArgs, get_roadmap),
    "list_sessions": (ListSessionsArgs, list_sessions),
    "get_progress": (GetProgressArgs, get_progress),
    "search_faqs": (SearchFaqsArgs, search_faqs),
    "reschedule_session": (RescheduleSessionArgs, reschedule_session),
    "escalate_to_coach": (EscalateToCoachArgs, escalate_to_coach),
    "log_feedback": (LogFeedbackArgs, log_feedback),
}

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "list_students",
        "description": (
            "Use this tool when you need to find or list students that the caller is "
            "authorized to view (their own record for a teen, linked children for a parent, "
            "or assigned students for a coach). Provide an optional case-insensitive 'name' "
            "filter to narrow results. Returns matching student records with student_id, "
            "name, grade, coach_id, and status. If multiple students match a name or the "
            "caller has multiple linked students (e.g. a parent with two children), ask the "
            "user to clarify which student they mean before calling student-specific tools."
        ),
        "required": [],
        "optional": ["name"],
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Optional case-insensitive substring to filter student names.",
                }
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_roadmap",
        "description": (
            "Use this tool to retrieve a student's personal learning roadmap, including "
            "their goals, milestones, statuses (done, in_progress, not_started), and due "
            "dates. Requires 'student_id'. Only accessible to the student themselves, their "
            "linked parents, or their assigned coach. If the caller has multiple students "
            "and has not specified which one, call list_students or ask for clarification "
            "instead of guessing a student_id."
        ),
        "required": ["student_id"],
        "optional": [],
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The unique identifier of the student (e.g., 'ST001').",
                }
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_sessions",
        "description": (
            "Use this tool to list mentor sessions for a specific student, optionally "
            "filtered by 'status' ('upcoming' or 'past'). Requires 'student_id'. Returns "
            "sessions sorted earliest-first with session_id, type, mentor_name, start "
            "datetime, duration_min, status, and family-safe summary (coaches also receive "
            "internal_note). Only accessible to the student, their linked parents, or their "
            "assigned coach. Ask for clarification if the student is ambiguous."
        ),
        "required": ["student_id"],
        "optional": ["status"],
        "enums": {"status": ["upcoming", "past"]},
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The unique identifier of the student (e.g., 'ST001').",
                },
                "status": {
                    "type": "string",
                    "enum": ["upcoming", "past"],
                    "description": "Optional filter for 'upcoming' or 'past' sessions.",
                },
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_progress",
        "description": (
            "Use this tool to retrieve chronological progress log entries for a specific "
            "student. Requires 'student_id' and accepts optional inclusive 'from' and 'to' "
            "date filters in YYYY-MM-DD format. Only accessible to the student, their "
            "linked parents, or their assigned coach. Ask for clarification if the target "
            "student is ambiguous."
        ),
        "required": ["student_id"],
        "optional": ["from", "to"],
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The unique identifier of the student (e.g., 'ST012').",
                },
                "from": {
                    "type": "string",
                    "description": "Optional inclusive start date in YYYY-MM-DD format.",
                },
                "to": {
                    "type": "string",
                    "description": "Optional inclusive end date in YYYY-MM-DD format.",
                },
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_faqs",
        "description": (
            "Use this tool to answer programme policy, schedule, payment, or support "
            "questions from the official Alcovia FAQ knowledge base. Requires 'query'. "
            "Returns matching FAQ entries with faq_id, question, answer, and updated_at "
            "ranked by relevance and recency. Internal-only FAQs are automatically excluded "
            "for teens and parents. If no relevant FAQ is returned, tell the user you could "
            "not find an answer rather than guessing."
        ),
        "required": ["query"],
        "optional": [],
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural-language search query or keywords.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "reschedule_session",
        "description": (
            "Use this tool to move an upcoming scheduled mentor session to a new future "
            "date and time. Requires 'session_id' and 'new_datetime' (ISO-8601 datetime "
            "with timezone, e.g., '2026-12-28T17:30:00+05:30'). Only the student, their "
            "linked parents, or their assigned coach can reschedule. Rejects past times, "
            "completed or cancelled sessions, and times that conflict with another scheduled "
            "session for the same student. If the user has not specified which session or "
            "an exact future date/time, call list_sessions or ask for clarification."
        ),
        "required": ["session_id", "new_datetime"],
        "optional": [],
        "parameters": {
            "type": "object",
            "properties": {
                "session_id": {
                    "type": "string",
                    "description": "The unique identifier of the session (e.g., 'S005').",
                },
                "new_datetime": {
                    "type": "string",
                    "description": "New future ISO-8601 datetime with timezone.",
                },
            },
            "required": ["session_id", "new_datetime"],
            "additionalProperties": False,
        },
    },
    {
        "name": "escalate_to_coach",
        "description": (
            "Use this tool when a student or parent needs human coach follow-up (such as "
            "mentor changes, schedule conflicts, or programme concerns) that cannot be "
            "resolved directly. Requires 'student_id', 'reason', and 'summary'. Only "
            "accessible to callers authorized for the student, and the student must have "
            "an assigned coach. Logs an escalation task without sending external messages. "
            "Ask for clarification if the student or reason is unclear."
        ),
        "required": ["student_id", "reason", "summary"],
        "optional": [],
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The unique identifier of the student.",
                },
                "reason": {
                    "type": "string",
                    "description": "Short category or reason for the escalation (e.g., 'mentor_change').",
                },
                "summary": {
                    "type": "string",
                    "description": "Clear summary of the issue and requested follow-up.",
                },
            },
            "required": ["student_id", "reason", "summary"],
            "additionalProperties": False,
        },
    },
    {
        "name": "log_feedback",
        "description": (
            "Use this tool to record feedback about a workshop, mentor session, or the "
            "programme on behalf of a student. Requires 'student_id' and 'text'. Only "
            "accessible to the student, their linked parents, or their assigned coach. "
            "Persists the feedback entry without sending notifications. Ask for "
            "clarification if the student or feedback text is missing."
        ),
        "required": ["student_id", "text"],
        "optional": [],
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The unique identifier of the student.",
                },
                "text": {
                    "type": "string",
                    "description": "The feedback message to record.",
                },
            },
            "required": ["student_id", "text"],
            "additionalProperties": False,
        },
    },
]


def _error_response(code: str, message: str, status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "ok": False,
            "error": {
                "code": code,
                "message": message,
            },
        },
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    store = DataStore(
        data_dir=resolved_settings.data_dir,
        baseline_dir=resolved_settings.baseline_dir,
        actions_log_path=resolved_settings.actions_log_path,
    )

    application = FastAPI(
        title="Alcovia AI Assistant Tool Layer",
        version="1.0.0",
    )
    application.state.store = store

    @application.exception_handler(ToolError)
    async def handle_tool_error(_: Request, exc: ToolError) -> JSONResponse:
        return _error_response(exc.code, exc.message)

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        detail = errors[0].get("msg", "Invalid request payload.") if errors else "Invalid request payload."
        return _error_response("invalid_request", detail)

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        _: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = "not_found" if exc.status_code == 404 else "invalid_request"
        return _error_response(code, str(exc.detail))

    @application.get("/tools")
    async def get_tools() -> dict[str, Any]:
        return {"tools": TOOL_DEFINITIONS}

    @application.post("/tools/{tool_name}")
    async def invoke_tool(
        tool_name: str, payload: ToolInvocationRequest
    ) -> dict[str, Any]:
        if tool_name not in TOOL_REGISTRY:
            raise NotFoundError(f"Tool '{tool_name}' does not exist.")

        caller = authenticate_caller(store, payload.caller_id, payload.role)
        args_model, handler = TOOL_REGISTRY[tool_name]
        try:
            parsed_args = args_model.model_validate(payload.args)
        except ValidationError as exc:
            first = exc.errors()[0] if exc.errors() else {}
            loc = ".".join(str(part) for part in first.get("loc", []))
            msg = first.get("msg", "Invalid tool arguments.")
            full_msg = f"{loc}: {msg}" if loc else msg
            raise InvalidRequestError(full_msg) from exc

        data = handler(store, caller, parsed_args)
        return {"ok": True, "data": data}

    @application.post("/reset")
    async def reset_state() -> dict[str, Any]:
        store.reset()
        return {"ok": True, "data": {"reset": True}}

    return application


app = create_app()
