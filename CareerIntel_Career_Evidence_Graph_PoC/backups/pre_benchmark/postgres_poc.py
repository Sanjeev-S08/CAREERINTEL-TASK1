from dotenv import load_dotenv

load_dotenv()
import os,json
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb
ROOT=Path(__file__).resolve().parents[1]
D=json.loads((ROOT/"data/sample_candidate.json").read_text())
DSN=os.getenv("POSTGRES_DSN","postgresql://careerintel:careerintel@localhost:5432/careerintel")
def main():
 with psycopg.connect(DSN) as con:
  with con.cursor() as cur:
   cur.execute((ROOT/"postgres/schema.sql").read_text())
   c=D["candidate"]
   cur.execute("INSERT INTO candidate(candidate_id,display_name) VALUES(%s,%s) ON CONFLICT DO NOTHING",(c["candidate_id"],c["name"]))
   for i in D["items"]:
    attrs={k:v for k,v in i.items() if k not in ("item_id","item_type","title")}
    cur.execute("INSERT INTO career_item(item_id,item_type,title,attributes) VALUES(%s,%s,%s,%s) ON CONFLICT(item_id) DO UPDATE SET title=EXCLUDED.title,attributes=EXCLUDED.attributes",
      (i["item_id"],i["item_type"],i["title"],Jsonb(attrs)))
   cur.execute("INSERT INTO item_skill(project_item_id,skill_item_id) VALUES('PROJ-001','SKILL-PY'),('PROJ-001','SKILL-SQL') ON CONFLICT DO NOTHING")
   for x in D["claims"]:
    cur.execute("""INSERT INTO career_claim(claim_id,candidate_id,item_id,claim_type,claim_key,claim_value,status)
      VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(candidate_id,claim_type,claim_key)
      DO UPDATE SET claim_value=EXCLUDED.claim_value,updated_at=now() RETURNING claim_id""",
      (x["claim_id"],c["candidate_id"],x["item_id"],x["claim_type"],x["claim_key"],x["claim_value"],x["status"]))
    actual=cur.fetchone()[0]
    sid="SRC-"+x["source_reference"].replace("/","_").replace(".","_")
    cur.execute("INSERT INTO evidence_source(source_id,source_type,source_reference) VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",(sid,x["source_type"],x["source_reference"]))
    cur.execute("INSERT INTO claim_evidence VALUES(%s,%s) ON CONFLICT DO NOTHING",(actual,sid))
   cur.execute("SELECT claim_id,claim_value,status,version FROM career_claim WHERE claim_id='CLM-PY' FOR UPDATE")
   old=cur.fetchone()
   cur.execute("INSERT INTO claim_version(claim_id,version,claim_value,status) VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",(old[0],old[3],old[1],old[2]))
   cur.execute("INSERT INTO claim_approval(claim_id,decision,decided_by,comment) SELECT claim_id,status,'sample-user','Sample approval event' FROM career_claim WHERE status='APPROVED' AND claim_id NOT IN (SELECT claim_id FROM claim_approval) ON CONFLICT DO NOTHING")
   cur.execute("UPDATE career_claim SET claim_value='Intermediate',status='PENDING',version=version+1,updated_at=now() WHERE claim_id='CLM-PY' RETURNING claim_id,claim_value,status,version")
   updated=cur.fetchone()
   cur.execute("""INSERT INTO career_claim(claim_id,candidate_id,item_id,claim_type,claim_key,claim_value,status)
      VALUES('CLM-PY-DUP',%s,'SKILL-PY','SKILL','python','Intermediate','PENDING')
      ON CONFLICT(candidate_id,claim_type,claim_key) DO UPDATE SET updated_at=now() RETURNING claim_id""",(c["candidate_id"],))
   duplicate_resolves_to=cur.fetchone()[0]
   cur.execute("SELECT count(*) FROM career_claim WHERE candidate_id=%s",(c["candidate_id"],))
   count=cur.fetchone()[0]
   out={"technology":"PostgreSQL","claim_count":count,"duplicate_resolves_to":duplicate_resolves_to,
        "duplicate_created":duplicate_resolves_to!="CLM-PY","updated_python_claim":updated}
   (ROOT/"outputs/postgres_output.json").write_text(json.dumps(out,indent=2,default=str))
   print(json.dumps(out,indent=2,default=str))
if __name__=="__main__": main()
