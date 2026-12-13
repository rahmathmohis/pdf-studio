"""One agent: a few read-only tools, then a typed proposal, checked by the shared validator, with a capped repair loop."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from pdfreport.assistant import ops as ops_mod, tools
from pdfreport.assistant.diff import diff
from pdfreport.assistant.model import Completion, Model
from pdfreport.assistant.settings import AssistantSettings
from pdfreport.designer import validate
from pdfreport.designer.draft import Draft
from pdfreport.errors import ConfigError, QueryError, RowError

PROMPTS = Path(__file__).parent / "prompts"
SQL_COLUMNS = ("QRY_TXT", "QRY_TXT_SCNDRY", "GRPH_QRY")


def system_prompt(version: str) -> str:
    path = PROMPTS / f"system_{version}.md"
    if not path.is_file():
        raise ConfigError(f"prompt version '{version}' does not exist ({path.name})")
    return path.read_text(encoding="utf-8")


def prompt_hash(version: str) -> str:
    """Identifies the exact prompt text used; stored with every proposal."""
    return hashlib.sha256(system_prompt(version).encode()).hexdigest()[:12]


@dataclass
class Proposal:
    request: str
    sub_area: str
    ops: tuple[ops_mod.Op, ...] = ()
    unsupported: tuple[str, ...] = ()
    needs_input: tuple[str, ...] = ()
    changes: list[dict] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)       # why the proposal was refused, if it was
    base: str = ""                                          # fingerprint of the draft the proposal was made against
    model: str = ""
    prompt: str = ""
    calls: list[dict] = field(default_factory=list)         # one entry per model call: kind, tokens, seconds

    @property
    def ok(self) -> bool:
        return bool(self.ops) and not self.problems

    @property
    def input_tokens(self) -> int:
        return sum(c["input_tokens"] for c in self.calls)

    @property
    def output_tokens(self) -> int:
        return sum(c["output_tokens"] for c in self.calls)

    @property
    def seconds(self) -> float:
        return sum(c["seconds"] for c in self.calls)


def _context(draft: Draft, request: str) -> str:
    lines = "\n".join(tools.outline(draft))
    return (f"Sub-area: {draft.sub_area}\nRequest: {tools.redact(request)}\n\n"
            f"Rows (page, frame, order, component, first words of the query):\n<row_data>\n{lines}\n</row_data>")


def _problems(draft: Draft, db: str, ops: tuple[ops_mod.Op, ...], dry_run) -> tuple[Draft | None, list[str]]:
    """Apply the operations to a copy and run the validator, plus a dry run of every SQL the operations wrote."""
    try:
        after = ops_mod.trial(draft, ops)
    except (RowError, KeyError, ValueError, TypeError) as exc:
        return None, [str(exc)]
    before = {p for p in validate.validate(draft, db)}
    found = [f"{p.column}: {p.message}" for p in validate.validate(after, db) if p not in before]
    for op in ops:
        for column, value in (op.columns or {}).items():
            if column in SQL_COLUMNS and isinstance(value, str) and value.strip():
                result = tools.check_sql(value, db, dry_run)
                if not result["ok"]:
                    found.append(f"{column}: {result['error']}")
    return after, found[:20]


def propose(model: Model, settings: AssistantSettings, draft: Draft, request: str, db: str, dry_run=None) -> Proposal:
    """Ask the model for a proposal. Never changes `draft`. A refused proposal has `problems` and no usable ops."""
    p = Proposal(request, draft.sub_area, base=ops_mod.fingerprint(draft), model=model.name,
                 prompt=f"{settings.prompt_version}:{prompt_hash(settings.prompt_version)}")
    messages = [{"role": "system", "content": system_prompt(settings.prompt_version)},
                {"role": "user", "content": _context(draft, request)}]
    tool_calls = answers = 0
    while len(p.calls) < settings.max_model_calls:
        done: Completion = model.complete(messages, settings.max_tokens)
        messages.append({"role": "assistant", "content": done.text})
        step = {"input_tokens": done.input_tokens, "output_tokens": done.output_tokens, "seconds": round(done.seconds, 3)}
        error, is_tool, counted = None, False, False
        try:
            reply = ops_mod.parse_reply(done.text)
            is_tool = isinstance(reply, dict) and "tool" in reply
            if is_tool:
                tool_calls += 1
                if set(reply) - {"tool", "args"}:
                    raise RowError("a tool call has only 'tool' and 'args'")
                if tool_calls > settings.max_tool_calls:
                    raise RowError(f"too many tool calls (limit {settings.max_tool_calls}); give the final answer now")
                result = tools.run_tool(str(reply["tool"]), reply.get("args", {}), draft, db, dry_run)
                p.calls.append({"kind": "tool", **step})
                messages.append({"role": "user", "content": f"<row_data>{result}</row_data>\nContinue: another tool call or the final answer."})
                continue
            answers += 1
            counted = True
            envelope = ops_mod.parse_envelope(reply, settings.max_ops)
            p.unsupported, p.needs_input = envelope.unsupported, envelope.needs_input
            if not envelope.ops:
                p.calls.append({"kind": "answer", **step})
                return p
            after, problems = _problems(draft, db, envelope.ops, dry_run)
            if not problems:
                p.ops, p.changes, p.problems = envelope.ops, diff(draft, after), []
                p.calls.append({"kind": "answer", **step})
                return p
            error = "\n".join(problems)
        except (RowError, QueryError, KeyError, TypeError) as exc:
            error = f"missing field {exc}" if isinstance(exc, KeyError) else str(exc)
            if not is_tool and not counted:
                answers += 1                                         # a reply that is not even JSON is an answer attempt
        p.calls.append({"kind": "tool" if is_tool else "answer", **step})
        p.problems = error.splitlines()[:20]
        if not is_tool and answers >= settings.max_answer_attempts:
            return p
        messages.append({"role": "user", "content": (
            "Your reply was rejected. Nothing was changed. Fix these problems and reply again"
            + (" (a tool call or the full final answer)" if is_tool else " with the full final answer")
            + ":\n<row_data>\n" + error + "\n</row_data>")})
    p.problems = p.problems or ["stopped: the model call limit was reached"]
    return p


def apply(draft: Draft, proposal: Proposal) -> None:
    """Apply an approved proposal to the real draft as one undo step. Refuses if the draft changed since it was made."""
    if not proposal.ok:
        raise RowError("this proposal was refused by the validator and cannot be applied")
    if ops_mod.fingerprint(draft) != proposal.base:
        raise RowError("the draft changed after this proposal was made; ask again so it is checked against the current rows")
    ops_mod.apply_ops(draft, proposal.ops)
