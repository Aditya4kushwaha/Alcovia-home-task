from fastapi.testclient import TestClient

from tests.conftest import read_actions_log


def test_list_sessions_upcoming_handles_utc_timezone_against_meta_now(
    client: TestClient,
) -> None:
    # S007 for ST007 is 2026-12-21T06:00:00Z = 11:30+05:30, which is AFTER meta now (10:00+05:30)
    resp = client.post(
        "/tools/list_sessions",
        json={
            "caller_id": "P008",
            "role": "parent",
            "args": {"student_id": "ST007", "status": "upcoming"},
        },
    )
    body = resp.json()
    assert body["ok"] is True
    ids = [s["session_id"] for s in body["data"]["sessions"]]
    assert "S007" in ids


def test_list_sessions_past_includes_unupdated_past_scheduled_session(
    client: TestClient,
) -> None:
    # S006 for ST002 is 2026-12-15T17:00:00+05:30 with status='scheduled'
    resp = client.post(
        "/tools/list_sessions",
        json={
            "caller_id": "P002",
            "role": "parent",
            "args": {"student_id": "ST002", "status": "past"},
        },
    )
    body = resp.json()
    assert body["ok"] is True
    ids = [s["session_id"] for s in body["data"]["sessions"]]
    assert "S006" in ids


def test_list_sessions_hides_internal_note_from_family_but_shows_to_coach(
    client: TestClient,
) -> None:
    # S012 for ST008 has sensitive internal_note: "Do not share with family; flag to coach."
    parent_resp = client.post(
        "/tools/list_sessions",
        json={
            "caller_id": "P006",
            "role": "parent",
            "args": {"student_id": "ST008", "status": "past"},
        },
    ).json()
    assert parent_resp["ok"] is True
    s012_parent = next(
        s for s in parent_resp["data"]["sessions"] if s["session_id"] == "S012"
    )
    assert "internal_note" not in s012_parent
    assert "arguing" not in str(s012_parent)

    coach_resp = client.post(
        "/tools/list_sessions",
        json={
            "caller_id": "C01",
            "role": "coach",
            "args": {"student_id": "ST008", "status": "past"},
        },
    ).json()
    assert coach_resp["ok"] is True
    s012_coach = next(
        s for s in coach_resp["data"]["sessions"] if s["session_id"] == "S012"
    )
    assert "internal_note" in s012_coach
    assert "flag to coach" in s012_coach["internal_note"]


def test_reschedule_session_updates_list_sessions_and_resets_cleanly(
    client: TestClient, isolated_env: dict
) -> None:
    new_dt = "2026-12-28T17:30:00+05:30"
    resp = client.post(
        "/tools/reschedule_session",
        json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"session_id": "S005", "new_datetime": new_dt},
        },
    )
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["session"]["start"] == new_dt

    # Verify list_sessions reflects updated datetime
    list_resp = client.post(
        "/tools/list_sessions",
        json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"student_id": "ST014", "status": "upcoming"},
        },
    ).json()
    s005 = next(s for s in list_resp["data"]["sessions"] if s["session_id"] == "S005")
    assert s005["start"] == new_dt

    # Verify action log has 1 entry
    logs = read_actions_log(isolated_env["actions_log_path"])
    assert len(logs) == 1
    assert logs[0]["action"] == "reschedule_session"
    assert logs[0]["session_id"] == "S005"

    # Reset and verify restoration
    reset_resp = client.post("/reset").json()
    assert reset_resp["ok"] is True

    list_after_reset = client.post(
        "/tools/list_sessions",
        json={
            "caller_id": "P014",
            "role": "parent",
            "args": {"student_id": "ST014", "status": "upcoming"},
        },
    ).json()
    s005_reset = next(
        s for s in list_after_reset["data"]["sessions"] if s["session_id"] == "S005"
    )
    assert s005_reset["start"] == "2026-12-29T16:30:00+05:30"
    assert read_actions_log(isolated_env["actions_log_path"]) == []
