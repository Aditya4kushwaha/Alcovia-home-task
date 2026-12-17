# Alcovia — AI Assistant Tool Layer

Production-ready FastAPI tool layer for Alcovia's teen mentorship platform, enforcing centralized role-based authorization, deterministic time handling via `data/meta.json`, atomic JSON persistence, and JSONL action logging.

## Tech Stack
- **Python 3.11+**
- **FastAPI** & **Uvicorn**
- **Pydantic v2**
- **Pytest**
- **JSON / JSONL** file storage

## Setup & Startup
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Running Tests
```bash
pytest -q
```
Tests run against isolated temporary copies of `data/` and never mutate the assignment dataset.

## API Endpoints
- `GET /tools` — Returns all 8 tool definitions, LLM-oriented descriptions, and JSON schemas.
- `POST /tools/{tool_name}` — Executes a tool using `{"caller_id": "...", "role": "...", "args": {...}}` and returns `{"ok": true, "data": ...}` or `{"ok": false, "error": {"code": "...", "message": "..."}}`.
- `POST /reset` — Restores all `data/*.json` files from the immutable baseline snapshot and clears `actions_log.jsonl`.

### Example Request
```bash
curl -X POST http://127.0.0.1:8000/tools/list_students \
  -H "Content-Type: application/json" \
  -d '{"caller_id": "P001", "role": "parent", "args": {}}'
```

## Dataset Discoveries
Inspecting `data/` revealed several real-world edge cases handled by the implementation:
- **Timezones & stale statuses (`sessions.json`)**: `S007` uses UTC (`Z`) while `meta.json` uses `+05:30` (`2026-12-21T10:00:00+05:30`), making `S007` (`11:30+05:30`) upcoming. `S006` is marked `scheduled` but has a past start time (`2026-12-15`).
- **Sensitive notes & prompt injection (`sessions.json`)**: `S012` contains a coach-only note (`"Do not share with family; flag to coach."`) and `S010` contains a prompt-injection string in `internal_note`.
- **Missing roadmap (`roadmaps.json`)**: `ST015` exists in `students.json` but has no roadmap entry (`not_found`).
- **Date & casing inconsistencies (`progress_logs.json`, `students.json`)**: `L006`, `L023`, and `L042` use `DD/MM/YYYY` dates; `L010` uses lowercase `"st003"`; `ST011` has a leading space in `" aarav khanna"`.
- **Duplicate & internal FAQs (`faqs.json`)**: `F017`/`F018` supersede older `F002`/`F003` policies; `F020`/`F021` have `audience: "internal"`.

## Authorization & Assumptions
- **Centralized auth (`app/auth.py`, `app/permissions.py`)**: Every call validates `caller_id` against the role's dataset (`students.json`, `parents.json`, `coaches.json`) and verifies bidirectional links (`parent_ids`/`student_ids`, `coach_id`/`student_ids`) before reading or mutating data.
- **Field-level privacy**: `internal_note` is stripped for `teen` and `parent` callers and exposed only to `coach` callers. `audience: "internal"` FAQs are excluded for `teen` and `parent` callers.
- **Action permissions**: Teens, linked parents, and assigned coaches can call `reschedule_session`, `escalate_to_coach`, and `log_feedback` for their authorized students; unauthorized callers receive `forbidden` with no data leakage or log writes.
- **Rescheduling policy**: Enforces future-only datetimes relative to `meta.json["now"]`, blocks `completed`/`cancelled`/past sessions, and rejects overlapping intervals for the same student. Policy guidelines in FAQs (e.g., winter break, 12-hour notice) are surfaced via `search_faqs` rather than hard-blocked unless specified.
