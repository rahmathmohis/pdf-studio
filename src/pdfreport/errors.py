"""Errors that say where a problem is."""


class ConfigError(Exception):
    """A setting is missing or invalid. The message never contains secret values."""


class QueryError(Exception):
    """A query was refused by the guard or failed in Snowflake."""


class RowError(Exception):
    """A metadata row or file is invalid. The message names the file, line and column."""
