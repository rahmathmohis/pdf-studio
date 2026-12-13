"""Score the assistant on edit requests: the result is judged from the rows it produces, never from its prose."""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from pdfreport.assistant import agent, ops as ops_mod
from pdfreport.assistant.diff import _show
from pdfreport.assistant.model import Model, ScriptedModel
from pdfreport.assistant.settings import AssistantSettings
from pdfreport.designer.draft import Draft
from pdfreport.designer.sample import sample_draft
from pdfreport.errors import RowError

TASKS = Path(__file__).resolve().parents[3] / "eval" / "assistant_tasks.json"


@dataclass
class Outcome:
    id: str
    passed: bool
    reasons: list[str]
    calls: int
    input_tokens: int
    output_tokens: int
    seconds: float
    model_said: str = ""
    problems: list[str] = field(default_factory=list)


def _entry(draft: Draft, key: dict):
    return ops_mod._find(draft, ops_mod.Op("update_row", key.get("table", "layout"), key), "check")


def _value(draft: Draft, cell: dict, column: str, path: str | None) -> Any:
    entry = _entry(draft, cell)
    shown = _show(entry.table, column, entry.data.get(column))
    return shown.get(path) if path and isinstance(shown, dict) else shown


def _eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:
        return a == b


def _holds(shown: Any, text: str) -> bool:
    items = shown if isinstance(shown, list) else [shown]
    return any(text in str(i) for i in items if i is not None)


def _check(before: Draft, after: Draft, test: dict) -> str | None:
    """None when the check passes, else why it failed."""
    try:
        if "cell" in test:
            got = _value(after, test["cell"], test["column"], test.get("path"))
            label = f"{test['column']}{'.' + test['path'] if test.get('path') else ''} at {test['cell']['order']}"
            if "equals" in test and not _eq(got, test["equals"]):
                return f"{label}: expected {test['equals']!r}, got {got!r}"
            if "contains" in test and not _holds(got, test["contains"]):
                return f"{label}: does not contain {test['contains']!r}"
            if "not_contains" in test and _holds(got, test["not_contains"]):
                return f"{label}: still contains {test['not_contains']!r}"
        elif "absent" in test:
            try:
                _entry(after, test["absent"])
                return f"row {test['absent']['order']} still exists"
            except RowError:
                return None
        elif "count" in test:
            table = test["count"]["table"]
            n = lambda d: sum(1 for e in d.entries if e.table == table)       # noqa: E731
            if n(after) - n(before) != test["count"]["delta"]:
                return f"row count changed by {n(after) - n(before)}, expected {test['count']['delta']}"
        elif "unchanged" in test:
            if ops_mod.fingerprint(before) != ops_mod.fingerprint(after):
                return "the draft changed but the request should not change it"
    except RowError as exc:
        return str(exc)
    return None


def _untouched(before: Draft, after: Draft, touches: list[dict]) -> list[str]:
    """Rows changed, added or deleted that the task did not list in `touches` (added rows are judged by the count check)."""
    allowed = set()
    for key in touches:
        entry = _entry(before, key)
        allowed |= {entry.id} | {c.id for c in [before.chart_of(entry)] if c}
    dump = lambda e: json.dumps(e.data, default=str, sort_keys=True)      # noqa: E731
    old, new = {e.id: e for e in before.entries}, {e.id: e for e in after.entries}
    changed = {i for i, e in new.items() if i in old and dump(e) != dump(old[i])} | {i for i in old if i not in new}
    return [f"changed a row the request did not mention (page {old[i].data['PAGE_NMBR']}, frame {old[i].data['FRM_NUM']}, "
            f"row {old[i].data['ROW_ORDR']})" for i in sorted(changed - allowed)]


def oracle_model(task: dict) -> ScriptedModel:
    reply: dict[str, Any] = {"ops": task["oracle"]}
    if task.get("oracle_reason"):
        reply["unsupported"] = [task["oracle_reason"]]
    if task.get("oracle_needs"):
        reply["needs_input"] = [task["oracle_needs"]]
    return ScriptedModel([json.dumps(reply)], name="oracle")


def run_task(task: dict, model: Model, settings: AssistantSettings) -> Outcome:
    draft = sample_draft(task["sub_area"])
    for step in task.get("setup", []):
        entry = _entry(draft, step["cell"])
        draft.set_field(entry.id, step["column"], str(entry.data.get(step["column"]) or "") + step["append"])
    before = ops_mod.trial(draft, ())                    # a copy with no change, to compare with
    proposal = agent.propose(model, settings, draft, task["request"], "EVAL_DB")
    after = ops_mod.trial(draft, proposal.ops) if proposal.ok else ops_mod.trial(draft, ())
    reasons = [r for t in task["expect"] if (r := _check(before, after, t))]
    if not any("unchanged" in t for t in task["expect"]):
        reasons += _untouched(before, after, task.get("touches", []))
    return Outcome(task["id"], not reasons, reasons, len(proposal.calls), proposal.input_tokens, proposal.output_tokens,
                   proposal.seconds, "; ".join(proposal.unsupported + proposal.needs_input), proposal.problems)


def oracle_model_for(task: dict) -> ScriptedModel:
    return oracle_model(task)


def run(model_for, settings: AssistantSettings, tasks_path: Path = TASKS, only: set[str] | None = None) -> list[Outcome]:
    tasks = json.loads(tasks_path.read_text(encoding="utf-8"))["tasks"]
    return [run_task(t, model_for(t), settings) for t in tasks if not only or t["id"] in only]


def summary(outcomes: list[Outcome]) -> dict[str, Any]:
    seconds = sorted(o.seconds for o in outcomes)
    pct = lambda q: seconds[min(len(seconds) - 1, round(q * (len(seconds) - 1)))] if seconds else 0.0      # noqa: E731
    return {"tasks": len(outcomes), "passed": sum(o.passed for o in outcomes),
            "pass_rate": round(sum(o.passed for o in outcomes) / max(1, len(outcomes)), 3),
            "latency_p50_s": round(statistics.median(seconds), 2) if seconds else 0.0, "latency_p95_s": round(pct(0.95), 2),
            "input_tokens": sum(o.input_tokens for o in outcomes), "output_tokens": sum(o.output_tokens for o in outcomes),
            "model_calls": sum(o.calls for o in outcomes)}
