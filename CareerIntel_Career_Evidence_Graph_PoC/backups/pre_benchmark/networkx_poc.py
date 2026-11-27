import json
from pathlib import Path
from datetime import datetime, timezone
import networkx as nx
ROOT=Path(__file__).resolve().parents[1]
DATA=json.loads((ROOT/"data/sample_candidate.json").read_text())
G=nx.DiGraph()
def now(): return datetime.now(timezone.utc).isoformat()
def upsert_claim(candidate_id, claim):
    cid=claim["claim_id"]
    if G.has_node(cid):
        n=G.nodes[cid]
        if n.get("claim_value") != claim["claim_value"]:
            n.setdefault("history",[]).append({"version":n.get("version",1),"claim_value":n.get("claim_value"),"recorded_at":now()})
            n["version"]=n.get("version",1)+1
        n.update({k:v for k,v in claim.items() if k!="claim_id"})
        n["updated_at"]=now()
    else:
        G.add_node(cid,**claim,created_at=now(),updated_at=now(),version=1,history=[])
    G.add_node(candidate_id,node_type="CANDIDATE")
    if not G.has_edge(candidate_id,cid): G.add_edge(candidate_id,cid,relation="HAS_CLAIM")
    sid="SRC-"+claim["source_reference"].replace("/","_").replace(".","_")
    G.add_node(sid,node_type="EVIDENCE_SOURCE",source_type=claim["source_type"],source_reference=claim["source_reference"])
    if not G.has_edge(cid,sid): G.add_edge(cid,sid,relation="SUPPORTED_BY")
def main():
    cid=DATA["candidate"]["candidate_id"]
    for item in DATA["items"]:
        G.add_node(item["item_id"], node_type=item["item_type"], title=item["title"], **{k:v for k,v in item.items() if k not in ("item_id","item_type","title")})
    for c in DATA["claims"]:
        upsert_claim(cid,c)
        G.add_edge(c["claim_id"],c["item_id"],relation="DESCRIBES")
    # Project-to-skill links from the common sample data.
    G.add_edge("PROJ-001","SKILL-PY",relation="USES_SKILL")
    G.add_edge("PROJ-001","SKILL-SQL",relation="USES_SKILL")
    upsert_claim(cid,{**DATA["claims"][0],"claim_value":"Intermediate","status":"PENDING"})
    claims=[{"claim_id":n,**dict(d)} for n,d in G.nodes(data=True) if d.get("claim_type")]
    out={"technology":"NetworkX","nodes":G.number_of_nodes(),"edges":G.number_of_edges(),"claim_count":len(claims),
         "python_claim_count":sum(x["claim_id"]=="CLM-PY" for x in claims),
         "updated_python_value":G.nodes["CLM-PY"]["claim_value"],"python_version":G.nodes["CLM-PY"]["version"],
         "python_status":G.nodes["CLM-PY"]["status"],"persistence":"in-memory only; export required"}
    (ROOT/"outputs/networkx_output.json").write_text(json.dumps(out,indent=2))
    print(json.dumps(out,indent=2))
if __name__=="__main__": main()
