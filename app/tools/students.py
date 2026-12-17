from typing import Any

from app.auth import CallerContext
from app.data_store import DataStore
from app.exceptions import InvalidRequestError
from app.permissions import get_authorized_students
from app.schemas import ListStudentsArgs


def _serialize_student(student: dict[str, Any]) -> dict[str, Any]:
    return {
        "student_id": student.get("student_id"),
        "name": (student.get("name") or "").strip(),
        "grade": student.get("grade"),
        "coach_id": student.get("coach_id"),
        "status": student.get("status"),
    }


def list_students(
    store: DataStore,
    caller: CallerContext,
    args: ListStudentsArgs,
) -> dict[str, Any]:
    authorized = get_authorized_students(store, caller)

    if args.name is not None:
        query = args.name.strip()
        if not query:
            raise InvalidRequestError("name filter cannot be empty when provided.")
        needle = query.lower()
        authorized = [
            s for s in authorized if needle in (s.get("name") or "").strip().lower()
        ]

    return {"students": [_serialize_student(s) for s in authorized]}
