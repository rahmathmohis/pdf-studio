"""One place that opens a Snowflake connection."""
from __future__ import annotations

import snowflake.connector

from pdfreport.config import SnowflakeSettings
from pdfreport.errors import ConfigError


def connect(s: SnowflakeSettings, paramstyle: str | None = None):
    """Open a connection. Warehouse and database are optional so discovery works before they are chosen."""
    if s.missing():
        raise ConfigError("Missing settings: " + ", ".join(s.missing()))
    args = {"account": s.account, "user": s.user, "role": s.role, "login_timeout": 30, "network_timeout": 90,
            "enable_server_session_keep_alive_auto_detection": False}
    if s.authenticator == "PROGRAMMATIC_ACCESS_TOKEN":
        args.update(authenticator="PROGRAMMATIC_ACCESS_TOKEN", token=s.secret)
    else:
        args.update(password=s.secret)
    if paramstyle:
        args["paramstyle"] = paramstyle
    if s.warehouse:
        args["warehouse"] = s.warehouse
    if s.database:
        args["database"] = s.database
    return snowflake.connector.connect(**args)
