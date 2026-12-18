import csv,statistics as st,datetime as dt,math,pathlib
raw=list(csv.DictReader(open('private/RP_daily_250.csv')))
keys='JCI AMZN WWE NSC BA BBY PCLN INTC'.split()
data={}
for k in keys:
 rows=sorted([r for r in raw if r['ticker']==k],key=lambda r:r['date'])
 i=next(i for i,r in enumerate(rows) if r['date']=='2019-01-10') if k=='AMZN' else 250
 p={j-i:float(r['adj_close']) for j,r in enumerate(rows)}
 assert len(set(r['date'] for r in rows))==501 and min(p.values())>0
 ret={t:100*(p[t]/p[t-1]-1) for t in range(-150,121)}
 vol={t:st.stdev(ret[j] for j in range(t-20,t+1)) for t in range(-120,121)}
 price={t:100*p[t]/p[-1] for t in vol}
 date=dt.date.fromisoformat(rows[i]['date']).strftime('%d %b %Y').lstrip('0')
 data[k]=(date,price,vol)
 #print(k,date, 'index -120,0,20,120',*[round(price[j],2) for j in (-120,0,20,120)], 'range',round(min(price.values())),round(max(price.values())), 'vol max',round(max(vol.values()),2),max(vol,key=vol.get),'pre post sd',*[round(st.stdev(ret[j] for j in rng),2) for rng in (range(-120,0),range(1,121))])

names=['Johnson Controls','Amazon','WWE','Norfolk Southern','Boeing','Best Buy','Priceline','Intel']
s='ROWS45\nCHARTS1\nCHARTS2'
rows=[]
charts=['','']
for j,k in enumerate(keys):
 date,p,v=data[k]
 r=[100*(p[t]/p[t-1]-1) for t in range(1,121)]
 orig=sorted([q for q in raw if q['ticker']==k],key=lambda q:q['date'])
 i=251 if k=='AMZN' else 250
 pr=[float(x['adj_close']) for x in orig]
 b=[100*(pr[t]/pr[t-1]-1) for t in range(i-120,i)]
 rows.append(names[j]+' & '+' & '.join(f'{x:.2f}' for x in [p[-120],p[0],p[20],p[120],st.stdev(b),st.stdev(r)])+r'\\')
 g=j//4
 if j%4==0:
  charts[g]+=r'\noindent\makebox[.5\linewidth]{\small\bfseries Adjusted price index}\makebox[.5\linewidth]{\small\bfseries Rolling daily volatility (\%)}\par'+'\n'
 charts[g]+=r'{\small\sffamily\color{ink}\textbf{'+names[j]+'}~~'+k+r'\hfill '+date+r'\par}\nopagebreak'+'\n'
 for m,y in enumerate([p,v]):
  color='rust' if m else 'teal'
  lo,hi,step=(0,5,1) if m else (70,140,20)
  ticks=range(0,6) if m else range(80,141,20)
  def Y(z):return (z-lo)/(hi-lo)*2.18
  def X(t):return (t+120)*6.65/240
  f=[r'\begin{tikzpicture}[x=1cm,y=1cm,every node/.style={font=\scriptsize\sffamily,text=ink}]']
  for z in ticks:
   f.append(r'\draw[grid] (0,%.3f)--(6.65,%.3f);\node[anchor=east] at (0,%.3f){%d};'%(Y(z),Y(z),Y(z),z))
  for t in [-120,-60,0,60,120]:
   f.append(r'\node at (%.3f,-.22){$%s$};'%(X(t),str(t) if t<=0 else '+'+str(t)))
  f.append(r'\draw[ink,dashed,thin] (3.325,0)--(3.325,2.18);')
  f.append(r'\draw[%s,line width=.75pt,line join=round] '%color+'--'.join('(%.3f,%.3f)'%(X(t),Y(z)) for t,z in y.items())+';')
  f.append(r'\fill[%s] (3.325,%.3f) circle (1.55pt);'%(color,Y(y[0])))
  f.append(r'\end{tikzpicture}'+(r'\par' if m else r'\hfill'))
  charts[g]+='\n'.join(f)+'\n'
s=s.replace('ROWS45','\n'.join(rows)).replace('CHARTS1',charts[0]).replace('CHARTS2',charts[1])
pathlib.Path('private/chart_panels.tex').write_text(s,encoding='ascii')
print(rows)

