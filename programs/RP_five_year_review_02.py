"""Offline five-year RP review. Run without arguments for Dec 2021 to Nov 2026.
No network. All original records and review activity stay local. No extraction changes.
Use --summary for counts only. Use --all for all available monthly files.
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

from datetime import date
import math,os,sys,json
# Public v15 event references. A match is an audit hint, never an automatic exclusion.
CASES=[
('NSC','2024-09-08',r'norfolk southern|alan shaw'),
('NVDA','2026-11-08',r'nvidia|nvda|jensen huang'),
('WWE','2022-06-15',r'wwe|vince mcmahon'),
('CNN','2022-02-02',r'jeff zucker|cnn'),
('Tesla','2022-07-24',r'elon musk|sergey brin'),
('BP','2023-09-12',r'bernard looney|bp'),
('Kohl','2025-05-01',r'kohl.s|ashley buchanan|chandra holt'),
('Astronomer','2025-07-19',r'astronomer|andy byron|kristin cabot|coldplay'),
('Nestle','2025-09-01',r'nestl[eé]|laurent freixe'),
('Gildan','2024-03-12',r'gildan|vince tyra'),
('UMC','2025-02-21',r'united microelectronics|robert tsao'),
('Douglas Elliman','2024-11-07',r'douglas elliman|howard lorber'),
('Real Brokerage','2026-01-26',r'real brokerage|tamir poleg'),
('NBC','2023-04-23',r'nbcuniversal|nbc universal|jeff shell'),
('Cboe','2023-09-19',r'cboe|edward tilly|ed tilly')]
events=[(name,date.fromisoformat(day).toordinal(),rxp(pat)) for name,day,pat in CASES]
ceor=rxp(CEO)
firmrole=rxp(r'company chief|bank chief|business executive|firm.s chief|managing director|corporate chief|bank boss|company boss')
policy=rxp(r'prime minister|senator|white house|election|political party|governor|cabinet minister|football|soccer|actor|actress|film|television series|tv series|movie|pop star|singer')
abstract=rxp(r'family affair|affair of state|state of affairs|love affair with|dating back|dating apps?|dating platform|friendship|platonic')
high=rxp(HIGH)
clear=rxp(r'affair|affairs with|extramarital|extra-marital|adultery|infidelity|mistress|romantic relationship|consensual relationship|sexual relationship|intimate relationship|secret relationship|workplace relationship')
stop=set('the for and over after with from that its has new who was his her more why how ceo ceos chief officer executive company bank president director business affair relationship relationships romance alleged claims during says resigns quits steps down fired former love office employee staffer boss chairman founder cofounder fired personal undisclosed out report reports about amid into this not been what know news firm scandal misconduct board wife divorce sexual romantic married extramarital girlfriend mistress with loses over reveals against resign probe investigation made only their they after before admits denies over shares'.split())
def flags(a):
    t=a['t']
    d=date.fromisoformat(a['day']).toordinal()
    prior=[(abs(d-when),n) for n,when,pat in events if abs(d-when)<=45 and pat.search(t)]
    a['prior']=min(prior)[1] if prior else ''
    a['ord']=d
    ceo=bool(ceor.search(t))
    lead=ceo or bool(firmrole.search(t))
    direct=bool(clear.search(t))
    work=bool(job.search(t))
    act=bool(action.search(t))
    rel=bool(high.search(t) or strong.search(t))
    tier=decide(t)[0]
    a['other']=bool(known.search(t)) and not prior
    a['signal']='explicit' if direct else 'workplace' if work else 'other'
    if prior:return 'Prior'
    if abstract.search(t) and not (work or act or high.search(t) or (friend.search(t) and direct)):return 'Reserve'
    if lead and (direct or high.search(t) or (work and rel)):return 'First'
    if lead and act and rx[3].search(t):return 'First'
    if policy.search(t) and not (ceo or work or act):return 'Reserve'
    if (work or act) and (high.search(t) or direct) and (rx[0].search(t) or business.search(t)):return 'Watch'
    if tier=='A' or (lead and rel) or (work and act and high.search(t)):return 'Second'
    if tier=='B' or (ceo and rx[4].search(t)):return 'Context'
    return 'Reserve'

def load(files):
    entries=[]
    for p in files:
        for a in collect(p).values():
            a['tier']=flags(a)
            a['words']=set(w for w in norm(a['t']).split() if len(w)>2 and w not in stop and not w.isdigit())
            entries.append(a)
    return sorted(entries,key=lambda a:(a['ord'],a['k']))

def bundle(entries):
    # Fixed representative prevents chains spanning unrelated incidents.
    df=Counter(w for a in entries for w in a['words'])
    buckets=defaultdict(list)
    groups=[]
    for a in entries:
        tier=a['tier']
        anchors={w for w in a['words'] if df[w]<=max(80,len(entries)*.015)}
        tokens=[(tier,w) for w in anchors]+[(tier,'id:'+i) for i in a['ids'] if i]
        candidates=set()
        for token in tokens:
            for j in reversed(buckets[token]):
                if a['ord']-groups[j][0]['ord']>14:break
                candidates.add(j)
        best=(0,-1)
        for j in candidates:
            b=groups[j][0]
            if b['prior']!=a['prior']:continue
            delta=a['ord']-b['ord']
            both=a['words']&b['words']
            overlap=len(both)/max(1,len(a['words']|b['words']))
            match=a['ids']&b['ids']
            rare=len(anchors&both)
            exact=norm(a['t'])==norm(b['t'])
            if exact or (match and rare>=2 and overlap>=.18) or (match and delta<=3 and rare>=1 and overlap>=.33) or (rare>=2 and overlap>=.55):
                best=max(best,(overlap+int(bool(match))+.05*rare-.001*delta,j))
        if best[1]<0:
            for token in tokens:buckets[token].append(len(groups))
            groups.append([a])
        else:groups[best[1]].append(a)
    return groups

def queues(groups):
    q=defaultdict(list)
    for g in groups:q[g[0]['tier']].append(g)
    for arr in q.values():
        arr.sort(key=lambda g:(g[0]['signal']!='explicit',-len(g),g[0]['day'],g[0]['k']))
    # Deterministic audit sample by tier and 12-month block.
    blocks=defaultdict(list)
    for name in ('Watch','Second','Context','Reserve','Prior'):
        for g in q[name]:
            d=date.fromisoformat(g[0]['day'])
            blocks[name,d.year+(d.month==12)].append(g)
    for k,arr in sorted(blocks.items()):
        q['Checks'].extend(sorted(arr,key=lambda g:key('RP-qa'+g[0]['k']))[:2])
    return q

def gid(g):return key('|'.join(sorted(a['k'] for a in g)))
def stamp():return datetime.now().isoformat(timespec='seconds')
def read_marks(p):
    if not p.exists():return {}
    with p.open(encoding='utf-8',newline='') as f:
        return {r[1]:r[2] for r in csv.reader(f) if len(r)==3}
def save(p,g,label):
    with p.open('a',encoding='utf-8',newline='') as f:
        csv.writer(f).writerow([stamp(),gid(g),label])
def export(folder,groups,marks):
    out=folder/('Leads_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.csv')
    with out.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['Decision','Bundle','Tier','Prior hint','First seen UTC in file','Headline','Issuer tags','RP IDs','Story IDs'])
        for g in groups:
            label=marks.get(gid(g))
            if label not in ('Keep','Unsure'):continue
            for a in g:
                w.writerow([label,gid(g),a['tier'],a['prior'],a['day'],safe(a['t'])]+[safe(' | '.join(sorted(a[k]))) for k in ('names','ids','stories')])
    return out

def viewer(win,q,groups,folder):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from tkinter.scrolledtext import ScrolledText
    folder.mkdir(exist_ok=True,parents=True)
    p=folder/'decisions.csv'
    marks=read_marks(p)
    win.title('RP  |  Local headline review 2')
    win.geometry('1060x680')
    bar=ttk.Frame(win,padding=10)
    bar.pack(fill='x')
    name=tk.StringVar(value='First')
    box=ttk.Combobox(bar,textvariable=name,values=['First','Checks','Watch','Second','Context','Reserve','Prior'],state='readonly',width=12)
    box.pack(side='left')
    status=ttk.Label(bar,padding=8)
    status.pack(side='left',fill='x',expand=True)
    status.bind('<Configure>',lambda e:status.configure(wraplength=max(120,e.width-15)))
    ttk.Label(win,text='Decisions save automatically. Use Unsure for mixed bundles. Skip leaves a bundle unmarked.',wraplength=530).pack()
    body=ScrolledText(win,height=5,width=20,wrap='word',font=('Segoe UI',12),padx=15,pady=12,spacing3=8)
    body.pack(expand=True,fill='both',padx=12,pady=8)
    body.tag_config('meta',foreground='#12645f',font=('Segoe UI',10))
    buttons=ttk.Frame(win,padding=10)
    buttons.pack(fill='x',before=body.frame)
    i=0
    def show(j):
        nonlocal i
        arr=q[name.get()]
        if not arr:return
        i=j%len(arr)
        g=arr[i]
        left=sum(gid(h) not in marks for h in arr)
        status.configure(text=f"{i+1} / {len(arr)}     {left} remaining     {marks.get(gid(g),'Unmarked')}     {len(g)} titles     {g[0]['tier']}  {g[0]['prior']}")
        body.configure(state='normal')
        body.delete('1.0','end')
        for a in g:
            tags=', '.join(sorted(a['names'] or a['ids']))
            body.insert('end',a['day']+' UTC   |   '+str(len(a['stories']))+' stories   |   '+tags+'\n','meta')
            body.insert('end',a['t']+'\n\n')
        body.configure(state='disabled')
        body.yview_moveto(0)
    def resume(event=None):
        show(next((j for j,h in enumerate(q[name.get()]) if gid(h) not in marks),0))
    def mark(label):
        arr=q[name.get()]
        if not arr:return
        g=arr[i]
        try:save(p,g,label)
        except OSError as e:return messagebox.showerror('Could not save',str(e))
        marks[gid(g)]=label
        for j in range(i+1,i+len(arr)):
            if gid(arr[j%len(arr)]) not in marks:return show(j)
        show(i)
        messagebox.showinfo('Queue complete','All bundles in this queue have decisions. Select another queue or export.')
    def output():
        try:out=export(folder,groups,marks)
        except OSError as e:return messagebox.showerror('Export failed',str(e))
        messagebox.showinfo('Keep and Unsure saved locally',str(out))
    box.bind('<<ComboboxSelected>>',resume)
    for title,fn in [('Previous',lambda:show(i-1)),('Skip',lambda:show(i+1))]+[(v,lambda v=v:mark(v)) for v in ('Keep','Unrelated','Known','Unsure')]+[('Export leads',output)]:
        col=len(buttons.winfo_children())
        buttons.columnconfigure(col%4,weight=1,uniform='nav')
        ttk.Button(buttons,text=title,command=fn,width=1).grid(row=col//4,column=col%4,sticky='ew',padx=3,pady=2)
    resume()
    return mark


def main():
    root=Path.home()/'RP_WRDS'/'History_01'
    files=sorted(p for p in root.glob('????-??.csv.gz') if '--all' in sys.argv or '2021-12'<=p.name[:7]<='2026-11')
    if not files or ('--all' not in sys.argv and len(files)!=60):
        raise SystemExit(f'Found {len(files)} files in {root}. Expected 60. Use --all for available files.')
    print('Reading',len(files),'local months. Please wait...',flush=True)
    a=load(files)
    groups=bundle(a)
    q=queues(groups)
    print(len(a),'monthly titles,',len(groups),'bundles.',{k:len(v) for k,v in q.items()})
    if '--summary' in sys.argv:return
    import tkinter as tk
    win=tk.Tk()
    viewer(win,q,groups,root.parent/'Five_year_review')
    win.mainloop()
if __name__=='__main__':main()
