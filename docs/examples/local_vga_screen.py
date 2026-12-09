"""Independent linear cable sensitivity; no vendor I-V/ESD model."""
import numpy as np
from scipy.linalg import expm, solve


def screen(weights, shunt, length, receiver_pf, source_pf, *, dt=.1, sections=64, rail=5., rout=10., skew=9.):
    # States: node voltages (driver, cable nodes), line inductor currents.
    n=sections; m=2*n+1
    a=np.zeros((m,m)); b=np.zeros(m)
    cap=np.full(n+1,333.333e-12*(length/5)/n)
    cap[0]=source_pf*1e-12; cap[-1]+=receiver_pf*1e-12
    l=1875e-9*(length/5)/n; r=.5*(length/5)/n
    g=1/(np.array(weights,dtype=float)+rout)
    a[0,0]=-(sum(g)+1/shunt)*1e-9/cap[0]
    b[0]=1e-9/cap[0]
    a[n,n]-=1e-9/(75*cap[n])
    for i in range(n):
        k=n+1+i
        a[i,k]-=1e-9/cap[i]; a[i+1,k]+=1e-9/cap[i+1]
        a[k,i]=1e-9/l; a[k,i+1]=-1e-9/l; a[k,k]=-r*1e-9/l
    # Exact propagation for piecewise-linear forcing over each dt interval.
    aug=np.zeros((m+2,m+2)); aug[:m,:m]=a; aug[:m,m]=b; aug[m,m+1]=1
    exp=expm(aug*dt); p=exp[:m,:m]; q=exp[:m,m]; s=exp[:m,m+1]
    t=np.arange(round(700/dt)+1)*dt
    drive=np.zeros_like(t)
    for bit,conductance in enumerate(g):
        u=np.full_like(t,float((1>>bit)&1)); old=(1>>bit)&1
        for instant,code in ((200,2),(360,3),(520,0)):
            new=(code>>bit)&1
            if new!=old:
                edge=instant+(skew if bit else 0)
                u+=(new-old)*np.clip((t-edge)/2,0,1)
                old=new
        drive+=rail*conductance*u
    dc=solve(a,-b)
    state=dc*drive[0]; output=np.empty_like(t); output[0]=state[n]
    for i in range(len(t)-1):
        state=p@state+q*drive[i]+s*(drive[i+1]-drive[i])/dt
        output[i+1]=state[n]
    errors=[]
    for instant,code in ((200,2),(360,3),(520,0)):
        target=dc[n]*rail*sum(v for bit,v in enumerate(g) if code&(1<<bit))
        window=(t>=instant+128-1e-9)&(t<=instant+159+1e-9)
        errors.append(float(np.max(np.abs(output[window]-target))))
    return max(errors)*1000,dc[n]*rail*sum(g)

if __name__=='__main__':
    for length,cap in ((1.5,30),(5,30),(1.5,400)):
        for label,w,sh,c in (("64",(806,392),110,24),("63",(1500,750),float('inf'),20)):
            a=screen(w,sh,length,cap,c,dt=.1)
            b=screen(w,sh,length,cap,c,dt=.05)
            assert abs(a[0]-b[0])<.1,(a,b)
            print(label,length,cap,*(round(v,6) for v in b),"dt delta mV",round(abs(a[0]-b[0]),6))
