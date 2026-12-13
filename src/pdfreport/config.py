"""Settings from a git-ignored .env file. Secrets are never printed."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

from pdfreport.errors import ConfigError

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]{0,254}$")
ACCOUNT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,100}$")
AUTHENTICATORS = {"PROGRAMMATIC_ACCESS_TOKEN", "SNOWFLAKE"}


@dataclass(frozen=True)
class SnowflakeSettings:
    account: str
    user: str
    role: str
    authenticator: str
    secret: str
    warehouse: str
    database: str
    edl_clnt_id: int = 1
    edl_tnnt_id: int = 1

    def __repr__(self) -> str:
        return (f"SnowflakeSettings(account={self.account!r}, user={self.user!r}, role={self.role!r}, "
                f"authenticator={self.authenticator!r}, secret=<{'set' if self.secret else 'missing'}>, "
                f"warehouse={self.warehouse!r}, database={self.database!r})")

    def missing(self) -> list[str]:
        """Names of the settings still empty (names only, never values)."""
        names = {"SNOWFLAKE_ACCOUNT": self.account, "SNOWFLAKE_USER": self.user,
                 "SNOWFLAKE_ROLE": self.role, "SNOWFLAKE_PAT": self.secret}
        return [k for k, v in names.items() if not v]


def _int(name: str, value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number") from None


def _ident(name: str, value: str) -> str:
    if value and not IDENT.match(value):
        raise ConfigError(f"{name} is not a valid Snowflake identifier")
    return value


def load_snowflake(path: str | Path = ".env") -> SnowflakeSettings:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"{path} not found. Copy .env.example to .env and fill it in.")
    env = {k: (v or "").strip() for k, v in dotenv_values(path).items()}
    account = env.get("SNOWFLAKE_ACCOUNT", "")
    if account and not ACCOUNT.match(account):
        raise ConfigError("SNOWFLAKE_ACCOUNT looks wrong; use the account identifier, for example ORG-ACCOUNT")
    auth = env.get("SNOWFLAKE_AUTHENTICATOR", "PROGRAMMATIC_ACCESS_TOKEN").upper()
    if auth not in AUTHENTICATORS:
        raise ConfigError(f"SNOWFLAKE_AUTHENTICATOR must be one of {sorted(AUTHENTICATORS)}")
    secret = env.get("SNOWFLAKE_PAT", "") if auth == "PROGRAMMATIC_ACCESS_TOKEN" else env.get("SNOWFLAKE_PASSWORD", "")
    return SnowflakeSettings(
        account=account,
        user=env.get("SNOWFLAKE_USER", ""),
        role=_ident("SNOWFLAKE_ROLE", env.get("SNOWFLAKE_ROLE", "")),
        authenticator=auth,
        secret=secret,
        warehouse=_ident("SNOWFLAKE_WAREHOUSE", env.get("SNOWFLAKE_WAREHOUSE", "")),
        database=_ident("SNOWFLAKE_DATABASE", env.get("SNOWFLAKE_DATABASE", "")),
        edl_clnt_id=_int("EDL_CLNT_ID", env.get("EDL_CLNT_ID", "1")),
        edl_tnnt_id=_int("EDL_TNNT_ID", env.get("EDL_TNNT_ID", "1")),
    )
