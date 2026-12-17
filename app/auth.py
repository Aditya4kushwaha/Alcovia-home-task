from dataclasses import dataclass
from typing import Any

from app.data_store import DataStore
from app.exceptions import ForbiddenError, InvalidRequestError
from app.schemas import Role


@dataclass(frozen=True)
class CallerContext:
    caller_id: str
    role: Role
    record: dict[str, Any]


def authenticate_caller(store: DataStore, caller_id: str, role: Role) -> CallerContext:
    """Validate caller_id and confirm it exists in the corresponding role dataset."""
    normalized_id = caller_id.strip()
    if not normalized_id:
        raise InvalidRequestError("caller_id must be a non-empty string.")

    if role == "teen":
        records = store.get_students()
        id_field = "student_id"
    elif role == "parent":
        records = store.get_parents()
        id_field = "parent_id"
    elif role == "coach":
        records = store.get_coaches()
        id_field = "coach_id"
    else:
        raise InvalidRequestError(f"Unsupported role '{role}'.")

    for record in records:
        if record.get(id_field) == normalized_id:
            return CallerContext(caller_id=normalized_id, role=role, record=record)

    raise ForbiddenError("Caller identity is not valid for the supplied role.")
