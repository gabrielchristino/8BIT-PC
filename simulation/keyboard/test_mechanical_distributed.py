"""16-node piecewise-linear matrix, implicit Euler; exploratory, not SPICE."""
import math
import unittest

class Matrix:
    def __init__(self, pull=4700, supply=5., colcap=200e-12, rowcap=100e-12,
                 vf=.28, series=100., ron=6., reverse=1e-8, off=1e-8, junction=0., clamp=False):
        self.pull,self.supply,self.vf,self.series,self.ron=pull,supply,vf,series,ron
        self.reverse,self.off=reverse,off
        self.junction=junction
        self.clamp=clamp
        self.min_voltage=0.
        self.max_voltage=supply
        self.peak_clamp_current=0.
        self.cap=[colcap]*8+[rowcap]*8
        self.v=[supply]*8+[0.]*8

    def step(self, dt, pressed, mask, missing_diode=frozenset()):
        # Columns 0..7, rows 8..15. Forward current column -> row.
        # A missing diode is modeled as a bidirectional closed contact.
        links=[(k%8,8+k//8,k in missing_diode) for k in sorted(pressed)]
        old=self.v[:]
        d=[c/dt for c in self.cap]
        v=old[:]
        # Damped Newton on the coupled KCL equations, with exact
        # piecewise-linear Jacobian. Positive capacitive diagonal makes
        # each Jacobian symmetric positive definite.
        g=[1/self.pull]*8+[1/self.ron if mask&(1<<i) else self.off for i in range(8)]
        src=[self.supply/self.pull]*8+[0.]*8
        def clamp_current(i,x):
            # Illustrative 0.3V knee / 10ohm dynamic resistance.
            # Column input protection to both rails; row MOSFET body
            # diode to ground only. NOT actual HCT14/AO3400A parameters.
            if not self.clamp:
                return 0.,0.
            if x<-.3:
                return (x+.3)/10.,.1
            if i<8 and x>self.supply+.3:
                return (x-self.supply-.3)/10.,.1
            return 0.,0.
        def equations(x):
            f=[d[i]*(x[i]-old[i])+g[i]*x[i]-src[i] for i in range(16)]
            jac=[[0.]*16 for _ in range(16)]
            for i in range(16):
                current,conductance=clamp_current(i,x[i])
                f[i]+=current
                jac[i][i]=d[i]+g[i]+conductance
            for a,b,short in links:
                dv=x[a]-x[b]
                conductance=1/self.series if short else self.reverse+(1/self.series if dv>self.vf else 0.)
                current=dv/self.series if short else self.reverse*dv+max(0.,dv-self.vf)/self.series
                # Constant differential junction capacitance across a closed
                # switch/diode path; series resistance is not split into an
                # internal node. Open paths and shorted diodes have no Cj.
                cj=0. if short else self.junction/dt
                current+=cj*(dv-(old[a]-old[b]))
                conductance+=cj
                f[a]+=current
                f[b]-=current
                jac[a][a]+=conductance
                jac[b][b]+=conductance
                jac[a][b]-=conductance
                jac[b][a]-=conductance
            return f,jac
        def solve(a,b):
            # Cholesky without external dependencies.
            l=[[0.]*16 for _ in range(16)]
            for i in range(16):
                for j in range(i+1):
                    z=a[i][j]-sum(l[i][k]*l[j][k] for k in range(j))
                    l[i][j]=math.sqrt(z) if i==j else z/l[j][j]
            y=[0.]*16
            for i in range(16):
                y[i]=(b[i]-sum(l[i][j]*y[j] for j in range(i)))/l[i][i]
            x=[0.]*16
            for i in range(15,-1,-1):
                x[i]=(y[i]-sum(l[j][i]*x[j] for j in range(i+1,16)))/l[i][i]
            return x
        for iteration in range(100):
            f,jac=equations(v)
            norm=max(map(abs,f))
            if norm<1e-8:
                if not all(math.isfinite(x) for x in v):
                    raise RuntimeError("nonfinite node voltage")
                # Preserve strict legacy rail guard; explicit clamp mode
                # permits excursions only inside an exploratory stress
                # envelope, not a component absolute maximum rating.
                limit=.5 if self.clamp else 1e-7
                if any(x < -limit or x > self.supply+limit for x in v):
                    raise RuntimeError(f"node voltage outside modeled envelope: min={min(v):.9g} max={max(v):.9g} mask={mask:#x} keys={len(pressed)} dt={dt:g}")
                self.min_voltage=min(self.min_voltage,min(v))
                self.max_voltage=max(self.max_voltage,max(v))
                self.peak_clamp_current=max(self.peak_clamp_current,max(abs(clamp_current(i,x)[0]) for i,x in enumerate(v)))
                self.v=v
                return
            delta=solve(jac,[-x for x in f])
            merit=sum(x*x for x in f)
            scale=1.
            for _ in range(40):
                trial=[x+scale*y for x,y in zip(v,delta)]
                residual,_=equations(trial)
                if sum(x*x for x in residual)<merit:
                    v=trial
                    break
                scale*=.5
            else:
                raise RuntimeError(f"KCL line search failed: mask={mask:#x}, keys={len(pressed)}, residual={norm:g}")
        raise RuntimeError(f"implicit KCL solver did not converge: mask={mask:#x}, keys={len(pressed)}, residual={norm:g}")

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
    def test_dense_all_off(self):
        m=Matrix(series=30.)
        m.advance(480e-9,set(range(64)),0)
        self.assertTrue(all(0<=v<=5. for v in m.v))
        self.assertLess(max(m.v[:8])-min(m.v[:8]),1e-6)
        self.assertLess(max(m.v[8:])-min(m.v[8:]),1e-6)
        print("PASS dense all-off KCL symmetry")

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

    def test_parameter_corners(self):
        # Hypothetical bounds, not manufacturer-qualified corners.
        # A scenario is rejected if any sampled node lacks the target margin.
        from itertools import product
        patterns=[{0,1,8},set(range(64)),set(range(0,64,8)),
                  {k for k in range(64) if (k//8+k%8)%2==0}]
        for pull in (4700,10000):
            counts=[0,0,0,0]
            worst_low=0.
            worst_high=5.5
            for supply,cap,vf,ron,reverse,pressed in product(
                    (4.5,5.5),(200e-12,1000e-12),(.28,.40),
                    (6.,15.),(1e-8,2e-6),patterns):
                m=Matrix(pull=pull,supply=supply,colcap=cap,rowcap=cap/2,
                         vf=vf,series=30.,ron=ron,reverse=reverse)
                rows=m.scan(pressed)
                seen,ambiguous=classify(rows)
                counts[0]+=1
                counts[1]+=seen==pressed and not ambiguous
                counts[2]+=bool(pressed-seen)
                counts[3]+=bool(seen-pressed)
                for row,values in enumerate(rows):
                    for col,value in enumerate(values):
                        if 8*row+col in pressed: worst_low=max(worst_low,value)
                        else: worst_high=min(worst_high,value)
            print(f"distributed R={pull} cases={counts[0]} pass={counts[1]} missed_margin={counts[2]} false_low={counts[3]} max_pressed_V={worst_low:.6f} min_released_V={worst_high:.6f}")
            self.assertEqual(counts[0],128)
            self.assertGreater(counts[1],0)
            self.assertLess(counts[1],counts[0])

    def test_candidate_tradeoff(self):
        # Targeted comparative sweep. Vf and RON are independent proxies,
        # not an assertion that an actual diode/MOSFET meets these values.
        from itertools import product
        patterns=[set(range(64)),{k for k in range(64) if (k//8+k%8)%2==0},
                  set(range(8))]
        for pull in (4700,6800,8200,10000):
            for vf,ron in ((.28,6.),(.28,2.),(.24,2.),(.32,2.)):
                low=0.
                high=5.5
                low_fail=high_fail=passed=0
                for supply,cap,pressed in product((4.5,5.5),(200e-12,1000e-12),patterns):
                    m=Matrix(pull=pull,supply=supply,colcap=cap,rowcap=cap/2,
                             vf=vf,series=30.,ron=ron,reverse=2e-6)
                    rows=m.scan(pressed)
                    lo=max(v for r,row in enumerate(rows) for col,v in enumerate(row)
                           if 8*r+col in pressed)
                    hi=min((v for r,row in enumerate(rows) for col,v in enumerate(row)
                            if 8*r+col not in pressed),default=supply)
                    low=max(low,lo)
                    high=min(high,hi)
                    low_fail+=lo>.4
                    high_fail+=hi<2.3
                    passed+=lo<=.4 and hi>=2.3
                print(f"tradeoff R={pull} Vf={vf:.2f} Ron={ron:g} pass={passed}/12 "
                      f"low_fail={low_fail} high_fail={high_fail} "
                      f"low_margin_V={.4-low:.6f} high_margin_V={high-2.3:.6f}")
                self.assertTrue(0<=passed<=12)
                self.assertEqual(passed==12,low<=.4 and high>=2.3)
        # Analytic steady-state check with all eight columns conducting.
        # Symmetric columns, negligible leakage, row voltage = 8*I*RON.
        for pull,ron in ((4700,6.),(6800,2.),(10000,15.)):
            m=Matrix(pull=pull,vf=.28,series=30.,ron=ron,reverse=0.,off=0.)
            m.advance(8e-6,set(range(8)),1)
            current=(5.-.28)/(pull+30.+8*ron)
            expected=.28+current*(30.+8*ron)
            self.assertAlmostEqual(m.v[0],expected,places=5)
            self.assertAlmostEqual(m.v[8],8*current*ron,places=5)
        print("PASS symmetric eight-key analytic DC reference")

    def test_low_resistance_candidate(self):
        # Exploratory gate/driver-independent DC/RC proxies, not AO3400A
        # guaranteed bounds. Include resistor tolerance and diode variation.
        from itertools import product
        patterns=[set(range(64)),set(range(8)),
                  {k for k in range(64) if (k//8+k%8)%2==0}]
        for nominal in (4700,6800,8200):
            passed=low_fail=high_fail=0
            low=0.
            high=5.5
            for tol,supply,vf,ron,pressed in product(
                    (.95,1.05),(4.5,5.5),(.28,.32,.40),(.1,1.),patterns):
                m=Matrix(pull=nominal*tol,supply=supply,colcap=1000e-12,
                         rowcap=500e-12,vf=vf,series=30.,ron=ron,reverse=2e-6)
                rows=m.scan(pressed)
                lo=max(v for r,row in enumerate(rows) for j,v in enumerate(row)
                       if 8*r+j in pressed)
                hi=min((v for r,row in enumerate(rows) for j,v in enumerate(row)
                        if 8*r+j not in pressed),default=supply)
                low=max(low,lo)
                high=min(high,hi)
                low_fail+=lo>.4
                high_fail+=hi<2.3
                passed+=lo<=.4 and hi>=2.3
            print(f"low-RON R={nominal} pass={passed}/72 low_fail={low_fail} "
                  f"high_fail={high_fail} low_margin={.4-low:.6f} high_margin={high-2.3:.6f}")
            self.assertGreater(passed,0)
            self.assertLess(passed,72) # Vf=0.40 leaves no resistive headroom.
            self.assertGreater(low_fail,0)

    def test_gate_charge_budget(self):
        # Charge/current arithmetic only: constant average current is
        # assumed, not guaranteed by the ACT273 static output rating.
        q=7e-9
        gap=480e-9
        allowance=80e-9
        required=q/(gap-allowance)
        self.assertAlmostEqual(required,0.0175)
        for current,expected in ((.008,False),(.016,False),(.024,True)):
            self.assertEqual(q/current+allowance<=gap,expected)
        print(f"illustrative gate budget Q=7nC gap=480ns reserve=80ns Iavg={required*1000:.2f}mA")

    def test_diode_headroom(self):
        # Symmetric eight-key DC bound under the piecewise linear model.
        # Derive maximum Vf for the target, rather than assuming a part meets it.
        for nominal in (4700,6800,8200):
            pull=nominal*.95
            for ron in (.1,1.):
                series=30.+8*ron
                supply=5.5
                target=.4
                vf_limit=target-(supply-target)*series/pull
                print(f"diode headroom R={nominal} Ron={ron:g} Vf_limit={vf_limit:.6f}V")
                self.assertLess(vf_limit,.4)
                self.assertGreater(vf_limit,.32)
                for offset,expected in ((-.005,True),(.005,False)):
                    m=Matrix(pull=pull,supply=supply,vf=vf_limit+offset,
                             series=30.,ron=ron,reverse=0.,off=0.)
                    m.advance(8e-6,set(range(8)),1)
                    self.assertEqual(max(m.v[:8])<=target,expected)
        print("PASS diode headroom boundary positive and negative")

    def test_diode_parasitic_proxy(self):
        # Lumped sensitivity only: eight junction capacitances added to
        # each column and row. Not an actual coupled junction model.
        # Deliberately model all junctions as contributing, even open keys.
        patterns=[{0,1,8},set(range(8)),set(range(0,64,8)),
                  {k for k in range(64) if (k//8+k%8)%2==0}]
        for cj in (0.,10e-12,175e-12):
            passed=0
            lowest_high=5.5
            highest_low=0.
            for pressed in patterns:
                m=Matrix(pull=6800*1.05,supply=4.5,vf=.32,series=30.,
                         ron=1.,reverse=2e-6,colcap=1000e-12+8*cj,
                         rowcap=500e-12+8*cj)
                rows=m.scan(pressed)
                low=max(v for r,row in enumerate(rows) for j,v in enumerate(row)
                        if 8*r+j in pressed)
                high=min(v for r,row in enumerate(rows) for j,v in enumerate(row)
                         if 8*r+j not in pressed)
                lowest_high=min(lowest_high,high)
                highest_low=max(highest_low,low)
                passed+=low<=.4 and high>=2.3
            print(f"junction proxy Cj_pF={cj*1e12:g} pass={passed}/4 "
                  f"max_low={highest_low:.6f} min_high={lowest_high:.6f}")
            if cj==0.:
                self.assertEqual(passed,4)
            self.assertTrue(0<=passed<=4)

    def test_clamp_reference(self):
        # Exact single-node implicit Euler reference with lower clamp on.
        m=Matrix(clamp=True,colcap=200e-12)
        m.v[0]=-.45
        dt=1e-9
        d=200e-12/dt
        g=1/m.pull
        expected=(d*(-.45)+g*m.supply-.03)/(d+g+.1)
        m.step(dt,set(),0)
        self.assertAlmostEqual(m.v[0],expected,places=7)
        self.assertGreater(m.peak_clamp_current,0.)
        # Upper column clamp and lower row clamp are asymmetric by design.
        m=Matrix(clamp=True)
        m.v[0]=5.45
        m.v[8]=-.45
        m.step(dt,set(),0)
        self.assertLess(m.v[0],5.45)
        self.assertGreater(m.v[8],-.45)
        # An extreme excursion still fails the explicit stress envelope.
        m=Matrix(clamp=True)
        m.v[8]=10.
        with self.assertRaisesRegex(RuntimeError,"outside modeled envelope"):
            m.step(dt,set(),0)
        print("PASS clamp analytical reference and excursion rejection")

    def test_coupled_capacitance(self):
        # Independent exact backward-Euler reference for two nodes
        # connected by a capacitor, with a column pull-up and an off row.
        m=Matrix(pull=6800,colcap=200e-12,rowcap=100e-12,
                 vf=10.,reverse=0.,off=0.,junction=175e-12)
        m.v[0]=1.
        m.v[8]=0.
        dt=80e-9
        a=200e-12/dt
        b=100e-12/dt
        j=175e-12/dt
        g=1/6800
        x=(a+j)+5*g
        y=-j
        det=(a+g+j)*(b+j)-j*j
        expected_col=((b+j)*x+j*y)/det
        expected_row=(j*x+(a+g+j)*y)/det
        m.step(dt,{0},0)
        self.assertAlmostEqual(m.v[0],expected_col,places=6)
        self.assertAlmostEqual(m.v[8],expected_row,places=6)
        # An open switch must not couple the column and row in this model.
        m=Matrix(junction=175e-12)
        m.step(dt,set(),0)
        self.assertAlmostEqual(m.v[8],0.,places=7)
        print("PASS coupled junction two-node analytical reference and open path")

    def test_coupled_junction_sweep(self):
        patterns=[{0,1,8},set(range(8)),set(range(0,64,8)),
                  {k for k in range(64) if (k//8+k%8)%2==0},set(range(64))]
        for cj in (0.,10e-12,175e-12):
            passed=0
            low=0.
            high=4.5
            for pressed in patterns:
                m=Matrix(pull=6800*1.05,supply=4.5,vf=.32,series=30.,
                         ron=1.,reverse=2e-6,colcap=1000e-12,
                         rowcap=500e-12,junction=cj)
                rows=m.scan(pressed)
                low=max(low,max(v for r,row in enumerate(rows) for j,v in enumerate(row)
                                if 8*r+j in pressed))
                high=min(high,min((v for r,row in enumerate(rows) for j,v in enumerate(row)
                                   if 8*r+j not in pressed),default=4.5))
                seen,ambiguous=classify(rows)
                passed+=seen==pressed and not ambiguous
            print(f"coupled Cj_pF={cj*1e12:g} pass={passed}/5 max_low={low:.6f} min_high={high:.6f}")
            if cj==0.:
                self.assertEqual(passed,5)
        # Compare the actual coupled solver at two resolutions.
        pressed={0,1,8,63}
        # Reproduce the original failure with strict unclamped rail guard.
        with self.assertRaisesRegex(RuntimeError,"outside modeled envelope"):
            Matrix(series=30.,junction=10e-12).scan(pressed,dt=40e-9)
        models=[Matrix(series=30.,junction=10e-12,clamp=True) for _ in range(2)]
        coarse=models[0].scan(pressed,dt=80e-9)
        fine=models[1].scan(pressed,dt=40e-9)
        for dt,m in zip((80,40),models):
            print(f"clamped dt_ns={dt} min_V={m.min_voltage:.9f} max_V={m.max_voltage:.9f} peak_clamp_A={m.peak_clamp_current:.9g}")
        self.assertEqual(classify(coarse),(pressed,set()))
        self.assertEqual(classify(fine),(pressed,set()))
        error=max(abs(a-b) for x,y in zip(coarse,fine) for a,b in zip(x,y))
        print(f"coupled junction refinement difference {error:.6f} V")
        self.assertLess(error,.1)

    def test_candidate_coupled_corners(self):
        # Candidate stress screen, with independently tracked voltage
        # margins and transient envelope. Not manufacturer qualification.
        from itertools import product
        patterns=[{0,1,8},set(range(64)),set(range(8)),
                  {k for k in range(64) if (k//8+k%8)%2==0}]
        for nominal in (4700,6800,8200):
            passed=low_fail=high_fail=0
            worst_low=0.
            worst_high=5.5
            peak_over=peak_under=peak_current=0.
            for tol,supply,vf,cj,pressed in product(
                    (.95,1.05),(4.5,5.5),(.28,.32),(10e-12,20e-12),patterns):
                m=Matrix(pull=nominal*tol,supply=supply,colcap=1000e-12,
                         rowcap=500e-12,vf=vf,series=30.,ron=1.,
                         reverse=2e-6,junction=cj,clamp=True)
                rows=m.scan(pressed)
                lo=max(v for r,row in enumerate(rows) for j,v in enumerate(row)
                       if 8*r+j in pressed)
                hi=min((v for r,row in enumerate(rows) for j,v in enumerate(row)
                        if 8*r+j not in pressed),default=supply)
                low_fail+=lo>.4
                high_fail+=hi<2.3
                passed+=lo<=.4 and hi>=2.3
                worst_low=max(worst_low,lo)
                worst_high=min(worst_high,hi)
                peak_over=max(peak_over,m.max_voltage-supply)
                peak_under=max(peak_under,-m.min_voltage)
                peak_current=max(peak_current,m.peak_clamp_current)
            print(f"coupled candidate R={nominal} pass={passed}/64 "
                  f"low_fail={low_fail} high_fail={high_fail} "
                  f"low_margin={.4-worst_low:.6f} high_margin={worst_high-2.3:.6f} "
                  f"overshoot_V={peak_over:.6f} undershoot_V={peak_under:.6f} "
                  f"peak_clamp_A={peak_current:.9g}")
            self.assertGreater(passed,0)
            self.assertEqual(passed==64,low_fail==0 and high_fail==0)

    def test_gate_delay_schedule(self):
        # Explicit delayed switch events, independent of gate charge model.
        # Timing inputs are hypothetical, NOT guaranteed device delays.
        # Hold prior row active until its turn-off delay expires.
        pressed={0,1,8,17,26,35,44,53,62,63}
        dt=40e-9
        for off_ticks,on_ticks in ((2,2),(10,4),(16,2)):
            m=Matrix(pull=6800*1.05,supply=4.5,colcap=1000e-12,
                     rowcap=500e-12,vf=.32,series=30.,ron=1.,
                     reverse=2e-6,junction=20e-12,clamp=True)
            observations=[]
            overlap=0
            previous=7
            for row in range(8):
                # Command previous row off at tick 0, next row on at
                # tick 12 (480ns). Sample at tick 212 (8us later).
                for tick in range(212):
                    mask=(1<<previous if tick<off_ticks else 0)
                    if tick>=12+on_ticks:
                        mask|=1<<row
                    overlap+=mask.bit_count()>1
                    m.step(dt,pressed,mask)
                observations.append(tuple(m.v[:8]))
                previous=row
            seen,ambiguous=classify(observations)
            print(f"gate schedule off_ns={40*off_ticks} on_ns={40*on_ticks} "
                  f"overlap_ticks={overlap} bitmap_ok={seen==pressed and not ambiguous} "
                  f"min_V={m.min_voltage:.6f} max_V={m.max_voltage:.6f} "
                  f"peak_clamp_A={m.peak_clamp_current:.9g}")
            self.assertEqual(overlap,8*max(0,off_ticks-12-on_ticks))
            if off_ticks<=12:
                self.assertEqual(classify(observations),(pressed,set()))
                self.assertEqual(overlap,0)
            else:
                self.assertGreater(overlap,0)

    def test_repeat_and_release(self):
        m=Matrix(series=30.)
        for pressed in (set(range(64)),set(),{0,1,8},set(range(0,64,8)),set()):
            self.assertEqual(classify(m.scan(pressed)),(pressed,set()))
        print("PASS consecutive distributed scans with retained node charge")

    def test_step_refinement(self):
        pressed={0,1,8,63}
        coarse=Matrix(series=30.).scan(pressed,dt=80e-9)
        fine=Matrix(series=30.).scan(pressed,dt=40e-9)
        self.assertEqual(classify(coarse),(pressed,set()))
        self.assertEqual(classify(fine),(pressed,set()))
        error=max(abs(a-b) for x,y in zip(coarse,fine) for a,b in zip(x,y))
        print(f"80ns vs 40ns sampled voltage difference {error:.6f} V")
        self.assertLess(error,.1)

    def test_axial_keyboard_part_screen(self):
        # BAT85S: Vishay 85513 rev 2.2, 25 C, max VF .32 V at 1 mA.
        # 2N7000: onsemi NDS7002A/D rev 11, max RON 5.3 ohm at
        # VGS=4.5 V, ID=75 mA, 25 C. Neither value is a full-temperature bound.
        pull=6800*.95
        supply=5.5
        target=.4
        vf=.32
        series=30.
        # Upper bound on column pull-up current, even with ideal zero drop.
        self.assertLess(supply/pull, .001)
        def pressed_voltage(vf, ron):
            path=series+8*ron
            return vf+(supply-vf)*path/(pull+path)
        base=pressed_voltage(vf,1.)
        conditional=pressed_voltage(vf,5.3)
        self.assertLess(base,target)
        self.assertLess(conditional,target)
        self.assertGreater(pressed_voltage(.4,1.),target)
        self.assertGreater(pressed_voltage(vf,15.),target)
        # Even an ideal 4.5 V driver cannot guarantee 4.5 V at the gate
        # through the existing 330 ohm / 100 kohm network at minimum rail.
        gate_ceiling=4.5*100000/(100000+330)
        self.assertLess(gate_ceiling,4.5)
        print(f"BAT85S 25C screen pull_mA_max={1000*supply/pull:.6f} "
              f"low_V_Ron1={base:.6f} low_V_Ron5p3={conditional:.6f} "
              f"ideal_gate_ceiling_V={gate_ceiling:.6f}; "
              "2N7000 not qualified; physical validation BLOCKED")

    def test_tn0702_catalogue_screen(self):
        # DS20005941A pp. 2-3: 5 ohm at VGS=2 V/50 mA,
        # 2.5 ohm at 3 V/200 mA, 25 C; Ciss max 200 pF at VDS=20 V.
        # Use conservative DC proxies, not a guaranteed low-current curve.
        pull=6800*.95
        vf=.32
        supply=5.5
        def low(ron):
            path=30+8*ron
            return vf+(supply-vf)*path/(pull+path)
        self.assertLess(8*supply/pull,.05)
        self.assertLess(low(2.5),.4)
        self.assertLess(low(5.),.4)
        self.assertGreater(low(15.),.4)
        # Conditional gate RC, not a switching guarantee: 4.4/.1 V
        # driver endpoints, 330 ohm + illustrative 50 ohm driver,
        # 100k pulldown, assumed effective C (not bounded by Ciss at 20 V).
        r=380.
        rpd=100000.
        hi=4.4*rpd/(rpd+r)
        lo=.1*rpd/(rpd+r)
        tau=(r*rpd/(r+rpd))*200e-12
        def off_time(cap_scale):
            return tau*cap_scale*math.log((hi-lo)/(.5-lo))
        self.assertGreater(hi,3.)
        self.assertLess(off_time(1),400e-9)
        self.assertGreater(off_time(4),400e-9)
        print(f"TN0702 conditional DC low_R2p5={low(2.5):.6f}V "
              f"low_R5={low(5.):.6f}V gate_high={hi:.6f}V "
              f"off_to_0p5={off_time(1)*1e9:.3f}ns; physical qualification BLOCKED")

    def test_tn0702_coupled_proxy(self):
        # Reuse existing coupled model; 125 pF Coss added as a
        # sensitivity proxy, not a guaranteed capacitance at 5 V.
        # RON 2.5/5 ohm are catalogue test-point proxies at 25 C.
        from itertools import product
        patterns=[{0,1,8},set(range(64)),
                  {k for k in range(64) if (k//8+k%8)%2==0}]
        passed=0
        worst_low=0.
        worst_high=5.5
        for ron,supply,pressed in product((2.5,5.),(4.5,5.5),patterns):
            m=Matrix(pull=6800*(.95 if supply==5.5 else 1.05),
                     supply=supply,colcap=1000e-12,rowcap=625e-12,
                     vf=.32,series=30.,ron=ron,reverse=2e-6,
                     junction=20e-12,off=2e-8,clamp=True)
            rows=m.scan(pressed)
            lo=max(v for r,row in enumerate(rows) for j,v in enumerate(row)
                   if 8*r+j in pressed)
            hi=min((v for r,row in enumerate(rows) for j,v in enumerate(row)
                    if 8*r+j not in pressed),default=supply)
            worst_low=max(worst_low,lo)
            worst_high=min(worst_high,hi)
            passed+=lo<=.4 and hi>=2.3
        # Keep the result exploratory: even a proxy failure is useful
        # evidence against substitution, not a failure of the baseline.
        self.assertEqual(passed==12,worst_low<=.4 and worst_high>=2.3)
        self.assertTrue(0<=passed<=12)
        print(f"TN0702 coupled proxy {passed}/12 max_low={worst_low:.6f} "
              f"min_high={worst_high:.6f}; physical qualification BLOCKED")

if __name__=="__main__":
    unittest.main(verbosity=2)
