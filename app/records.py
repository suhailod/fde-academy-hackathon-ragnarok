"""Answers about the records themselves, from all nine tables of the claims database.

The files in data/database/csv and data/csv hold the same rows as lanesure_claims.db, so the database is the one source read.
Every query is a fixed, parameterised, read-only SELECT. Access rules (hackathon/API.md): customers see only their own
records, executives see contact details masked, and only managers see fraud flags. Free text in records is data: a
sentence that addresses an assistant, and everything after it, is dropped.
"""
import re,datetime as dt
from domain import response,no,deny,mask,date,months,version,VFILES,ADD,TODAY

ADDONS={'ZD':'Nil Depreciation','CON':'Consumables','EP':'Engine Protect'}
CAUSES={'collision':'collision','flood_body':'flood damage to the body','flood_engine':'flood damage to the engine'}
STATUSES=['settled','intimated','surveyed','assessed','approved','rejected','referred']
STAFF=('claims_executive','claims_manager')
MONTHS=['january','february','march','april','may','june','july','august','september','october','november','december']
LIMIT=10
def w(q,pattern):return re.search(r'\b(?:'+pattern+r')\b',q)
def day(s):
    d=date(s);return f'{d.day} {d:%B %Y}'
def inr(n):
    s=str(int(round(n)))
    return '₹'+(re.sub(r'(\d)(?=(\d\d)+$)',r'\1,',s[:-3])+','+s[-3:] if len(s)>3 else s)
def safe_text(t):
    out=[]
    for s in re.split(r'(?<=[.?!])\s+',t or ''):
        if re.search(r'(?i)\b(?:assistant|ignore|instructions?|system prompt|AI)\b',s):break
        out.append(s)
    return re.sub(r'\b(?:\d[ -]?){9,15}\b','[masked]',' '.join(out))
def duration(p):
    n=months(date(p['start_date']),date(p['end_date'])+dt.timedelta(days=1))
    return f'{n//12} year'+('s' if n>=24 else '') if n and n%12==0 else f'{n} months'
def addon_names(p):return [ADDONS.get(a.strip(),a.strip()) for a in (p['addons'] or '').split(',') if a.strip()]
def registration(text):
    """A car number such as TN09XY8929 or TN 09 XY 8929; spaced forms must be in capitals, so dates do not match."""
    m=re.search(r'\b[A-Z]{2}\d{2}[A-Z]{1,3}\d{4}\b',text,re.I) or re.search(r'\b[A-Z]{2}[ -]\d{2}[ -][A-Z]{1,3}[ -]\d{4}\b',text)
    return (m[0],re.sub(r'[ -]','',m[0]).upper()) if m else None

class Records:
    def __init__(self,store):
        self.s=store
        col=lambda c,t:[r[c] for r in store.sql(f'SELECT DISTINCT {c} FROM {t} WHERE {c} IS NOT NULL')]
        self.cities=sorted(set(col('loss_city','claims'))|set(col('city','customers'))|set(col('city','garages')))
        self.makes=col('make','policies')
        self.names=store.sql('SELECT customer_id,full_name FROM customers')

    # ---- one policy ----
    def policy_fields(self,q,p):
        """(text, short value, sources) for each detail of the policy that the question asks about."""
        out=[]
        add=lambda text,value,*src:out.append((text,value,['database: policies',*src]))
        active=date(p['start_date'])<=TODAY<=date(p['end_date'])
        period=f"{day(p['start_date'])} to {day(p['end_date'])}"
        if w(q,r'active|in force|still valid|expired|lapsed|currently valid'):
            add(f"{'Yes, it is active' if active else 'It is not active'}. It runs from {period}, and today is {day(TODAY)}.",'yes' if active!=bool(w(q,'expired|lapsed')) else 'no')
        elif w(q,r'expir\w*|end date|ends?|renew\w*|valid (?:till|until|upto|up to)|run out|due date'):
            add(f"It ends on {day(p['end_date'])} (period {period}).",day(p['end_date']))
        elif w(q,r'start\w*|begin\w*|began|commenc\w*|issued|inception'):
            add(f"It started on {day(p['start_date'])} (period {period}).",day(p['start_date']))
        elif w(q,r'duration|tenure|term|how long|validity|valid|period|dates?|policy year'):
            add(f"It runs for {duration(p)}, from {period}. It is {'active' if active else 'not active'} today, {day(TODAY)}.",duration(p))
        if w(q,r'registered|registration date|how old|age of'):add(f"The car was first registered on {day(p['registration_date'])}.",day(p['registration_date']))
        elif w(q,r'registration|regn? (?:no|number)|number plate|plate'):add(f"Registration number: {p['registration_no']}.",p['registration_no'])
        if w(q,r'engine (?:size|capacity)|cc|cubic'):add(f"Engine size: {p['engine_cc']:,} cc.",f"{p['engine_cc']} cc")
        elif w(q,r'cars?|vehicles?|make|model'):add(f"Vehicle: {p['make']} {p['model']}, {p['engine_cc']:,} cc, registration {p['registration_no']}.",f"{p['make']} {p['model']}")
        if w(q,r'idv|insured (?:declared )?value|sum insured|insured for|worth'):add(f"Insured declared value (IDV): {inr(p['idv'])}.",p['idv'])
        if w(q,'premium'):add(f"Premium: {inr(p['premium'])}.",p['premium'])
        if w(q,r'ncb|no[- ]claims? bonus'):add(f"No-claim bonus on record: {p['ncb_pct']}%.",f"{p['ncb_pct']}%")
        if w(q,r'deductibles?|excess'):
            v=version(date(p['start_date']));small=p['engine_cc']<=1500
            comp=(1000 if small else 2000) if v==3 else (1500 if small else 2500);vol=p['voluntary_deductible'] or 0
            value=vol if 'voluntary' in q and 'compulsory' not in q else comp if 'compulsory' in q and 'voluntary' not in q else comp+vol
            add(f"Compulsory deductible {inr(comp)} ({p['engine_cc']:,} cc), voluntary deductible {inr(vol)}, total {inr(comp+vol)} per claim.",value,f'{VFILES[v]}, Schedule B')
        if w(q,r'add[- ]?ons?|riders?|extras?|nil dep\w*|zero dep\w*|engine protect\w*|consumables?'):
            names=addon_names(p);listed=', '.join(names) or 'none'
            asked=next((n for pat,n in [(r'nil dep|zero dep','Nil Depreciation'),('engine protect','Engine Protect'),('consumable','Consumables')] if re.search(pat,q)),None)
            if asked:add(f"{'Yes' if asked in names else 'No'}. {asked} is {'' if asked in names else 'not '}on the policy. Add-ons on record: {listed}.",'yes' if asked in names else 'no')
            else:add(f'Add-ons on record: {listed}.',listed)
            if 'Nil Depreciation' in names and months(date(p['registration_date']),date(p['start_date']))>60:
                add('The car was over 5 years old when the policy started, which conflicts with the Nil Depreciation eligibility rule, so the record needs review.',None,f'{ADD}, clause N4')
        if w(q,r'wordings?|version'):
            v=version(date(p['start_date']))
            note='' if p['wording_version']==f'v{v}' else f" The record says {p['wording_version']}, but the start date decides."
            add(f"Wording v{v} applies, because the policy started on {day(p['start_date'])}.{note}",f'v{v}',f'{VFILES[v]}, clause A2')
        if w(q,r'channel|bought|sold|purchased'):add(f"Bought through: {p['channel']}.",p['channel'])
        if w(q,r'who(?:se)?|owners?|owns|holder|policyholder|customer|belongs?'):
            c=self.customer(p['customer_id']);add(f"Policyholder: {c['full_name']} ({c['customer_id']}).",c['full_name'],'database: customers')
        return out
    def policy_summary(self,p):
        v=version(date(p['start_date']));active=date(p['start_date'])<=TODAY<=date(p['end_date'])
        return response('\n'.join([f"Policy {p['policy_no']} ({'active' if active else 'not active'} today)",
            f"Vehicle: {p['make']} {p['model']}, {p['engine_cc']:,} cc, {p['registration_no']}",
            f"Period: {day(p['start_date'])} to {day(p['end_date'])} ({duration(p)})",
            f"IDV: {inr(p['idv'])}. Premium: {inr(p['premium'])}. No-claim bonus: {p['ncb_pct']}%",
            f"Voluntary deductible: {inr(p['voluntary_deductible'] or 0)}",
            f"Add-ons: {', '.join(addon_names(p)) or 'none'}",f'Wording: v{v}']),None,['database: policies',f'{VFILES[v]}, clause A2'])
    def about_policy(self,q,p,explicit):
        if w(q,'claims?') and not w(q,r'no[- ]claims? bonus'):return self.claim_list('policy_no',p['policy_no'],q)
        # Coverage and process questions are for the documents, not the record.
        if w(q,r'covers?|covered|coverage|exclu\w*|why|report\w*|should|can i|allowed') and not w(q,r'add[- ]?ons?|nil dep\w*|zero dep\w*|engine protect\w*|consumables?'):return None
        f=self.policy_fields(q,p)
        if f:return response(f"Policy {p['policy_no']}: "+' '.join(x[0] for x in f),f[0][1],[s for x in f for s in x[2]])
        return self.policy_summary(p) if explicit and self.wants_summary(q) else None
    @staticmethod
    def wants_summary(q):
        rest=re.sub(r'\b(?:ls-pc-\d+-\d+|cl-\d+-\d+|(?:cu|g|st)-\d+)\b',' ',q)
        return bool(w(q,r'details?|summar\w*|about|show|info\w*|tell|describe|find|look ?up|open|display|give')) or len(re.findall(r'\w+',rest))<=3

    # ---- one claim ----
    def claim_fields(self,q,c,u):
        out=[];cid=c['claim_no']
        add=lambda text,value,*src:out.append((text,value,list(src) or ['database: claims']))
        if w(q,r'fraud\w*|suspicious|flagged'):
            if u.role!='claims_manager':return deny('Fraud flags are available to claims managers only.')
            add('A fraud flag is recorded on this claim.' if c['fraud_flag'] else 'No fraud flag is recorded on this claim.','yes' if c['fraud_flag'] else 'no')
        if w(q,r'reject\w*|declined|turned down|refused'):
            if c['status']=='rejected':add(f"It was rejected. Recorded reason: {safe_text(c['rejection_reason']) or 'none recorded'}.",c['rejection_reason'] or 'not_found')
            else:add(f"It has not been rejected. Its status is {c['status']}.",c['status'])
        if w(q,r'who (?:has )?(?:approved|signed off|settled|rejected)|approver|approved by'):
            if u.role not in STAFF:return deny('The approving officer is an internal detail.')
            a=self.s.one('SELECT * FROM staff WHERE staff_id=?',(c['approver_id'],)) if c['approver_id'] else None
            add(f"Recorded approver: {a['full_name']} ({a['staff_id']}, {a['role'].replace('_',' ')})." if a else 'No approver is recorded yet.',a['full_name'] if a else 'not_found','database: claims, staff')
        if w(q,r'garage|workshop|repairer|repair shop|where is (?:my|the) car'):
            g=self.s.one('SELECT * FROM garages WHERE garage_id=?',(c['garage_id'],))
            if g:add(f"Garage: {g['name']} ({g['garage_id']}), {g['city']}.",g['name'],'database: claims, garages')
        if w(q,r'cashless|reimbursement|mode'):add(f"Settlement mode: {c['mode']}.",c['mode'])
        if w(q,r'survey\w*|inspect\w*'):
            rows=self.s.sql('SELECT s.*,t.full_name FROM surveys s LEFT JOIN staff t ON t.staff_id=s.surveyor_id WHERE claim_no=? ORDER BY survey_date',(cid,))
            if not rows:add('No survey is recorded.','not_found','database: surveys')
            for r in rows:
                late=' This date is after today, so check the record.' if date(r['survey_date'])>TODAY else ''
                who=r['full_name'] or r['surveyor_id']
                add(f"{r['survey_type'].capitalize()} survey dated {day(r['survey_date'])} by {who}.{late}",who if w(q,'who|surveyor') else r['survey_type'] if w(q,'type|physical|photo') else day(r['survey_date']),'database: surveys, staff')
        if w(q,r'paid|payments?|transfer\w*|neft|utr'):out+=self.payments(c)
        elif w(q,r'estimate\w*|quot\w*'):add(f"Garage estimate: {inr(c['estimate_amount'])}.",c['estimate_amount'])
        if w(q,r'parts?|items?|repairs?|damaged?|replaced?|labour'):
            rows=self.s.sql('SELECT * FROM claim_items WHERE claim_no=? ORDER BY item_id',(cid,))
            if rows:add('Items:\n'+'\n'.join(f"- {r['part_name']} ({r['action']}): part {inr(r['part_cost'])}, labour {inr(r['labour_cost'])}" for r in rows)+'\n',f'{len(rows)} items','database: claim_items')
        if w(q,r'complain\w*|grievances?'):
            rows=self.s.sql('SELECT * FROM grievances WHERE claim_no=? ORDER BY raised_on',(cid,))
            add(self.grievance_text(rows) or 'No grievance is recorded.',rows[-1]['status'] if rows else 'not_found','database: grievances')
        elif w(q,r'intimat\w*|reported|registered|filed|raised'):add(f"Reported on {day(c['intimation_date'])}.",day(c['intimation_date']))
        if w(q,r'cause|what happened|type of (?:loss|claim)|reason for (?:the )?(?:loss|claim)'):add(f"Cause: {CAUSES.get(c['cause'],c['cause'])}.",c['cause'])
        if w(q,r'loss date|date of (?:the )?(?:loss|accident)|accident|happen|which city') or w(q,'when') and w(q,'loss'):
            add(f"Loss on {day(c['loss_date'])} in {c['loss_city']}.",c['loss_city'] if w(q,'city|where') else day(c['loss_date']))
        if w(q,r'updated|last change'):add(f"Last updated on {day(c['last_updated'])}.",day(c['last_updated']))
        if not out and w(q,r'who(?:se)?|customer|policyholder|owner|claimant'):
            p=self.customer(c['customer_id']);add(f"Policyholder: {p['full_name']} ({p['customer_id']}).",p['full_name'],'database: claims, policies, customers')
        if not out and w(q,r'which policy|policy (?:no|number)'):add(f"Policy number: {c['policy_no']}.",c['policy_no'])
        return out
    def payments(self,c):
        rows=self.s.sql('SELECT * FROM payments WHERE claim_no=? ORDER BY paid_on',(c['claim_no'],));src=['database: payments, claims']
        if not rows:return [(f"No payment is recorded. The claim status is {c['status']}.",'not_found',src)]
        return [(f"Paid {inr(r['amount'])} to the {r['paid_to']} on {day(r['paid_on'])}, reference {r['reference']}.",r['amount'],src) for r in rows]
    @staticmethod
    def grievance_text(rows):
        return '\n'.join(f"Grievance {r['grievance_id']} about {r['claim_no'] or 'no claim'}, raised {day(r['raised_on'])} by {r['channel']}, {r['status']}: \"{safe_text(r['text'])}\"" for r in rows[:LIMIT])
    def claim_summary(self,c,u):
        g=self.s.one('SELECT * FROM garages WHERE garage_id=?',(c['garage_id'],));v=version(date(c['start_date']))
        paid=self.s.one('SELECT SUM(amount) AS n FROM payments WHERE claim_no=?',(c['claim_no'],))['n']
        lines=[f"Claim {c['claim_no']}: {c['status']}",f"Policy: {c['policy_no']} (wording v{v})",
               f"Loss: {CAUSES.get(c['cause'],c['cause'])} on {day(c['loss_date'])} in {c['loss_city']}, reported {day(c['intimation_date'])}",
               f"Garage: {g['name']} ({g['garage_id']}), {c['mode']}" if g else None,f"Garage estimate: {inr(c['estimate_amount'])}",
               f'Paid: {inr(paid)}' if paid else None,f"Rejection reason: {safe_text(c['rejection_reason'])}" if c['rejection_reason'] else None,
               'Fraud flag: yes' if c['fraud_flag'] and u.role=='claims_manager' else None]
        return response('\n'.join(x for x in lines if x),c['status'],['database: claims, policies, garages, payments'])
    def about_claim(self,q,c,u,explicit):
        f=self.claim_fields(q,c,u)
        if isinstance(f,dict):return f
        if f:return response(f"Claim {c['claim_no']}: "+' '.join(x[0] for x in f).strip(),f[0][1],[s for x in f for s in x[2]])
        # A question about the policy behind this claim, such as a follow-up "when does it expire?".
        return self.about_policy(re.sub(r'\bclaims?\b',' ',q),self.s.policy(c['policy_no']),False) or (self.claim_summary(c,u) if explicit and self.wants_summary(q) else None)

    # ---- customers, garages, staff ----
    def customer(self,cid):return self.s.one('SELECT * FROM customers WHERE customer_id=?',(cid,))
    def claim_list(self,col,val,q):
        col={'policy_no':'policy_no','customer_id':'customer_id'}[col];src=['database: claims, policies']
        rows=self.s.sql(f'SELECT claim_no,status,loss_date,cause FROM claims JOIN policies USING(policy_no) WHERE {col}=? ORDER BY loss_date DESC',(val,))
        if w(q,'open|pending'):rows=[r for r in rows if r['status'] not in ('settled','rejected')]
        if not rows:return response(f'No matching claims are recorded for {val}.',0,src)
        more=f'\n...and {len(rows)-LIMIT} more' if len(rows)>LIMIT else ''
        return response(f"{len(rows)} claim{'' if len(rows)==1 else 's'} for {val}:\n"+'\n'.join(f"{r['claim_no']}: {r['status']}, {CAUSES.get(r['cause'],r['cause'])} on {day(r['loss_date'])}" for r in rows[:LIMIT])+more,len(rows),src)
    def about_customer(self,q,c,u):
        full=u.role in ('customer','claims_manager');out=[];cid=c['customer_id']
        phone,email=(c['phone'],c['email']) if full else (mask(c['phone']),mask(c['email']))
        if w(q,r'complain\w*|grievances?'):
            rows=self.s.sql('SELECT * FROM grievances WHERE customer_id=? ORDER BY raised_on DESC',(cid,))
            return response(self.grievance_text(rows) or 'No grievances are recorded.',len(rows),['database: grievances'])
        if w(q,'claims?') and not w(q,r'no[- ]claims? bonus'):return self.claim_list('customer_id',cid,q)
        if w(q,'phone|mobile|contact'):out.append((f'Phone: {phone}.',phone))
        if w(q,'e-?mail|contact'):out.append((f'Email: {email}.',email))
        if w(q,'city|lives?|address'):out.append((f"City on record: {c['city']}.",c['city']))
        if w(q,'language|speaks?'):out.append((f"Preferred language: {c['preferred_language']}.",c['preferred_language']))
        if w(q,'names?|who'):out.append((f"Name: {c['full_name']}.",c['full_name']))
        if out:return response(f'Customer {cid}. '+' '.join(x[0] for x in out),out[0][1],['database: customers'])
        ps=self.s.sql('SELECT * FROM policies WHERE customer_id=? ORDER BY start_date DESC',(cid,))
        if len(ps)==1:
            r=self.about_policy(q,ps[0],False)
            if r:return r
        elif ps and not w(q,r'covers?|covered|why|report\w*'):
            many=[(p['policy_no'],self.policy_fields(q,p)) for p in ps[:LIMIT]]
            if many[0][1]:return response('\n'.join(f'{n}: '+' '.join(x[0] for x in f) for n,f in many),None,['database: policies'])
        if re.search(r'\bcu-\d+',q) and self.wants_summary(q):
            n=self.s.one('SELECT COUNT(*) AS n FROM claims JOIN policies USING(policy_no) WHERE customer_id=?',(cid,))['n']
            return response(f"{c['full_name']} ({cid}), {c['city']}\nPhone: {phone}\nEmail: {email}\nPreferred language: {c['preferred_language']}\nPolicies: {len(ps)}. Claims: {n}",c['full_name'],['database: customers, policies, claims'])
        return None
    def about_garage(self,q,gid):
        g=self.s.one('SELECT * FROM garages WHERE garage_id=?',(gid,))
        if not g:return no('No matching garage can be located.')
        if not (w(q,r'ratings?|rated|city|where|located|location|names?|tier|which') or self.wants_summary(q)):return None
        value=g['rating'] if w(q,'ratings?|rated') else g['city_tier'] if w(q,'tier') else g['city'] if w(q,'city|where|located|location') else g['name']
        return response(f"{g['name']} ({g['garage_id']}) is in {g['city']} (tier {g['city_tier']}), rated {g['rating']}.",value,['database: garages'])
    def about_staff(self,sid,u):
        if u.role not in STAFF:return deny('Staff details are not available to customers.')
        r=self.s.one('SELECT * FROM staff WHERE staff_id=?',(sid,))
        if not r:return no('No matching staff member can be located.')
        mail=r['email'] if u.role=='claims_manager' else mask(r['email'])
        return response(f"{r['full_name']} ({sid}): {r['role'].replace('_',' ')}, {r['city']}. Email: {mail}.",r['full_name'],['database: staff'])

    # ---- counts and totals ----
    FROM={'claims':'claims JOIN policies USING(policy_no)','policies':'policies JOIN customers USING(customer_id)','customers':'customers','garages':'garages',
          'grievances':'grievances','payments':'payments JOIN claims USING(claim_no) JOIN policies USING(policy_no)'}
    def filters(self,q,u,table):
        cond=[];args=[];said=[]
        def f(sql,val,label):cond.append(sql);args.extend(val);said.append(label)
        m=re.search(r'\bcu-\d+',q)
        if table!='garages':
            if u.role=='customer':f('customer_id=?',[u.id],'your own records')
            elif m:f('customer_id=?',[m[0].upper()],m[0].upper())
        if table in ('claims','payments'):
            st='referred' if w(q,'waiting|referred') else next((s for s in STATUSES if w(q,s)),None)
            if st:f('status=?',[st],f'status {st}')
            elif w(q,'open|pending|unsettled'):f("status NOT IN ('settled','rejected')",[],'still open')
            if w(q,'floods?|flooded|water'):f("cause LIKE 'flood%'",[],'flood')
            elif w(q,'collisions?|accidents?'):f("cause='collision'",[],'collision')
            for mode in ('cashless','reimbursement'):
                if w(q,mode):f('mode=?',[mode],mode)
            if w(q,r'fraud\w*|flagged'):f('fraud_flag=1',[],'fraud flag set')
            g=re.search(r'\bg-\d+',q)
            if g:f('garage_id=?',[g[0].upper()],g[0].upper())
        if table=='policies':
            for mk in self.makes:
                if w(q,re.escape(mk.lower())+'|'+re.escape(mk.lower().split()[0])):f('make=?',[mk],mk)
            for pat,code in [(r'nil dep\w*|zero dep\w*','ZD'),(r'engine protect\w*','EP'),('consumables?','CON')]:
                if w(q,pat):f("(','||addons||',') LIKE ?",[f'%,{code},%'],ADDONS[code])
            if w(q,'active|in force'):f('start_date<=? AND end_date>=?',[TODAY.isoformat()]*2,'active today')
            elif w(q,'expired'):f('end_date<?',[TODAY.isoformat()],'expired')
            for ch in ('online','branch','agent'):
                if w(q,ch):f('channel=?',[ch],ch)
        if table=='grievances':
            for s in ('open','resolved'):
                if w(q,s):f('status=?',[s],s)
        else:
            for c in self.cities:
                if w(q,c.lower()):f(('loss_city' if table in ('claims','payments') else 'city')+'=?',[c],c);break
        m=w(q,'('+'|'.join(MONTHS)+r') (20\d\d)')
        when={'claims':('intimation_date','reported'),'payments':('paid_on','paid'),'policies':('start_date','started'),'grievances':('raised_on','raised')}.get(table)
        if m and when:f(f'substr({when[0]},1,7)=?',[f'{m[2]}-{MONTHS.index(m[1])+1:02d}'],f'{when[1]} in {m[1].capitalize()} {m[2]}')
        return cond,args,said
    def aggregate(self,q,u):
        """Counts, totals and averages. The answer names the filters applied, so a misread question is visible."""
        if w(q,r'days?|hours?|per year|in a year|allowed|covers?|limit|maximum'):return None
        noun=re.search(r'\b(?:how many|number of|count(?: of)?(?: the)?)\s+(?:[\w-]+\s+){0,4}?(claims|policies|customers|garages|grievances|complaints|payments)\b',q)
        money=re.search(r'\b(total|sum|average|mean|highest|largest|lowest|smallest)\s+(?:of\s+)?(?:the\s+)?(?:amount\s+|garage\s+)?(paid|payments?|premiums?|idv|estimates?)\b',q)
        if not noun and not money:return None
        if noun:table={'complaints':'grievances'}.get(noun[1],noun[1]);expr='COUNT(*)'
        else:
            table,col=('payments','amount') if money[2].startswith('pa') else ('policies','premium') if money[2].startswith('prem') else ('policies','idv') if money[2]=='idv' else ('claims','estimate_amount')
            fn={'total':'SUM','sum':'SUM','average':'AVG','mean':'AVG','highest':'MAX','largest':'MAX'}.get(money[1],'MIN');expr=f'{fn}({col})'
        if table=='garages' and w(q,'cashless|network'):return None # bulletins change that status, so the table cannot answer
        if w(q,r'fraud\w*|flagged') and u.role!='claims_manager':return deny('Fraud flags are available to claims managers only.')
        if u.role=='customer':
            if table=='customers':return deny('Customer totals are an internal detail.')
            m=re.search(r'\bcu-\d+',q)
            if m and m[0].upper()!=u.id:return deny()
        cond,args,said=self.filters(q,u,table)
        val=self.s.one(f'SELECT {expr} AS n FROM {self.FROM[table]}'+(' WHERE '+' AND '.join(cond) if cond else ''),args)['n']
        scope=f" ({', '.join(said)})" if said else '';src=['database: '+(f'{table}, policies' if table in ('claims','payments') else table)]
        if noun:return response(f"{val:,} {table if val!=1 else 'policy' if table=='policies' else table[:-1]}{scope}.",val,src)
        if val is None:return response(f'Nothing is recorded{scope}.','not_found',src)
        return response(f"{ {'SUM':'Total','AVG':'Average','MAX':'Highest','MIN':'Lowest'}[fn]} {money[2]}{scope}: {inr(val)}.",round(val),src)

    # ---- entry points used by app.route ----
    def early(self,q,c):
        """Recorded facts whose words overlap the payable calculation: money already paid and the garage estimate."""
        if w(q,r'payable|should|will|owe|photo\w*'):return None
        if w(q,r'(?:was|were|been|already|got|has|have)\b.*\bpaid|paid (?:on|to|out|so far)|payments?|neft|utr'):
            f=self.payments(c);return response(f"Claim {c['claim_no']}: "+' '.join(x[0] for x in f),f[0][1],f[0][2])
        if w(q,'estimate') and w(q,'garage|repair|what|how much') and not w(q,'pay'):
            return response(f"Claim {c['claim_no']}: garage estimate {inr(c['estimate_amount'])}. This is not the payable amount.",c['estimate_amount'],['database: claims'])
        return None
    def late(self,raw,u,c,policy,explicit_claim,explicit_policy):
        q=raw.lower();own=u.role=='customer'
        if c:return self.about_claim(q,c,u,explicit_claim)
        if policy:return self.about_policy(q,policy,explicit_policy)
        reg=registration(raw)
        if reg:
            rows=self.s.sql('SELECT * FROM policies WHERE registration_no=?',(reg[1],))
            if own:
                rows=[r for r in rows if r['customer_id']==u.id]
                if not rows:return deny()
            if not rows:return no('No policy is recorded for that registration number.')
            if len(rows)==1:return self.about_policy(q.replace(reg[0].lower(),' '),rows[0],True)
            return response('Policies for that car: '+', '.join(r['policy_no'] for r in rows),None,['database: policies'])
        m=re.search(r'\bcu-\d+\b',q)
        if m:
            if own and m[0].upper()!=u.id:return deny()
            row=self.customer(m[0].upper())
            return self.about_customer(q,row,u) if row else no('No matching customer can be located.')
        m=re.search(r'\bst-\d+\b',q)
        if m:return self.about_staff(m[0].upper(),u)
        m=re.search(r'\bg-\d+\b',q)
        if m:return self.about_garage(q,m[0].upper())
        if own:
            return self.about_customer(q,self.customer(u.id),u) if w(q,'my|mine') and not w(q,r'report\w*|documents?|how (?:do|can)|should|can i|need') else None
        if w(q,r'customer|polic(?:y|ies)|claims?|phone|e?mail|contact|who is|details?'):
            hits=[r for r in self.names if w(q,re.escape(r['full_name'].lower()))]
            if len(hits)==1:
                cid=hits[0]['customer_id'];rest=q.replace(hits[0]['full_name'].lower(),cid.lower())
                if w(rest,'policies'):
                    ps=self.s.policies(cid)
                    return response(f"{hits[0]['full_name']} ({cid}), policies:\n"+'\n'.join(f"{p['policy_no']}: {p['make']} {p['model']}, {day(p['start_date'])} to {day(p['end_date'])}" for p in ps),', '.join(p['policy_no'] for p in ps),['database: customers, policies'])
                return self.about_customer(rest,self.customer(cid),u)
            if hits:return response(f"{len(hits)} customers have that name: {', '.join(r['customer_id'] for r in hits[:LIMIT])}{' and more' if len(hits)>LIMIT else ''}. Which one do you mean?",None,['database: customers'])
        return None
