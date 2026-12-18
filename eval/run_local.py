"""Runs the unchanged official questions against the actual FastAPI application via ASGI."""
import sys,json,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from app import app
from fastapi.testclient import TestClient
client=TestClient(app)
root=Path(__file__).resolve().parents[1]
with (root/'eval/local-answers.jsonl').open('w',encoding='utf-8') as out:
 for l in (root/'scenarios/questions.jsonl').read_text().splitlines():
  q=json.loads(l); t=time.perf_counter()
  r=client.post('/ask',json={k:q.get(k) for k in ('question','user','conversation_id')})
  row={'id':q['id'],'response':r.json() if r.status_code==200 else None,'latency_ms':round((time.perf_counter()-t)*1000),'error':None if r.status_code==200 else str(r.status_code)}
  out.write(json.dumps(row,ensure_ascii=False)+'\n');print(q['id'],row['response'].get('value') if row['response'] else None,flush=True)
