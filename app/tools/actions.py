from typing import Any

from app.auth import CallerContext
from app.data_store import DataStore
from app.exceptions import InvalidRequestError
from app.permissions import authorize_student_access
from app.schemas import EscalateToCoachArgs, LogFeedbackArgs


def escalate_to_coach(
    store: DataStore,
    caller: CallerContext,
    args: EscalateToCoachArgs,
) -> dict[str, Any]:
    reason = args.reason.strip()
    summary = args.summary.strip()
    if not reason:
        raise InvalidRequestError("reason must be a non-empty string.")
    if not summary:
        raise InvalidRequestError("summary must be a non-empty string.")

    student = authorize_student_access(store, caller, args.student_id)
    student_id = student["student_id"]
    coach_id = str(student.get("coach_id") or "").strip()

    coaches = {c.get("coach_id") for c in store.get_coaches()}
    if not coach_id or coach_id not in coaches:
        raise InvalidRequestError(
            f"Student '{student_id}' does not have an assigned coach."
        )

    task_id = store.next_action_id("escalate_to_coach", "T")
    now_iso = store.get_now().isoformat()

    store.append_action_log(
        {
            "action": "escalate_to_coach",
            "task_id": task_id,
            "caller_id": caller.caller_id,
            "role": caller.role,
            "student_id": student_id,
            "coach_id": coach_id,
            "reason": reason,
            "summary": summary,
            "timestamp": now_iso,
        }
    )

    return {
        "task": {
            "task_id": task_id,
            "student_id": student_id,
            "coach_id": coach_id,
            "reason": reason,
        }
    }


def log_feedback(
    store: DataStore,
    caller: CallerContext,
    args: LogFeedbackArgs,
) -> dict[str, Any]:
    text = args.text.strip()
    if not text:
        raise InvalidRequestError("text must be a non-empty string.")

    student = authorize_student_access(store, caller, args.student_id)
    student_id = student["student_id"]

    feedback_id = store.next_action_id("log_feedback", "FB")
    now_iso = store.get_now().isoformat()

    store.append_action_log(
        {
            "action": "log_feedback",
            "feedback_id": feedback_id,
            "caller_id": caller.caller_id,
            "role": caller.role,
            "student_id": student_id,
            "text": text,
            "timestamp": now_iso,
        }
    )

    return {
        "feedback": {
            "feedback_id": feedback_id,
            "student_id": student_id,
        }
    }
