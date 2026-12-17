from typing import Any

from app.auth import CallerContext
from app.data_store import DataStore
from app.exceptions import ForbiddenError, InvalidRequestError, NotFoundError


def _is_linked(caller: CallerContext, student: dict[str, Any]) -> bool:
    student_id = student.get("student_id")
    if caller.role == "teen":
        return caller.caller_id == student_id
    if caller.role == "parent":
        parent_students = caller.record.get("student_ids") or []
        student_parents = student.get("parent_ids") or []
        return student_id in parent_students and caller.caller_id in student_parents
    if caller.role == "coach":
        coach_students = caller.record.get("student_ids") or []
        return (
            student_id in coach_students
            and student.get("coach_id") == caller.caller_id
        )
    return False


def get_authorized_students(
    store: DataStore, caller: CallerContext
) -> list[dict[str, Any]]:
    """Return all student records the caller is authorized to access."""
    students = store.get_students()
    return [student for student in students if _is_linked(caller, student)]


def authorize_student_access(
    store: DataStore, caller: CallerContext, student_id: str
) -> dict[str, Any]:
    """Verify student exists and caller is authorized to access them."""
    normalized_id = student_id.strip()
    if not normalized_id:
        raise InvalidRequestError("student_id must be a non-empty string.")

    students = store.get_students()
    target: dict[str, Any] | None = None
    for student in students:
        if student.get("student_id") == normalized_id:
            target = student
            break

    if target is None:
        raise NotFoundError(f"Student '{normalized_id}' was not found.")

    if not _is_linked(caller, target):
        raise ForbiddenError("You are not authorized to access this student's records.")

    return target
