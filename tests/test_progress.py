from fastapi.testclient import TestClient


def test_get_progress_inclusive_boundaries_and_sorted(client: TestClient) -> None:
    resp = client.post(
        "/tools/get_progress",
        json={
            "caller_id": "P012",
            "role": "parent",
            "args": {"student_id": "ST012", "from": "2026-11-06", "to": "2026-12-10"},
        },
    )
    body = resp.json()
    assert body["ok"] is True
    dates = [e["date"] for e in body["data"]["entries"]]
    assert dates == ["2026-11-06", "2026-12-05", "2026-12-10"]


def test_get_progress_handles_dd_mm_yyyy_and_lowercase_student_id(
    client: TestClient,
) -> None:
    # ST002 has L006 with date '17/12/2026'
    resp_st002 = client.post(
        "/tools/get_progress",
        json={
            "caller_id": "P002",
            "role": "parent",
            "args": {"student_id": "ST002", "from": "2026-12-01", "to": "2026-12-21"},
        },
    ).json()
    assert resp_st002["ok"] is True
    assert [e["date"] for e in resp_st002["data"]["entries"]] == [
        "2026-12-07",
        "2026-12-17",
        "2026-12-18",
    ]

    # ST003 has L010 with student_id 'st003'
    resp_st003 = client.post(
        "/tools/get_progress",
        json={"caller_id": "ST003", "role": "teen", "args": {"student_id": "ST003"}},
    ).json()
    assert resp_st003["ok"] is True
    log_ids = [e["log_id"] for e in resp_st003["data"]["entries"]]
    assert "L010" in log_ids


def test_get_progress_rejects_invalid_dates_and_inverted_range(
    client: TestClient,
) -> None:
    bad_fmt = client.post(
        "/tools/get_progress",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"student_id": "ST001", "from": "12-01-2026"},
        },
    ).json()
    assert bad_fmt["ok"] is False
    assert bad_fmt["error"]["code"] == "invalid_request"

    inverted = client.post(
        "/tools/get_progress",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {
                "student_id": "ST001",
                "from": "2026-12-20",
                "to": "2026-12-01",
            },
        },
    ).json()
    assert inverted["ok"] is False
    assert inverted["error"]["code"] == "invalid_request"
