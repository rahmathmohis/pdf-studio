"""The one interface to a language model, with the Snowflake Cortex implementation and a scripted one for tests."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

from pdfreport.config import SnowflakeSettings
from pdfreport.errors import ConfigError

Message = dict[str, str]          # {"role": "system" | "user" | "assistant", "content": text}


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int
    seconds: float


class Model(Protocol):
    name: str

    def complete(self, messages: list[Message], max_tokens: int) -> Completion: ...


class CortexModel:
    """Snowflake Cortex REST `inference:complete`, called with the account's PAT. Temperature 0."""

    def __init__(self, settings: SnowflakeSettings, name: str, timeout: int):
        if settings.authenticator != "PROGRAMMATIC_ACCESS_TOKEN":
            raise ConfigError("The assistant calls Cortex over REST and needs SNOWFLAKE_AUTHENTICATOR=PROGRAMMATIC_ACCESS_TOKEN")
        self.name, self._timeout, self._token = name, timeout, settings.secret
        self._url = f"https://{settings.account.lower()}.snowflakecomputing.com/api/v2/cortex/inference:complete"

    def complete(self, messages: list[Message], max_tokens: int) -> Completion:
        body = json.dumps({"model": self.name, "messages": messages, "temperature": 0, "max_tokens": max_tokens,
                           "stream": False}).encode()
        request = urllib.request.Request(self._url, data=body, headers={
            "Authorization": "Bearer " + self._token, "Content-Type": "application/json", "Accept": "application/json",
            "X-Snowflake-Authorization-Token-Type": "PROGRAMMATIC_ACCESS_TOKEN"})
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as reply:
                data = json.load(reply)
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:300].decode("utf-8", "replace")
            raise ConfigError(f"Cortex refused the request for model '{self.name}' (HTTP {exc.code}): {detail}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ConfigError(f"Cortex could not be reached: {exc}") from None
        usage = data.get("usage", {})
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raise ConfigError("Cortex reply has no message content") from None
        return Completion(text, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)),
                          time.monotonic() - started)


class ScriptedModel:
    """Returns prepared replies in order; records what it was asked. For tests and the harness check."""

    def __init__(self, replies: list[str], name: str = "scripted"):
        self.name, self._replies, self.asked = name, list(replies), []

    def complete(self, messages: list[Message], max_tokens: int) -> Completion:
        self.asked.append(list(messages))
        if not self._replies:
            raise ConfigError("ScriptedModel has no more replies")
        text = self._replies.pop(0)
        return Completion(text, sum(len(m["content"]) for m in messages) // 4, len(text) // 4, 0.0)
