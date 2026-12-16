"""Profile loading: the interim TOML loads typed; bad profiles fail fast; the
cleanup chain compiles once and applies in order; nothing is ever eval'd."""
import re

import pytest

from pdfreport.validate.profile import CleanupChain, ProfileError, load


def test_interim_profile_loads_with_seven_areas():
    profile = load("interim")
    assert profile.name == "interim"
    assert profile.file_subject_area_nm == "QTRLY_INTRM_PERFRM_PAGE"
    assert [a.name for a in profile.areas] == [
        "FIRST_LOGO_PAGE", "OVERALL_INTERIM_PERFORMANCE_SUMMARY", "PROVIDER_ORG_SUMMARY_PAGE",
        "INTRM_EPSD_SMMRY_PAGE", "QUALITY_METRICS_SECTION", "EPSD_COST_DTLS", "INTRM_LIST_OF_EPSD_PAGE"]
    text_area = profile.areas[0]
    assert text_area.level == "provider" and text_area.indicator == "text"
    assert text_area.components[0].kind == "text"
    assert "box_text" in text_area.components[0].component_types


def test_execution_sql_is_guarded_select_with_bound_placeholders():
    profile = load("interim")
    sql = profile.execution.sql()
    assert sql.strip().startswith("SELECT")
    assert "{temp_prov_tin}" in sql or "?" in re.sub(r"'[^']*'", "'?'", sql)  # literal placeholders bind
    from pdfreport.data.guard import check_read_only
    check_read_only(sql)          # the guard must accept the assembled query


def test_contract_header_regex_substitutes_contract_values():
    profile = load("interim")
    pattern = profile.contract_header_pattern({"cntrct_seq_nbr": "1", "cntrct_nm": "Sample Contract"})
    assert pattern.match("[1. Sample Contract] Overall")
    assert not pattern.match("[2. Other Contract]")


def test_cleanup_chain_applies_in_order(tmp_path):
    chain = CleanupChain.compile([
        {"pattern": "&nbsp;", "replace": " "},
        {"pattern": "\\s{2,}", "replace": " "},
        {"pattern": "<.*?>", "replace": ""},
        {"pattern": "67", "replace": "68"},
    ], "test")
    assert chain.apply("a&nbsp;&nbsp;b <b>67</b>") == "a b 68"


def test_bad_cleanup_regex_fails_fast(tmp_path):
    write_profile(tmp_path, "bad_cleanup", cleanup=[{"pattern": "(", "replace": ""}])
    with pytest.raises(ProfileError, match="bad cleanup pattern"):
        load("bad_cleanup", root=tmp_path)


def test_missing_area_fails_fast(tmp_path):
    write_profile(tmp_path, "no_area", areas=False)
    with pytest.raises(ProfileError, match="at least one \\[\\[area\\]\\]"):
        load("no_area", root=tmp_path)


def test_unknown_section_fails_fast(tmp_path):
    write_profile(tmp_path, "typo", extra_section="[wensite]\nx = 1\n")
    with pytest.raises(ProfileError, match="unknown section"):
        load("typo", root=tmp_path)


def test_unknown_component_kind_fails_fast(tmp_path):
    write_profile(tmp_path, "bad_kind", kind="bargraph")
    with pytest.raises(ProfileError, match="not implemented"):
        load("bad_kind", root=tmp_path)


def test_missing_profile_name_fails_fast(tmp_path):
    # The file is other.toml but declares [profile] name = "mismatch" — the
    # loader must refuse it for not matching the requested profile name.
    text = "[profile]\nname = 'mismatch'\n[execution]\nselect = 'A'\nfrom = 'T'\n[audit]\nsql = 'SELECT 1'\n[[area]]\nname = 'A'\nlevel = 'provider'\n"
    (tmp_path / "other.toml").write_text(text, encoding="utf-8")
    with pytest.raises(ProfileError, match="does not match the file name"):
        load("other", root=tmp_path)


def test_profile_does_not_eval_anywhere(tmp_path):
    """The loader must never execute code: a variables value that looks like code is
    treated as a literal value and only used for regex substitution."""
    text = """
[profile]
name = "safe"
[execution]
select = "A"
from = "{db_name}.T"
contract_header_regex = "^{boom}"
[variables]
boom = "__import__('os').system('echo pwned')"
[audit]
sql = "SELECT 1"
[[area]]
name = "A"
level = "provider"
"""
    (tmp_path / "safe.toml").write_text(text, encoding="utf-8")
    profile = load("safe", root=tmp_path)
    assert profile.variables["boom"].startswith("__import__")
    pattern = profile.contract_header_pattern({"boom": profile.variables["boom"]})
    assert "__import__" in pattern.pattern      # escaped literal, never executed
    assert not pattern.match("__import__('os')")
    # The compiled pattern is the re.escape'd literal, so it matches the RAW
    # payload text but never executes it.
    assert pattern.match("__import__('os').system('echo pwned')")


def test_contract_header_regex_references_unknown_variable_fails(tmp_path):
    write_profile(tmp_path, "badvar", contract_regex="^{nope}")
    with pytest.raises(ProfileError, match="unknown"):
        load("badvar", root=tmp_path)


def write_profile(root, name, *, cleanup=None, areas=True, extra_section="", kind="text",
                  contract_regex=None):
    cleanup_toml = ""
    if cleanup is not None:
        # TOML inline tables use = not : (a dict repr is JSON, not TOML).
        entries = ", ".join(
            "{{ pattern = \"{p}\", replace = \"{r}\" }}".format(
                p=str(e.get("pattern", "")).replace('"', '\\"'),
                r=str(e.get("replace", "")).replace('"', '\\"'))
            for e in cleanup)
        cleanup_toml = f"cleanup = [{entries}]\n"
    areas_toml = f"""
[[area]]
name = "A"
level = "provider"
[[area.component]]
kind = "{kind}"
{cleanup_toml}
""" if areas else ""
    regex_toml = f'contract_header_regex = "{contract_regex}"\n' if contract_regex else ""
    text = f"""[profile]
name = "{name}"
[execution]
select = "A"
from = "{{db_name}}.T"
{regex_toml}
[audit]
sql = "SELECT 1"
{extra_section}{areas_toml}"""
    (root / f"{name}.toml").write_text(text, encoding="utf-8")


def test_ignore_bands_load_and_validate(tmp_path):
    ok = "\n[[area]]\nname = \"B\"\nlevel = \"provider\"\nignore_bands = [[60, 100]]\n"
    (tmp_path / "bands.toml").write_text("[profile]\nname = \"bands\"\n[execution]\nselect = \"A\"\nfrom = \"T\"\n[audit]\nsql = \"SELECT 1\"\n" + ok, encoding="utf-8")
    assert load("bands", root=tmp_path).areas[0].ignore_bands == ((60.0, 100.0),)
    bad = ok.replace("[[60, 100]]", "[[100, 60]]")
    (tmp_path / "bad.toml").write_text("[profile]\nname = \"bad\"\n[execution]\nselect = \"A\"\nfrom = \"T\"\n[audit]\nsql = \"SELECT 1\"\n" + bad, encoding="utf-8")
    with pytest.raises(ProfileError, match="y_max above y_min"):
        load("bad", root=tmp_path)
    assert all(a.ignore_bands for a in load("interim").areas if a.name in ("OVERALL_INTERIM_PERFORMANCE_SUMMARY", "PROVIDER_ORG_SUMMARY_PAGE"))
