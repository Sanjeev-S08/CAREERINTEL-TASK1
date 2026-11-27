# CareerIntel – Career Evidence Graph Benchmarking Report

**Project title:** CareerIntel – Career Evidence Graph Benchmarking  
**Domain:** AI-enabled career intelligence and persistent career profiles  
**Technologies:** PostgreSQL, Neo4j Community Edition, NetworkX, Python

## 1. Objective
Benchmark the three shortlisted technologies using a common fictional candidate dataset. Demonstrate modelling of skills, experience, projects, achievements, relationships, career claims, evidence sources, approval status and timestamps. Test insertion, retrieval, update and duplicate prevention. This is a small PoC, not a complete product.

## 2. Data model
Entities: Candidate, CareerItem (Skill/Experience/Project/Achievement), CareerClaim, EvidenceSource, ClaimEvidence, ClaimApproval and ClaimVersion.
Relationships: Candidate HAS_CLAIM CareerClaim; CareerClaim DESCRIBES CareerItem; CareerClaim SUPPORTED_BY EvidenceSource; CareerClaim HAS_APPROVAL ClaimApproval; CareerClaim HAS_VERSION ClaimVersion; Project USES_SKILL Skill.

## 3. Comparison
| Criterion | PostgreSQL | Neo4j Community | NetworkX |
|---|---|---|---|
| Type | Relational DBMS | Property graph DBMS | Python graph library |
| Persistence | Durable | Durable | In-memory; export needed |
| Representation | Tables, keys, joins, JSONB | Nodes, typed edges, properties | Nodes, edges, attributes |
| Query | SQL | Cypher | Python API |
| Relationships | Joins/recursive SQL | Native graph traversal | Direct graph traversal |
| Duplicate handling | UNIQUE + ON CONFLICT | MERGE + uniqueness constraint | App-level stable ID check |
| Transactions | ACID | ACID | No DB transaction manager |
| Operations | Low–medium | Medium | Low |
| Best fit | Persistent profile source of truth | Relationship-heavy traversal | Prototyping, analysis, visualisation |

## 4. Duplicate and update design
Use `(candidate_id, claim_type, normalized claim_key)` as the logical identity. Repeated Python skill submissions for the same candidate should resolve to one claim. Preserve stable claim ID and created timestamp; update updated timestamp, increment version and store the previous value. Similarity matching should only flag possible duplicates; ambiguous claims must be clarified rather than silently merged.

## 5. Functional tests
| Test | Operation | Expected result |
|---|---|---|
| T1 | Insert candidate and claims | All sample claims created |
| T2 | Retrieve candidate claims | Correct linked claims returned |
| T3 | Submit Python twice | One logical Python claim |
| T4 | Update Beginner to Intermediate | Same claim ID; version increments |
| T5 | Attach source | Evidence reference retrievable |
| T6 | Approval | Claim-level decision recorded |
| T7 | Timestamp | created_at preserved; updated_at advances |
| T8 | Restart | PostgreSQL/Neo4j retain data; NetworkX memory graph is lost |


## 5A. Executed benchmark results

All three benchmark implementations were executed locally against the isolated
benchmark candidate `BENCH-001`, containing five claims.

| Technology | Retrieve median (ms) | Update median (ms) | Duplicate check median (ms) |
|---|---:|---:|---:|
| NetworkX | 0.0006 | 0.0006 | 0.0014 |
| PostgreSQL | 7.2479 | 4.6483 | 4.1603 |
| Neo4j Community | 3.1534 | 2.9793 | 1.9054 |
Functional benchmark results:

| Validation | NetworkX | PostgreSQL | Neo4j |
|---|---|---|---|
| Initial claims | 5 | 5 | 5 |
| Final claims | 5 | 5 | 5 |
| Python claim updated | Pass | Pass | Pass |
| Version incremented to 2 | Pass | Pass | Pass |
| Duplicate logical claim rejected | Pass | Pass | Pass |
| Persistence | In-memory | Persistent | Persistent |

Neo4j additionally recorded one previous Python claim version.

**Interpretation:** These timings are preliminary observations, not a fair
performance ranking. NetworkX operates in memory, while PostgreSQL and Neo4j
involve database communication and transaction overhead. The scripts also
measure different implementation paths. A controlled comparison would require
equivalent operations, warm-up, identical datasets, repeated runs, and
consistent treatment of connection overhead. No performance winner is claimed.

Duplicate prevention mechanisms differ:
- PostgreSQL: database uniqueness on candidate, claim type and claim key,
  combined with `ON CONFLICT DO NOTHING`.
- Neo4j: application-level logical-key existence check inside a transaction,
  supported by database uniqueness constraints on stable IDs.
- NetworkX: application-level graph inspection; it does not provide database
  constraints or multi-user transaction guarantees.

The benchmark uses a separate candidate ID and does not replace the original
sample candidate records.

## 6. Licensing, cost and limitations
- PostgreSQL License: permissive, BSD/MIT-like; no licence fee, including commercial use. Hosting, backup and operations still cost money.
- Neo4j Community Edition: GPLv3, free and self-hostable. Enterprise Edition is commercial and has additional enterprise capabilities. Legal review is recommended before use in a proprietary product.
- NetworkX: 3-clause BSD, permissive and free. It is not a persistent multi-user database; durability, concurrency and audit guarantees must be supplied by another system.
- No paid APIs are required for this local PoC. Check container image and dependency licences before production.

## 7. Reuse, adapt, build
Reuse: PostgreSQL, Neo4j Community, NetworkX, Python drivers and JSON.
Adapt: Career entity schema, claim identity rules, evidence mapping, approval/version workflow.
Build only missing: canonicalisation policy, conflict resolution, approval API/UI and immutable audit policy.

## 8. Integration feasibility
Python integration is available for all three. PostgreSQL uses psycopg; Neo4j uses its Python driver over Bolt; NetworkX is imported directly. PostgreSQL is simplest as the persistent application database. Adding Neo4j alongside PostgreSQL creates a second service and synchronisation requirement. NetworkX is easiest to embed but not suitable as the persistent shared source of truth.

## 9. Recommendation
Use PostgreSQL first as the authoritative store for candidates, claims, evidence, approval decisions and revisions. Use relational constraints and transactions for correctness; JSONB only for flexible non-core attributes. Use NetworkX for graph analysis/visualisation. Add Neo4j only if real product requirements demonstrate frequent multi-hop graph queries that justify operating and synchronising another database.

## 10. Benchmark honesty and limitations
This is a functional PoC, not a statistically controlled performance bake-off. No latency or throughput winner is claimed. For timing, use the same machine, data and configuration; warm up, repeat 5–10 times, and report median and p95. Record versions, hardware and dataset size. The PostgreSQL and Neo4j benchmark scripts were executed against live local services. The recorded measurements are preliminary and should not be treated as a controlled performance comparison.

## 11. References
- Neo4j editions: https://neo4j.com/pricing/
- Neo4j operations and editions: https://neo4j.com/docs/operations-manual/current/introduction/
- Neo4j constraints: https://neo4j.com/docs/cypher-manual/current/schema/constraints/
- PostgreSQL licence: https://www.postgresql.org/about/licence/
- PostgreSQL features: https://www.postgresql.org/about/
- NetworkX documentation/licence: https://networkx.org/documentation/latest/
- NetworkX graph types: https://networkx.org/documentation/stable/reference/classes/index.html
