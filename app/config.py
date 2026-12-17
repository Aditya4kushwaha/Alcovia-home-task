from dataclasses import dataclass
from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    baseline_dir: Path
    actions_log_path: Path


def get_settings() -> Settings:
    data_dir = Path(os.getenv("ALCOVIA_DATA_DIR", BASE_DIR / "data"))
    baseline_dir = Path(os.getenv("ALCOVIA_BASELINE_DIR", BASE_DIR / "data_baseline"))
    actions_log_path = Path(
        os.getenv("ALCOVIA_ACTIONS_LOG_PATH", BASE_DIR / "actions_log.jsonl")
    )
    return Settings(
        data_dir=data_dir,
        baseline_dir=baseline_dir,
        actions_log_path=actions_log_path,
    )
