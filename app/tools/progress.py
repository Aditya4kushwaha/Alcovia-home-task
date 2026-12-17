from datetime import date, datetime
from typing import Any

from app.auth import CallerContext
from app.data_store import DataStore
from app.exceptions import InvalidRequestError
from app.permissions import authorize_student_access
from app.schemas import GetProgressArgs


def _parse_iso_date_arg(raw: str | None, field_name: str) -> date | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        raise InvalidRequestError(f"'{field_name}' date cannot be empty when provided.")
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise InvalidRequestError(
            f"Invalid '{field_name}' date format '{raw}'. Expected YYYY-MM-DD."
        ) from exc


def _parse_entry_date(raw: Any) -> date | None:
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        return date.fromisoformat(cleaned)
    except ValueError:
        pass
    try:
        return datetime.strptime(cleaned, "%d/%m/%Y").date()
    except ValueError:
        return None


def get_progress(
    store: DataStore,
    caller: CallerContext,
    args: GetProgressArgs,
) -> dict[str, Any]:
    student = authorize_student_access(store, caller, args.student_id)
    student_id = student["student_id"]

    from_date = _parse_iso_date_arg(args.from_date, "from")
    to_date = _parse_iso_date_arg(args.to_date, "to")
    if from_date is not None and to_date is not None and from_date > to_date:
        raise InvalidRequestError("'from' date cannot be after 'to' date.")

    matched: list[tuple[date | None, dict[str, Any]]] = []
    for entry in store.get_progress_logs():
        entry_student_id = str(entry.get("student_id") or "").strip().upper()
        if entry_student_id != student_id.upper():
            continue

        parsed_date = _parse_entry_date(entry.get("date"))
        if (from_date is not None or to_date is not None) and parsed_date is None:
            continue
        if from_date is not None and parsed_date is not None and parsed_date < from_date:
            continue
        if to_date is not None and parsed_date is not None and parsed_date > to_date:
            continue

        matched.append(
            (
                parsed_date,
                {
                    "log_id": entry.get("log_id"),
                    "student_id": student_id,
                    "date": parsed_date.isoformat() if parsed_date else None,
                    "text": entry.get("text", ""),
                },
            )
        )

    matched.sort(
        key=lambda item: (
            item[0] is None,
            item[0] or date.max,
            str(item[1].get("log_id") or ""),
        )
    )

    return {"entries": [item[1] for item in matched]}
