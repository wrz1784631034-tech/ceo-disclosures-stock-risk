"""Synthetic checks of the v29 functions. No vendor observations are used."""
import ast
import json
from pathlib import Path
import numpy as np
from scipy.special import gammaln
from scipy.optimize import minimize as optimize
from scipy.signal import lfilter
from statsmodels.api import OLS

root = Path(__file__).resolve().parent
nb = json.loads((root/'programs/RP_checks_v29.ipynb').read_text())
source = '\n'.join(''.join(c['source']) for c in nb['cells'] if c['cell_type']=='code')
# Load only the two definitions, skipping notebook I/O and analysis cells.
functions = {f.name:f for f in ast.parse(source).body if isinstance(f,ast.FunctionDef)}
starts = []
def minimize(fun,x0,**kw):
    starts.append(tuple(x0[2:4]))
    return optimize(fun,x0,**kw)
for name in ['scan','fitvar']:
    exec(compile(ast.Module(body=[functions[name]],type_ignores=[]),name,'exec'))

rng=np.random.default_rng(493)
n=100
m=rng.normal(size=n)
X=np.column_stack((np.ones(n),m))
y=0.8*m+rng.normal(size=n)+1.4*(np.arange(n)>=48)
def ols_error(x,z):
    return z-x@np.linalg.lstsq(x,z,rcond=None)[0]
def direct_f(z):
    rss=ols_error(X,z)
    splits=np.arange(15,86)
    f=[]
    for k in splits:
        a=ols_error(X[:k],z[:k])
        b=ols_error(X[k:],z[k:])
        s=a@a+b@b
        f.append(((rss@rss-s)/2)/(s/(n-4)))
    return splits[np.argmax(f)],max(f)
k,w,p=scan(y,m,seed=38,B=1999)
j,f=direct_f(y)
assert j==k
np.testing.assert_allclose(w,2*f,rtol=1e-10)
# Independently compute F from least-squares residuals for each bootstrap split.
boot=np.random.default_rng(38)
hits=0
for start in range(0,1999,100):
    count=min(100,1999-start)
    groups=(np.arange(n)[None,:]+boot.integers(10,size=(count,1)))//10
    signs=boot.choice([-1.,1.],size=(count,n//10+2))
    draws=ols_error(X,y)*np.take_along_axis(signs,groups,axis=1)
    hits+=sum(direct_f(z)[1]>=f for z in draws)
assert p==(hits+1)/2000
print('Split, W=2F, bootstrap p:',k,w,2*f,p)

e=rng.standard_t(8,300)
D=(np.arange(len(e))>150).astype(float)
e*=1+0.25*D
v=np.mean(e**2)
for dist in ['normal','t']:
    for shift in [False,True]:
        starts.clear()
        _,sd,params=fitvar(e,D,dist,shift)
        assert starts==[(.06,.90),(.15,.55)]
        a,b=params['alpha'],params['beta']
        u=np.log(params['target']/v)
        d=2*np.log(params['sd_ratio'])
        if not shift:
            assert d==0
        h=lagged_square=v
        values=[]
        for error,post in zip(e,D):
            h=(1-a-b)*v*np.exp(u+d*post)+a*lagged_square+b*h
            values.append(h)
            lagged_square=error**2
        np.testing.assert_allclose(sd**2,values,rtol=1e-10)
print('GARCH recursions and both initializations verified for four fits.')
post=(np.arange(n)>50).astype(float)
model=OLS(y,np.column_stack([X,np.arange(n)==50,post,post*m]))
cov=model.fit(cov_type='HAC',cov_kwds={'maxlags':0,'use_correction':True}).cov_params()
np.testing.assert_allclose(cov,model.fit(cov_type='HC1').cov_params(),atol=1e-10)
print('Zero-lag corrected covariance matches HC1.')
