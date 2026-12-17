from datetime import datetime, timedelta
from typing import Any

from app.auth import CallerContext
from app.data_store import DataStore
from app.exceptions import InvalidRequestError, NotFoundError
from app.permissions import authorize_student_access
from app.schemas import ListSessionsArgs, RescheduleSessionArgs, Role


def _parse_session_datetime(raw: Any, default_tz: Any) -> datetime | None:
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned or ("T" not in cleaned and " " not in cleaned):
        return None
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=default_tz)
    return dt


def _parse_requested_datetime(raw: str, default_tz: Any) -> datetime:
    cleaned = raw.strip()
    if not cleaned or ("T" not in cleaned and " " not in cleaned):
        raise InvalidRequestError(
            f"Invalid datetime '{raw}'. Expected ISO-8601 datetime with time and timezone."
        )
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise InvalidRequestError(
            f"Invalid datetime '{raw}'. Expected ISO-8601 datetime."
        ) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=default_tz)
    return dt


def _serialize_session(session: dict[str, Any], role: Role) -> dict[str, Any]:
    result: dict[str, Any] = {
        "session_id": session.get("session_id"),
        "student_id": session.get("student_id"),
        "type": session.get("type"),
        "mentor_name": session.get("mentor_name"),
        "start": session.get("start"),
        "duration_min": session.get("duration_min"),
        "status": session.get("status"),
        "summary": session.get("summary_for_family") or None,
    }
    if role == "coach":
        result["internal_note"] = session.get("internal_note") or None
    return result


def list_sessions(
    store: DataStore,
    caller: CallerContext,
    args: ListSessionsArgs,
) -> dict[str, Any]:
    student = authorize_student_access(store, caller, args.student_id)
    student_id = student["student_id"]
    now = store.get_now()

    matched: list[tuple[datetime | None, dict[str, Any]]] = []
    for session in store.get_sessions():
        if session.get("student_id") != student_id:
            continue

        start_dt = _parse_session_datetime(session.get("start"), now.tzinfo)
        if args.status == "upcoming":
            if (
                start_dt is None
                or start_dt < now
                or session.get("status") != "scheduled"
            ):
                continue
        elif args.status == "past":
            if start_dt is None or start_dt >= now:
                continue

        matched.append((start_dt, _serialize_session(session, caller.role)))

    matched.sort(
        key=lambda item: (
            item[0] is None,
            item[0] or datetime.max.replace(tzinfo=now.tzinfo),
            str(item[1].get("session_id") or ""),
        )
    )

    return {"sessions": [item[1] for item in matched]}


def reschedule_session(
    store: DataStore,
    caller: CallerContext,
    args: RescheduleSessionArgs,
) -> dict[str, Any]:
    session_id = args.session_id.strip()
    if not session_id:
        raise InvalidRequestError("session_id must be a non-empty string.")

    now = store.get_now()
    new_dt = _parse_requested_datetime(args.new_datetime, now.tzinfo)
    if new_dt <= now:
        raise InvalidRequestError(
            "Cannot reschedule a session to a past or current date/time."
        )

    sessions = store.get_sessions()
    target: dict[str, Any] | None = None
    for session in sessions:
        if session.get("session_id") == session_id:
            target = session
            break

    if target is None:
        raise NotFoundError(f"Session '{session_id}' was not found.")

    student_id = str(target.get("student_id") or "").strip()
    authorize_student_access(store, caller, student_id)

    status = target.get("status")
    if status in ("completed", "cancelled"):
        raise InvalidRequestError(f"Cannot reschedule a {status} session.")
    if status != "scheduled":
        raise InvalidRequestError(
            f"Cannot reschedule session with status '{status}'."
        )

    current_start = _parse_session_datetime(target.get("start"), now.tzinfo)
    if current_start is not None and current_start <= now:
        raise InvalidRequestError(
            "Cannot reschedule a session whose scheduled time has already passed."
        )
    if current_start is not None and new_dt == current_start:
        raise InvalidRequestError(
            "New datetime must differ from the current scheduled start time."
        )

    duration_min = int(target.get("duration_min") or 45)
    new_end = new_dt + timedelta(minutes=duration_min)

    for other in sessions:
        if other.get("session_id") == session_id:
            continue
        if other.get("student_id") != student_id:
            continue
        if other.get("status") != "scheduled":
            continue
        other_start = _parse_session_datetime(other.get("start"), now.tzinfo)
        if other_start is None:
            continue
        other_duration = int(other.get("duration_min") or 45)
        other_end = other_start + timedelta(minutes=other_duration)
        if new_dt < other_end and other_start < new_end:
            raise InvalidRequestError(
                "Requested time conflicts with another scheduled session for this student."
            )

    new_start_iso = new_dt.isoformat()
    old_start = target.get("start")
    updated = store.update_session_start(session_id, new_start_iso)

    store.append_action_log(
        {
            "action": "reschedule_session",
            "caller_id": caller.caller_id,
            "role": caller.role,
            "student_id": student_id,
            "session_id": session_id,
            "old_start": old_start,
            "new_start": new_start_iso,
            "timestamp": now.isoformat(),
        }
    )

    return {"session": _serialize_session(updated, caller.role)}
