from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
from typing import Any

from app.exceptions import InvalidRequestError, NotFoundError


class DataStore:
    """Centralized, thread-safe JSON and JSONL storage layer."""

    DATA_FILES = (
        "students.json",
        "parents.json",
        "coaches.json",
        "roadmaps.json",
        "sessions.json",
        "progress_logs.json",
        "faqs.json",
        "meta.json",
    )

    def __init__(
        self,
        data_dir: Path,
        baseline_dir: Path,
        actions_log_path: Path,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.baseline_dir = Path(baseline_dir)
        self.actions_log_path = Path(actions_log_path)
        self._lock = threading.RLock()
        self._ensure_baseline()
        self._ensure_actions_log()

    def _ensure_baseline(self) -> None:
        with self._lock:
            if not self.baseline_dir.exists():
                self.baseline_dir.mkdir(parents=True, exist_ok=True)
                for filename in self.DATA_FILES:
                    src = self.data_dir / filename
                    if src.exists():
                        shutil.copy2(src, self.baseline_dir / filename)

    def _ensure_actions_log(self) -> None:
        with self._lock:
            self.actions_log_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.actions_log_path.exists():
                self.actions_log_path.write_text("", encoding="utf-8")

    def _read_json(self, filename: str) -> Any:
        path = self.data_dir / filename
        if not path.exists():
            raise NotFoundError(f"Data file '{filename}' is missing.")
        try:
            raw = path.read_text(encoding="utf-8")
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InvalidRequestError(f"Malformed JSON in '{filename}'.") from exc

    def _write_json_atomic(self, filename: str, payload: Any) -> None:
        target = self.data_dir / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(target.parent),
            prefix=f".{filename}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(serialized)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, target)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def get_meta(self) -> dict[str, Any]:
        with self._lock:
            meta = self._read_json("meta.json")
            if not isinstance(meta, dict) or "now" not in meta:
                raise InvalidRequestError("meta.json must be an object containing 'now'.")
            return meta

    def get_now(self) -> datetime:
        meta = self.get_meta()
        raw_now = meta.get("now")
        if not isinstance(raw_now, str) or not raw_now.strip():
            raise InvalidRequestError("Invalid 'now' timestamp in meta.json.")
        try:
            dt = datetime.fromisoformat(raw_now.strip())
        except ValueError as exc:
            raise InvalidRequestError("Malformed ISO timestamp in meta.json.") from exc
        if dt.tzinfo is None:
            raise InvalidRequestError("meta.json 'now' timestamp must include timezone info.")
        return dt

    def get_students(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._read_json("students.json")
            if not isinstance(data, list):
                raise InvalidRequestError("students.json must be a list.")
            return data

    def get_parents(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._read_json("parents.json")
            if not isinstance(data, list):
                raise InvalidRequestError("parents.json must be a list.")
            return data

    def get_coaches(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._read_json("coaches.json")
            if not isinstance(data, list):
                raise InvalidRequestError("coaches.json must be a list.")
            return data

    def get_roadmaps(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._read_json("roadmaps.json")
            if not isinstance(data, list):
                raise InvalidRequestError("roadmaps.json must be a list.")
            return data

    def get_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._read_json("sessions.json")
            if not isinstance(data, list):
                raise InvalidRequestError("sessions.json must be a list.")
            return data

    def get_progress_logs(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._read_json("progress_logs.json")
            if not isinstance(data, list):
                raise InvalidRequestError("progress_logs.json must be a list.")
            return data

    def get_faqs(self) -> list[dict[str, Any]]:
        with self._lock:
            data = self._read_json("faqs.json")
            if not isinstance(data, list):
                raise InvalidRequestError("faqs.json must be a list.")
            return data

    def update_session_start(self, session_id: str, new_start: str) -> dict[str, Any]:
        with self._lock:
            sessions = self.get_sessions()
            updated: dict[str, Any] | None = None
            for session in sessions:
                if session.get("session_id") == session_id:
                    session["start"] = new_start
                    updated = dict(session)
                    break
            if updated is None:
                raise NotFoundError(f"Session '{session_id}' was not found.")
            self._write_json_atomic("sessions.json", sessions)
            return updated

    def append_action_log(self, entry: dict[str, Any]) -> None:
        with self._lock:
            self._ensure_actions_log()
            line = json.dumps(entry, ensure_ascii=False) + "\n"
            with self.actions_log_path.open("a", encoding="utf-8") as handle:
                handle.write(line)
                handle.flush()
                os.fsync(handle.fileno())

    def read_action_logs(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self.actions_log_path.exists():
                return []
            entries: list[dict[str, Any]] = []
            for raw_line in self.actions_log_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                entries.append(json.loads(line))
            return entries

    def next_action_id(self, action_name: str, prefix: str) -> str:
        with self._lock:
            count = 0
            if self.actions_log_path.exists():
                for raw_line in self.actions_log_path.read_text(encoding="utf-8").splitlines():
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                        if record.get("action") == action_name:
                            count += 1
                    except json.JSONDecodeError:
                        continue
            return f"{prefix}-{count + 1:04d}"

    def reset(self) -> None:
        with self._lock:
            if not self.baseline_dir.exists():
                raise NotFoundError("Baseline data directory does not exist.")
            for filename in self.DATA_FILES:
                src = self.baseline_dir / filename
                if src.exists():
                    payload = json.loads(src.read_text(encoding="utf-8"))
                    self._write_json_atomic(filename, payload)
            self.actions_log_path.parent.mkdir(parents=True, exist_ok=True)
            self.actions_log_path.write_text("", encoding="utf-8")
