import json
from pathlib import Path

from fastapi.testclient import TestClient

SAMPLE_CALLS_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_calls.json"


def test_all_sample_calls_match_expected_responses(client: TestClient) -> None:
    samples = json.loads(SAMPLE_CALLS_PATH.read_text(encoding="utf-8"))
    for sample in samples:
        tool = sample["tool"]
        req = sample["request"]
        expected = sample["response"]

        resp = client.post(f"/tools/{tool}", json=req)
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True

        if tool == "search_faqs":
            expected_first = expected["data"]["results"][0]
            actual_results = body["data"]["results"]
            assert len(actual_results) >= 1
            assert actual_results[0]["faq_id"] == expected_first["faq_id"]
            assert actual_results[0]["question"] == expected_first["question"]
            assert actual_results[0]["answer"] == expected_first["answer"]
            assert actual_results[0]["updated_at"] == expected_first["updated_at"]
            # Ensure internal FAQs are absent for teen caller
            assert all(r["faq_id"] not in {"F020", "F021"} for r in actual_results)
        elif tool == "escalate_to_coach":
            assert body["data"]["task"]["student_id"] == expected["data"]["task"]["student_id"]
            assert body["data"]["task"]["coach_id"] == expected["data"]["task"]["coach_id"]
            assert body["data"]["task"]["reason"] == expected["data"]["task"]["reason"]
            assert isinstance(body["data"]["task"]["task_id"], str)
            assert len(body["data"]["task"]["task_id"]) > 0
        elif tool == "log_feedback":
            assert body["data"]["feedback"]["student_id"] == expected["data"]["feedback"]["student_id"]
            assert isinstance(body["data"]["feedback"]["feedback_id"], str)
            assert len(body["data"]["feedback"]["feedback_id"]) > 0
        else:
            assert body == expected
