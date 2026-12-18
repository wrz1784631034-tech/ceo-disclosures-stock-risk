"""Offline RP headline prioritization. Run with no arguments for all saved months,
or pass 2026-11 for one month. No network, no changes to original downloads.
Keep all outputs local. Review a cluster representative first. Expand uncertain
clusters using Group in Audit.csv. Decisions belong in a separate file by Key.
"""
import re, csv, gzip, sys, hashlib, random
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime
ROLE=r'\b(ceos?|chief exec(utive)?s?|chair(man|woman|person)?|president|co[- ]?founder|founder|managing director|executive|company boss|tycoon|billionaire|company chief|bank boss|businessman|businesswoman)\b'
CEO=r'\b(ceos?|chief exec(utive)?s?)\b'
HIGH=r'\b(extra[- ]?marital|infidelity|adultery|mistress|love affair with (an? )?(aide|employee|staffer)|(romantic|sexual|intimate|consensual|undisclosed|inappropriate|improper|secret|workplace|office) relationships?|(dating|relationship with) (an? |the )?(employee|colleague|staffer|subordinate|co-worker|coworker|consultant))\b'
REL=r'\b(affair|affairs with|romance|lover|girlfriend|boyfriend|tryst|love triangle|cheating scandal|personal relationship|fraterni[sz]ation|relationship policy|relationship with|dating)\b'
CONTEXT=r'\b(divorc\w*|personal misconduct|personal conduct|sexual misconduct|inappropriate conduct)\b'
rx=[re.compile(x,re.I) for x in [ROLE,CEO,HIGH,REL,CONTEXT]]
known=re.compile(r'\b(lloyds|horta.os[oó]rio|continental resources|harold hamm|johnson controls?|molinaroli|i[ -]?gate|phaneesh murthy|norfolk southern|alan shaw|nvidia|jensen huang|amazon|bezos|wwe|vince mcmahon|wpp|martin sorrell|aviva|andrew moss|est[eé]e lauder|william lauder|wynn resorts|steve wynn|stephen (a. )?wynn|boeing|stonecipher|google|eric schmidt)\b',re.I)
def screen(title):
    role,ceo,high,rel,context=[bool(x.search(title)) for x in rx]
    if ceo and (high or rel): return '1 CEO relationship'
    if role and (high or rel): return '2 Other role'
    if high: return '3 Specific phrase'
    if role and context: return '4 Context only'
    return '5 Check SQL match'

def rxp(p): return re.compile(r'\b(?:'+p+r')\b',re.I)
friend=rxp(r'friendships?|friends?|platonic')
weak=rxp(r'dating (?:back|to|apps?|sites?|platforms?)|family affair|state of affairs|love affair with (?:the|a|an|technology|investing|stocks)|relationship with (?:its|the|our|their|customers?|investors?|shareholders?|suppliers?|government|china|india|russia|banks?|partners?)|film|movie|tv series|reality show')
strong=rxp(r'extra[- ]?marital|infidelity|adultery|mistress|affair|affairs with|romance|tryst|love triangle|cheating scandal|fraterni[sz]ation|girlfriend|boyfriend|lover')
job=rxp(r'employee|staffer|subordinate|co-?worker|aide|intern|colleague|consultant|assistant|vendor|staff|workplace|office|contractor')
action=rxp(r'resign\w*|steps? down|fired|oust\w*|terminat\w*|dismiss\w*|suspend\w*|board probe|ethics|code of conduct|investigat\w*|misconduct')
business=rxp(r'company|board|firm|director|employer|business|manager|boss|banker|senior officer|leadership|corporate|shareholders?|investors?')
def norm(t):return re.sub(r'[\W_]+',' ',t.casefold()).strip()
def key(t):return hashlib.sha256(t.encode()).hexdigest()[:20]
def safe(t):return "'"+t if t.lstrip().startswith(('=','+','-','@')) else t

explicit=rxp(r'affair|extra[- ]?marital|adultery|infidelity|mistress')
alternative=rxp(r'boss|company head|chief|managing partner')
def decide(t):
    role,ceo,high,rel,ctx=[bool(x.search(t)) for x in rx]
    evidence=high or bool(strong.search(t))
    workplace=bool(job.search(t))
    consequence=bool(action.search(t))
    # Soft negatives never veto explicit allegations or employment signals.
    if (friend.search(t) or weak.search(t)) and not (high or workplace or consequence or strong.search(t)):
        return 'C','possible idiom, friendship or nonpersonal use'
    if ceo and (evidence or (rel and (workplace or consequence))):return 'A','CEO plus relationship signal'
    if (role or alternative.search(t)) and explicit.search(t) and not weak.search(t):return 'A','leadership with explicit term'
    if role and (evidence or rel) and (workplace or consequence):return 'A','leadership plus workplace or governance signal'
    if high and (workplace or business.search(t)) and consequence:return 'A','workplace and governance signal'
    if (role or alternative.search(t)) and explicit.search(t) and not weak.search(t):return 'A','leadership with explicit term'
    if role and (evidence or ctx or workplace or consequence):return 'B','leadership context'
    if high and (workplace or consequence or business.search(t)):return 'B','possible company connection'
    if ceo:return 'B','ambiguous CEO mention'
    return 'C','weak role or relationship context'

def collect(p):
    g={}
    with gzip.open(p,'rt',encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            t=r['headline'].strip()
            if not t:continue
            d=r['rpa_date_utc'][:10]
            k=key(d[:7]+'|'+norm(t))
            a=g.setdefault(k,dict(k=k,t=t,day=d,ids=set(),stories=set(),names=set()))
            if d<a['day']:a.update(day=d,t=t)
            if r.get('rp_entity_id'):a['ids'].add(r['rp_entity_id'])
            if r.get('rp_story_id'):a['stories'].add(r['rp_story_id'])
            if r.get('entity_name'):a['names'].add(r['entity_name'])
    return g

def classify(g):
    # Only infer overlap for a heavily covered prior name with a dominant tag.
    buckets=defaultdict(list)
    for a in g.values():
        m=known.search(a['t'])
        if m:buckets[m.group().casefold()].append(a)
    tags=set()
    for rows in buckets.values():
        top=Counter(x for a in rows for x in a['ids']).most_common(2)
        if len(rows)>=20 and top and top[0][1]>=0.8*len(rows) and (len(top)==1 or top[0][1]>=1.5*top[1][1]):
            tags.add(top[0][0])
    for a in g.values():
        t=a['t']
        tier,why=decide(t)
        a.update(base=tier,reason=why,old=screen(t)[0],tier=tier)
        if known.search(t):a.update(tier='K',reason='prior name only, verify same event')
        elif tags & a['ids']:a.update(tier='T',reason='overlapping tag only, verify separately')
    return g

def cluster(g):
    # Keep separate titles unless a shared entity, close dates and high token overlap agree.
    groups=defaultdict(list)
    index=defaultdict(set)
    for a in sorted(g.values(),key=lambda z:(z['day'],z['k'])):
        tokens=set(norm(a['t']).split())
        a['tokens']=tokens
        candidates=set()
        for eid in (a['ids'] if a['tier']!='K' else ()):candidates.update(index[a['tier'],a['base'],eid])
        best=(0,'')
        for k in candidates:
            b=g[k]
            if abs(int(a['day'][-2:])-int(b['day'][-2:]))>3:continue
            if min(len(tokens),len(b['tokens']))<5:continue
            sim=len(tokens&b['tokens'])/len(tokens|b['tokens'])
            if sim>=.80:best=max(best,(sim,k))
        group=best[1] or a['k']
        if not best[1] and a['tier']!='K':
            for eid in a['ids']:index[a['tier'],a['base'],eid].add(group)
        a['group']=group
        groups[group].append(a)
    return groups

def process(p):
    g=classify(collect(p))
    groups=cluster(g)
    return g,groups
def select(g,groups,month):
    chosen={k:'Priority' for k in groups if g[k]['tier']=='A'}
    rng=random.Random(month+'-RP01')
    # Monthly quality checks cover every nonpriority stratum, including known-name matches.
    for tier,n in [('B',2),('C',2),('T',3),('K',2)]:
        pool=sorted(k for k in groups if g[k]['tier']==tier)
        for k in rng.sample(pool,min(n,len(pool))):chosen[k]='Spot check '+tier
    return chosen

def export(files,dest):
    from contextlib import ExitStack
    dest.mkdir(parents=True,exist_ok=False)
    with ExitStack() as stack:
        def output(filename,fields):
            f=stack.enter_context((dest/filename).open('x',encoding='utf-8-sig',newline=''))
            w=csv.writer(f)
            w.writerow(fields)
            return w
        fields=['Task','Tier','Reason','Group','Key','First UTC in month','Headline','Tagged entities (verify)','Story IDs','Group size','Decision','Notes']
        queue=output('Start_here.csv',fields)
        audit=output('Audit.csv',fields)
        summary=output('Counts.csv',['Month','Total','Prior name K','Tag only T','Priority A','Secondary B','Low C','Priority representatives','Spot checks','Friend or friendship'])
        for p in files:
            month=p.name[:7]
            g,groups=process(p)
            chosen=select(g,groups,month)
            counts=Counter(a['tier'] for a in g.values())
            n=sum(v=='Priority' for v in chosen.values())
            summary.writerow([month,len(g),*[counts[k] for k in 'KTABC'],n,len(chosen)-n,sum(bool(friend.search(a['t'])) for a in g.values())])
            for k in sorted(groups,key=lambda k:(chosen.get(k,'zzz'),g[k]['day'],k)):
                for a in groups[k]:
                    task=chosen.get(k,'Reserve') if a['k']==k else 'Similar headline'
                    row=[task,a['tier'],a['reason'],k,a['k'],a['day'],safe(a['t']),safe(' | '.join(sorted(a['names']))[:30000]),len(a['stories']),len(groups[k]),'','']
                    audit.writerow(row)
                    if k in chosen and a['k']==k:queue.writerow(row)
            print(month,len(g),'groups,',n,'priority +',len(chosen)-n,'checks',flush=True)
    print('Private review folder:',dest)
if __name__=='__main__':
    root=Path.home()/'RP_WRDS'/'History_01'
    if len(sys.argv)>2 or (len(sys.argv)==2 and not re.fullmatch(r'\d{4}-\d\d',sys.argv[1])):raise SystemExit('Use YYYY-MM or no arguments.')
    files=sorted(root.glob((sys.argv[1] if len(sys.argv)==2 else '????-??')+'.csv.gz'),reverse=True)
    if not files:raise SystemExit('No completed checkpoints found.')
    export(files,root/('Triage_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')))
