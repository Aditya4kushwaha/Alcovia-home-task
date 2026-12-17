from fastapi.testclient import TestClient


def test_get_roadmap_teen_own(client: TestClient) -> None:
    resp = client.post(
        "/tools/get_roadmap",
        json={"caller_id": "ST001", "role": "teen", "args": {"student_id": "ST001"}},
    )
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["student_id"] == "ST001"
    assert len(body["data"]["goals"]) == 2
    assert body["data"]["goals"][0]["milestones"][0]["status"] == "done"


def test_get_roadmap_parent_linked_child(client: TestClient) -> None:
    resp = client.post(
        "/tools/get_roadmap",
        json={"caller_id": "P004", "role": "parent", "args": {"student_id": "ST006"}},
    )
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["student_id"] == "ST006"


def test_get_roadmap_coach_assigned_student(client: TestClient) -> None:
    resp = client.post(
        "/tools/get_roadmap",
        json={"caller_id": "C03", "role": "coach", "args": {"student_id": "ST004"}},
    )
    body = resp.json()
    assert body["ok"] is True
    assert body["data"]["student_id"] == "ST004"


def test_get_roadmap_missing_for_new_student_returns_not_found(client: TestClient) -> None:
    # ST015 has no roadmap in roadmaps.json
    resp = client.post(
        "/tools/get_roadmap",
        json={"caller_id": "ST015", "role": "teen", "args": {"student_id": "ST015"}},
    )
    body = resp.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "not_found"
