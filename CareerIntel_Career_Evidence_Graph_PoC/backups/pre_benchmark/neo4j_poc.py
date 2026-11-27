import dotenv
dotenv.load_dotenv()
import json
import os
from pathlib import Path

from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "sample_candidate.json").read_text())


def main():
    driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(
            os.getenv("NEO4J_USER", "neo4j"),
            os.getenv("NEO4J_PASSWORD", "careerintel_password"),
        ),
    )

    try:
        driver.verify_connectivity()
        with driver.session() as session:
            # Apply uniqueness constraints before inserting sample data.
            for query in (ROOT / "neo4j" / "constraints.cypher").read_text().split(";"):
                if query.strip():
                    session.run(query).consume()

            candidate = DATA["candidate"]
            session.run(
                """
                MERGE (c:Candidate {candidate_id: $candidate_id})
                ON CREATE SET c.created_at = datetime()
                SET c.name = $name, c.updated_at = datetime()
                """,
                candidate_id=candidate["candidate_id"],
                name=candidate["name"],
            ).consume()

            # Store item attributes as individual Neo4j properties.
            for item in DATA["items"]:
                attributes = {
                    key: value
                    for key, value in item.items()
                    if key not in ("item_id", "item_type", "title")
                }
                session.run(
                    """
                    MERGE (i:CareerItem {item_id: $item_id})
                    SET i.item_type = $item_type, i.title = $title
                    SET i += $attributes
                    """,
                    item_id=item["item_id"],
                    item_type=item["item_type"],
                    title=item["title"],
                    attributes=attributes,
                ).consume()

            # MERGE by stable claim ID. ON CREATE prevents reruns from resetting
            # an already-updated claim to its original sample value.
            for claim in DATA["claims"]:
                source_id = (
                    "SRC-"
                    + claim["source_reference"].replace("/", "_").replace(".", "_")
                )
                session.run(
                    """
                    MATCH (c:Candidate {candidate_id: $candidate_id})
                    MATCH (i:CareerItem {item_id: $item_id})
                    MERGE (cl:CareerClaim {claim_id: $claim_id})
                    ON CREATE SET
                        cl.created_at = datetime(),
                        cl.version = 1,
                        cl.claim_value = $claim_value,
                        cl.status = $status,
                        cl.updated_at = datetime()
                    SET cl.claim_type = $claim_type,
                        cl.claim_key = $claim_key
                    MERGE (c)-[:HAS_CLAIM]->(cl)
                    MERGE (cl)-[:DESCRIBES]->(i)
                    MERGE (src:EvidenceSource {source_id: $source_id})
                    ON CREATE SET src.captured_at = datetime()
                    SET src.source_type = $source_type,
                        src.source_reference = $source_reference
                    MERGE (cl)-[:SUPPORTED_BY]->(src)
                    """,
                    candidate_id=candidate["candidate_id"],
                    item_id=claim["item_id"],
                    claim_id=claim["claim_id"],
                    claim_type=claim["claim_type"],
                    claim_key=claim["claim_key"],
                    claim_value=claim["claim_value"],
                    status=claim["status"],
                    source_id=source_id,
                    source_type=claim["source_type"],
                    source_reference=claim["source_reference"],
                ).consume()

            # Demonstrate project-to-skill relationships.
            session.run(
                """
                MATCH (project:CareerItem {item_id: 'PROJ-001'})
                MATCH (python:CareerItem {item_id: 'SKILL-PY'})
                MATCH (sql:CareerItem {item_id: 'SKILL-SQL'})
                MERGE (project)-[:USES_SKILL]->(python)
                MERGE (project)-[:USES_SKILL]->(sql)
                """
            ).consume()

            # Store the original user approval as an approval event.
            session.run(
                """
                MATCH (cl:CareerClaim)
                WHERE cl.status = 'APPROVED'
                WITH cl, 'APPROVAL-' + cl.claim_id AS approval_id
                MERGE (ap:ClaimApproval {approval_id: approval_id})
                ON CREATE SET
                    ap.decided_at = datetime(),
                    ap.decided_by = 'sample-user'
                SET ap.decision = 'APPROVED'
                MERGE (cl)-[:HAS_APPROVAL]->(ap)
                """
            ).consume()

            # One-time, idempotent update: preserve version 1 as a separate node,
            # then move the current claim to version 2.
            session.run(
                """
                MATCH (cl:CareerClaim {claim_id: 'CLM-PY'})
                WHERE cl.version = 1
                  AND cl.claim_value = 'Beginner'
                  AND cl.status = 'APPROVED'
                MERGE (v:ClaimVersion {version_id: 'CLM-PY-V1'})
                ON CREATE SET
                    v.version = cl.version,
                    v.claim_value = cl.claim_value,
                    v.status = cl.status,
                    v.recorded_at = datetime()
                MERGE (cl)-[:HAS_VERSION]->(v)
                SET cl.claim_value = 'Intermediate',
                    cl.status = 'PENDING',
                    cl.version = 2,
                    cl.updated_at = datetime()
                """
            ).consume()

            rows = [
                record.data()
                for record in session.run(
                    """
                    MATCH (c:Candidate {candidate_id: $candidate_id})-[:HAS_CLAIM]->(cl:CareerClaim)
                    OPTIONAL MATCH (cl)-[:SUPPORTED_BY]->(src:EvidenceSource)
                    RETURN cl.claim_id AS claim_id,
                           cl.claim_value AS claim_value,
                           cl.status AS status,
                           cl.version AS version,
                           src.source_reference AS source
                    ORDER BY claim_id
                    """,
                    candidate_id=candidate["candidate_id"],
                )
            ]

            summary = session.run(
                """
                MATCH (cl:CareerClaim {claim_id: 'CLM-PY'})
                OPTIONAL MATCH (cl)-[:HAS_VERSION]->(v:ClaimVersion)
                RETURN count(DISTINCT cl) AS python_claim_node_count,
                       count(DISTINCT v) AS python_version_count
                """
            ).single()

            output = {
                "technology": "Neo4j",
                "claim_count": len(rows),
                "python_claim_node_count": summary["python_claim_node_count"],
                "python_version_count": summary["python_version_count"],
                "claims": rows,
            }
            (ROOT / "outputs" / "neo4j_output.json").write_text(
                json.dumps(output, indent=2, default=str)
            )
            print(json.dumps(output, indent=2, default=str))
    finally:
        driver.close()


if __name__ == "__main__":
    main()
