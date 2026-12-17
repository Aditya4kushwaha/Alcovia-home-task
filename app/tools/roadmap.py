from typing import Any

from app.auth import CallerContext
from app.data_store import DataStore
from app.exceptions import NotFoundError
from app.permissions import authorize_student_access
from app.schemas import GetRoadmapArgs


def get_roadmap(
    store: DataStore,
    caller: CallerContext,
    args: GetRoadmapArgs,
) -> dict[str, Any]:
    student = authorize_student_access(store, caller, args.student_id)
    student_id = student["student_id"]

    for roadmap in store.get_roadmaps():
        if roadmap.get("student_id") == student_id:
            return {
                "student_id": roadmap.get("student_id"),
                "updated_at": roadmap.get("updated_at"),
                "goals": roadmap.get("goals", []),
            }

    raise NotFoundError(f"Roadmap for student '{student_id}' was not found.")
