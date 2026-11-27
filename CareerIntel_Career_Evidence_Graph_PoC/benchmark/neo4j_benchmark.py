
import json
import os
import statistics
import time
from pathlib import Path

from neo4j import GraphDatabase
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


def measure(operation, repeats=5):
    timings = []

    for _ in range(repeats):
        start = time.perf_counter()
        operation()
        timings.append((time.perf_counter() - start) * 1000)

    return round(statistics.median(timings), 4)


def setup_database(driver):
    candidate = get_candidate()

    with driver.session() as session:
        session.run(
            """
            MERGE (c:Candidate {candidate_id: $candidate_id})
            ON CREATE SET c.created_at = datetime()
            SET c.name = $name
            """,
            candidate_id=candidate["candidate_id"],
            name=candidate["name"],
        ).consume()

        for claim in get_claims():
            session.run(
                """
                MATCH (c:Candidate {candidate_id: $candidate_id})
                MERGE (cl:CareerClaim {claim_id: $claim_id})
                ON CREATE SET
                    cl.claim_value = $claim_value,
                    cl.status = $status,
                    cl.version = 1,
                    cl.created_at = datetime(),
                    cl.updated_at = datetime()
                SET cl.candidate_id = $candidate_id,
                    cl.claim_type = $claim_type,
                    cl.claim_key = $claim_key
                MERGE (c)-[:HAS_CLAIM]->(cl)
                """,
                candidate_id=candidate["candidate_id"],
                claim_id=claim["claim_id"],
                claim_value=claim["claim_value"],
                status=claim["status"],
                claim_type=claim["claim_type"],
                claim_key=claim["claim_key"],
            ).consume()


def retrieve_python(driver):
    claim = get_python_claim()

    with driver.session() as session:
        record = session.run(
            """
            MATCH (c:Candidate {candidate_id: $candidate_id})
                  -[:HAS_CLAIM]->(cl:CareerClaim {
                      claim_type: $claim_type,
                      claim_key: $claim_key
                  })
            RETURN cl.claim_id AS claim_id,
                   cl.claim_value AS claim_value,
                   cl.status AS status,
                   cl.version AS version
            """,
            candidate_id=get_candidate()["candidate_id"],
            claim_type=claim["claim_type"],
            claim_key=claim["claim_key"],
        ).single()

        return dict(record) if record else None


def update_python(driver):
    target = get_update_target()

    with driver.session() as session:
        session.run(
            """
            MATCH (cl:CareerClaim {claim_id: 'BENCH-CLM-PY'})
            WHERE cl.claim_value <> $claim_value
               OR cl.status <> $status

            MERGE (v:ClaimVersion {
                version_id: 'BENCH-CLM-PY-V1'
            })
            ON CREATE SET
                v.version = cl.version,
                v.claim_value = cl.claim_value,
                v.status = cl.status,
                v.recorded_at = datetime()

            MERGE (cl)-[:HAS_VERSION]->(v)

            SET cl.claim_value = $claim_value,
                cl.status = $status,
                cl.version = cl.version + 1,
                cl.updated_at = datetime()
            """,
            claim_value=target["claim_value"],
            status=target["status"],
        ).consume()


def _prevent_duplicate(tx, candidate_id, duplicate):
    result = tx.run(
        """
        MATCH (c:Candidate {candidate_id: $candidate_id})
        OPTIONAL MATCH (c)-[:HAS_CLAIM]->(existing:CareerClaim {
            claim_type: $claim_type,
            claim_key: $claim_key
        })
        WITH c, count(existing) AS existing_count
        WHERE existing_count = 0

        CREATE (cl:CareerClaim {
            claim_id: $claim_id,
            candidate_id: $candidate_id,
            claim_type: $claim_type,
            claim_key: $claim_key,
            claim_value: $claim_value,
            status: $status,
            version: 1,
            created_at: datetime(),
            updated_at: datetime()
        })
        CREATE (c)-[:HAS_CLAIM]->(cl)
        RETURN cl.claim_id AS claim_id
        """,
        candidate_id=candidate_id,
        claim_id=duplicate["claim_id"],
        claim_type=duplicate["claim_type"],
        claim_key=duplicate["claim_key"],
        claim_value=duplicate["claim_value"],
        status=duplicate["status"],
    )

    return result.single() is not None


def prevent_duplicate(driver):
    with driver.session() as session:
        return session.execute_write(
            _prevent_duplicate,
            get_candidate()["candidate_id"],
            get_duplicate_claim(),
        )


def main():
    driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI"),
        auth=(
            os.getenv("NEO4J_USER"),
            os.getenv("NEO4J_PASSWORD"),
        ),
    )

    try:
        driver.verify_connectivity()
        setup_database(driver)

        initial_count = len(get_claims())

        retrieve_time = measure(lambda: retrieve_python(driver))
        update_time = measure(lambda: update_python(driver))
        duplicate_time = measure(lambda: prevent_duplicate(driver))

        duplicate_inserted = prevent_duplicate(driver)
        python_claim = retrieve_python(driver)

        with driver.session() as session:
            record = session.run(
                """
                MATCH (cl:CareerClaim {claim_id: 'BENCH-CLM-PY'})
                OPTIONAL MATCH (cl)-[:HAS_VERSION]->(v:ClaimVersion)
                RETURN count(DISTINCT v) AS version_count
                """
            ).single()

            final_count = session.run(
                """
                MATCH (:Candidate {candidate_id: $candidate_id})
                      -[:HAS_CLAIM]->(cl:CareerClaim)
                RETURN count(cl) AS claim_count
                """,
                candidate_id=get_candidate()["candidate_id"],
            ).single()["claim_count"]

        output = {
            "technology": "Neo4j",
            "candidate_id": get_candidate()["candidate_id"],
            "initial_claim_count": initial_count,
            "final_claim_count": final_count,
            "python_claim": python_claim,
            "python_version_history_count": record["version_count"],
            "duplicate_inserted": duplicate_inserted,
            "operations": {
                "retrieve_median_ms": retrieve_time,
                "update_median_ms": update_time,
                "duplicate_check_median_ms": duplicate_time,
            },
            "persistence": "Persistent graph database storage",
        }

        output_path = ROOT / "benchmark" / "results" / "neo4j_benchmark.json"
        output_path.write_text(json.dumps(output, indent=2, default=str))

        print(json.dumps(output, indent=2, default=str))

    finally:
        driver.close()


if __name__ == "__main__":
    main()
