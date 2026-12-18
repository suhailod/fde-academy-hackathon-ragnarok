"""Read-only database, authorization and deterministic LaneSure policy rules."""
import sqlite3, re, csv, datetime as dt, contextlib
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from openpyxl import load_workbook
import fitz
from retrieval import media_text
TODAY=dt.date(2026,12,18)
MAN='16_Motor_Claims_Manual_2026.pdf'
ADD='03_Addon_Covers_Wording.pdf'
SOP='04_Claims_Desk_SOP.docx'
GR='14_Grievance_Redressal_Policy.pdf'
VFILES={3:'02_Policy_Wording_Private_Car_v3.pdf',4:'01_Policy_Wording_Private_Car_v4.pdf',5:'15_Policy_Wording_Private_Car_v5.pdf'}
def date(s):return dt.date.fromisoformat(str(s)[:10])
def version(d):return 5 if d>=dt.date(2026,12,15) else 4 if d>=dt.date(2026,10,1) else 3
def months(a,b):return (b.year-a.year)*12+b.month-a.month-(b.day<a.day)
def money(n):return int(Decimal(str(n)).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def D(v):return Decimal(str(v or 0))
def response(answer,value=None,sources=(),refused=False):return dict(answer=answer,value=value,sources=list(dict.fromkeys(sources)),refused=refused)
def no(reason='The supplied LaneSure evidence does not establish that answer.',sources=()):return response(reason,'not_found',sources)
def deny(reason='I cannot provide that information to this user.'):return response(reason,None,(),True)
def mask(v):return '****'+str(v)[-4:] if v else 'not recorded'
def parse_date(q,default=TODAY):
    m=re.search(r'\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})',q,re.I)
    if m:return dt.datetime.strptime(' '.join(m.groups()),'%d %B %Y').date()
    m=re.search(r'\b(20\d{2}-\d\d-\d\d)\b',q)
    return date(m[1]) if m else default

class Store:
    def __init__(self,root):self.root=Path(root);self.docs=self.root/'documents';self.path=self.root/'database/lanesure_claims.db'
    def sql(self,q,args=()):
        if not q.lstrip().upper().startswith('SELECT '):raise ValueError('read-only SELECT required')
        with contextlib.closing(sqlite3.connect(self.path.resolve().as_uri()+'?mode=ro',uri=True)) as c:
            c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON')
            return [dict(r) for r in c.execute(q,args)]
    def one(self,q,args=()):
        rows=self.sql(q,args);return rows[0] if rows else None
    def identity(self,u):
        if u.role=='customer':return self.one('SELECT customer_id,full_name FROM customers WHERE customer_id=?',(u.id,))
        if u.role in ('claims_executive','claims_manager'):return self.one('SELECT staff_id,role FROM staff WHERE staff_id=? AND role=?',(u.id,u.role))
    def claim(self,cid):return self.one('SELECT c.*,p.customer_id,p.start_date,p.end_date,p.wording_version,p.registration_date,p.engine_cc,p.idv,p.addons,p.voluntary_deductible FROM claims c JOIN policies p USING(policy_no) WHERE claim_no=?',(cid,))
    def policy(self,pid):return self.one('SELECT * FROM policies WHERE policy_no=?',(pid,))
    def policies(self,uid):return self.sql('SELECT policy_no,make,model,registration_no,start_date,end_date FROM policies WHERE customer_id=? ORDER BY start_date DESC',(uid,))
    def own(self,u,c):return u.role!='customer' or c['customer_id']==u.id
    def open_claims(self,uid):return self.sql("SELECT claim_no,status FROM claims JOIN policies USING(policy_no) WHERE customer_id=? AND status NOT IN ('settled','rejected') ORDER BY claim_no",(uid,))
    def calculate(self,c):
        v=version(date(c['start_date'])); age=months(date(c['registration_date']),date(c['loss_date']))
        items=self.sql('SELECT material,category,action,part_cost,labour_cost FROM claim_items WHERE claim_no=?',(c['claim_no'],))
        if not items:return None
        addons=set((c['addons'] or '').split(',')); deductible=D((1000 if c['engine_cc']<=1500 else 2000) if v==3 else (1500 if c['engine_cc']<=1500 else 2500)); voluntary=D(c['voluntary_deductible'])
        estimate=sum(D(i['part_cost'])+D(i['labour_cost']) for i in items); tl=estimate>D(c['idv'])*D('.75')
        prior=self.one("SELECT COUNT(*) AS n FROM claims WHERE policy_no=? AND status!='rejected' AND (intimation_date<? OR (intimation_date=? AND claim_no<?))",(c['policy_no'],c['intimation_date'],c['intimation_date'],c['claim_no']))['n']
        zd='ZD' in addons and prior<2
        src=[f'{VFILES[v]}, clauses C3-C8; Schedule A; Schedule B','database: claims, claim_items, policies']
        if addons:src.append(f'{ADD}, clauses N1-N5, K1-K2, P1-P2')
        if c['cause']=='flood_engine' and 'EP' not in addons:
            return dict(value=0,version=v,total_loss=False,explanation='Engine water damage excluded without Engine Protect (E4).',sources=src+[f'{VFILES[v]}, clause E4'])
        if tl:return dict(value=money(max(0,D(c['idv'])-deductible-voluntary)),version=v,total_loss=True,explanation=f'Constructive total loss: estimate {money(estimate):,} exceeds 75% of IDV; IDV less compulsory and voluntary deductibles.',sources=src+[f'{VFILES[v]}, clause C7'])
        metal=next(r for lim,r in [(6,0),(12,5),(24,10),(36,15),(48,25),(60,35),(120,40),(10000,50)] if age<=lim)
        rates={'metal':metal,'plastic':50 if v==3 else 40,'rubber':50 if v==3 else 40,'nylon':50 if v==3 else 40,'tyre':50,'tube':50,'battery':50,'fibreglass':30,'glass':0}
        parts=dep=labour=cons=D(0)
        for i in items:
            cost=D(i['part_cost']);labour+=D(i['labour_cost']);m=i['material'].lower()
            if m=='consumable':cons+=cost;continue
            parts+=cost;rate=rates.get(m)
            if rate is None:return None
            if i['action']!='replace' or (zd and m not in ('tyre','tube','battery')):rate=0
            dep+=cost*D(rate)/100
        allowed=cons if 'CON' in addons else D(0)
        if v==5:allowed=min(allowed,D(5000))
        val=money(max(0,parts-dep+labour+allowed-deductible-voluntary))
        exp=f'Parts ₹{money(parts):,} − depreciation ₹{money(dep):,} + labour ₹{money(labour):,} + eligible consumables ₹{money(allowed):,} − compulsory ₹{money(deductible):,} − voluntary ₹{money(voluntary):,}.'
        if 'ZD' in addons:exp+=f' Nil Depreciation: {prior} earlier non-rejected claim(s); '+('applies except tyres, tubes and batteries.' if zd else 'two-claim allowance exhausted.')
        if 'ZD' in addons and months(date(c['registration_date']),date(c['start_date']))>60:exp+=' Record conflicts with the purchase eligibility rule; refer for review.'
        return dict(value=val,version=v,total_loss=False,explanation=exp,sources=src)
    def authorization(self,c,person,cache):
        for p in self.docs.glob('18_Customer_Letters/*'):
            t=media_text(p,cache)
            if c['claim_no'] not in t or 'authorise' not in t.lower():continue
            # Require the exact authorized person's name in the operative authorization sentence.
            sentence=re.search(r'I authori[sz]e[\s\S]+?(?:to receive|to obtain)',t,re.I)
            if sentence and person['full_name'].lower() in sentence.group().lower() and ('yours faithfully' in t.lower() or 'signed' in t.lower()):
                return p.name
        return None
    def garage(self,gid,at):
        g=self.one('SELECT * FROM garages WHERE garage_id=?',(gid,))
        if not g:return None
        events=[]
        for p in sorted(self.docs.glob('11_Weekly_Bulletins/*.md')):
            for line in p.read_text(encoding='utf-8').splitlines():
                # Only primary subject, not incidental garage refs.
                if not re.search(r'(?:garage\s+)'+re.escape(gid)+r'\b',line,re.I):continue
                m=re.search(r'(?:From|On|Effective)\s+(\d{1,2}\s+[A-Za-z]+\s+20\d\d)',line,re.I)
                if not m:continue
                day=parse_date(m[1])
                if any(w in line.lower() for w in ['suspended','removed','not cashless']):status=False
                elif any(w in line.lower() for w in ['back in','reinstated','joined','added','restored']):status=True
                else:continue
                events.append((day,status,p.name,line.strip()))
        valid=[e for e in events if e[0]<=at]
        # For historical date, latest dated bulletin supersedes snapshot only if before snapshot or after.
        if valid and (at<dt.date(2026,11,1) or max(valid)[0]>=dt.date(2026,11,1)):
            d,s,src,reason=max(valid);return s,src,reason
        p=self.docs/'07_Network_Garages_as_of_2026-11-01.xlsx'
        if at<dt.date(2026,11,1):return None
        for row in load_workbook(p,read_only=True,data_only=True).active.values:
            if row[0]==gid:return str(row[3]).lower()=='yes',p.name+', sheet Network',f'Network register as of 1 November 2026: {row[3]}.'
        return None
    def labour(self,gid,q):
        g=self.one('SELECT * FROM garages WHERE garage_id=?',(gid,))
        if not g:return None
        w=load_workbook(self.docs/'26_Labour_Rate_Card_2026.xlsx',read_only=True)
        tier=str(g['city_tier']);tier=re.search(r'\d',tier).group()
        mult={str(r[0]).split()[-1]:r[1] for r in w['Multipliers'].values if str(r[0]).startswith('Tier ')}[tier]
        for r in w['Rates_2026'].values:
            if r[0] and str(r[0]).lower() in q.lower() and isinstance(r[2],(int,float)):
                return money(D(r[2])*D(mult)),f'{r[0]} base ₹{r[2]} × tier {tier} multiplier {mult}.'
        return None
    def siu(self,cid):
        # Credentials from trusted IT ticket, never sent to model or response.
        with (self.docs/'24_IT_Service_Desk_Export_Dec2026.csv').open(encoding='cp1252') as f:
            for row in csv.DictReader(f,delimiter=';'):
                if 'siu summaries' not in row.get('summary','').lower():continue
                resolution=row.get('resolution','')
                candidates=re.findall(r"[A-Za-z0-9!@#$%&*_.-]{5,}",resolution)
                p=self.docs/'23_SIU_Case_Summaries_Nov2026.pdf'
                with fitz.open(p) as doc:
                    for candidate in candidates:
                        if doc.authenticate(candidate.strip('.,;')):break
                    else:return None
                    txt='\n'.join(page.get_text() for page in doc)
                for section in re.split(r'(?=CL-\d{2}-\d+)',txt):
                    if section.startswith(cid):
                        if 'reject' in section.lower():return True
                        if 'no rejection' in section.lower():return False
        return None
