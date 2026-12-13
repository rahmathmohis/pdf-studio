"""Derive sql/ddl.sql from ALL_DDL.sql PART 2. Run: python tools/derive_ddl.py <ALL_DDL.sql> sql/ddl.sql"""
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().split("\n")
start = next(i for i, l in enumerate(lines) if l.startswith("-- PART 2  Snowflake source data tables (GET_DDL"))
end = next(i for i, l in enumerate(lines) if l.startswith("-- PART 3") and i > start)
body = "\n".join(lines[start + 1:end - 1])
policy = re.compile(r"\) WITH ROW ACCESS POLICY \S+ ON \([^)]*\)\n;")
n_policy = len(policy.findall(body))
body = policy.sub(");", body)
body = body.replace("D01_CRCA.", "{db_name}.")
assert "ROW ACCESS" not in body and "D01_" not in body
tables = re.findall(r"CREATE TABLE IF NOT EXISTS (\S+) \(", body)
header = f"""-- Source and metadata tables. Derived from ALL_DDL.sql PART 2 by tools/derive_ddl.py.
-- Changes from the original, and nothing else:
--   1. The database name D01_CRCA is replaced by the placeholder {{db_name}} (validated, filled from config).
--   2. The WITH ROW ACCESS POLICY clause is removed from all {n_policy} tables (the account lacks that policy).
--   3. CREATE DATABASE and CREATE SCHEMA statements are added (IF NOT EXISTS).
-- Column names, types, collations, defaults and NOT NULL are unchanged. No OR REPLACE and no DROP anywhere.

CREATE DATABASE IF NOT EXISTS {{db_name}};
CREATE SCHEMA IF NOT EXISTS {{db_name}}.CRCA_ANTM_DX;
CREATE SCHEMA IF NOT EXISTS {{db_name}}.CRCA_ANTM_STG;
"""
open(dst, "w", encoding="utf-8", newline="\n").write(header + body.strip() + "\n")
print(len(tables), "tables;", n_policy, "policy clauses removed")
