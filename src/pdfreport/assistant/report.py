"""`pdfreport assist-eval`: run the evaluation and print pass rate, latency and tokens."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from pdfreport.assistant import evaluate
from pdfreport.assistant.model import CortexModel
from pdfreport.assistant.settings import load as load_settings
from pdfreport.config import load_snowflake
from pdfreport.errors import ConfigError


def run(env: Path, live: bool, only: set[str] | None, out: Path) -> int:
    try:
        settings = load_settings()
        if live:
            model = CortexModel(load_snowflake(env), settings.model, settings.timeout_seconds)
            outcomes = evaluate.run(lambda t: model, settings, only=only)
            label = f"live model {settings.model}, prompt {settings.prompt_version}"
        else:
            outcomes = evaluate.run(evaluate.oracle_model_for, settings, only=only)
            label = "scripted oracle (checks the harness, not a model)"
    except ConfigError as exc:
        print("FIX    " + str(exc))
        return 1
    for o in outcomes:
        print(f"{'ok  ' if o.passed else 'FAIL'}   {o.id:<26} calls {o.calls}  tokens {o.input_tokens}/{o.output_tokens}  {o.seconds:5.1f}s")
        for reason in o.reasons + o.problems:
            print(f"         {reason[:160]}")
    total = evaluate.summary(outcomes)
    print(f"\n{label}\n" + "  ".join(f"{k}={v}" for k, v in total.items()))
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"assistant_eval_{'live' if live else 'scripted'}.json"
    path.write_text(json.dumps({"mode": label, "summary": total, "tasks": [asdict(o) for o in outcomes]}, indent=1), encoding="utf-8")
    print(f"ok     wrote {path}")
    return 0 if total["passed"] == total["tasks"] else 1
