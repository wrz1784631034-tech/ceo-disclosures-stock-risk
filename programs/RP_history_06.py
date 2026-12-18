"""RP historical screen 06 | run in VS Code with Python and wrds.
Default: 2005-01 through 2026-11, newest first. For a subset pass YYYY-MM YYYY-MM.
Use --review to rebuild the queue offline. Stop with Ctrl+C and rerun to resume.
Keep files local. Each monthly export is a checkpoint. Never edit those exports.
Review_latest.csv is regenerated. If locked, see the dated snapshot printed in the terminal. Original Review.csv stays untouched. Store manual work separately using the stable key.
"""
import threading
import re,csv,sys,gzip,calendar,hashlib,os,time,uuid
from pathlib import Path
from datetime import date,timedelta,datetime,timezone
from collections import Counter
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
# Keep a role-free lane for high-specificity phrases and a separate divorce lane.
# No company or CEO names appear in the SQL filters.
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

def query(table,cols,a,b):
    if not re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+',table): raise ValueError('Invalid table')
    name='entity_name' if 'entity_name' in cols else 'CAST(NULL AS text) AS entity_name'
    def pred(x):return 'headline ~* $pat$'+x.replace(r'\b',r'\y')+'$pat$'
    return f"""SELECT DISTINCT rp_story_id,rpa_date_utc,headline,rp_entity_id,{name}
FROM {table} WHERE rpa_date_utc >= DATE '{a}' AND rpa_date_utc < DATE '{b+timedelta(days=1)}'
AND ({pred(HIGH)} OR ({pred(ROLE)} AND ({pred(REL)} OR {pred(CONTEXT)})))
LIMIT 50001"""

def periods(lo,hi):
    a=date.fromisoformat(lo+'-01')
    d=date.fromisoformat(hi+'-01')
    if not date(2005,1,1)<=a<=d<=date(2026,11,1):raise ValueError('Expected 2005-01 through 2026-11')
    while d>=a:
        yield d,d.replace(day=calendar.monthrange(d.year,d.month)[1])
        d=(d-timedelta(days=1)).replace(day=1)

def log(root,a,b,status,n='',table=''):
    def append(p):
        with p.open('a',newline='',encoding='utf8') as f:
            w=csv.writer(f)
            if not f.tell():w.writerow(['logged_utc','start','end','status','rows','table'])
            w.writerow([datetime.now(timezone.utc).isoformat(),a,b,status,n,table])
    try:append(root/'run.csv')
    except PermissionError:
        alternate=root/'run_fallback.csv'
        try:
            append(alternate)
            print('run.csv busy. Logged to',alternate)
        except PermissionError:
            print('Log files busy. Keep terminal output for this batch.')
    print(a,b,status,n,flush=True)

def write_frame(out,df):
    tmp=out.with_suffix('.partial')
    with gzip.open(tmp,'wt',newline='',encoding='utf8') as f:df.to_csv(f,index=False)
    os.replace(tmp,out)

def timeout_error(e):
    cause=getattr(e,'orig',e)
    return getattr(cause,'pgcode',None)=='57014' and 'statement timeout' in str(cause).lower()

def disconnected(e):
    cause=getattr(e,'orig',e)
    state=getattr(cause,'pgcode',None) or ''
    msg=str(cause).lower()
    if state.startswith(('28','42')) or state=='57014' or any(x in msg for x in (
        'password authentication failed','authentication failed','permission denied',
        'no password supplied','no pg_hba.conf entry','certificate verify failed',
        'invalid password','account locked','authentication rejected')):return False
    if isinstance(cause,(TimeoutError,ConnectionError)):return True
    if getattr(e,'connection_invalidated',False) or state.startswith('08') or state in ('57P01','57P02','57P03'):return True
    return any(msg in str(cause).lower() for msg in (
        'server closed the connection','connection already closed','connection is closed',
        'ssl connection has been closed','ssl syscall error','connection reset',
        'timeout expired','operation timed out','temporary failure in name resolution','broken pipe','connection timed out','could not receive data from server',
        'could not send data to server','connection refused','connection to server was lost'))

class SplitRead(Exception):
    """A long read lost its socket. Retry in smaller checkpoints."""

class ReadSession:
    """Only retry the read-only SQL generated by this script."""
    def __init__(self,db,delay=time.sleep):
        self.db=db
        self.delay=delay
        self.reset=False
        self.configure()

    def configure(self):
        from sqlalchemy import text
        conn=self.db.connection
        limit=int(conn.execute(text("SELECT setting::int FROM pg_settings WHERE name='statement_timeout'")).scalar_one())
        if limit==0 or limit>300000:
            conn.execute(text("SET statement_timeout = '300s'"))
            limit=300000
        print('Statement timeout (seconds):',limit/1000,flush=True)

    def reopen(self):
        from contextlib import suppress
        with suppress(Exception):self.db.connection.close()
        # Dispose the old pool without discarding the authenticated engine settings.
        self.db.engine.dispose()
        self.db.connection=self.db.engine.connect()
        self.configure()
        self.reset=False

    def raw_sql(self,sql,split_on_drop=False):
        if not sql.lstrip().upper().startswith('SELECT '):raise ValueError('Read-only SELECT expected')
        pauses=iter((10,30,60,120,180))
        attempts=0
        while True:
            phase='reconnect' if self.reset else 'read'
            try:
                if self.reset:
                    self.reopen()
                    print('Reconnected. Continuing pending read.',flush=True)
                phase='read'
                started=time.monotonic()
                return self.db.raw_sql(sql)
            except Exception as exc:
                if timeout_error(exc):
                    self.reset=True
                    raise
                if not disconnected(exc):raise
                self.reset=True
                if phase=='read' and split_on_drop and time.monotonic()-started>=120:
                    raise SplitRead('Long read disconnected') from None
                pause=next(pauses,None)
                if pause is None:
                    raise SystemExit('WRDS unavailable after five retries. Stopped safely. Rerun later to resume.') from None
                attempts+=1
                print(f'WRDS {phase} failed. Retry {attempts}/5 in {pause}s.',flush=True)
                self.delay(pause)

def timed_read(db,sql,a,b):
    stop=threading.Event()
    started=time.monotonic()
    def report():
        while not stop.wait(60):
            print('Waiting for WRDS',a,b,int(time.monotonic()-started),'seconds elapsed',flush=True)
    thread=threading.Thread(target=report,daemon=True)
    thread.start()
    try:return db.raw_sql(sql,split_on_drop=(a<b))
    finally:stop.set()

def interrupted(root,a):
    for filename in ('run.csv','run_fallback.csv'):
        p=root/filename
        if not p.exists():continue
        try:
            with p.open(encoding='utf-8-sig',newline='') as f:
                if any(r.get('start')==str(a) and (r.get('status') or '').startswith('incomplete') for r in csv.DictReader(f)):return True
        except PermissionError:pass
    return False

def month(db,root,t,c,a,b,first=False):
    # A capped month is retried as smaller windows. Never accept a truncated result.
    def get(x,y,child=False):
        import pandas as pd
        part=parts/f'{x}_{y}.csv.gz'
        if part.exists():
            return pd.read_csv(part,compression='gzip',dtype=str,keep_default_na=False)
        try:
            data=timed_read(db,query(t,c,x,y),x,y)
        except Exception as exc:
            if x==y or not (timeout_error(exc) or isinstance(exc,SplitRead)):raise
            print('Long query interrupted. Splitting',x,y,flush=True)
        else:
            if len(data)<=50000:
                if child:
                    parts.mkdir(parents=True,exist_ok=True)
                    write_frame(part,data)
                return data
        if x==y:raise ValueError('Single day above cap. No checkpoint created.')
        mid=x+(y-x)//2
        return pd.concat([get(x,mid,True),get(mid+timedelta(days=1),y,True)],ignore_index=True)
    parts=root/'Parts_03'/str(a)[:7]
    if first or parts.exists() or interrupted(root,a):
        import pandas as pd
        parts.mkdir(parents=True,exist_ok=True)
        frames=[]
        x=a
        while x<=b:
            y=min(x+timedelta(days=6),b)
            path=parts/f'{x}_{y}.csv.gz'
            if path.exists():
                frame=pd.read_csv(path,compression='gzip',dtype=str,keep_default_na=False)
                print('Reusing saved dates',x,y,flush=True)
            else:
                print('Searching smaller window',x,y,flush=True)
                frame=get(x,y)
                write_frame(path,frame)
                print('Saved window',x,y,len(frame),'rows',flush=True)
            frames.append(frame)
            x=y+timedelta(days=1)
        df=pd.concat(frames,ignore_index=True)
    else:
        df=get(a,b)
    if df.empty:
        # Distinguish absence of matches from absence of source rows.
        test=db.raw_sql(f"SELECT 1 AS present FROM {t} WHERE rpa_date_utc >= DATE '{a}' AND rpa_date_utc < DATE '{b+timedelta(days=1)}' LIMIT 1")
        if test.empty:
            log(root,a,b,'no source rows observed',0,t)
            return False
    write_frame(root/(str(a)[:7]+'.csv.gz'),df)
    log(root,a,b,'queried',len(df),t)
    return True

def safe(t):
    return "'"+t if t.lstrip().startswith(('=','+','-','@')) else t

def review(root,files=None):
    groups={}
    reviewed=set()
    old=root.parent/'RP_review_20261217_152659.csv'
    if old.exists():
        with old.open(encoding='utf-8-sig',newline='') as f: prior=list(csv.DictReader(f))
        if len(prior)==1036 and all(prior[i-2].get('First observed UTC date')==d for i,d in [(12,'2013-03-22'),(14,'2013-05-21'),(15,'2016-08-08'),(16,'2019-01-09')]):
            for i in (12,14,15,16):
                r=prior[i-2]
                reviewed.add((r['First observed UTC date'],r['Headline'].strip()))
    for p in sorted(files if files is not None else root.glob('????-??.csv.gz')):
        with gzip.open(p,'rt',encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                h=r['headline'].strip()
                if not h:continue
                d=r['rpa_date_utc'][:10]
                norm=re.sub(r'[\W_]+',' ',h.casefold()).strip()
                tag='Prior name' if known.search(h) else 'Unmatched name'
                if (d,h) in reviewed:tag='Prior unrelated'
                code=hashlib.sha256((d[:7]+'|'+norm).encode()).hexdigest()[:20]
                g=groups.setdefault(code,[d,d,h,tag,screen(h),set(),set()])
                if d<g[0]:g[0],g[2]=d,h
                g[1]=max(d,g[1])
                if r['rp_story_id']:g[5].add(r['rp_story_id'])
                if r.get('entity_name'):g[6].add(r['entity_name'])
    candidates=sorted(groups.items(),key=lambda kv:(kv[1][3]!='Unmatched name',kv[1][4],kv[1][0],kv[0]))
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]
    tmp=root/('Review_'+stamp+'.tmp')
    with tmp.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(['Key','Name check','Screen','Earliest UTC in month','Latest UTC in month','Headline','Tagged entities (verify)','Story IDs'])
        for k,(a,b,h,tag,rank,ids,names) in candidates:
            w.writerow([k,tag,rank,a,b,safe(h),safe(' | '.join(sorted(names))[:30000]),len(ids)])
    dest=root/'Review_latest.csv'
    try:os.replace(tmp,dest)
    except PermissionError:
        dest=root/('Review_'+stamp+'.csv')
        tmp.rename(dest)
        print('Review_latest.csv busy. Separate snapshot saved. Search can continue.')
    print('Current review:',dest,flush=True)
    counts=Counter(g[4] for g in groups.values() if g[3]=='Unmatched name')
    print('Unmatched headline groups',dict(counts),'| flagged prior groups',len(groups)-sum(counts.values()),flush=True)
    return groups

def refresh(root):
    try:
        review(root)
        return True
    except (OSError,csv.Error,UnicodeError,KeyError,EOFError) as ex:
        print('Review update deferred:',type(ex).__name__,str(ex)[:200],flush=True)
        print('Monthly files are independent. Run with --review later to rebuild offline.')
        return False

def run(db,root,jobs):
    meta=list(db.raw_sql(META).itertuples(index=False,name=None))
    done=0
    pending=False
    for a,b in jobs:
        if (root/(str(a)[:7]+'.csv.gz')).exists():continue
        opts=choices(meta,a.year)
        exact=[x for x in opts if x[0]==f'ravenpack_full.rpa_full_equities_{a.year}']
        opts=exact or opts
        if len(opts)!=1:
            log(root,a,b,'missing or ambiguous table')
            continue
        t,c=opts[0]
        print('Searching',a,b,flush=True)
        try:success=month(db,root,t,c,a,b,first=(done==0))
        except (Exception,KeyboardInterrupt,SystemExit) as ex:
            log(root,a,b,'incomplete '+('retry limit' if isinstance(ex,SystemExit) else type(ex).__name__),'',t)
            raise
        if success:
            done+=1
            pending=True
            if done==1 or done%6==0:
                refresh(root)
                pending=False
    if pending:refresh(root)
    print('New months saved',done)

def main():
    root=Path.home()/'RP_WRDS'/'History_01'
    root.mkdir(parents=True,exist_ok=True)
    print('Private output folder',root)
    if sys.argv[1:]==['--review']:
        if not refresh(root):raise SystemExit(1)
        return
    if len(sys.argv) not in (1,3):raise SystemExit('Pass YYYY-MM YYYY-MM or no arguments.')
    jobs=list(periods(*(sys.argv[1:] or ['2005-01','2026-11'])))
    missing=[(a,b) for a,b in jobs if not (root/(str(a)[:7]+'.csv.gz')).exists()]
    print(len(jobs)-len(missing),'months already saved.',len(missing),'remaining.')
    if missing and not (root/'Review_latest.csv').exists() and any(root.glob('????-??.csv.gz')):refresh(root)
    if missing:
        print('Next month:',str(missing[0][0])[:7],flush=True)
        import wrds
        from wrds.sql import WRDS_CONNECT_ARGS
        opts=dict(WRDS_CONNECT_ARGS,connect_timeout=30,keepalives=1,keepalives_idle=60,keepalives_interval=15,keepalives_count=4)
        try:
            db=wrds.Connection(wrds_connect_args=opts)
        except Exception as exc:
            if disconnected(exc):raise SystemExit('Initial WRDS connection unavailable. No query issued. Try later.') from None
            raise
        try:
            run(ReadSession(db),root,missing)
        except KeyboardInterrupt:
            print('Paused. Rerun this script to resume from the first unsaved window.')
            return
        except Exception:
            print('Search interrupted. Rerun to resume. --review rebuilds without login.')
            raise
        finally:
            try:db.close()
            except Exception:print('Connection was already unavailable at shutdown.')
    else:refresh(root)
    print('Months without checkpoints:',sum(not (root/(str(a)[:7]+'.csv.gz')).exists() for a,b in jobs))
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('Paused. Saved checkpoints are retained.')
