"""Small helpers for running the queries in sql/queries.sql."""

import re
from pathlib import Path

import pandas as pd

QUERIES_FILE = Path(__file__).resolve().parents[1] / "sql" / "queries.sql"


def load_queries(path=QUERIES_FILE):
    """Return {id: statement} for every '-- [id]' block in the SQL file."""
    queries = {}
    for statement in Path(path).read_text().split(";"):
        match = re.search(r"-- \[(\w+)\]", statement)
        if match:
            queries[match.group(1)] = statement.strip() + ";"
    return queries


def business_question(statement):
    """The comment lines after the '-- [id]' marker state the business question."""
    lines = [line[2:].strip() for line in statement.splitlines() if line.startswith("--")]
    return " ".join(lines).split("] ", 1)[-1]


def run_all(connection, path=QUERIES_FILE):
    """Create the views, then run every query through pd.read_sql. Returns {id: DataFrame}."""
    queries = load_queries(path)
    connection.executescript(queries["setup"])
    return {qid: pd.read_sql(sql, connection) for qid, sql in queries.items() if qid != "setup"}
