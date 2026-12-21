"""Reproducible fictional grant ledger. No input files or external data."""
import random
import sqlite3
from contextlib import contextmanager

PROGRAMS = ("Atlas", "Beacon", "Cedar")
REGIONS = ("North", "South", "East", "West")
MONTHS = tuple(f"2025-{m:02d}" for m in range(1, 13))

DDL = """
CREATE TABLE enrollment (
    period TEXT NOT NULL, program TEXT NOT NULL, region TEXT NOT NULL,
    household INTEGER NOT NULL, person INTEGER NOT NULL, credits INTEGER NOT NULL,
    PRIMARY KEY (period, program, person)
)
"""
# Each grant is repeated for all enrolled members. Ambiguous grants fail closed.
GRANTS = """
SELECT period, program, household, MIN(region) AS region,
       CASE WHEN MIN(credits) = MAX(credits) AND MIN(region) = MAX(region)
            THEN MIN(credits) END AS credits
FROM enrollment GROUP BY period, program, household
"""


def records():
    rng = random.Random(73)
    for home in range(1, 1601):
        program = rng.choices(PROGRAMS, weights=(5, 3, 2))[0]
        region = rng.choice(REGIONS)
        members = rng.randint(1, 5)
        base = rng.choice((60, 90, 120, 150))
        for i, month in enumerate(MONTHS):
            if rng.random() > 0.52 + 0.028 * i + (0.09 if i in (3, 7) else 0):
                continue
            for member in range(members):
                yield month, program, region, home, home * 10 + member, base + 5 * (i // 3)


@contextmanager
def database(dsn=""):
    if dsn:
        import psycopg2
        conn = psycopg2.connect(dsn, connect_timeout=5, options="-c statement_timeout=10000")
        conn.set_session(readonly=True)
    else:
        conn = sqlite3.connect(":memory:")
    try:
        cur = conn.cursor()
        if not dsn:
            cur.execute(DDL)
            cur.executemany("INSERT INTO enrollment VALUES (?,?,?,?,?,?)", records())
            cur.execute("CREATE INDEX by_program ON enrollment(program, period)")
            cur.execute("CREATE VIEW grants AS " + GRANTS)
            conn.commit()
            cur.execute("PRAGMA query_only=ON")
        else:
            cur.execute("SET LOCAL search_path TO pg_catalog, decision_demo")
        yield cur
    finally:
        conn.close()


def install_demo():
    """One-time setup in an empty, dedicated PostgreSQL database."""
    import os
    import psycopg2
    from psycopg2.extras import execute_values
    from contextlib import closing

    with closing(psycopg2.connect(os.environ["DEMO_SETUP_DSN"])) as conn, conn:
        with conn.cursor() as cur:
            # Refuse to overwrite an existing schema.
            cur.execute("CREATE SCHEMA decision_demo")
            cur.execute("SET LOCAL search_path TO decision_demo")
            cur.execute(DDL)
            execute_values(cur, "INSERT INTO enrollment VALUES %s", list(records()))
            cur.execute("CREATE INDEX by_program ON enrollment(program, period)")
            cur.execute("CREATE MATERIALIZED VIEW grants AS " + GRANTS)
            cur.execute("CREATE UNIQUE INDEX by_grant ON grants(program, period, household)")
            cur.execute("ANALYZE enrollment")
            cur.execute("ANALYZE grants")


if __name__ == "__main__":
    install_demo()
