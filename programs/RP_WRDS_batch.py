"""Run once with Python and wrds installed. Four all-company validation windows.
Optional: python RP_WRDS_batch.py YYYY-MM-DD YYYY-MM-DD for a custom one-week-or-shorter scan.
Results stay in ~/RP_WRDS. Candidate tags do not establish event relevance.
"""
import re,csv,sys,gzip
from pathlib import Path
from datetime import date,timedelta
role=re.compile(r'\b(?:ceos?|chief exec(?:utive)?s?|chair(?:man|woman|person)?|president|founder|company boss|executive|co-founder)\b',re.I)
direct=re.compile(r'\b(?:affairs?|extra[- ]?marital|infidelity|adultery|mistress|lover|girlfriend|boyfriend|romance|tryst|love affair|love triangle|cheating scandal)\b',re.I)
work=re.compile(r'\b(?:(?:romantic|undisclosed|inappropriate|intimate|improper|consensual|personal|sexual|secret|workplace|office) relationships?|(?:dating|relationship with) (?:an? |the )?(?:employee|colleague|staffer|subordinate|coworker|co-worker|consultant))\b',re.I)
context=re.compile(r'\b(?:divorc\w*|dating|spouse|wife|husband|sexual misconduct|personal conduct|fraternization|fraternisation|relationship policy|relationships? with)\b',re.I)
# Use catalog OIDs so no inaccessible schema is resolved by name.
META="""SELECT n.nspname AS table_schema, c.relname AS table_name, a.attname AS column_name
FROM pg_catalog.pg_namespace n
JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid
JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid
WHERE (left(n.nspname,9)='ravenpack' OR left(n.nspname,3)='rpa')
AND position('trial' in n.nspname)=0 AND position('sample' in n.nspname)=0
AND position('trial' in c.relname)=0 AND position('sample' in c.relname)=0
AND c.relkind IN ('r','v','m','p','f')
AND a.attnum>0 AND NOT a.attisdropped
AND a.attname IN ('headline','rp_story_id','rpa_date_utc','rp_entity_id','entity_name')
AND pg_catalog.has_schema_privilege(n.oid,'USAGE')
AND pg_catalog.has_table_privilege(c.oid,'SELECT')"""
def choices(records,y):
    tables={}
    for schema,name,col in records:
        full=schema+'.'+name
        if not re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+',full): continue
        if 'full' not in full or 'equit' not in full or any(k in full for k in ('sample','trial')): continue
        years=re.findall(r'(?:19|20)[0-9]{2}',name)
        if years and str(y) not in years: continue
        tables.setdefault(full,set()).add(col)
    return sorted((k,v) for k,v in tables.items() if {'rp_story_id','headline','rpa_date_utc','rp_entity_id'}<=v)
def pg(rx):
    return rx.pattern.replace("(?:","(").replace(r'\b',r'\y')
def query(table,cols,start,end):
    if not re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+',table): raise ValueError('Invalid table')
    name='entity_name' if 'entity_name' in cols else "CAST(NULL AS text) AS entity_name"
    return f"""SELECT DISTINCT rp_story_id,rpa_date_utc,headline,rp_entity_id,{name}
FROM {table}
WHERE rpa_date_utc >= DATE '{start.isoformat()}' AND rpa_date_utc < DATE '{(end+timedelta(days=1)).isoformat()}'
AND (headline ~* $rx${pg(direct)}$rx$ OR headline ~* $rx${pg(work)}$rx$
 OR (headline ~* $rx${pg(role)}$rx$ AND headline ~* $rx${pg(context)}$rx$))
LIMIT 50001"""

CHECKS=[
 ('2013-03-21','CLR',r'continental resources|harold hamm'),
 ('2013-05-20','IGTE',r'i[ -]?gate|phaneesh murthy'),
 ('2016-08-09','LYG',r'lloyds|horta.os[oó]rio'),
 ('2019-01-09','AMZN',r'amazon|bezos')]
def windows(args):
    if not args:
        for day,label,pattern in CHECKS:
            d=date.fromisoformat(day)
            yield d-timedelta(days=1),d+timedelta(days=1),label,pattern
    else:
        if len(args)!=2: raise SystemExit('Use two dates or no arguments.')
        a,b=map(date.fromisoformat,args)
        if a.year!=b.year or not 0<=(b-a).days<7: raise SystemExit('Choose 1-7 days within one year.')
        yield a,b,'custom',None

def run(db,folder,jobs):
    meta=list(db.raw_sql(META).itertuples(index=False,name=None))
    for a,b,label,pattern in jobs:
        out=folder/f'RP_matches_{a}_{b}.csv.gz'
        opts=choices(meta,a.year)
        exact=[x for x in opts if x[0]==f'ravenpack_full.rpa_full_equities_{a.year}']
        opts=exact or opts
        if len(opts)!=1:
            print(label,'Skipped. No unique Full Equities table for',a.year)
            continue
        t,cols=opts[0]
        print(label,a,b,flush=True)
        if not out.exists():
            df=db.raw_sql(query(t,cols,a,b))
            if len(df)>50000:
                print('Cap reached. Split this window. No partial results saved.')
                continue
            if df.empty:
                print('No rows returned. Check coverage.')
                continue
            tmp=out.with_suffix('.gz.part')
            with gzip.open(tmp,'xt',encoding='utf-8',newline='') as f: df.to_csv(f,index=False)
            tmp.rename(out)
        else: print('Using existing file.')
        allids=set()
        hits=set()
        with gzip.open(out,'rt',encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                sid=row['rp_story_id'].strip()
                if not sid: continue
                allids.add(sid)
                if pattern and re.search(pattern,row['headline'],re.I): hits.add(sid)
        print('Candidate story IDs',len(allids),'| Expected name in headline',len(hits) if pattern else 'n/a')
        print(out)
        with (folder/'RP_batch_log.csv').open('a',encoding='utf-8',newline='') as f:
            w=csv.writer(f)
            if f.tell()==0:w.writerow(['start','end','check','story_ids','name_hints','bytes'])
            w.writerow([a,b,label,len(allids),len(hits) if pattern else '',out.stat().st_size])
if __name__=='__main__':
    import wrds
    jobs=list(windows(sys.argv[1:]))
    folder=Path.home()/'RP_WRDS'
    folder.mkdir(exist_ok=True)
    db=wrds.Connection()
    try: run(db,folder,jobs)
    finally: db.close()
