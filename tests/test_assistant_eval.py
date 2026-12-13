import json

from pdfreport.assistant import evaluate
from pdfreport.assistant.settings import load


def test_the_task_set_is_large_enough_and_covers_every_operation_and_a_refusal():
    tasks = json.loads(evaluate.TASKS.read_text(encoding="utf-8"))["tasks"]
    assert len(tasks) >= 20 and len({t["id"] for t in tasks}) == len(tasks)
    used = {op["op"] for t in tasks for op in t["oracle"]}
    assert used == {"add_row", "update_row", "move_row", "delete_row"}
    assert sum(1 for t in tasks if not t["oracle"]) >= 5            # refusals, ambiguity
    assert any(t.get("setup") for t in tasks)                        # a prompt-injection case


def test_oracle_answers_pass_every_task():
    """Checks the harness and the tasks: the expected operations must satisfy the expectations, and nothing else may change."""
    outcomes = evaluate.run(evaluate.oracle_model_for, load())
    assert [o.id for o in outcomes if not o.passed] == [], [(o.id, o.reasons, o.problems) for o in outcomes if not o.passed]


def test_a_wrong_answer_fails_the_scorer():
    from pdfreport.assistant.model import ScriptedModel
    settings = load()
    task = next(t for t in json.loads(evaluate.TASKS.read_text(encoding="utf-8"))["tasks"] if t["id"] == "spacer-height")
    wrong = {"ops": [{"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 5}, "columns": {"SPC_HGHT": 30}}]}
    out = evaluate.run_task(task, ScriptedModel([json.dumps(wrong)]), settings)
    assert not out.passed and any("expected 30" in r for r in out.reasons) and any("did not mention" in r for r in out.reasons)
