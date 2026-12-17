import json
from pathlib import Path
import shutil
from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.main import create_app

REPO_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture()
def isolated_env(tmp_path: Path) -> dict[str, Any]:
    data_dir = tmp_path / "data"
    baseline_dir = tmp_path / "baseline"
    actions_log_path = tmp_path / "actions_log.jsonl"
    shutil.copytree(REPO_DATA_DIR, data_dir)

    settings = Settings(
        data_dir=data_dir,
        baseline_dir=baseline_dir,
        actions_log_path=actions_log_path,
    )
    app = create_app(settings)
    client = TestClient(app)
    return {
        "client": client,
        "data_dir": data_dir,
        "baseline_dir": baseline_dir,
        "actions_log_path": actions_log_path,
        "app": app,
    }


@pytest.fixture()
def client(isolated_env: dict[str, Any]) -> TestClient:
    return isolated_env["client"]


def read_actions_log(actions_log_path: Path) -> list[dict[str, Any]]:
    if not actions_log_path.exists():
        return []
    lines = [
        line.strip()
        for line in actions_log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [json.loads(line) for line in lines]
