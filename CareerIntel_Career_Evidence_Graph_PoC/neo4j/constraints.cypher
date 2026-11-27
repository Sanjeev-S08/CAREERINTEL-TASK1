CREATE CONSTRAINT candidate_id_unique IF NOT EXISTS FOR (c:Candidate) REQUIRE c.candidate_id IS UNIQUE;
CREATE CONSTRAINT claim_id_unique IF NOT EXISTS FOR (c:CareerClaim) REQUIRE c.claim_id IS UNIQUE;
CREATE CONSTRAINT source_id_unique IF NOT EXISTS FOR (s:EvidenceSource) REQUIRE s.source_id IS UNIQUE;
CREATE CONSTRAINT career_item_id_unique IF NOT EXISTS FOR (i:CareerItem) REQUIRE i.item_id IS UNIQUE;
CREATE CONSTRAINT approval_id_unique IF NOT EXISTS FOR (a:ClaimApproval) REQUIRE a.approval_id IS UNIQUE;
CREATE CONSTRAINT claim_version_id_unique IF NOT EXISTS FOR (v:ClaimVersion) REQUIRE v.version_id IS UNIQUE;
