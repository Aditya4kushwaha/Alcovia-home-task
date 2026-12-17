import json
from pathlib import Path

from fastapi.testclient import TestClient

from tests.conftest import read_actions_log


def test_get_tools_returns_all_eight_tools_with_schemas(client: TestClient) -> None:
    resp = client.get("/tools")
    assert resp.status_code == 200
    tools = resp.json()["tools"]
    names = {t["name"] for t in tools}
    assert names == {
        "list_students",
        "get_roadmap",
        "list_sessions",
        "get_progress",
        "search_faqs",
        "reschedule_session",
        "escalate_to_coach",
        "log_feedback",
    }
    for tool in tools:
        assert "description" in tool and len(tool["description"]) > 30
        assert "parameters" in tool
        assert "required" in tool
        assert "optional" in tool


def test_missing_arguments_empty_strings_and_invalid_ids(
    client: TestClient,
) -> None:
    # Missing required student_id
    r1 = client.post(
        "/tools/get_roadmap",
        json={"caller_id": "ST001", "role": "teen", "args": {}},
    ).json()
    assert r1["ok"] is False and r1["error"]["code"] == "invalid_request"

    # Empty strings
    r2 = client.post(
        "/tools/search_faqs",
        json={"caller_id": "ST001", "role": "teen", "args": {"query": "   "}},
    ).json()
    assert r2["ok"] is False and r2["error"]["code"] == "invalid_request"

    r3 = client.post(
        "/tools/log_feedback",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST001", "text": "   "},
        },
    ).json()
    assert r3["ok"] is False and r3["error"]["code"] == "invalid_request"

    # Non-existent student ID
    r4 = client.post(
        "/tools/get_roadmap",
        json={"caller_id": "C01", "role": "coach", "args": {"student_id": "ST999"}},
    ).json()
    assert r4["ok"] is False and r4["error"]["code"] == "not_found"

    # Non-existent session ID
    r5 = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"session_id": "S999", "new_datetime": "2026-12-28T17:30:00+05:30"},
        },
    ).json()
    assert r5["ok"] is False and r5["error"]["code"] == "not_found"

    # Unknown tool
    r6 = client.post(
        "/tools/unknown_tool",
        json={"caller_id": "ST001", "role": "teen", "args": {}},
    ).json()
    assert r6["ok"] is False and r6["error"]["code"] == "not_found"


def test_reschedule_rejects_past_completed_cancelled_and_conflicting_sessions(
    client: TestClient, isolated_env: dict
) -> None:
    # Past new_datetime (meta now is 2026-12-21T10:00:00+05:30)
    r_past = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"session_id": "S005", "new_datetime": "2026-12-20T10:00:00+05:30"},
        },
    ).json()
    assert r_past["ok"] is False and r_past["error"]["code"] == "invalid_request"

    # Completed session (S008 for ST010)
    r_completed = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "ST010",
            "role": "teen",
            "args": {"session_id": "S008", "new_datetime": "2026-12-28T17:30:00+05:30"},
        },
    ).json()
    assert r_completed["ok"] is False and r_completed["error"]["code"] == "invalid_request"

    # Cancelled session (S009 for ST004)
    r_cancelled = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "ST004",
            "role": "teen",
            "args": {"session_id": "S009", "new_datetime": "2026-12-28T17:30:00+05:30"},
        },
    ).json()
    assert r_cancelled["ok"] is False and r_cancelled["error"]["code"] == "invalid_request"

    # Past scheduled session (S006 for ST002 is 2026-12-15)
    r_stale = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "P002",
            "role": "parent",
            "args": {"session_id": "S006", "new_datetime": "2026-12-29T17:30:00+05:30"},
        },
    ).json()
    assert r_stale["ok"] is False and r_stale["error"]["code"] == "invalid_request"

    # Conflicting session: ST006 has S003 at 2026-12-23T17:00+05:30 (45m) and S004 at 2026-12-24T17:00+05:30
    r_conflict = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "P004",
            "role": "parent",
            "args": {"session_id": "S004", "new_datetime": "2026-12-23T17:15:00+05:30"},
        },
    ).json()
    assert r_conflict["ok"] is False and r_conflict["error"]["code"] == "invalid_request"

    assert read_actions_log(isolated_env["actions_log_path"]) == []


def test_malformed_json_and_missing_optional_fields_handled_gracefully(
    client: TestClient, isolated_env: dict
) -> None:
    # Missing optional fields in a progress log entry should not crash
    progress_path: Path = isolated_env["data_dir"] / "progress_logs.json"
    logs = json.loads(progress_path.read_text(encoding="utf-8"))
    logs.append({"log_id": "L999", "student_id": "ST001", "text": "No date field"})
    progress_path.write_text(json.dumps(logs), encoding="utf-8")

    r_ok = client.post(
        "/tools/get_progress",
        json={"caller_id": "ST001", "role": "teen", "args": {"student_id": "ST001"}},
    ).json()
    assert r_ok["ok"] is True
    assert any(e["log_id"] == "L999" for e in r_ok["data"]["entries"])

    # Malformed JSON file returns structured invalid_request instead of HTTP 500
    faqs_path: Path = isolated_env["data_dir"] / "faqs.json"
    faqs_path.write_text("{not valid json", encoding="utf-8")
    r_bad_json = client.post(
        "/tools/search_faqs",
        json={"caller_id": "ST001", "role": "teen", "args": {"query": "roadmap"}},
    )
    assert r_bad_json.status_code == 200
    assert r_bad_json.json()["ok"] is False
    assert r_bad_json.json()["error"]["code"] == "invalid_request"


def test_duplicate_reschedule_rejected_and_not_double_logged(
    client: TestClient, isolated_env: dict
) -> None:
    payload = {
        "caller_id": "P014",
        "role": "parent",
        "args": {"session_id": "S005", "new_datetime": "2026-12-28T17:30:00+05:30"},
    }
    first = client.post("/tools/reschedule_session", json=payload).json()
    assert first["ok"] is True

    second = client.post("/tools/reschedule_session", json=payload).json()
    assert second["ok"] is False
    assert second["error"]["code"] == "invalid_request"

    logs = read_actions_log(isolated_env["actions_log_path"])
    assert len(logs) == 1


def test_search_faqs_refund_policy_prefers_newest_entry(client: TestClient) -> None:
    resp = client.post(
        "/tools/search_faqs",
        json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"query": "what is the refund policy"},
        },
    ).json()
    assert resp["ok"] is True
    assert resp["data"]["results"][0]["faq_id"] == "F018"
    assert resp["data"]["results"][0]["updated_at"] == "2026-07-15"
