from fastapi.testclient import TestClient


def test_list_students_teen_only_own_record(client: TestClient) -> None:
    resp = client.post(
        "/tools/list_students",
        json={"caller_id": "ST001", "role": "teen", "args": {}},
    )
    body = resp.json()
    assert body["ok"] is True
    assert [s["student_id"] for s in body["data"]["students"]] == ["ST001"]


def test_list_students_parent_multiple_children(client: TestClient) -> None:
    # P004 (Manish Sethi) is linked to ST005 and ST006
    resp = client.post(
        "/tools/list_students",
        json={"caller_id": "P004", "role": "parent", "args": {}},
    )
    body = resp.json()
    assert body["ok"] is True
    assert [s["student_id"] for s in body["data"]["students"]] == ["ST005", "ST006"]


def test_list_students_multiple_parents_same_student(client: TestClient) -> None:
    # Both P006 and P007 are linked to ST008
    for parent_id in ("P006", "P007"):
        resp = client.post(
            "/tools/list_students",
            json={"caller_id": parent_id, "role": "parent", "args": {}},
        )
        body = resp.json()
        assert body["ok"] is True
        assert [s["student_id"] for s in body["data"]["students"]] == ["ST008"]


def test_list_students_coach_assigned_only_with_name_filter(client: TestClient) -> None:
    # C02 has ST003 (Aarav Mehta) and ST011 (" aarav khanna")
    resp = client.post(
        "/tools/list_students",
        json={"caller_id": "C02", "role": "coach", "args": {"name": "AARAV"}},
    )
    body = resp.json()
    assert body["ok"] is True
    students = body["data"]["students"]
    assert [s["student_id"] for s in students] == ["ST003", "ST011"]
    assert students[1]["name"] == "aarav khanna"


def test_list_students_no_match_returns_empty(client: TestClient) -> None:
    resp = client.post(
        "/tools/list_students",
        json={"caller_id": "C01", "role": "coach", "args": {"name": "Nonexistent"}},
    )
    body = resp.json()
    assert body == {"ok": True, "data": {"students": []}}
