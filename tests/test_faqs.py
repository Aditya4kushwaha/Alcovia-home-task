from fastapi.testclient import TestClient


def test_search_faqs_returns_newer_policy_first_and_excludes_internal_for_family(
    client: TestClient,
) -> None:
    # Reschedule policy: F017 (2026-09-01) is newer than F002 (2025-08-10)
    resp = client.post(
        "/tools/search_faqs",
        json={
            "caller_id": "P001",
            "role": "parent",
            "args": {"query": "how do I reschedule a session"},
        },
    ).json()
    assert resp["ok"] is True
    results = resp["data"]["results"]
    assert len(results) >= 1
    assert results[0]["faq_id"] == "F017"
    assert results[0]["updated_at"] == "2026-09-01"

    # Internal FAQs (F020, F021) must NOT appear for teen or parent
    for caller_id, role in [("ST001", "teen"), ("P001", "parent")]:
        internal_resp = client.post(
            "/tools/search_faqs",
            json={
                "caller_id": caller_id,
                "role": role,
                "args": {"query": "retention discount escalation SLA"},
            },
        ).json()
        assert internal_resp["ok"] is True
        ids = [r["faq_id"] for r in internal_resp["data"]["results"]]
        assert "F020" not in ids
        assert "F021" not in ids

    # Internal FAQs ARE visible to coaches
    coach_resp = client.post(
        "/tools/search_faqs",
        json={
            "caller_id": "C01",
            "role": "coach",
            "args": {"query": "retention discount"},
        },
    ).json()
    assert coach_resp["ok"] is True
    assert coach_resp["data"]["results"][0]["faq_id"] == "F020"


def test_search_faqs_no_relevant_match_returns_empty(client: TestClient) -> None:
    resp = client.post(
        "/tools/search_faqs",
        json={
            "caller_id": "ST001",
            "role": "teen",
            "args": {"query": "quantum mechanics astrophysics"},
        },
    ).json()
    assert resp == {"ok": True, "data": {"results": []}}
