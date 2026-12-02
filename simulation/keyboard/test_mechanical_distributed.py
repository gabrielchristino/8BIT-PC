"""16-node piecewise-linear matrix, implicit Euler; exploratory, not SPICE."""
import math
import unittest

class Matrix:
    def __init__(self, pull=4700, supply=5., colcap=200e-12, rowcap=100e-12,
                 vf=.28, series=100., ron=6., reverse=1e-8, off=1e-8):
        self.pull,self.supply,self.vf,self.series,self.ron=pull,supply,vf,series,ron
        self.reverse,self.off=reverse,off
        self.cap=[colcap]*8+[rowcap]*8
        self.v=[supply]*8+[0.]*8

    def step(self, dt, pressed, mask, missing_diode=frozenset()):
        # Columns 0..7, rows 8..15. Forward current column -> row.
        # A missing diode is modeled as a bidirectional closed contact.
        links=[(k%8,8+k//8,k in missing_diode) for k in sorted(pressed)]
        old=self.v[:]
        d=[c/dt for c in self.cap]
        v=old[:]
        # Nonlinear coordinate solve of the implicit KCL equations.
        # Each local equation is strictly monotonic; bisection handles knees.
        adj=[[] for _ in range(16)]
        for a,b,short in links:
            adj[a].append((b,1,short))
            adj[b].append((a,-1,short))
        g=[1/self.pull]*8+[1/self.ron if mask&(1<<i) else self.off for i in range(8)]
        src=[self.supply/self.pull]*8+[0.]*8
        def residual(i,x):
            result=d[i]*(x-old[i])+g[i]*x-src[i]
            for j,sign,short in adj[i]:
                dv=sign*(x-v[j])
                current=dv/self.series if short else self.reverse*dv+max(0.,dv-self.vf)/self.series
                result+=sign*current
            return result
        for iteration in range(500):
            change=0.
            for i in range(16):
                lo,hi=0.,self.supply
                for _ in range(32):
                    mid=(lo+hi)/2
                    if residual(i,mid)>0: hi=mid
                    else: lo=mid
                x=(lo+hi)/2
                change=max(change,abs(x-v[i]))
                v[i]=x
            if change<1e-8 and max(abs(residual(i,v[i])) for i in range(16))<1e-8:
                self.v=v
                return
        raise RuntimeError("implicit KCL solver did not converge")

    def advance(self, duration, pressed, mask, dt=80e-9, missing_diode=frozenset()):
        n=round(duration/dt)
        assert n>0 and abs(n*dt-duration)<1e-15
        for _ in range(n):
            self.step(dt,pressed,mask,missing_diode)

    def scan(self,pressed,dt=80e-9,missing_diode=frozenset()):
        observations=[]
        for row in range(8):
            self.advance(480e-9,pressed,0,dt,missing_diode)
            self.advance(8e-6,pressed,1<<row,dt,missing_diode)
            observations.append(tuple(self.v[:8]))
        return observations

def classify(rows):
    return {8*r+c for r,row in enumerate(rows) for c,v in enumerate(row) if v<=.4}, \
           {8*r+c for r,row in enumerate(rows) for c,v in enumerate(row) if .4<v<2.3}

class Tests(unittest.TestCase):
    def test_rc_reference(self):
        m=Matrix()
        m.v[0]=0.
        m.step(80e-9,set(),0)
        expected=5*80e-9/(4700*200e-12+80e-9)
        self.assertAlmostEqual(m.v[0],expected,places=7)

    def test_topologies(self):
        patterns=[set(),{0},{0,1,8},{0,9,18,27,36,45,54,63},
                  set(range(8)),set(range(0,64,8)),set(range(64))]
        for pull in (4700,10000):
            for pressed in patterns:
                m=Matrix(pull=pull,series=30.)
                seen,ambiguous=classify(m.scan(pressed))
                self.assertEqual(seen,pressed,(pull,pressed,seen))
                self.assertFalse(ambiguous,(pull,pressed,ambiguous))
        print("PASS 14 topology scans including all 64 pressed; 896 sampled columns")

    def test_missing_diode_negative(self):
        pressed={0,1,8}
        m=Matrix(series=30.)
        seen,ambiguous=classify(m.scan(pressed,missing_diode=pressed))
        self.assertTrue(9 in seen or 9 in ambiguous,(seen,ambiguous))

    def test_excess_cap_negative(self):
        m=Matrix(pull=10000,colcap=100e-9,series=30.)
        seen,ambiguous=classify(m.scan({0}))
        self.assertTrue(seen!={0} or ambiguous)

    def test_step_refinement(self):
        pressed={0,1,8,63}
        coarse=Matrix(series=30.).scan(pressed,dt=80e-9)
        fine=Matrix(series=30.).scan(pressed,dt=40e-9)
        self.assertEqual(classify(coarse),(pressed,set()))
        self.assertEqual(classify(fine),(pressed,set()))
        error=max(abs(a-b) for x,y in zip(coarse,fine) for a,b in zip(x,y))
        print(f"80ns vs 40ns sampled voltage difference {error:.6f} V")
        self.assertLess(error,.1)

if __name__=="__main__":
    unittest.main(verbosity=2)
