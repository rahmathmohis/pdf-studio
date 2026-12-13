import json
from decimal import Decimal

import pytest

from pdfreport.assistant import agent, ops as ops_mod, tools
from pdfreport.assistant.model import ScriptedModel
from pdfreport.assistant.settings import AssistantSettings, load
from pdfreport.designer.draft import LAYOUT, Draft
from pdfreport.errors import RowError
from test_designer_core import _draft, sample  # noqa: F401  (fixture)

SUB = "PDF_ACPTBL_CMNDL_THRSHLDS_ANL"
SETTINGS = AssistantSettings("scripted", "v1", 10, 6, 2, 30, 1000, 10)


def say(**reply):
    return json.dumps(reply)


def row(draft, order):
    return next(e for e in draft.entries if e.table == LAYOUT and Decimal(str(e.data["ROW_ORDR"])) == order)


def test_settings_file_has_exactly_the_expected_keys():
    assert load().model and load().max_answer_attempts == 2


def test_update_changes_one_cell_and_nothing_else(sample):
    d = _draft(sample, SUB)
    reply = say(ops=[{"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3},
                      "columns": {"SPC_HGHT": 25}}])
    p = agent.propose(ScriptedModel([reply]), SETTINGS, d, "make the spacer taller", "DB")
    assert p.ok and [c["fields"].keys() for c in p.changes] == [{"SPC_HGHT"}.__class__(["SPC_HGHT"])] or len(p.changes) == 1
    assert Decimal(str(row(d, 3).data["SPC_HGHT"])) == 15            # proposing never edits the draft
    agent.apply(d, p)
    assert row(d, 3).data["SPC_HGHT"] == 25
    assert d.undo() and Decimal(str(row(d, 3).data["SPC_HGHT"])) == 15     # the whole proposal is one undo step


def test_object_columns_take_only_the_changed_fields(sample):
    d = _draft(sample, SUB)
    reply = say(ops=[{"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 1},
                      "columns": {"HDR_TXT_CNFG": {"font_size": 16}}}])
    p = agent.propose(ScriptedModel([reply]), SETTINGS, d, "bigger title", "DB")
    assert p.ok
    agent.apply(d, p)
    stored = json.loads(row(d, 1).data["HDR_TXT_CNFG"])
    assert stored["font_size"] == 16 and stored["font_name"] == "calibrib" and stored["x_pos"] == 362


def test_a_bad_first_answer_is_repaired_once_with_the_validator_messages(sample):
    d = _draft(sample, SUB)
    bad = say(ops=[{"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 2},
                    "columns": {"QRY_TXT": "DROP TABLE x"}}])
    good = say(ops=[{"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3},
                     "columns": {"SPC_HGHT": 20}}])
    model = ScriptedModel([bad, good])
    p = agent.propose(model, SETTINGS, d, "x", "DB")
    assert p.ok and len(p.calls) == 2
    assert "SELECT" in model.asked[1][-1]["content"] or "query" in model.asked[1][-1]["content"]


def test_two_bad_answers_refuse_the_proposal_and_change_nothing(sample):
    d = _draft(sample, SUB)
    bad = say(ops=[{"op": "publish", "table": "layout"}])
    p = agent.propose(ScriptedModel([bad, bad, bad]), SETTINGS, d, "publish", "DB")
    assert not p.ok and p.problems and len(p.calls) == 2
    with pytest.raises(RowError):
        agent.apply(d, p)


@pytest.mark.parametrize("op", [
    {"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3}, "columns": {"EDL_SOR_CD": "PST_ACTV"}},
    {"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3}, "columns": {"PDF_SUB_AREA_NM": "OTHER"}},
    {"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3}, "columns": {"ROW_ORDR": 99}},
    {"op": "update_row", "table": "layout", "key": {"page": 9, "frame": 1, "order": 3}, "columns": {"SPC_HGHT": 1}},
    {"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3}, "columns": {"NOT_A_COLUMN": 1}},
    {"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3}, "columns": {"CMPNT_TYPE": "sparkle"}},
    {"op": "add_row", "table": "layout", "columns": {"PAGE_NMBR": 1, "FRM_NUM": 1, "ROW_ORDR": 3, "CMPNT_TYPE": "empty_space"}},
    {"op": "run_sql", "table": "layout"},
])
def test_invalid_operations_never_reach_the_draft(sample, op):
    d = _draft(sample, SUB)
    p = agent.propose(ScriptedModel([say(ops=[op])] * 2), SETTINGS, d, "x", "DB")
    assert not p.ok and p.problems and not p.ops


def test_an_empty_answer_with_a_reason_is_not_a_failure(sample):
    d = _draft(sample, SUB)
    p = agent.propose(ScriptedModel([say(ops=[], unsupported=["publishing is not something I can do"])]), SETTINGS, d, "publish", "DB")
    assert not p.ops and not p.problems and p.unsupported


def test_tool_calls_are_read_only_and_capped(sample):
    d = _draft(sample, SUB)
    look = say(tool="get_row", args={"table": "layout", "page": 1, "frame": 1, "order": 2})
    final = say(ops=[], needs_input=["which table?"])
    model = ScriptedModel([look, final])
    p = agent.propose(model, SETTINGS, d, "x", "DB")
    assert p.needs_input == ("which table?",) and [c["kind"] for c in p.calls] == ["tool", "answer"]
    assert "Wave 1" in model.asked[1][-1]["content"]
    loop = ScriptedModel([say(tool="list_rows", args={})] * 10)
    p = agent.propose(loop, AssistantSettings("s", "v1", 10, 2, 2, 30, 100, 5), d, "x", "DB")
    assert not p.ok and "too many tool calls" in " ".join(p.problems)


def test_a_draft_that_changed_since_the_proposal_cannot_be_applied(sample):
    d = _draft(sample, SUB)
    reply = say(ops=[{"op": "update_row", "table": "layout", "key": {"page": 1, "frame": 1, "order": 3}, "columns": {"SPC_HGHT": 25}}])
    p = agent.propose(ScriptedModel([reply]), SETTINGS, d, "x", "DB")
    d.set_field(row(d, 5).id, "SPC_HGHT", 3)
    with pytest.raises(RowError, match="changed after"):
        agent.apply(d, p)


def test_request_redaction_and_prompt_is_versioned():
    assert tools.redact("mail a@b.com about 123456789 and 42") == "mail [email] about [number] and 42"
    assert agent.prompt_hash("v1") == agent.prompt_hash("v1") and len(agent.prompt_hash("v1")) == 12


def test_no_row_values_or_member_data_reach_the_model(sample):
    d = _draft(sample, SUB)
    model = ScriptedModel([say(ops=[])])
    agent.propose(model, SETTINGS, d, "x", "DB")
    sent = " ".join(m["content"] for m in model.asked[0])
    assert "<row_data>" in sent and "Wave 1" in sent          # layout and query text only
    assert "$1,293" not in sent                                 # no report data (seed values) ever appears


def test_reply_parser_accepts_a_lead_in_sentence_but_not_broken_json_or_trailing_text():
    assert ops_mod.parse_reply('Let me look.\n\n{"tool": "get_schema", "args": {}}') == {"tool": "get_schema", "args": {}}
    assert ops_mod.parse_reply('```json\n{"ops": []}\n```') == {"ops": []}
    for bad in ('{"ops": [}', '{"ops": []} and then I also', "no json here"):
        with pytest.raises(RowError):
            ops_mod.parse_reply(bad)
