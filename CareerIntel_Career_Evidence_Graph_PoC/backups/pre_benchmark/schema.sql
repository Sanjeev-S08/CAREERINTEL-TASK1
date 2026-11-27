CREATE TABLE IF NOT EXISTS candidate(
 candidate_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS career_item(
 item_id TEXT PRIMARY KEY, item_type TEXT NOT NULL, title TEXT NOT NULL, attributes JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE TABLE IF NOT EXISTS career_claim(
 claim_id TEXT PRIMARY KEY, candidate_id TEXT NOT NULL REFERENCES candidate(candidate_id),
 item_id TEXT NOT NULL REFERENCES career_item(item_id), claim_type TEXT NOT NULL,
 claim_key TEXT NOT NULL, claim_value TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('PENDING','APPROVED','REJECTED','NEEDS_CLARIFICATION','REVOKED')),
 version INTEGER NOT NULL DEFAULT 1, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE(candidate_id,claim_type,claim_key));
CREATE TABLE IF NOT EXISTS evidence_source(
 source_id TEXT PRIMARY KEY, source_type TEXT NOT NULL, source_reference TEXT NOT NULL,
 captured_at TIMESTAMPTZ NOT NULL DEFAULT now(), metadata JSONB NOT NULL DEFAULT '{}'::jsonb);
CREATE TABLE IF NOT EXISTS claim_evidence(
 claim_id TEXT REFERENCES career_claim(claim_id) ON DELETE CASCADE,
 source_id TEXT REFERENCES evidence_source(source_id), PRIMARY KEY(claim_id,source_id));
CREATE TABLE IF NOT EXISTS claim_approval(
 approval_id BIGSERIAL PRIMARY KEY, claim_id TEXT REFERENCES career_claim(claim_id),
 decision TEXT NOT NULL, decided_by TEXT NOT NULL, decided_at TIMESTAMPTZ DEFAULT now(), comment TEXT);
CREATE TABLE IF NOT EXISTS claim_version(
 claim_id TEXT REFERENCES career_claim(claim_id), version INTEGER, claim_value TEXT NOT NULL,
 status TEXT NOT NULL, recorded_at TIMESTAMPTZ DEFAULT now(), PRIMARY KEY(claim_id,version));

CREATE TABLE IF NOT EXISTS item_skill(
 project_item_id TEXT REFERENCES career_item(item_id) ON DELETE CASCADE,
 skill_item_id TEXT REFERENCES career_item(item_id) ON DELETE CASCADE,
 PRIMARY KEY(project_item_id,skill_item_id));
