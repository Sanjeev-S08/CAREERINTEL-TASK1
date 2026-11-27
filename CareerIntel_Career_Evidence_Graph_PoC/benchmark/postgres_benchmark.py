
import os
import json
import time
import statistics
from pathlib import Path

import psycopg

from benchmark.common_operations import (
    get_candidate,
    get_claims,
    get_python_claim,
    get_update_target,
    get_duplicate_claim,
)

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

ROOT = Path(__file__).resolve().parents[1]

DSN = os.getenv("POSTGRES_DSN")
if not DSN:
    raise RuntimeError("POSTGRES_DSN is missing. Configure it in your .env file.")


def setup_database():
    candidate = get_candidate()
    claims = get_claims()

    with psycopg.connect(DSN) as con:
        with con.cursor() as cur:
            cur.execute(
                """
                INSERT INTO candidate(candidate_id, display_name)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
                """,
                (candidate["candidate_id"], candidate["name"])
            )

            for claim in claims:
                item_id = "BENCH-ITEM-" + claim["claim_id"]

                cur.execute(
                    """
                    INSERT INTO career_item(item_id, item_type, title)
                    VALUES (%s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (item_id, claim["claim_type"], claim["claim_key"])
                )

                cur.execute(
                    """
                    INSERT INTO career_claim(
                        claim_id, candidate_id, item_id,
                        claim_type, claim_key, claim_value, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (
                        claim["claim_id"],
                        candidate["candidate_id"],
                        item_id,
                        claim["claim_type"],
                        claim["claim_key"],
                        claim["claim_value"],
                        claim["status"],
                    )
                )


def retrieve_python():
    claim = get_python_claim()

    with psycopg.connect(DSN) as con:
        with con.cursor() as cur:
            cur.execute(
                """
                SELECT claim_id, claim_value, status, version
                FROM career_claim
                WHERE candidate_id = %s
                  AND claim_type = %s
                  AND claim_key = %s
                """,
                (
                    get_candidate()["candidate_id"],
                    claim["claim_type"],
                    claim["claim_key"],
                )
            )
            return cur.fetchone()


def update_python():
    claim = get_python_claim()
    target = get_update_target()

    with psycopg.connect(DSN) as con:
        with con.cursor() as cur:
            cur.execute(
                """
                SELECT claim_id, claim_value, status, version
                FROM career_claim
                WHERE candidate_id = %s
                  AND claim_type = %s
                  AND claim_key = %s
                FOR UPDATE
                """,
                (
                    get_candidate()["candidate_id"],
                    claim["claim_type"],
                    claim["claim_key"],
                )
            )

            old = cur.fetchone()

            if old is None:
                raise RuntimeError("Python benchmark claim not found")

            if old[1] != target["claim_value"] or old[2] != target["status"]:
                cur.execute(
                    """
                    INSERT INTO claim_version(
                        claim_id, version, claim_value, status
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (old[0], old[3], old[1], old[2])
                )

                cur.execute(
                    """
                    UPDATE career_claim
                    SET claim_value = %s,
                        status = %s,
                        version = version + 1,
                        updated_at = now()
                    WHERE claim_id = %s
                    RETURNING claim_id, claim_value, status, version
                    """,
                    (target["claim_value"], target["status"], old[0])
                )

                return cur.fetchone()

            return old


def prevent_duplicate():
    duplicate = get_duplicate_claim()
    candidate_id = get_candidate()["candidate_id"]

    with psycopg.connect(DSN) as con:
        with con.cursor() as cur:
            cur.execute(
                """
                INSERT INTO career_claim(
                    claim_id, candidate_id, item_id,
                    claim_type, claim_key, claim_value, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT(candidate_id, claim_type, claim_key)
                DO NOTHING
                RETURNING claim_id
                """,
                (
                    duplicate["claim_id"],
                    candidate_id,
                    "BENCH-ITEM-" + get_python_claim()["claim_id"],
                    duplicate["claim_type"],
                    duplicate["claim_key"],
                    duplicate["claim_value"],
                    duplicate["status"],
                )
            )

            inserted = cur.fetchone()
            return inserted is not None


def measure(operation, repeats=5):
    timings = []

    for _ in range(repeats):
        start = time.perf_counter()
        operation()
        timings.append((time.perf_counter() - start) * 1000)

    return round(statistics.median(timings), 4)


def main():
    setup_database()

    retrieval_time = measure(retrieve_python)
    update_time = measure(update_python)
    duplicate_time = measure(prevent_duplicate)
    duplicate_inserted = prevent_duplicate()

    python_claim = retrieve_python()

    with psycopg.connect(DSN) as con:
        with con.cursor() as cur:
            cur.execute(
                """
                SELECT count(*)
                FROM career_claim
                WHERE candidate_id = %s
                """,
                (get_candidate()["candidate_id"],)
            )
            claim_count = cur.fetchone()[0]

    output = {
        "technology": "PostgreSQL",
        "candidate_id": get_candidate()["candidate_id"],
        "initial_claim_count": len(get_claims()),
        "final_claim_count": claim_count,
        "python_claim": python_claim,
        "duplicate_inserted": duplicate_inserted,
        "operations": {
            "retrieve_median_ms": retrieval_time,
            "update_median_ms": update_time,
            "duplicate_check_median_ms": duplicate_time,
        },
        "persistence": "Persistent database storage"
    }

    output_path = ROOT / "benchmark" / "results" / "postgres_benchmark.json"
    output_path.write_text(json.dumps(output, indent=2, default=str))

    print(json.dumps(output, indent=2, default=str))


if __name__ == "__main__":
    main()
