"""Reconstruction of equations 5-7 with a new seed (20261218). Run from repository root."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests

windows = [(-1,1),(-5,-1),(0,0),(-3,3),(-5,5),(1,20)]

def estimate(data,date,lo,hi):
    data=data.sort_values('dt').reset_index(drop=True)
    i=data.dt.searchsorted(date)
    assert data.dt.is_unique and i>=250 and i+hi<len(data) and data.dt.iloc[i]==date
    z=data.iloc[i-250:i+hi+1]
    assert z.valid.astype(str).str.lower().eq('true').all()
    X=np.column_stack([np.ones(len(z)),100*z.market.to_numpy(float)])
    y=z.ret.to_numpy(float)*100
    assert np.isfinite(y).all() and np.isfinite(X).all()
    A=X[:221]
    inv=np.linalg.inv(A.T@A)
    err=y-X@(inv@A.T@y[:221])
    sd=np.sqrt(err[:221]@err[:221]/219)
    q=X[250+lo:].sum(axis=0)
    L=hi-lo+1
    se=sd*np.sqrt(L+q@inv@q)
    car=err[250+lo:].sum()
    Q=np.array([A[k:k+L].sum(axis=0) for k in range(222-L)])
    scale=sd*np.sqrt(L-((Q@inv)*Q).sum(axis=1))
    placebo=np.convolve(err[:221],np.ones(L),'valid')*se/scale
    return car,car/se,placebo

def main(root):
    rng=np.random.default_rng(20261218)
    events=pd.read_csv('tables/table_03.csv')
    rows=[]
    for group,part in events.groupby('Group',sort=False):
        for lo,hi in windows:
            values=[]
            for _,r in part.iterrows():
                dt=pd.to_datetime(r['Day zero'],format='%d %b %Y')
                tag=r.Ticker+'_'+str(dt.date())
                tag={'AMZN_2019-01-10':'AMZN_2019-01-09','NSC_2024-09-09':'NSC_2024-09-08'}.get(tag,tag)
                data=pd.read_csv(root/(tag+'.csv'),parse_dates=['dt'])
                values.append(estimate(data,dt,lo,hi))
            car,score,blocks=zip(*values)
            null=np.mean([rng.choice(b,50000) for b in blocks],axis=0)
            z=sum(score)/np.sqrt(len(score)*219/217)
            p=(1+np.sum(abs(null)>=abs(np.mean(car))))/50001
            rows.append([group,lo,hi,len(car),np.mean(car),np.median(car),2*norm.sf(abs(z)),p])
    out=pd.DataFrame(rows,columns=['group','lo','hi','n','mean_pp','median_pp','normal_p','placebo_p'])
    for col in ['normal_p','placebo_p']:
        out[col+'_holm']=multipletests(out[col],method='holm')[1]
    out.to_csv(root/'group_windows_rebuilt.csv',index=False)

if __name__=='__main__':
    main(Path(sys.argv[1]))
