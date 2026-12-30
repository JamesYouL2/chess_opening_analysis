"""DuckDB helpers."""

from typing import Any

import duckdb
import polars as pl


def connect(memory_limit: str = "3GB") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(config={"memory_limit": memory_limit, "preserve_insertion_order": False})
    con.execute("SET TimeZone = 'UTC'")
    return con


def fetch_row(con: duckdb.DuckDBPyConnection, sql: str, params: dict[str, Any]) -> dict[str, Any]:
    """Run a query that returns exactly one row, as a dict."""
    result = con.execute(sql, params)
    names = [column[0] for column in result.description or []]
    return dict(zip(names, result.fetchone() or (), strict=True))


def fetch_frame(con: duckdb.DuckDBPyConnection, sql: str, params: dict[str, Any]) -> pl.DataFrame:
    """Run a query with a small result. DuckDB's own conversion would need pyarrow."""
    result = con.execute(sql, params)
    names = [column[0] for column in result.description or []]
    return pl.DataFrame(result.fetchall(), schema=names, orient="row", infer_schema_length=None)
