"""Independent retrieval labels derived from the governing documents, not the official answer key."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from app import idx
cases=[
('What is the period within which an accident must be reported under the newest wording?','15_Policy_Wording_Private_Car_v5.pdf','F1',5,'text PDF'),
('When is a repair considered a constructive total loss?','15_Policy_Wording_Private_Car_v5.pdf','C7',5,'text PDF'),
('What documents replace a misplaced registration certificate?','16_Motor_Claims_Manual_2026.pdf','3.4',5,'text PDF'),
('Who can view SIU findings?','16_Motor_Claims_Manual_2026.pdf','10.3',5,'text PDF'),
('How frequently must a customer receive an update on an open file?','04_Claims_Desk_SOP.docx','6.',5,'Word'),
('Pune monsoon flood relief claims reported within thirty days','Circular_LS-CL-2026-41_scanned.pdf','',5,'scan'),
('Flood executive approval amount Kolhapur region West-3','Circular_LS-CL-2026-44_scanned.pdf','',5,'scan'),
('Painting per panel base rate and city tier multiplier','26_Labour_Rate_Card_2026.xlsx','Rates_2026',5,'spreadsheet'),
('G-131 joined cashless network Kolhapur','bulletin_2026-12-07.md','',5,'Markdown'),
('Tyre tube battery exception Nil Depreciation','03_Addon_Covers_Wording.pdf','N2',5,'text PDF')]
out={}
for hybrid in [False,True]:
 name='hybrid' if hybrid else 'lexical'
 groups={}
 for q,source,locator,v,kind in cases:
  hits=idx.search(q,v,5,hybrid)
  rank=next((i+1 for i,h in enumerate(hits) if source==h['source'] and (not locator or locator.lower() in h['locator'].lower())),None)
  groups.setdefault(kind,[]).append(rank)
  print(name,kind,source,locator,rank)
 out[name]={k:{'n':len(v),'recall_at_1':sum(r==1 for r in v)/len(v),'recall_at_5':sum(r is not None for r in v)/len(v)} for k,v in [('Overall',[r for rs in groups.values() for r in rs]),*groups.items()]}
Path(__file__).with_name('retrieval-results.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
