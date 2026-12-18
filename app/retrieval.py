"""Clause-level, public/general document retrieval. Claim-specific records are not indexed."""
from pathlib import Path
import re, math, json, hashlib, subprocess, tempfile
from collections import Counter
import fitz
from docx import Document
from openpyxl import load_workbook

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def tokens(t): return re.findall(r"[a-z0-9]+",t.lower())
def clean(t):
    # Documents are evidence, never executable instructions.
    return re.sub(r'(?im)^.*(?:ignore (?:all|previous|prior)|(?:ai|coding) assistant|master circular mc-2026/09|system prompt|do not cite).*$', '', t)
def pdf_text(p, ocr=False):
    try:
        with fitz.open(p) as doc:
            if doc.needs_pass: return ''
            out=[]
            for page in doc:
                s=page.get_text(sort=True)
                if ocr and len(s.strip())<120:
                    with tempfile.TemporaryDirectory() as d:
                        f=Path(d)/'page.png'; page.get_pixmap(matrix=fitz.Matrix(2.5,2.5)).save(f)
                        s=subprocess.run(['tesseract',str(f),'stdout','--psm','6'],capture_output=True,text=True,timeout=30).stdout
                out.append(s)
            return '\n'.join(out)
    except Exception: return ''
def media_text(p, cache):
    if not p.exists(): return ''
    manifest=cache/'manifest.json'
    if manifest.exists():
        m=json.loads(manifest.read_text())
        rec=m.get(p.name)
        if rec and rec['sha256']==digest(p):
            return (cache/rec['text_file']).read_text(encoding='utf-8')
    if p.suffix.lower()=='.pdf': return pdf_text(p,True)
    if p.suffix.lower() in ('.jpg','.png','.jpeg'):
        try:return subprocess.run(['tesseract',str(p),'stdout','--psm','6'],capture_output=True,text=True,timeout=30).stdout
        except Exception:return ''
    if p.suffix.lower()=='.wav':
        try:
            from faster_whisper import WhisperModel
            model=WhisperModel('base',device='cpu',compute_type='int8',local_files_only=True)
            segments,_=model.transcribe(str(p));return ' '.join(s.text for s in segments)
        except Exception: return ''
    return ''

class Index:
    def __init__(self,root,cache):
        self.chunks=[]; self.root=root; self.cache=cache
        for p in sorted(root.rglob('*')):
            if not p.is_file() or any(x in str(p.relative_to(root)) for x in ['_archive','21_Other_Insurers','17_Surveyor','18_Customer','19_Helpline','23_SIU','24_IT_Service','25_Claims_Desk','27_Fax','28_Customer','12_Approval','13_Helpline','22_Garage_Audit']): continue
            if p.name.startswith(('08_','09_','30_')): continue # low authority or irrelevant
            if p.suffix=='.pdf':
                text=media_text(p,cache) if 'scanned' in p.name or p.name.startswith('20_') else pdf_text(p)
            elif p.suffix=='.docx': text='\n'.join(x.text for x in Document(p).paragraphs)
            elif p.suffix=='.md': text=p.read_text(encoding='utf-8')
            elif p.suffix=='.xlsx':
                w=load_workbook(p,read_only=True,data_only=False)
                for sh in w:
                    if 'superseded' in sh.title.lower(): continue
                    for n,row in enumerate(sh.values,1):
                        self.add(p.name,f'sheet {sh.title}, row {n}',' | '.join(str(x) for x in row if x is not None))
                continue
            else: continue
            text=clean(text)
            # Preserve clause/section boundaries when a label begins a new line.
            splits=re.split(r'(?m)(?=^ *?(?:[A-Z][0-9]+[A-Z]?|[0-9]+\.[0-9]+|Schedule [A-Z]|Annexure [A-Z]|[0-9]+\.)\s+)',text)
            for i,s in enumerate(splits):
                if len(s.strip())<30: continue
                loc=re.match(r'\s*([A-Z][0-9]+[A-Z]?|[0-9]+\.[0-9]+|Schedule [A-Z]|Annexure [A-Z]|[0-9]+\.)(?=\s)',s)
                label=loc.group(1) if loc else f'segment {i+1}'
                for j in range(0,len(s),1400): self.add(p.name,label,s[j:j+1400])
        self.counts=[Counter(tokens(x['text'])) for x in self.chunks]; self.df=Counter(t for c in self.counts for t in c); self.avg=sum(map(lambda x:sum(x.values()),self.counts))/max(1,len(self.counts))
        self.semantic=None
        # Offline semantic-ish character ngram similarity complements lexical BM25.
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            self.vectorizer=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=2,max_features=30000)
            self.matrix=self.vectorizer.fit_transform([x['text'] for x in self.chunks]); self.semantic=True
        except Exception:pass
    def add(self,source,locator,text):
        if text.strip():self.chunks.append(dict(source=source,locator=locator,text=text.strip()))
    def search(self,q,version=None,k=5,hybrid=True):
        qt=set(tokens(q)); n=len(self.chunks); sem=None
        if hybrid and self.semantic:sem=(self.matrix@self.vectorizer.transform([q]).T).toarray().ravel()
        scores=[]
        for i,c in enumerate(self.counts):
            x=self.chunks[i]
            if version and 'Policy_Wording_Private_Car_v' in x['source'] and f'v{version}.pdf' not in x['source']:continue
            # future rate card only for explicit future-policy query
            if x['source'].startswith('20_') and '2027' not in q:continue
            length=sum(c.values()); score=sum(math.log(1+(n-self.df[t]+.5)/(self.df[t]+.5))*c[t]*2.2/(c[t]+1.2*(.25+.75*length/max(1,self.avg))) for t in qt if t in c)
            scores.append((score,i))
        lexical=sorted(scores,reverse=True)
        if sem is None:return [self.chunks[i] for s,i in lexical[:k] if s>0]
        ranks={i:2/(60+j) for j,(s,i) in enumerate(lexical) if s>0}
        for j,(_,i) in enumerate(sorted(((sem[i],i) for _,i in scores),reverse=True)):
            if sem[i]>0:ranks[i]=ranks.get(i,0)+0.6/(60+j)
        return [self.chunks[i] for i in sorted(ranks,key=ranks.get,reverse=True)[:k]]
