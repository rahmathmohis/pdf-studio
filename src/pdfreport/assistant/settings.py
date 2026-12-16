"""Assistant settings: the model name and the caps. Built in; each can be overridden by an ASSISTANT_* variable in .env."""
from __future__ import annotations

import os
from dataclasses import dataclass, fields

from pdfreport.errors import ConfigError


@dataclass(frozen=True)
class AssistantSettings:
    model: str = "claude-sonnet-4-5"
    prompt_version: str = "v1"
    max_model_calls: int = 10
    max_tool_calls: int = 6
    max_answer_attempts: int = 2
    max_ops: int = 30
    max_tokens: int = 4000
    timeout_seconds: int = 120


def load() -> AssistantSettings:
    """Defaults, with ASSISTANT_MODEL, ASSISTANT_MAX_OPS ... taken from the environment when set."""
    values = {}
    for f in fields(AssistantSettings):
        raw = os.environ.get("ASSISTANT_" + f.name.upper())
        if raw is not None:
            try:
                values[f.name] = f.type if False else (type(getattr(AssistantSettings, f.name))(raw))
            except ValueError:
                raise ConfigError(f"ASSISTANT_{f.name.upper()} must be a {type(getattr(AssistantSettings, f.name)).__name__}") from None
    return AssistantSettings(**values)
