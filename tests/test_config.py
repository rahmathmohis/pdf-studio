import pytest

from pdfreport.config import load_snowflake
from pdfreport.errors import ConfigError


def write(tmp_path, text):
    p = tmp_path / ".env"
    p.write_text(text, encoding="utf-8")
    return p


def test_missing_pat_is_reported_by_name_only(tmp_path):
    s = load_snowflake(write(tmp_path, "SNOWFLAKE_ACCOUNT=ORG-ACCT\nSNOWFLAKE_USER=U\nSNOWFLAKE_ROLE=R\nSNOWFLAKE_PAT=\n"))
    assert s.missing() == ["SNOWFLAKE_PAT"]


def test_secret_never_appears_in_repr(tmp_path):
    s = load_snowflake(write(tmp_path, "SNOWFLAKE_ACCOUNT=ORG-ACCT\nSNOWFLAKE_USER=U\nSNOWFLAKE_ROLE=R\nSNOWFLAKE_PAT=tok-123456\n"))
    assert "tok-123456" not in repr(s) and "tok-123456" not in str(s)
    assert s.missing() == []


def test_bad_identifier_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_snowflake(write(tmp_path, "SNOWFLAKE_ACCOUNT=ORG-ACCT\nSNOWFLAKE_DATABASE=a;drop table x\n"))


def test_unknown_authenticator_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_snowflake(write(tmp_path, "SNOWFLAKE_ACCOUNT=ORG-ACCT\nSNOWFLAKE_AUTHENTICATOR=EXTERNALBROWSER\n"))


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError):
        load_snowflake(tmp_path / "nope.env")
