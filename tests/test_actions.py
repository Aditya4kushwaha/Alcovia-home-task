from fastapi.testclient import TestClient

from tests.conftest import read_actions_log


def test_escalate_to_coach_logs_action_and_resets(
    client: TestClient, isolated_env: dict
) -> None:
    resp = client.post(
        "/tools/escalate_to_coach",
        json={
            "caller_id": "P009",
            "role": "parent",
            "args": {
                "student_id": "ST009",
                "reason": "mentor_change",
                "summary": "Timings clash with football practice.",
            },
        },
    ).json()
    assert resp["ok"] is True
    assert resp["data"]["task"]["student_id"] == "ST009"
    assert resp["data"]["task"]["coach_id"] == "C02"
    assert resp["data"]["task"]["reason"] == "mentor_change"

    logs = read_actions_log(isolated_env["actions_log_path"])
    assert len(logs) == 1
    assert logs[0]["action"] == "escalate_to_coach"
    assert logs[0]["caller_id"] == "P009"
    assert logs[0]["coach_id"] == "C02"
    assert logs[0]["timestamp"] == "2026-12-21T10:00:00+05:30"

    client.post("/reset")
    assert read_actions_log(isolated_env["actions_log_path"]) == []


def test_log_feedback_logs_action_with_unique_ids(
    client: TestClient, isolated_env: dict
) -> None:
    r1 = client.post(
        "/tools/log_feedback",
        json={
            "caller_id": "ST010",
            "role": "teen",
            "args": {"student_id": "ST010", "text": "Great mentor session!"},
        },
    ).json()
    r2 = client.post(
        "/tools/log_feedback",
        json={
            "caller_id": "P010",
            "role": "parent",
            "args": {"student_id": "ST010", "text": "Very helpful check-in."},
        },
    ).json()
    assert r1["ok"] is True and r2["ok"] is True
    assert r1["data"]["feedback"]["feedback_id"] != r2["data"]["feedback"]["feedback_id"]

    logs = read_actions_log(isolated_env["actions_log_path"])
    assert len(logs) == 2
    assert logs[0]["caller_id"] == "ST010"
    assert logs[1]["caller_id"] == "P010"
