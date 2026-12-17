from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import read_actions_log


def test_unauthorized_read_operations_return_forbidden_without_leakage(
    client: TestClient,
) -> None:
    cases = [
        # Parent accessing unrelated student
        ("P001", "parent", "get_roadmap", {"student_id": "ST002"}, "Capstone project"),
        ("P001", "parent", "list_sessions", {"student_id": "ST002"}, "Farah Siddiqui"),
        ("P001", "parent", "get_progress", {"student_id": "ST002"}, "project board"),
        # Teen accessing another teen's records
        ("ST001", "teen", "get_roadmap", {"student_id": "ST002"}, "Capstone"),
        ("ST001", "teen", "list_sessions", {"student_id": "ST003"}, "Aditya Rao"),
        ("ST001", "teen", "get_progress", {"student_id": "ST003"}, "user interviews"),
        # Coach accessing unassigned student
        ("C01", "coach", "get_roadmap", {"student_id": "ST003"}, "ST003"),
        ("C01", "coach", "list_sessions", {"student_id": "ST004"}, "Nikhil Desai"),
        ("C01", "coach", "get_progress", {"student_id": "ST004"}, "ST004"),
    ]
    for caller_id, role, tool, args, sensitive_hint in cases:
        resp = client.post(
            f"/tools/{tool}",
            json={"caller_id": caller_id, "role": role, "args": args},
        ).json()
        assert resp["ok"] is False
        assert resp["error"]["code"] == "forbidden"
        assert sensitive_hint not in resp["error"]["message"]


def test_invalid_caller_and_role_mismatch_return_forbidden(
    client: TestClient,
) -> None:
    # Invalid caller ID
    r1 = client.post(
        "/tools/list_students",
        json={"caller_id": "P999", "role": "parent", "args": {}},
    ).json()
    assert r1["ok"] is False
    assert r1["error"]["code"] == "forbidden"

    # Role and caller ID mismatch (P001 claiming coach or teen)
    r2 = client.post(
        "/tools/list_students",
        json={"caller_id": "P001", "role": "coach", "args": {}},
    ).json()
    assert r2["ok"] is False
    assert r2["error"]["code"] == "forbidden"

    r3 = client.post(
        "/tools/list_students",
        json={"caller_id": "ST001", "role": "parent", "args": {}},
    ).json()
    assert r3["ok"] is False
    assert r3["error"]["code"] == "forbidden"


def test_unauthorized_actions_do_not_modify_data_or_log(
    client: TestClient, isolated_env: dict
) -> None:
    sessions_path: Path = isolated_env["data_dir"] / "sessions.json"
    before_sessions = sessions_path.read_text(encoding="utf-8")

    # Unauthorized reschedule (P001 trying to reschedule ST014's session S005)
    r1 = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"session_id": "S005", "new_datetime": "2026-12-28T17:30:00+05:30"},
        },
    ).json()
    assert r1["ok"] is False
    assert r1["error"]["code"] == "forbidden"

    # Unauthorized escalation (ST001 trying to escalate for ST002)
    r2 = client.post(
        "/tools/escalate_to_coach",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST002", "reason": "other", "summary": "Test"},
        },
    ).json()
    assert r2["ok"] is False
    assert r2["error"]["code"] == "forbidden"

    # Unauthorized feedback (C01 trying to log feedback for unassigned ST003)
    r3 = client.post(
        "/tools/log_feedback",
        json={
            "caller_id": "C01",
            "role": "coach",
            "args": {"student_id": "ST003", "text": "Test feedback"},
        },
    ).json()
    assert r3["ok"] is False
    assert r3["error"]["code"] == "forbidden"

    assert sessions_path.read_text(encoding="utf-8") == before_sessions
    assert read_actions_log(isolated_env["actions_log_path"]) == []
