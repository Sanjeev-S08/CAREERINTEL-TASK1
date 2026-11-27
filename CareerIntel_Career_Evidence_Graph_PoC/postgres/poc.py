
import os
import json
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "data" / "sample_candidate.json").read_text())

DSN = os.getenv("POSTGRES_DSN")
if not DSN:
    raise RuntimeError("POSTGRES_DSN is missing. Configure it in your .env file.")


def main():
    with psycopg.connect(DSN) as con:
        with con.cursor() as cur:

            cur.execute((ROOT / "postgres" / "schema.sql").read_text())

            candidate = D["candidate"]

            cur.execute(
                """
                INSERT INTO candidate(candidate_id, display_name)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
                """,
                (candidate["candidate_id"], candidate["name"])
            )

            for item in D["items"]:
                attrs = {
                    k: v for k, v in item.items()
                    if k not in ("item_id", "item_type", "title")
                }

                cur.execute(
                    """
                    INSERT INTO career_item(
                        item_id, item_type, title, attributes
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT(item_id) DO NOTHING
                    """,
                    (
                        item["item_id"],
                        item["item_type"],
                        item["title"],
                        Jsonb(attrs)
                    )
                )

            cur.execute(
                """
                INSERT INTO item_skill(project_item_id, skill_item_id)
                VALUES
                    ('PROJ-001', 'SKILL-PY'),
                    ('PROJ-001', 'SKILL-SQL')
                ON CONFLICT DO NOTHING
                """
            )

            for claim in D["claims"]:

                cur.execute(
                    """
                    INSERT INTO career_claim(
                        claim_id, candidate_id, item_id,
                        claim_type, claim_key, claim_value, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    RETURNING claim_id
                    """,
                    (
                        claim["claim_id"],
                        candidate["candidate_id"],
                        claim["item_id"],
                        claim["claim_type"],
                        claim["claim_key"],
                        claim["claim_value"],
                        claim["status"]
                    )
                )

                inserted = cur.fetchone()

                if inserted:
                    actual_id = inserted[0]
                else:
                    cur.execute(
                        """
                        SELECT claim_id
                        FROM career_claim
                        WHERE candidate_id = %s
                          AND claim_type = %s
                          AND claim_key = %s
                        """,
                        (
                            candidate["candidate_id"],
                            claim["claim_type"],
                            claim["claim_key"]
                        )
                    )
                    actual_id = cur.fetchone()[0]

                source_id = (
                    "SRC-"
                    + claim["source_reference"]
                    .replace("/", "_")
                    .replace(".", "_")
                )

                cur.execute(
                    """
                    INSERT INTO evidence_source(
                        source_id, source_type, source_reference
                    )
                    VALUES (%s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (
                        source_id,
                        claim["source_type"],
                        claim["source_reference"]
                    )
                )

                cur.execute(
                    """
                    INSERT INTO claim_evidence(claim_id, source_id)
                    VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (actual_id, source_id)
                )

            # Preserve approval events without duplicating them.
            cur.execute(
                """
                INSERT INTO claim_approval(
                    claim_id, decision, decided_by, comment
                )
                SELECT
                    claim_id, status, 'sample-user', 'Sample approval event'
                FROM career_claim c
                WHERE c.status = 'APPROVED'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM claim_approval a
                      WHERE a.claim_id = c.claim_id
                  )
                """
            )

            # Update Python only if its current state differs.
            cur.execute(
                """
                SELECT claim_id, claim_value, status, version
                FROM career_claim
                WHERE claim_id = 'CLM-PY'
                FOR UPDATE
                """
            )

            old = cur.fetchone()

            target_value = "Intermediate"
            target_status = "PENDING"

            if old[1] != target_value or old[2] != target_status:

                # Save the exact previous state before updating.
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
                    (target_value, target_status, old[0])
                )

                updated = cur.fetchone()

            else:
                # Already at target state: do not create another version.
                updated = old

            # Test duplicate prevention using the logical claim key.
            cur.execute(
                """
                INSERT INTO career_claim(
                    claim_id, candidate_id, item_id,
                    claim_type, claim_key, claim_value, status
                )
                VALUES (
                    'CLM-PY-DUP', %s, 'SKILL-PY',
                    'SKILL', 'python', 'Intermediate', 'PENDING'
                )
                ON CONFLICT(candidate_id, claim_type, claim_key)
                DO NOTHING
                RETURNING claim_id
                """,
                (candidate["candidate_id"],)
            )

            duplicate_insert = cur.fetchone()

            if duplicate_insert:
                duplicate_resolves_to = duplicate_insert[0]
            else:
                cur.execute(
                    """
                    SELECT claim_id
                    FROM career_claim
                    WHERE candidate_id = %s
                      AND claim_type = 'SKILL'
                      AND claim_key = 'python'
                    """,
                    (candidate["candidate_id"],)
                )
                duplicate_resolves_to = cur.fetchone()[0]

            cur.execute(
                """
                SELECT count(*)
                FROM career_claim
                WHERE candidate_id = %s
                """,
                (candidate["candidate_id"],)
            )

            count = cur.fetchone()[0]

            output = {
                "technology": "PostgreSQL",
                "claim_count": count,
                "duplicate_resolves_to": duplicate_resolves_to,
                "duplicate_created": duplicate_resolves_to != "CLM-PY",
                "updated_python_claim": updated
            }

            (ROOT / "outputs" / "postgres_output.json").write_text(
                json.dumps(output, indent=2, default=str)
            )

            print(json.dumps(output, indent=2, default=str))


if __name__ == "__main__":
    main()
