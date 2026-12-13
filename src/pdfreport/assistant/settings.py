"""Assistant settings: the model name and the caps. Read from config/assistant.json."""
from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

from pdfreport.errors import ConfigError

PATH = Path("config/assistant.json")


@dataclass(frozen=True)
class AssistantSettings:
    model: str
    prompt_version: str
    max_model_calls: int
    max_tool_calls: int
    max_answer_attempts: int
    max_ops: int
    max_tokens: int
    timeout_seconds: int


def load(path: Path = PATH) -> AssistantSettings:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"{path}: {exc}") from None
    names = {f.name for f in fields(AssistantSettings)}
    if set(raw) != names:
        raise ConfigError(f"{path}: expected exactly {sorted(names)}; missing {sorted(names - set(raw))}, unknown {sorted(set(raw) - names)}")
    return AssistantSettings(**raw)
