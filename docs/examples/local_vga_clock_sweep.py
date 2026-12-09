"""Local RGB222 and clock parameter screens, NOT electrical signoff.

Reuses local_vga_screen.screen. Run with OPENBLAS_NUM_THREADS=1.
"""
from itertools import product
from math import inf, exp, log
import numpy as np
from local_vga_screen import screen


def dc(w, sh, rail=(4.9,5.1), rout=10):
    v=[]; zs=[]
    for a,b,s,l,r0,r1 in product((.99,1.01),(.99,1.01),(.99,1.01),
                                 (73.5,76.5),(0,rout),(0,rout)):
        g=1/np.array([w[0]*a+r0,w[1]*b+r1])
        z=1/(sum(g)+1/(sh*s)); zs.append(z)
        v.append([sum(g[i] for i in range(2) if code>>i&1)/(1/z+1/l)
                  for code in range(4)])
    v=np.array(v); lo=v.min(axis=0)*rail[0]; hi=v.max(axis=0)*rail[1]
    return lo[3],hi[3],min(lo[1:]-hi[:-1]),min(zs),max(zs)


def pulse(rail,r,c,high=16,low=16):
    # Ideal periodic square wave through one RC. Threshold windows
    # are not datasheet tWH/tWL nor propagation/skew specifications.
    tau=r*c/1000
    a,b=exp(-high/tau),exp(-low/tau)
    top=rail*(1-a)/(1-a*b); bottom=top*b
    def width(th,high_state):
        if high_state:
            if top<=th: return 0.
            if bottom>=th: return high+low
            rise=tau*log((rail-bottom)/(rail-th)); fall=tau*log(top/th)
            return high-rise+fall
        if bottom>=th: return 0.
        if top<=th: return high+low
        rise=tau*log((rail-bottom)/(rail-th)); fall=tau*log(top/th)
        return low-fall+rise
    return bottom,top,width(2,True),width(.8,False)


if __name__=="__main__":
    lo=(910,1000,1100,1200,1300,1500,1600,1800,2000,2200,2400,2700)
    hi=(390,430,470,510,560,620,680,750,820,910,1000,1100)
    opts=[(a,b) for a,b in product(lo,hi) if a>b]
    for rail in ((4.5,5.5),(4.85,5.15),(4.9,5.1),(4.95,5.05)):
        for ro in (10,26.7):
            valid=[]
            for w in opts:
                m=dc(w,inf,rail,ro)
                if m[0]>=.665 and m[1]<=.77 and m[2]>.1:
                    valid.append((w,m))
            valid.sort(key=lambda x:(abs(x[0][0]/x[0][1]-2),
                                     abs((x[1][0]+x[1][1])/2-.7175)))
            print("DC",rail,ro,"total",len(opts),"amplitude+step pass",len(valid),"best",valid[:3])
    for w in ((1500,750),(1300,680),(1300,620),(1200,680),(806,392),(820,390)):
        sh=110 if w in ((806,392),(820,390)) else inf
        print("candidate",w,dc(w,sh,(4.9,5.1),26.7))
    for name,w,sh,c in (("64",(806,392),110,24),
                       ("63-original",(1500,750),inf,20),
                       ("63-1300/680",(1300,680),inf,20),
                       ("63-1300/620",(1300,620),inf,20)):
        for length,cap in product((.3,.5,1.,1.5),(30,100)):
            print("RLC",name,length,cap,*screen(w,sh,length,cap,c))
    for n,dt in product((32,64,128),(.1,.05)):
        print("convergence",n,dt,screen((1300,680),inf,1.5,30,20,sections=n,dt=dt))
    for mode,n in (("one",1),("three",3),("five",5),("eight",8)):
        rows=[pulse(3.3,22+r,n*10+c) for r,c in product((10,25,50),(2,5,10))]
        print("XO",mode,"C range",n*10+2,n*10+10,
              "worst valid high low",min(x[2] for x in rows),min(x[3] for x in rows),
              "max-load compliant cases",sum(n*10+c<=15 for r,c in product((10,25,50),(2,5,10))))
    for ser in (0,22,33,39,47):
        rows=[pulse(4.5,ser+r,n*ci+wire)
              for r,n,ci,wire in product((5,10,20,30),(4,5,6),(3,5,8,10),(2,5,10))]
        print("final branch series",ser,"cases",len(rows),
              "worst valid high/low ns",min(x[2] for x in rows),min(x[3] for x in rows))
    for width in (16,10.6,5.2):
        print("narrow pulse input",width,"58pF, 30+39ohm",
              pulse(4.5,69,58,high=width,low=32-width))
