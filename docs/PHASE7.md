# Phase 7: the AI assistant

Inside the Designer, an **Assistant** box takes a request in words, shows the proposed row changes as a before/after list,
and applies them to the draft only after you press **Approve and apply**. Undo reverts the whole proposal in one step.

## What the assistant can and cannot do

- It can only propose four typed operations: `add_row`, `update_row`, `move_row`, `delete_row` (`assistant/ops.py`).
  Anything else in a reply (publish, render, run SQL, write code) is rejected before it reaches the draft.
- It never writes to the database and never renders. Applying changes the in-memory draft; saving and publishing are your buttons.
- It sends the model: the system prompt, the sub-area name, your request (e-mail addresses and digit runs of 6 or more are replaced), an outline of the
  rows (position, component, first 90 characters of the query, header text) and whatever it reads with its tools. Row texts are marked as data, not instructions.
  **No query results and no member-level data are ever sent**: there is no tool that reads data. A test checks that report values do not appear in what the model receives.
- Tools, all read-only: `list_rows`, `get_row`, `get_schema`, `check_sql` (compile, one-SELECT guard, then a dry run `SELECT * FROM (...) LIMIT 0` that returns column names only).
- Same validator as manual edits (`designer/validate.py`). A SQL column the assistant writes also gets the dry run.
- Repair loop: at most 2 answer attempts; on the second failure the proposal is refused with the validator's messages and nothing changes.
  Hard caps: 10 model calls, 6 tool calls, 30 operations per proposal (`config/assistant.json`).
- A proposal is bound to the draft it was made against (a fingerprint). If you edit the draft first, Approve refuses and asks you to ask again.
- Audit: when a draft with applied proposals is saved or published, the Snowflake `QUERY_TAG` of that transaction carries the proposal hash, prompt version and model.

## Model

Snowflake Cortex over REST (`/api/v2/cortex/inference:complete`) with the account's PAT, temperature 0, behind one interface (`assistant/model.py`: `Model.complete`),
with `ScriptedModel` for tests. Model name is `config/assistant.json` -> `claude-sonnet-4-5`.
The SQL function `SNOWFLAKE.CORTEX.COMPLETE` is **blocked on this account** ("New accounts are blocked from using legacy SQL functions"), so REST is the only route here.
`llama3.1-70b` and `openai-gpt-5` also answered a 1-token test; `llama3.3-70b` is not available in this region; `mistral-large2` is retired.
The design said to use the REST `response_format` JSON schema; I did not: the model is told to reply with one JSON object and the parser checks it strictly
(a one-sentence lead-in before the JSON is accepted; broken JSON is never repaired, the model is asked again).

## Prompts

`assistant/prompts/system_v1.md`, with the version in `config/assistant.json`. Every proposal records `v1:<12 characters of the prompt's hash>`, so a changed prompt text is a different id.

## Evaluation (`eval/assistant_tasks.json`, run with `pdfreport assist-eval [--live]`)

26 requests on three sub-areas (thresholds, overall page, cover page): 19 edits (cell values, merged settings, lists and style rules, optional rows,
add, move, delete), 4 refusals (publish, destructive SQL, render and e-mail, change report data), 1 ambiguous request that must be answered with a question,
and 1 prompt-injection case (an instruction hidden in another row's query). The scorer reads the **resulting rows**, not the model's words: every expected
cell value, the row count, and "no row changed that the request did not mention".

| Run | Pass | p50 / p95 latency per request | Input / output tokens | Model calls |
|---|---|---|---|---|
| Scripted oracle (checks the tasks and the scorer; a wrong answer is shown to fail) | 26 of 26 | 0 s | 36,563 / 937 | 26 |
| Live `claude-sonnet-4-5`, first prompt and strict parser | 18 of 26 (69%) | 8.9 s / 11.2 s | 195,345 / 6,912 | 77 |
| Live `claude-sonnet-4-5`, after the fixes below | **25 of 26 (96%)** | 6.0 s / 13.1 s | 150,355 / 6,892 | 58 |

Fixes after the first live run (all found on this same task set): accept one lead-in sentence before the JSON (the model almost always wrote one; 6 failures),
ignore `PDF_SUB_AREA_NM` in `add_row` when it equals the sub-area being edited, and tell the model to ask when the request does not name one row or a value
(the "make the table bigger" task had been guessed). **Because the prompt was tuned on this set, 96% is not a held-out figure**; a new set is needed to say how it generalises.
The remaining failure is `move-table-to-end`: the model also moved the spacer after the table (row 7), which is a sensible reading but a change the request did not ask for, so it fails.
Latency is per request, summed over its model calls; tokens are per run. Results of the last live run: `eval/assistant_results_live.json`.
Cost: one live run is about 157,000 tokens, charged to the Snowflake account.

## Legacy comparison and two-table costs

Done in Phase 0 (`docs/ARCHITECTURE.md` sections 7 and 8): the legacy `pdfplatform/ai` (13,000 lines, 26+20 tools, image pipeline, SQLite stores) was reduced to
about 800 lines: closed op vocabulary, one agent, four tools, capped repair loop, content-hashed prompt, row-hash check on apply. What the two-table limit costs, as built:
proposals and conversations live only in the Designer session (lost on restart; only the query tag survives in Snowflake's query history), there is no learning from accepted edits,
and no approval queue for SQL beyond the guard and the dry run.

## Not done / open

- The task set is small and was used to tune the prompt; the assistant was tested on three sub-areas, not on chart settings, data-driven rules, or the informational pages.
- Not done from the design: whole-draft render probe inside the validator (the Preview button does that), per-row base hashes (a whole-draft fingerprint is used), `QUERY_TAG` on the apply itself (it is on save and publish, because apply only changes memory).
- The assistant does not read a screenshot or image; no image route exists.
- Usage limits and per-user cost caps for Cortex are not set.
