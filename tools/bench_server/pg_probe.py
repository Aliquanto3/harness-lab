"""I0 (c): probe of a PostgreSQL (Scaleway Serverless SQL Database) with psycopg 3.

The URL comes from the environment (`HL_PG_URL`), never from an argument or a file. psycopg is
not a project dependency (that is I6): run it with a pinned version, see README.

    HL_PG_URL=postgresql://... uv run --with "psycopg[binary]==3.3.10" \
        python tools/bench_server/pg_probe.py

Reports the time of the first request (the wake-up of a database at rest) and whether a write
then a read of `jsonb`, `bytea` and `timestamptz` give back what was written.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import UTC, datetime
from typing import Any

URL_VARIABLE = "HL_PG_URL"
TABLE = "hl_i0_probe"


def probe(url: str) -> dict[str, Any]:
    import psycopg  # imported here: the module stays importable without the driver

    result: dict[str, Any] = {"psycopg": psycopg.__version__}
    t0 = time.monotonic()
    conn = psycopg.connect(url, connect_timeout=60)
    result["connect_s"] = round(time.monotonic() - t0, 3)
    with conn:
        t1 = time.monotonic()
        conn.execute("SELECT 1").fetchone()
        result["first_query_s"] = round(time.monotonic() - t1, 3)
        result["wake_total_s"] = round(time.monotonic() - t0, 3)
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS {TABLE} "
            "(id serial PRIMARY KEY, doc jsonb, blob bytea, at timestamptz)"
        )
        doc, blob, now = {"é": [1, 2, {"k": "v"}], "n": None}, bytes(range(256)), datetime.now(UTC)
        t2 = time.monotonic()
        row = conn.execute(
            f"INSERT INTO {TABLE} (doc, blob, at) VALUES (%s::jsonb, %s, %s) RETURNING id",
            (json.dumps(doc), blob, now),
        ).fetchone()
        result["write_s"] = round(time.monotonic() - t2, 3)
        t3 = time.monotonic()
        got = conn.execute(f"SELECT doc, blob, at FROM {TABLE} WHERE id = %s", (row[0],)).fetchone()
        result["read_s"] = round(time.monotonic() - t3, 3)
        result["jsonb_ok"] = got[0] == doc
        result["bytea_ok"] = bytes(got[1]) == blob
        result["timestamptz_ok"] = abs((got[2] - now).total_seconds()) < 0.001
        conn.execute(f"DROP TABLE {TABLE}")
    return result


def main() -> int:
    url = os.environ.get(URL_VARIABLE, "").strip()
    if not url:
        print(f"{URL_VARIABLE} is not set: nothing to probe.", file=sys.stderr)
        return 2
    try:
        report = probe(url)
    except ImportError:
        print(
            'psycopg 3 is missing: run with `uv run --with "psycopg[binary]==..."`.',
            file=sys.stderr,
        )
        return 3
    except Exception as exc:  # noqa: BLE001 - one readable line, never the URL
        print(f"probe failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0 if all(report.get(k) for k in ("jsonb_ok", "bytea_ok", "timestamptz_ok")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
