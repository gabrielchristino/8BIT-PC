"""Bound the Rev10 switched-resistor RGB332 candidate at a 75-ohm load."""

import math
import unittest


from rgb332_ladder import (BLUE, BLUE_SHUNT, BLEED, LOAD, LOAD_TOLERANCE, RED_GREEN, REFERENCE,
                          RG_SHUNT, SWITCH_RESISTANCE, parallel, voltage)


def voltage_ratio_bounds(code, weights, shunt):
    # For a fixed code, higher active conductance raises voltage.
    # Higher ground conductance lowers it. This also covers interior values.
    branch_limits = tuple((weight * .99 + SWITCH_RESISTANCE[0], weight * 1.01 + SWITCH_RESISTANCE[1])
                          for weight in weights)
    lower_branches = tuple(upper if code & (1 << index) else lower
                           for index, (lower, upper) in enumerate(branch_limits))
    upper_branches = tuple(lower if code & (1 << index) else upper
                           for index, (lower, upper) in enumerate(branch_limits))
    return (voltage(code, lower_branches, shunt * .99, LOAD * (1 - LOAD_TOLERANCE), 1),
            voltage(code, upper_branches, shunt * 1.01, LOAD * (1 + LOAD_TOLERANCE), 1))


def solve_channel_iv(rail, weights, shunt, load, code, pin_curves):
    """Solve monotone (pin volts, outward amps) curves at a fixed rail.

    Each pin supplies a pair (high_curve, low_curve). Tables must
    include the operating interval; no extrapolation. Return node V,
    local source differential Z at that node, and pin currents.
    The load is excluded from Z but included in the DC operating point.
    Curves must include the appropriate clamp currents and references
    before calling this solver; it is not itself an IBIS parser.
    """
    from bisect import bisect_right
    tables = []
    for bit, (weight, curves) in enumerate(zip(weights, pin_curves, strict=True)):
        if weight <= 0:
            raise ValueError('nonpositive weight')
        curve = curves[0 if code & (1 << bit) else 1]
        if len(curve) < 2 or not all(b[0] > a[0] and b[1] <= a[1]
                                    for a,b in zip(curve,curve[1:])):
            raise ValueError('nonmonotone I-V table')
        table = tuple((v-weight*i, i) for v,i in curve)
        if table[0][0] > 0 or table[-1][0] < rail:
            raise ValueError('I-V table does not span node interval')
        tables.append((tuple(v for v,_ in table),table))

    def branch(v, xs, table):
        k=min(len(xs)-2,max(0,bisect_right(xs,v)-1))
        a,b=table[k:k+2]
        slope=(b[1]-a[1])/(b[0]-a[0])
        return a[1]+slope*(v-a[0]),slope

    a,b=0.,rail
    for _ in range(45):
        v=(a+b)/2
        currents=[branch(v,*t) for t in tables]
        if sum(i for i,_ in currents)>v/shunt+(v/load if load else 0): a=v
        else: b=v
    v=(a+b)/2
    currents=[branch(v,*t) for t in tables]
    z=1/(1/shunt-sum(s for _,s in currents))
    amps=tuple(i for i,_ in currents)
    if abs(sum(amps)-v/shunt-(v/load if load else 0))>1e-10:
        raise ValueError('KCL residual')
    return v,z,amps


def synthetic_iv(rail,rh,rl,knee):
    # Synthetic piecewise-linear fixture, NOT TI data.
    delta=sorted(set((0,.025,.05,.1,.2,rail/2,rail)))
    def amp(d,r):
        return min(d,.1)/r+max(d-.1,0)/(r+knee)
    return (tuple(sorted((rail-d,amp(d,rh)) for d in delta)),
            tuple((d,-amp(d,rl)) for d in delta))


class Rgb332Dac(unittest.TestCase):
    def test_regulated_lvc_nonlinear_iv_fixture(self):
        # Prepare measured/vendor I-V table ingestion without inventing
        # TI curves. SCAM008 Rev C is advertised at TI product page:
        # https://www.ti.com/lit/ibs/SCAM008 (not retrieved locally).
        # No vendor model embedded or downloaded during CI.
        from itertools import product
        w=(442,287)
        s=143
        rail=3.3
        linear=synthetic_iv(rail,10,10,0)
        for code in range(4):
            v,z,_=solve_channel_iv(rail,w,s,75,code,(linear,linear))
            self.assertAlmostEqual(v,voltage(code,(452,297),s,75,rail))
            self.assertAlmostEqual(z,parallel((s,452,297)))
        with self.assertRaisesRegex(ValueError,'nonmonotone'):
            solve_channel_iv(rail,w,s,75,3,((linear[0][::-1],linear[1]),linear))
        with self.assertRaisesRegex(ValueError,'span'):
            solve_channel_iv(rail,w,s,75,3,((linear[0][1:-1],linear[1]),linear))
        solves=0
        for name,profiles,expected in (
                ('synthetic 5..15ohm',((5,5,0),(12,12,3)),True),
                ('weak high negative',((35,10,0),),False),
                ('weak low negative',((10,100,0),),False)):
            passed=True
            min_white,max_white,min_step=math.inf,-math.inf,math.inf
            zlo,zhi=math.inf,-math.inf
            worst_current=0
            for rail in (3.201,3.399):
                levels=[[] for _ in range(4)]
                curves=[synthetic_iv(rail,*p) for p in profiles]
                for w0,w1,s,l in product((442*.99,442*1.01),(287*.99,287*1.01),
                                          (143*.99,143*1.01),(73.5,76.5)):
                    for pin_curves in product(curves,repeat=2):
                        for code in range(4):
                            v,z,i=solve_channel_iv(rail,(w0,w1),s,l,code,pin_curves)
                            _,z_open,_=solve_channel_iv(rail,(w0,w1),s,None,code,pin_curves)
                            solves+=2
                            levels[code].append(v)
                            zlo=min(zlo,z,z_open)
                            zhi=max(zhi,z,z_open)
                            worst_current=max(worst_current,*map(abs,i))
                self.assertLess(max(levels[0]),1e-10)
                min_white=min(min_white,min(levels[-1]))
                max_white=max(max_white,max(levels[-1]))
                min_step=min(min_step,min(min(b)-max(a)
                                         for a,b in zip(levels,levels[1:])))
            passed=(min_white>=.665 and max_white<=.77 and min_step>.10
                    and zlo>=67.5 and zhi<=82.5 and worst_current<.012)
            self.assertEqual(passed,expected)
            if name=='weak high negative':
                self.assertLess(min_white,.665)
            if name=='weak low negative':
                self.assertGreater(zhi,82.5)
            print("LVC IV SYNTHETIC",name,"white",min_white,max_white,
                  "step",min_step,"Z",zlo,zhi,"pin max mA",1000*worst_current,
                  "pass",passed)
        self.assertEqual(solves,1536)
        print("PASS LVC nonlinear IV solver synthetic controls",solves)
        print("OPEN SCAM008 not imported; measured/vendor curves at rail/PVT, "
              "clamps, SSO, package parasitics, dynamic behavior and actual "
              "DIP sourcing still required; no LVC qualification")

    def test_dc_amplitude_impedance_and_levels(self):
        for name, weights, shunt, step_limit in (
                ("red/green", RED_GREEN, RG_SHUNT, .06), ("blue", BLUE, BLUE_SHUNT, .10)):
            with self.subTest(channel=name):
                levels = [voltage_ratio_bounds(code, weights, shunt) for code in range(1 << len(weights))]
                self.assertEqual(levels[0], (0, 0))
                white_min, white_max = (ratio * rail for ratio, rail in zip(levels[-1], REFERENCE, strict=True))
                self.assertGreaterEqual(white_min, .665)
                self.assertLessEqual(white_max, .77)
                # Adjacent levels on the same rail. The bound allows independent branch variation.
                step = REFERENCE[0] * min(b[0] - a[1] for a, b in zip(levels, levels[1:]))
                self.assertGreater(step, step_limit)
                z_min = parallel((shunt * .99, *(weight * .99 for weight in weights)))
                z_max = parallel((shunt * 1.01, *(weight * 1.01 + SWITCH_RESISTANCE[1] for weight in weights)))
                self.assertGreaterEqual(z_min, 67.5)
                self.assertLessEqual(z_max, 82.5)
                print(f"{name}: white={white_min:.6f}..{white_max:.6f}V "
                      f"source={z_min:.3f}..{z_max:.3f}ohm min step on same rail={step:.6f}V")

    def test_permuted_bits_and_direct_act_buffer_negative(self):
        permuted = tuple(reversed(RED_GREEN))
        self.assertGreater(voltage_ratio_bounds(1, permuted, RG_SHUNT)[0], voltage_ratio_bounds(2, permuted, RG_SHUNT)[1])
        # Original 5 V ACT244 candidate at 1% resistor/load corners.
        # 35 ohms is an engineering proxy for driven output, not a datasheet limit.
        direct = (1870, 931, 464)
        low = voltage(7, tuple(r * 1.01 + 35 for r in direct), 105 * .99, 75 * .99, 4.5)
        high = voltage(7, tuple(r * .99 for r in direct), 105 * 1.01, 75 * 1.01, 5.5)
        self.assertLess(low, .63)
        self.assertGreater(high, .77)
        previous_blue_white = REFERENCE[0] * voltage_ratio_bounds(3, (453, 301), 130)[0]
        self.assertLess(previous_blue_white, .665)
        print(f"direct ACT244 wide-rail negative: white={low:.6f}..{high:.6f}V, "
              f"previous switched blue worst white={previous_blue_white:.6f}V")

    def test_loaded_current_and_supply_capacity(self):
        for weights, shunt in ((RED_GREEN, RG_SHUNT), (BLUE, BLUE_SHUNT)):
            for index, resistor in enumerate(weights):
                # Other switches grounded and all resistances at minimum maximize the branch current.
                return_path = parallel((shunt * .99, LOAD * (1 - LOAD_TOLERANCE),
                                        *(weight * .99 for i, weight in enumerate(weights) if i != index)))
                self.assertLess(REFERENCE[1] / (resistor * .99 + return_path), .010)
        self.assertGreater(REFERENCE[0] / (BLEED * 1.01), .001)
        short_branch = REFERENCE[1] / (min(RED_GREEN + BLUE) * .99)
        self.assertLess(short_branch, .060)
        total_short = REFERENCE[1] * sum(1 / (r * .99) for r in (*RED_GREEN, *RED_GREEN, *BLUE, BLEED))
        self.assertLess(total_short, .065)
        # Reserve 75 mA for the DAC supply. RthetaJA applies to the specified reference board.
        power = (5.5 - REFERENCE[0]) * .075 + 5.5 * .000425
        junction = 85 + power * 193.4
        self.assertLess(junction, 125)
        print(f"DAC branch short={short_branch * 1000:.3f}mA, aggregate={total_short * 1000:.3f}mA, "
              f"LDO board estimate Tj={junction:.2f}C")

    def test_pth_ldo_reference_screen(self):
        # MCP1700-3302E/TO DS20001826F pp3-4:
        # +/-3% at VIN=4.3V, IOUT=100uA, over TJ;
        # line +/-1%/V (4.3..6V), load +/-1.5% (0.1..250mA).
        # Sum independent allowances at 5.5V conservatively. This
        # is a conditional screen, not a statistical or physical bound.
        options = (("LP5907 reference", .02),
                   ("MCP1700 initial", .03),
                   ("MCP1700 line/load screen", .03+.012+.015))
        for name, tolerance in options:
            low, high = 3.3*(1-tolerance), 3.3*(1+tolerance)
            rg = [voltage_ratio_bounds(code, RED_GREEN, RG_SHUNT) for code in range(8)]
            blue = [voltage_ratio_bounds(code, BLUE, BLUE_SHUNT) for code in range(4)]
            # Enumerate every RGB332 word with independent branch bounds.
            count = 0
            for word in range(256):
                channels = (rg[word>>5], rg[(word>>2)&7], blue[word&3])
                for lo, hi in channels:
                    self.assertLessEqual(0, lo*low)
                    self.assertLessEqual(lo*low, hi*high)
                count += 1
            self.assertEqual(count, 256)
            for channel, levels in (("RG", rg), ("B", blue)):
                white_min, white_max = levels[-1][0]*low, levels[-1][1]*high
                # Diagnostic: even an ideal uniform gain adjustment cannot
                # meet both endpoints if its feasible interval is empty.
                gain_min, gain_max = .665/white_min, .77/white_max
                print(f"PTH LDO CONDITIONAL {name} {channel}: "
                      f"white={white_min:.6f}..{white_max:.6f}V "
                      f"ideal gain interval={gain_min:.6f}..{gain_max:.6f}")
                if tolerance == .02:
                    self.assertGreaterEqual(white_min, .665)
                    self.assertLessEqual(white_max, .77)
                else:
                    self.assertLess(white_min, .665)
                if tolerance > .05:
                    self.assertGreater(gain_min, gain_max)
            # The existing 75mA supply reserve is below the MCP1700
            # rating, but does not establish dynamic rail response.
            if tolerance > .02:
                self.assertGreater(4.75-high-.350, 0)
        print("OPEN MCP1700 PTH: white minimum fails; combined tolerance "
              "also defeats ideal gain-only correction; noise density at "
              "1kHz not comparable to LP5907 integrated noise; "
              "PSRR, transient load, startup, reverse current, "
              "effective capacitance and thermal remain open. No promotion.")

    def test_to220_ldo_rail_and_transient_screen(self):
        # TI LM1117T-3.3/NOPB SNOS412Q pp5,6,15: 3.235..3.365V
        # at VIN 4.75..10V, IOUT 0..800mA, TJ 0..125C.
        # MCP1825S DS20002056C pp7-8: +/-2.5% at 1mA and stated
        # VIN; line/load contributions separate. No substitution.
        channels = ((RED_GREEN, RG_SHUNT, .06), (BLUE, BLUE_SHUNT, .10))
        levels = [(weights, shunt, step, [voltage_ratio_bounds(code, weights, shunt)
                   for code in range(1 << len(weights))])
                  for weights, shunt, step in channels]
        # Both white amplitude and adjacent levels constrain the rail.
        min_rail = max(max(.665 / a[-1][0],
                       step / min(b[0]-c[1] for c,b in zip(a,a[1:])))
                       for _,_,step,a in levels)
        max_rail = min(.77 / a[-1][1] for _,_,_,a in levels)
        self.assertAlmostEqual(min_rail, 3.2205028104390916)
        self.assertAlmostEqual(max_rail, 3.4993656223765064)
        for name, low, high, expected in (
                ("LM1117T-3.3", 3.235, 3.365, True),
                ("MCP1825S initial", 3.3*.975, 3.3*1.025, False),
                ("MCP1825S additive screen", 3.3*(1-.03868), 3.3*(1+.03868), False)):
            ok = low >= min_rail and high <= max_rail
            self.assertEqual(ok, expected)
            print(f"TO220 LDO CONDITIONAL {name}: rail={low:.6f}..{high:.6f}V "
                  f"white RG/B min={levels[0][3][-1][0]*low:.6f}/"
                  f"{levels[1][3][-1][0]*low:.6f}V pass={ok}")
        droop = 3.235-min_rail
        self.assertAlmostEqual(droop, .0144971895609084)
        print(f"LM1117 CONDITIONAL droop budget={droop*1000:.3f}mV")
        # Isolated capacitor discharge model before regulator response:
        # lumped Ceff and effective series resistance. Not a loop
        # stability model, ignores distributed 100nF bypasses/ESL.
        # LM1117 requires at least 10uF tantalum, ESR .3..22ohm.
        # ESR grid here is an exploratory lumped series value, NOT a
        # claim about impedance of the actual parallel bypass network.
        from itertools import product
        rows = []
        for cap, fraction, esr, ma, ns in product(
                (10,22,47), (.5,.8,1), (.3,.5,1), (10,30,75), (128,1000,10000)):
            effective = cap*fraction
            delta = ma/1000*(esr+(ns/1000)/effective)
            ok = effective >= 10 and delta <= droop
            rows.append(ok)
        self.assertEqual(len(rows), 243)
        self.assertEqual(sum(rows), 72)
        self.assertGreater(.075*.3, droop) # full reserve step stress
        self.assertLess(.030*(.3+.128/22), droop)
        self.assertLess(2.2+.1+.1, 10) # existing nominal output capacitors
        # A 147-ohm blue shunt appears attractive but already exceeds
        # the unchanged impedance limit at the worst branch corner.
        z = parallel((147*1.01, *(r*1.01+SWITCH_RESISTANCE[1] for r in BLUE)))
        self.assertGreater(z, 82.5)
        print("PASS TO220 conditional rail/transient screen 72/243; "
              "147ohm blue shunt negative")
        print("OPEN LM1117: existing COUT inadequate; input headroom "
              "and dynamic/ESR/loop stability, noise/PSRR, reverse current, "
              "temperature and physical layout need qualification. No promotion.")

    def test_pth_ldo_pattern_load_screen(self):
        # TI LP2950ACZ-3.3/NOPB SNVS764R sec.6.6, 8.2.1.2:
        # 3.254..3.346V at 100uA..100mA over temperature, VIN=4.3V.
        # Add independent +/-0.2% line allowance conservatively.
        # Output capacitor guidance >=2.2uF, ceramic with series
        # resistance .1..2ohm; loop qualification remains necessary.
        rg, blue = (RED_GREEN, RG_SHUNT), (BLUE, BLUE_SHUNT)
        min_rail = max(.665/voltage_ratio_bounds((1<<len(w))-1,w,s)[0]
                       for w,s in (rg,blue))
        def channel_current(code, weights, shunt):
            # All resistor values at lower limit, zero switch RON,
            # minimum monitor termination. Supply current increases
            # with either active or grounded conductance by KCL.
            active = sum(1/(r*.99) for i,r in enumerate(weights) if code&(1<<i))
            ground = sum(1/(r*.99) for i,r in enumerate(weights) if not code&(1<<i))
            ground += 1/(shunt*.99)+1/(LOAD*(1-LOAD_TOLERANCE))
            return active*ground/(active+ground)
        def currents(rail):
            return [rail*(channel_current(word>>5,*rg)
                          +channel_current((word>>2)&7,*rg)
                          +channel_current(word&3,*blue)+1/(BLEED*.99))
                    for word in range(256)]
        from itertools import product
        for name, low, high, esrs, expected in (
                ("LM1117",3.235,3.365,(.3,.5,1),3),
                ("LP2950AC",3.254-.0066,3.346+.0066,(.1,.2,.3,.5),27)):
            loads = currents(high)
            self.assertEqual(loads.index(max(loads)),255)
            self.assertEqual(loads.index(min(loads)),0)
            self.assertLess(max(loads),.05)
            # Bound all 65536 color-to-color steady resistive changes.
            # Difference of upper-bound currents is NOT itself a bound.
            # Instead subtract only the minimum guaranteed bleed at
            # the high rail, with maximum bleed resistance.
            step = max(loads)-high/(BLEED*1.01)
            self.assertGreater(step,max(loads)-min(loads))
            self.assertLess(step,.05)
            self.assertLess(high*sum(1/(r*.99) for r in
                            (*RED_GREEN,*RED_GREEN,*BLUE,BLEED)),.065)
            droop = low-min_rail
            self.assertGreater(droop,0)
            results = []
            for ceff, esr, ns in product((10,22,47),esrs,(128,1000,10000)):
                delta = step*(esr+(ns/1000)/ceff)
                results.append(delta <= droop)
            print(f"PTH LDO PATTERN {name}: 256 colors, "
                  f"max DC={max(loads)*1000:.3f}mA, "
                  f"step bound={step*1000:.3f}mA, droop={droop*1000:.3f}mV, "
                  f"conditional {sum(results)}/{len(results)}")
            self.assertEqual(sum(results),expected)
            if name == "LP2950AC":
                self.assertGreater(4.75-high-.6,0)
                self.assertLess(step*(.1+1/22),droop)
                self.assertGreater(.075*(.5+10/10),droop)
        print("OPEN LP2950AC: no stock confirmed, integrated noise and PSRR "
              "not equivalent to LP5907; switch supply current, charge "
              "injection, simultaneous transitions, cable/ESL, actual "
              "loop response, startup, reverse current and thermal open. "
              "Resistive current screen only; retain 75mA reserve.")

    def test_direct_dac_architecture_screen(self):
        # Gigatron manual 20260623 p55 (CC BY-SA 4.0) uses direct
        # 750/1500-ohm DAC at 5V for two bits per channel. Here retain
        # RGB332, blanking gates and port protection; explore removing
        # U303/U304/U305, NOT an approved schematic or count reduction.
        # Independently chosen E96 neighborhoods, not copied hardware.
        from itertools import product
        grids = (( (1690,1740,1780,1820,1870,1910),
                   (845,866,887,909,931,953),
                   (422,432,442,453,464,475)),
                 ( (750,768,787,806,825,845),
                   (374,383,392,402,412,422)))
        def bounds(code, weights, shunt, rout):
            limits = tuple((r*.99,r*1.01+rout) for r in weights)
            lower = tuple(hi if code&(1<<i) else lo
                          for i,(lo,hi) in enumerate(limits))
            upper = tuple(lo if code&(1<<i) else hi
                          for i,(lo,hi) in enumerate(limits))
            # Optimistic Thevenin screen: source rails exactly VCC/GND,
            # independent source/sink resistance 0..rout. Not a
            # guaranteed ACT/HC/HCT output model.
            return (voltage(code,lower,shunt*.99,LOAD*.98,1),
                    voltage(code,upper,shunt*1.01,LOAD*1.02,1))
        expected = {
            .01: ((750,143),(235,111),(0,74),(0,21)),
            .02: ((600,120),(147,85),(0,44),(0,1)),
            .05: ((19,6),(0,0),(0,0),(0,0)),
            .10: ((0,0),(0,0),(0,0),(0,0))}
        for tol, counts in expected.items():
            low, high = 5*(1-tol), 5*(1+tol)
            for rout, expected_counts in zip((0,10,20,35),counts,strict=True):
                actual = []
                for grid, step_limit in zip(grids,(.06,.10),strict=True):
                    count = 0
                    for weights, shunt in product(product(*grid),(100,102,105,107,110)):
                        levels = [bounds(c,weights,shunt,rout)
                                  for c in range(1<<len(weights))]
                        zlo = parallel((shunt*.99,*(r*.99 for r in weights)))
                        zhi = parallel((shunt*1.01,*(r*1.01+rout for r in weights)))
                        step = low*min(b[0]-a[1] for a,b in zip(levels,levels[1:]))
                        count += (low*levels[-1][0]>=.665 and
                                  high*levels[-1][1]<=.77 and step>step_limit
                                  and zlo>=67.5 and zhi<=82.5)
                    actual.append(count)
                self.assertEqual(tuple(actual),expected_counts)
                print("DIRECT DAC CONDITIONAL rail tolerance/Rout/RG/B",
                      tol,rout,*actual)
        # For a fixed linear gain, even an ideal zero-Rout DAC cannot
        # cover 4.5..5.5V: the rail ratio exceeds allowed white ratio.
        self.assertGreater(5.5/4.5,.77/.665)
        # With unchanged rail conditions no arbitrary lowering of
        # the RGB acceptance limits is allowed. Black at real VOL,
        # output current, SSO, transient, ESD, cable reflections open.
        self.assertGreater(5.5/(374*.99),.004)
        # Domestic LP2950CZ grade (onsemi LP2950/D rev35 p4; vendor
        # advertises National stock, verify actual MPN before applying).
        # Full line/load/temp band 3.221..3.379V leaves very little
        # dynamic budget in the existing ladder even without extra
        # line allowance. Do not equate C and AC grades.
        min_rail = max(.665/voltage_ratio_bounds((1<<len(w))-1,w,s)[0]
                       for w,s in ((RED_GREEN,RG_SHUNT),(BLUE,BLUE_SHUNT)))
        self.assertGreater(3.221,min_rail)
        self.assertLess(3.221-min_rail,.001)
        self.assertGreater(3.254-min_rail,.030)
        print("OPEN DIRECT DAC: no full-envelope solution; "
              "CZ rail droop reserve mV",round((3.221-min_rail)*1000,3),
              "no promotion")

    def test_native_dip_4053_resistance_screen(self):
        # Three triple SPDT 4053 DIP16 instead of two TMUX1134:
        # 68 CIs total, one spare switch, no adapter. Keep RGB332,
        # LP2950CZ rail and existing amplitude/step/impedance gates.
        # TI SCHS122O pp9,11: HC/HCT at VCC=4.5V, VEE=0,
        # IO=1mA, -40..85C: full analog range RON max225ohm;
        # 90ohm typical at 25C. NOT guaranteed at DAC branch currents.
        # Sweep independent RON from zero (no guaranteed minimum)
        # to the specified/proxy maxima; this is a conservative
        # screening envelope, not a proof of physical impossibility.
        from itertools import product
        grids = (
            ((910,1000,1100,1200,1210,1300),
             (330,390,470,510,560,604,680),
             (82,120,150,180,220,270,309,330)),
            ((150,180,220,270,330,390,437,470),
             (68,100,120,150,180,220,270,301,330)),
        )
        def bounds(code,weights,shunt,ron):
            limits=tuple((r*.99,r*1.01+ron) for r in weights)
            lower=tuple(hi if code&(1<<i) else lo
                        for i,(lo,hi) in enumerate(limits))
            upper=tuple(lo if code&(1<<i) else hi
                        for i,(lo,hi) in enumerate(limits))
            return (voltage(code,lower,shunt*.99,LOAD*.98,1),
                    voltage(code,upper,shunt*1.01,LOAD*1.02,1))
        def metrics(weights,shunt,ron):
            levels=[bounds(code,weights,shunt,ron)
                    for code in range(1<<len(weights))]
            return (3.201*levels[-1][0],3.399*levels[-1][1],
                    3.201*min(b[0]-a[1] for a,b in zip(levels,levels[1:])),
                    parallel((shunt*.99,*(r*.99 for r in weights))),
                    parallel((shunt*1.01,*(r*1.01+ron for r in weights))))
        def accept(m,step):
            lo,hi,d,zlo,zhi=m
            return lo>=.665 and hi<=.77 and d>step and zlo>=67.5 and zhi<=82.5
        for ron in (9.8,25,50,100,150,225):
            counts=[]
            for grid,step in zip(grids,(.06,.10),strict=True):
                count=sum(accept(metrics(w,s,ron),step)
                          for w,s in product(product(*grid),
                              (110,120,130,143,147,160,180,200,220)))
                counts.append(count)
            self.assertEqual(counts,[4,2] if ron==9.8 else [0,0])
            print("NATIVE DIP 4053 CONDITIONAL RON max",ron,"RG/B",*counts)
        for weights,shunt,step in ((RED_GREEN,143,.06),((437,301),147,.10)):
            self.assertTrue(accept(metrics(weights,shunt,9.8),step))
            self.assertFalse(accept(metrics(weights,shunt,225),step))
        print("PASS native DIP 4053 resistor screen: no qualified solution "
              "in sampled grid above 9.8ohm reference envelope")
        print("OPEN native DIP: actual RON correlation/branch current, "
              "control thresholds, switching/settling, other topology "
              "or low-RON active DIP part and national supply; no promotion")

    def test_buffered_high_impedance_dac_screen(self):
        # Exploratory alternative, NOT an approved 69-CI candidate:
        # three DIP 4053 plus one quad video amplifier replacing two
        # TMUX1134. Isolate the ladder from the 75-ohm termination.
        # AD8044 Rev B p2, +5V: Vos max 8mV over temperature,
        # Ib max 4.5uA; 40ns typical settling to .1% at G=-1,
        # 2V step, RL=2k to 2.5V. Not a G=+2 VGA guarantee.
        # Gain 2 +/-1% is a proxy, 75ohm series 1% and load 2%.
        # Retain 3.201..3.399V rail, 1% resistors, independent
        # switch RON 0..225ohm from prior 4053 screen.
        gmin=1.98*73.5/(73.5+75.75)
        gmax=2.02*76.5/(76.5+74.25)
        ideal_pass=[]
        bounded_pass=[]
        for scale in (1,2,4,8,16,32,64):
            ideal=[]
            bounded=[]
            nodes=[]
            for weights,shunt,step in ((RED_GREEN,143,.06),
                                        ((437,301),147,.10)):
                w=tuple(r*scale for r in weights)
                s=parallel((shunt,LOAD))*scale
                limits=tuple((r*.99,r*1.01+225) for r in w)
                levels=[]
                for code in range(1<<len(w)):
                    lo=tuple(b if code&(1<<i) else a
                             for i,(a,b) in enumerate(limits))
                    hi=tuple(a if code&(1<<i) else b
                             for i,(a,b) in enumerate(limits))
                    # Amplifier input treated as high impedance;
                    # scaled shunt replaces original load in ladder.
                    def ratio(branches,sh):
                        return sum(1/r for i,r in enumerate(branches)
                                   if code&(1<<i))*parallel((*branches,sh))
                    levels.append((ratio(lo,s*.99),ratio(hi,s*1.01)))
                vmin=3.201*levels[-1][0]
                vmax=3.399*levels[-1][1]
                delta=3.201*min(b[0]-a[1] for a,b in zip(levels,levels[1:]))
                z=parallel((s*1.01,*(r*1.01+225 for r in w)))
                bias=4.5e-6*z
                err=.008+bias
                # Static offset cancels in same-channel adjacent
                # steps; conservative independent bias error remains.
                ideal.append(vmin>=.665 and vmax<=.77 and delta>step)
                bounded.append(gmin*(vmin-err)>=.665 and
                               gmax*(vmax+err)<=.77 and
                               gmin*(delta-2*bias)>step)
                nodes.append(z)
                print("BUFFERED DAC CONDITIONAL scale",scale,"bits",len(w),
                      "white",vmin,vmax,"step",delta,"Znode",z,
                      "error allowance",err,"DC",ideal[-1],bounded[-1])
            if all(ideal): ideal_pass.append(scale)
            if all(bounded): bounded_pass.append(scale)
            # Lumped node RC only, to 1%; explicitly not a cable or
            # amplifier model. No timing credit for the amplifier.
            for cap in (5,10,20,50):
                rc=-math.log(.01)*max(nodes)*cap*.001
                print("BUFFERED DAC RC CONDITIONAL",scale,cap,"pF",rc,"ns")
            if scale==32:
                self.assertGreater(-math.log(.01)*max(nodes)*20*.001,110)
            if scale==64:
                self.assertGreater(-math.log(.01)*max(nodes)*20*.001,128)
        self.assertEqual(ideal_pass,[32,64])
        self.assertEqual(bounded_pass,[])
        # No guaranteed black level: AD8044 output swing in
        # datasheet is measured with loads biased to 2.5V,
        # not a 150-ohm VGA path to ground. Keep as open gate.
        print("PASS buffered DAC sensitivity: ideal DC",ideal_pass,
              "bounded DC",bounded_pass)
        print("OPEN buffered DAC: no selected design; input impedance, "
              "black level, actual gain/error, stability, settling, "
              "switch parasitics, sourcing and additional IC count")

    def test_discrete_open_drain_dac_current_bound(self):
        # Explore replacing both TMUX packages by eight TO-92 NMOS
        # switches: VREF -> pullup -> bit node -> weight -> RGB.
        # NMOS clamps bit node to ground for black; open for white.
        # Unlike SPDT, the pullups burn current during blanking.
        # Ideal RON=0, no leakage, no resistor tolerances: necessary
        # screen for an envelope that includes zero RON, not proof
        # about all discrete DAC topologies or actual transistor I-V.
        # Keep existing white, source Z and 75mA rail budget.
        zlo,zhi=67.5,82.5
        vlo,vhi=3.201,3.399
        dg=1/zlo-1/zhi
        for load in (73.5,75,76.5):
            # At white, branch conductance g=1/(Rp+Rw).
            # White V=VREF*sum(g)/(1/Zwhite+1/load).
            g=.665/vlo*(1/zhi+1/load)
            # Black branch conductance is 1/Rw; define
            # d_i=1/Rw-g_i>0. Sum(d_i)<=dg from the Z gates.
            # Pullup conductance 1/Rp=g_i+g_i**2/d_i.
            # Cauchy: sum(g_i**2/d_i)>=sum(g_i)**2/sum(d_i).
            # All three channels must satisfy white and Z together.
            imin=3*vhi*(g+g*g/dg)+vhi/(BLEED*1.01)
            self.assertGreater(imin,.075)
            self.assertGreater(imin,.15)
            print("DISCRETE OPEN DRAIN CONDITIONAL load",load,
                  "ideal black current lower bound mA",1000*imin)
            # Construct equality witness with ideal component values,
            # for RGB332 weights; independently solve every color.
            for bits in (3,2):
                gs=[g*(1<<i)/((1<<bits)-1) for i in range(bits)]
                ds=[dg*x/g for x in gs]
                rw=[1/(x+y) for x,y in zip(gs,ds)]
                rp=[1/x-r for x,r in zip(gs,rw)]
                sh=1/(1/zhi-g)
                self.assertTrue(all(x>0 for x in rp+rw))
                self.assertAlmostEqual(parallel((sh,*rw)),zlo)
                self.assertAlmostEqual(parallel((sh,*(a+b for a,b in zip(rp,rw)))),zhi)
                self.assertAlmostEqual(vhi*sum(1/x for x in rp),
                                       vhi*(g+g*g/dg))
                levels=[]
                for code in range(1<<bits):
                    weights=tuple(a+b if code&(1<<i) else b
                                  for i,(a,b) in enumerate(zip(rp,rw)))
                    levels.append(voltage(code,weights,sh,load,vlo))
                self.assertEqual(levels[0],0)
                self.assertAlmostEqual(levels[-1],.665)
                self.assertTrue(all(b>a for a,b in zip(levels,levels[1:])))
        # Negative: narrowing the allowed impedance swing makes
        # the current lower bound even larger, not smaller.
        tight=1/72-1/78
        self.assertLess(tight,dg)
        self.assertGreater(3*vhi*(g+g*g/tight),.3)
        print("PASS discrete open-drain necessary current screen; "
              "reject passive pullup topology under current Z/rail gates")
        print("OPEN alternative push-pull PTH, gate drive/dead time, "
              "dynamic current, black level, slew, protection and stock")

    def test_reduced_palette_native_dip_direct_screen(self):
        # RGB222 (64) vs RGB221 (32). Keep two existing ACT08
        # blanking packages, U306, sync, pixel byte and frequency.
        # Potentially remove U303/U304/U305, NOT a netlist change.
        # Gigatron manual p55: direct 750/1500ohm at 5V, no claim
        # that its impedance/rail requirements match ISA-1.
        from itertools import product
        from collections import Counter
        # Use the previously documented RGB222 map; RGB221 is
        # a separate hypothetical format, not an ISA/firmware change.
        for bits,expected,packages in (((2,2,2),64,2),((2,2,1),32,2)):
            n=sum(bits)
            colors=Counter()
            for word,visible in product(range(256),(False,True)):
                code=(word&((1<<n)-1)) if visible else 0
                b=code&((1<<bits[2])-1)
                g=(code>>bits[2])&((1<<bits[1])-1)
                r=code>>(bits[2]+bits[1])
                if visible: colors[r,g,b]+=1
                else: self.assertEqual((r,g,b),(0,0,0))
            self.assertEqual(len(colors),expected)
            self.assertEqual(set(colors.values()),{256//expected})
            self.assertEqual((n+3)//4,packages)
            self.assertEqual((n+2)//3,2) # 4053 packages
            print("REDUCED PALETTE LOGIC",bits,expected,"blanking gates",n,
                  "unused",packages*4-n,"4053 packages",2)
        # Ideal direct resistor DAC at the unchanged logic rail:
        # white amplitude is proportional to supply for fixed gain.
        self.assertGreater(5.5/4.5,.77/.665)
        # At nominal 5V the unshunted 750/1500 example has Z=500ohm.
        self.assertAlmostEqual(parallel((750,1500)),500)
        self.assertLess(voltage(3,(1500,750),1e12,75,5),.665)
        # New one-bit blue grid vs two-bit channels. 1% weights/shunt,
        # 75ohm +/-2%, same white, step and impedance acceptance.
        # Thevenin 0..Rout is only a proxy, not a device guarantee.
        grids=(tuple(product((750,768,787,806,825,845),
                             (374,383,392,402,412,422))),
               tuple((r,) for r in (249,255,261,267,274,280,287,294,301)))
        cases=((.10,0,0,0),(.10,10,0,0),(.05,0,6,0),(.05,10,0,0),
               (.02,0,120,15),(.02,10,85,8),(.02,20,44,0),
               (.02,35,1,0),(.01,35,21,0))
        for tol,rout,expected2,expected1 in cases:
            counts=[]
            for grid in grids:
                count=0
                for w,s in product(grid,(100,102,105,107,110)):
                    levels=[]
                    limits=tuple((r*.99,r*1.01+rout) for r in w)
                    for code in range(1<<len(w)):
                        lower=tuple(b if code&(1<<i) else a
                                    for i,(a,b) in enumerate(limits))
                        upper=tuple(a if code&(1<<i) else b
                                    for i,(a,b) in enumerate(limits))
                        levels.append((voltage(code,lower,s*.99,LOAD*.98,1),
                                       voltage(code,upper,s*1.01,LOAD*1.02,1)))
                    low,high=5*(1-tol),5*(1+tol)
                    zmin=parallel((s*.99,*(r*.99 for r in w)))
                    zmax=parallel((s*1.01,*(r*1.01+rout for r in w)))
                    delta=low*min(b[0]-a[1] for a,b in zip(levels,levels[1:]))
                    count+=(low*levels[-1][0]>=.665 and high*levels[-1][1]<=.77
                            and delta>.10 and zmin>=67.5 and zmax<=82.5)
                counts.append(count)
            self.assertEqual(counts,[expected2,expected1])
            print("REDUCED PALETTE DIRECT CONDITIONAL tolerance/Rout",
                  tol,rout,"two-bit/one-bit",*counts)
        # A 3.3V 4mA/channel buffer (AHC244 example) cannot cover
        # even the minimum white monitor current using two rated
        # outputs, regardless of ladder and before source shunt.
        self.assertGreater(.665/76.5,2*.004)
        # Under 4.5..5.5V the ACT08 loaded VOH min3.76V
        # (SCAS535E p5, -24mA) is too loose for a direct DAC
        # guarantee from those endpoints alone; do not infer Rout.
        self.assertGreater(5.5/3.76,.77/.665)
        print("PASS reduced palette screen: 64 colors preferred to 32 "
              "for direct-drive margin and equal IC package count")
        print("OPEN direct DAC: narrower regulated supply not approved; "
              "characterize actual output I-V, VOL black, package current, "
              "slew, SSO, 75ohm cable, protection and firmware")

    def test_regulated_lvc244_dip_dac_screen(self):
        # Candidate: keep U301/U302 blanking, U305 LP2950 and U306,
        # replace U303/U304 by ONE SN74LVC244AN PDIP20 at RGB_VREF.
        # 66 CIs projected, six outputs for RGB222 (eight for RGB332).
        # TI SCAS414AG pp5-8: 5.5V-tolerant inputs, VIH2/VIL.8,
        # VOH>=2.4V at 3V/-12mA, <=85C; VOL<=.2V at 100uA,
        # 24mA recommended at 3V, 100mA aggregate absolute max,
        # tpd max5.9ns at 3.3+/-0.3V up to 85C.
        # Model R=0..Rout independently; not a vendor R guarantee.
        from itertools import product
        grids=(
            ((1100,1150,1210,1240,1300),(510,560,604,620,680),
             (249,270,287,301,309,330)),
            ((390,412,430,437,442,453,470,499,510),
             (249,270,287,301,309,330,348,360)),
        )
        low,high=3.201,3.399
        def metrics(w,s,rout):
            limits=tuple((r*.99,r*1.01+rout) for r in w)
            levels=[]
            for code in range(1<<len(w)):
                lo=tuple(b if code&(1<<i) else a
                         for i,(a,b) in enumerate(limits))
                hi=tuple(a if code&(1<<i) else b
                         for i,(a,b) in enumerate(limits))
                levels.append((voltage(code,lo,s*.99,LOAD*.98,1),
                               voltage(code,hi,s*1.01,LOAD*1.02,1)))
            return (low*levels[-1][0],high*levels[-1][1],
                    low*min(b[0]-a[1] for a,b in zip(levels,levels[1:])),
                    parallel((s*.99,*(r*.99 for r in w))),
                    parallel((s*1.01,*(r*1.01+rout for r in w))),
                    high/(.99*min(w)),
                    high*(3*sum(1/(r*.99) for r in w)+1/(BLEED*.99)))
        def accept(m,step):
            a,b,d,zlo,zhi,branch,total=m
            # Three identical channels is a conservative independent
            # package current screen, not a combined RGB332 search.
            return (a>=.665 and b<=.77 and d>step and zlo>=67.5
                    and zhi<=82.5 and branch<=.012 and total<.065)
        cases=((0,144,48),(9.8,7,10),(15,0,4),(20,0,0),
               (25,0,0),(35,0,0),(50,0,0))
        for rout,n3,n2 in cases:
            counts=[]
            for grid,step in zip(grids,(.06,.10),strict=True):
                counts.append(sum(accept(metrics(w,s,rout),step)
                                  for w,s in product(product(*grid),
                                    (120,130,133,137,143,147,150,160))))
            self.assertEqual(counts,[n3,n2])
            print("REGULATED LVC DIP CONDITIONAL Rout",rout,"3bit/2bit",*counts)
        # Representative RGB222 solution in the 15-ohm proxy.
        w,s=(442,287),143
        m=metrics(w,s,15)
        self.assertTrue(accept(m,.10))
        self.assertFalse(accept(metrics(w,s,20),.10))
        # Exhaustively solve nominal colors using six independent
        # outputs; no shared outputs and no output-enable blanking.
        colors=set()
        max_dc=0
        for word in range(64):
            codes=((word>>4)&3,(word>>2)&3,word&3)
            v=tuple(voltage(c,w,s,LOAD,high) for c in codes)
            colors.add(v)
            current=sum(sum((high-node)/r for i,r in enumerate(w)
                            if code&(1<<i))
                        for code,node in zip(codes,v,strict=True))
            max_dc=max(max_dc,current+high/BLEED)
        self.assertEqual(len(colors),64)
        self.assertLess(max_dc,m[-1])
        # Datasheet loaded voltage points alone are too loose to
        # guarantee the proxy. Even granting VOH=2.4V as a lower
        # source endpoint at the operating rail (not specified there),
        # a fixed ideal divider cannot cover that and 3.399V.
        self.assertGreater(high/2.4,.77/.665)
        # 15 ohm at 12mA would require <=180mV droop. The 3V
        # datasheet point permits 600mV, not a linear Rout inference.
        self.assertGreater(3.0-2.4,15*.012)
        # Illustrative black-level sensitivity only; 7mV is the
        # earlier settling error scale, not a new black acceptance gate.
        black_gain=voltage(3,w,s,LOAD,1)
        print("REGULATED LVC DIP candidate",w,s,"white/step/Z/short",m,
              "nominal DC max mA",1000*max_dc,
              "equal low voltage for 7mV black",.007/black_gain)
        print("PASS regulated LVC DIP sensitivity; 64-color candidate "
              "conditional on independently verified Rout <=15ohm")
        print("OPEN LVC244: loaded VOH/VOL, output I-V, black, "
              "supply transients, SSO, short protection, cable and "
              "actual national stock; no hardware promotion")

    def test_common_pth_regulator_reweighted_dac_screen(self):
        # Keep TMUX1134 and the existing eight bits. The LP2950CZ
        # 3.221..3.379V full DC band has only ~0.5mV downward reserve
        # with the current ladder. Explore a distinct resistor variant.
        # 20mV transient allowance each way is an exploratory target,
        # not measured regulation. All resistance corners remain 1%.
        low, high = 3.221-.020, 3.379+.020
        candidate = ((RED_GREEN,143,.06),((437,301),147,.10))
        def limits(weights,shunt,step):
            levels=[voltage_ratio_bounds(code,weights,shunt)
                    for code in range(1<<len(weights))]
            min_step=min(b[0]-a[1] for a,b in zip(levels,levels[1:]))
            zlo=parallel((shunt*.99,*(r*.99 for r in weights)))
            zhi=parallel((shunt*1.01,*(r*1.01+SWITCH_RESISTANCE[1]
                                      for r in weights)))
            current=max(high/(r*.99+parallel((shunt*.99,LOAD*.98,
                        *(x*.99 for j,x in enumerate(weights) if j!=i))))
                        for i,r in enumerate(weights))
            return (levels, min_step, zlo, zhi, current,
                    max(.665/levels[-1][0],step/min_step),
                    .77/levels[-1][1])
        rails=[]
        for weights, shunt, step in candidate:
            levels, d, zlo, zhi, current, rmin, rmax=limits(weights,shunt,step)
            self.assertEqual(levels[0],(0,0))
            self.assertGreaterEqual(low*levels[-1][0],.665)
            self.assertLessEqual(high*levels[-1][1],.77)
            self.assertGreater(low*d,step)
            self.assertGreaterEqual(zlo,67.5)
            self.assertLessEqual(zhi,82.5)
            self.assertLess(current,.010)
            rails.append((rmin,rmax))
            print("REWEIGHTED DAC CONDITIONAL",weights,shunt,
                  "white V",low*levels[-1][0],high*levels[-1][1],
                  "step V",low*d,"impedance ohm",zlo,zhi,
                  "branch mA",current*1000)
        rmin=max(r[0] for r in rails)
        rmax=min(r[1] for r in rails)
        self.assertGreater(3.221-rmin,.020)
        self.assertGreater(rmax-3.379,.020)
        # 437 ohm E192 (or 430 + 6.8 ohm in series, still 1%).
        # Check series alternative independently; no change in CI count.
        _,d,zlo,zhi,i,rlo,rhi=limits((436.8,301),147,.10)
        self.assertTrue(low>rlo and high<rhi and low*d>.10
                        and zlo>=67.5 and zhi<=82.5 and i<.010)
        self.assertGreater(limits(BLUE,147,.10)[3],82.5)
        self.assertGreater(limits((437,301),150,.10)[3],82.5)
        self.assertGreater(limits(BLUE,BLUE_SHUNT,.10)[5],low)
        self.assertLess(high*sum(1/(r*.99) for r in
                        (*RED_GREEN,*RED_GREEN,437,301,BLEED)),.065)
        self.assertGreater(low/(BLEED*1.01),.001)
        # Ideal direct DAC cannot be signed off from loaded ACT08 DC
        # points alone: SCAS535E p5, VOH min 3.76V at 4.5V/-24mA,
        # VOL max .44V at +24mA. Do not infer a linear Rout.
        self.assertGreater(5.5/3.76,.77/.665)
        # TL431 shunt-only alternative: even ideal exact 3.3V output,
        # 75mA reserve plus 1mA cathode minimum and <=100mA cathode
        # at no load. A single feed resistor cannot meet both.
        self.assertGreater((5.5-3.3)/.100,(4.5-3.3)/.076)
        print("PASS reweighted DAC conditional rail",rmin,rmax,
              "down/up reserve mV",(3.221-rmin)*1000,(rmax-3.379)*1000)
        print("OPEN reweighted LP2950CZ: no schematic or promotion; "
              "confirm exact manufacturer, resistor stock, dropout, "
              "noise, PSRR, loop stability, output capacitor, "
              "switch current, distributed cable/settling and layout.")

    def test_reduced_palette_reuse_sync_gate_screen(self):
        # U306 TPD7S019-15 nominal 15ohm + R313/R314 33.2ohm
        # approximates 50ohm. REV10_VIDEO.md leaves +/-8mA and
        # sustained connector short open. Investigate two spare
        # ACT08 AND gates (RGB222 only), other input tied high.
        # No change to raster, sync polarity, reset or ESD gates.
        from itertools import product
        self.assertEqual(2*4-6,2)
        self.assertEqual(2*4-8,0)
        for word,visible,hs,vs in product(range(256),(0,1),(0,1),(0,1)):
            # Truth-table contract only, not actual netlist.
            gates=tuple(((word>>i)&1)&visible for i in range(6))
            outputs=gates+(hs&1,vs&1)
            self.assertEqual(outputs[6:],(hs,vs))
            if not visible: self.assertEqual(outputs[:6],(0,)*6)
        self.assertAlmostEqual(15+33.2,48.2)
        # SCAS535E p5: SN74ACT08 VOH>=3.76V at 4.5V/-24mA,
        # VOL<=.44V at 24mA, -40..85C. Assuming monotone DC I-V,
        # conservatively reuse these endpoints at +/-8mA.
        # SLLSE33E p5: TPD -15 RT nominal, not guaranteed range.
        # 45..55ohm is a diagnostic target around nominal 50ohm,
        # not a new VGA standard or change to acceptance gates.
        options=(15,22,27,30,33.2,36,39,43,47)
        for rlo,rhi,expected in ((15,15,3),(15,20,1),(10,35,0),(0,50,0)):
            accepted=[]
            for r in options:
                zmin,zmax=r*.99+rlo,r*1.01+rhi
                voh=3.76-.008*r*1.01
                vol=.44+.008*r*1.01
                if zmin>=45 and zmax<=55 and voh>=2 and vol<=.8:
                    accepted.append(r)
            self.assertEqual(len(accepted),expected)
            print("REUSE SYNC CONDITIONAL Rout",rlo,rhi,
                  "series ohm options",accepted)
        r=33.2
        self.assertGreaterEqual(3.76-.008*r*1.01,2)
        self.assertLessEqual(.44+.008*r*1.01,.8)
        # A series resistor alone cannot guarantee <=24mA for a
        # sustained short with an ideal stiff 5.5V driver. This is
        # a conservative protection bound, not actual short current.
        max_r_for_low=(.8-.44)/.008/1.01
        min_r_for_short=5.5/.024/.99
        self.assertGreater(min_r_for_short,max_r_for_low)
        # Transient mismatch indicator for 50ohm cable: source
        # reflection coefficient at proxy corners, no cable model.
        gamma=lambda z:(z-50)/(z+50)
        self.assertLess(abs(gamma(48.2)),.02)
        self.assertGreater(abs(gamma(33.2*1.01+35)),.10)
        print("PASS reuse sync gate logical/conditional DC screen",
              "2048 combinations; no spare gates in RGB332")
        print("OPEN U306: actual ACT08 I-V, cable and edge/SSO, "
              "independent short/IEC protection, power-off injection; "
              "no schematic or IC removal")

    def test_sync_power_off_rail_clamp_screen(self):
        # U306 alternative: reuse ACT08 and add axial Schottky
        # clamps at the driver side of R313/R314 (33.2ohm).
        # TI SCAS535E p4: output clamp abs max +/-20mA,
        # recommended output current +/-24mA in powered operation.
        # Nexperia BAT85 2012 p3: Cd<=10pF at VR=1V/25C;
        # VF<=.4V at 10mA and <=.8V at 100mA, both 25C.
        # Fixed VF below is a conditional proxy, NOT a diode model
        # or safe-clamp guarantee. Consider external DC fault drive
        # while ISA-1 is off; normal VGA receiver is not a source.
        from itertools import product
        def response(vext,rs,vf,n,bleed,cap,t):
            r=rs+33.2*.99
            drive=max(0.,vext-vf)
            g=n/r+1/bleed
            vinf=(n*drive/r)/g
            rail=vinf*(-math.expm1(-t*g/cap))
            per_pin=max(0.,(drive-rail)/r) if n else 0.
            return rail,vinf,per_pin
        cases=0
        worst_rail=0.
        best_rail=math.inf
        for vext,rs,vf,n,bleed,cap in product(
                (3.3,5.5),(33.,50.,75.),(.2,.4,.8),(1,2),
                (100.,1000.,10000.),(10e-6,47e-6,100e-6)):
            rail,vinf,ipin=response(vext,rs,vf,n,bleed,cap,.1)
            _,_,initial=response(vext,rs,vf,n,bleed,cap,0.)
            self.assertGreaterEqual(initial,ipin)
            self.assertLessEqual(rail,vinf)
            self.assertGreater(rail,.5)
            # 0.5V is an illustrative off-rail diagnostic threshold,
            # not a guaranteed CPU brownout/reset or safety limit.
            best_rail=min(best_rail,rail)
            worst_rail=max(worst_rail,rail)
            cases+=1
        self.assertEqual(cases,324)
        rail,vinf,ipin=response(5.5,50,.4,2,1000,47e-6,.001)
        self.assertGreater(rail,1.5)
        self.assertGreater(vinf,4.8)
        self.assertGreater(response(5.5,50,.4,2,1000,47e-6,0)[2],.020)
        # Positive isolation control: ideal disconnected fault path.
        self.assertEqual(response(5.5,50,.4,0,1000,47e-6,.1),(0.,0.,0.))
        # KCL at equilibrium for this simple constant-drop network.
        self.assertAlmostEqual(2*(5.5-.4-vinf)/(50+33.2*.99),
                               vinf/1000)
        # No voltage across a powered-off output can be justified
        # by the absolute maximum clamp rating alone. External
        # clamp diversion does not guarantee zero internal current.
        print("SYNC OFF RAIL CLAMP CONDITIONAL",cases,
              "off-rail after 100ms V",best_rail,worst_rail,
              "example at 1ms V",rail,"steady V",vinf,
              "example initial per-pin mA",
              response(5.5,50,.4,2,1000,47e-6,0)[2]*1000)
        print("PASS sync rail clamp fault screen; passive rail clamp "
              "not sufficient for power-off isolation")
        print("OPEN U306 retain: actual source fault model, clamp "
              "sharing, rail sink/isolation, IEC and layout; "
              "advance other DIP blockers rather than assume protection")

    def test_isolated_vga_clamp_internal_backfeed(self):
        # User's proposed independent V_CLAMP (1N4148 to 5.1V
        # Zener, 2.2k bleed, 100nF). DC piecewise-linear sensitivity,
        # NOT vendor diode I-V, IEC surge or powered-off ACT08 model.
        # ACT08 output clamp abs max is +/-20mA, recommended
        # powered output drive +/-24mA (TI SCAS535E).
        # Include internal upper clamp paths through actual RGB
        # ladder weights and proposed sync series resistors.
        from itertools import product
        def zero(f,high=6.):
            low=0.
            for _ in range(36):
                mid=(low+high)/2
                if f(mid)>0: low=mid
                else: high=mid
            return (low+high)/2

        def solve(faults,series,rs=100.,volts=5.,extvf=.65,
                  invf=.65,isolated=False,floating=False):
            # Positive external DC fault sources only. Inactive
            # connectors are undriven; no monitor load assumed.
            def branch(kind,rail,clamp):
                weights=(806,392) if kind=="rgb" else (series,)
                shunt=110. if kind=="rgb" else math.inf
                def currents(v):
                    external=max(0.,(v-clamp-extvf)/5.)
                    internal=tuple(0. if isolated else
                                   max(0.,(v-rail-invf)/(w+5.))
                                   for w in weights)
                    return external,internal
                def residual(v):
                    external,internal=currents(v)
                    return (volts-v)/rs-v/shunt-external-sum(internal)
                v=zero(residual,volts)
                self.assertAlmostEqual(residual(v),0.,delta=1e-8)
                return currents(v)
            def at(rail):
                def residual(clamp):
                    return (sum(branch(k,rail,clamp)[0] for k in faults)
                            -clamp/2200.-max(0.,(clamp-5.1)/5.))
                clamp=zero(residual)
                self.assertAlmostEqual(residual(clamp),0.,delta=1e-8)
                currents=tuple(i for k in faults
                               for i in branch(k,rail,clamp)[1])
                return clamp,sum(currents),max(currents)
            # Compare a stiff zero-volt off rail with an unpowered
            # floating rail represented by 1k bleed at DC equilibrium.
            # 100nF and supply capacitors cannot prevent DC backfeed.
            rail=zero(lambda v:at(v)[1]-v/1000.) if floating else 0.
            clamp,current,peak=at(rail)
            if floating: self.assertAlmostEqual(current,rail/1000.,delta=1e-8)
            return rail,clamp,current,peak

        for faults in (("sync",),("rgb",),("sync","sync","rgb","rgb","rgb")):
            fixed=solve(faults,100)
            floating=solve(faults,100,floating=True)
            ideal=solve(faults,100,isolated=True)
            self.assertGreater(fixed[2],1e-6)
            self.assertGreater(floating[0],.5) # diagnostic, not POR limit
            self.assertEqual(ideal[2],0.)
            print("ISOLATED VGA CLAMP CONDITIONAL",faults,
                  "fixed rail (V,V,A,A)",fixed,"floating",floating,
                  "ideal isolation",ideal)
        # Independent sensitivity to diode drops and external source.
        for series,rs,extvf,invf in product((82,100,220,270),(50,100),
                                            (.4,.7),(.4,.7)):
            _,clamp,current,peak=solve(("sync",),series,rs,5.5,extvf,invf)
            self.assertGreater(current,1e-6)
            print("ISOLATED VGA SYNC FAULT",series,rs,extvf,invf,
                  "clamp V",clamp,"internal A",current,"peak A",peak)
        # Sustained short to ground at high output: ideal rail source
        # is a stress fixture, NOT a guaranteed ACT08 short current.
        for series in (82,100,220,270):
            current=5.5/series
            power=current**2*series
            print("VGA SYNC SHORT CONDITIONAL",series,current,power)
            self.assertEqual(current<=.024,series==270)
            self.assertEqual(power<=.25,series>=220)
        # Lower external clamp forward voltage or a bigger resistor
        # does not by itself establish powered-off isolation.
        print("OPEN U306 retain: V_CLAMP alone cannot guarantee isolation; "
              "actual I-V, pulse rating, negative ESD, shared clamp "
              "coupling, receiver TTL levels and thermal margin needed.")

    def test_power_off_tolerant_octals_rgb_sync_contract(self):
        # New role comparison: one octal buffer handles six RGB222
        # signals AFTER ACT08 blanking, and HSYNC/VSYNC. It would
        # replace U306, not be inserted on top of the 64-CI trial.
        # TI SCAS414AG pp6-7,12: SN74LVC244AN VCC 1.65..3.6,
        # Ioff +/-10uA at VCC=0, VI or VO=5.5V, -40..85C;
        # +/-20uA to 125C. VOH>=2.4V at VCC=3V, -12mA.
        # TI SCBS099J p4: SN74ABT244AN Ioff +/-100uA at VCC=0,
        # VI or VO<=5.5V; VOH>=2V at 4.5V/-32mA;
        # VOL<=.55V at 4.5V/64mA. Neither Ioff rating covers
        # intermediate supply voltage or powered enabled faults.
        from itertools import product
        for part,leak in (("LVC85",10e-6),("LVC125",20e-6),("ABT85",100e-6)):
            # Sum independent worst-case terminal leakages at the
            # specified off condition, not actual injection into VCC.
            for pins in (1,2,8):
                total=pins*leak
                self.assertGreater(total,1e-6)
                self.assertLessEqual(total,.0008)
                print("VGA IOFF TERMINAL BUDGET",part,pins,total)
        # Necessary overlap in ideal passive gain for all-white,
        # using independent conservative loaded-high and ideal
        # high-rail stress endpoints. No assumption that a particular
        # low-current driver actually reaches either stress endpoint.
        # Existing LVC RGB-only fixture uses (442,287), shunt 143,
        # dedicated 3.3V +/-3% reference. Sharing U57 XO rail is
        # not authorized; restoring U305 would add one CI to 64.
        for part,lo,hi,w,sh in (
                ("LVC",2.4,3.399,(442,287),143),
                ("ABT",2.0,5.5,(806,392),110)):
            lower_gain=.665/lo
            upper_gain=.770/hi
            self.assertGreater(lower_gain,upper_gain)
            vmin=voltage(3,w,sh,75,lo)
            vmax=voltage(3,w,sh,75,hi)
            self.assertLess(vmin,.665)
            print("VGA OCTAL CONSERVATIVE GAIN",part,lower_gain,upper_gain,
                  "existing network white proxy",vmin,vmax)
        # A positive synthetic control: closely bounded high output
        # voltage CAN make the fixed passive attenuation feasible.
        self.assertLessEqual(.665/3.201,.770/3.399)
        # Sync: retain previous +/-8mA screening load, TTL 2/.8V.
        # Use conservative datasheet loaded endpoints with monotone
        # I-V assumption, independent 1% R. Powered short criterion
        # is an ideal-source stress, not a guaranteed fault current.
        for part,voh,vol,rail,source,sink in (
                ("LVC",2.4,.55,3.6,.024,.024),
                ("ABT",2.,.55,5.5,.032,.064)):
            feasible=[]
            for r in (22,33.2,39,47,82,100,150,220,270):
                high=voh-.008*r*1.01
                low=vol+.008*r*1.01
                short=rail/(r*.99)
                ok=high>=2 and low<=.8 and short<=min(source,sink)
                if ok: feasible.append(r)
                print("VGA OCTAL SYNC CONDITIONAL",part,r,high,low,short,ok)
            self.assertFalse(feasible)
        # Six color outputs and two sync outputs use every channel.
        # Preserve active-low sync and black during blanking without
        # tri-state blanking (which changes DAC source impedance).
        for word,visible,hs,vs in product(range(256),(0,1),(0,1),(0,1)):
            gated=tuple(((word>>bit)&1)&visible for bit in range(6))
            y=gated+(hs,vs)
            self.assertEqual(y[-2:],(hs,vs))
            self.assertEqual(sum(y[:6]),(word&63).bit_count() if visible else 0)
        print("OPEN IOFF OCTALS: loaded I-V, dedicated rail/PDN, OE startup, "
              "powered faults, ESD and cable required; retain U306. "
              "No zero-leakage claim or schematic promotion.")

    def test_max4619_dip_candidate_and_transition_contract(self):
        # MAX4619 Rev4 pp2-3: 13 ohm at VCC=4.5V, 10mA, analog 3V
        # over rated temperature; 18ns transition at 300ohm/35pF.
        # Not a full-range RON or cable guarantee. CPE+ is Last Time Buy.
        # Three triple SPDT packages replace two TMUX, projected 68 CIs.
        from itertools import product
        def node(states, weights, shunt, load, rail):
            # -1 = break-before-make open, 0 = ground, 1 = reference.
            g = 1/shunt + 1/load
            active = 0.
            for state, weight in zip(states, weights, strict=True):
                if state != -1:
                    g += 1/weight
                    active += state/weight
            return rail*active/g
        for weights, shunt in ((RED_GREEN,143),((437,301),147)):
            n=len(weights)
            for code in range(1<<n):
                states=tuple((code>>i)&1 for i in range(n))
                self.assertAlmostEqual(node(states,weights,shunt,75,3.3),
                                       voltage(code,weights,shunt,75,3.3))
            # Exhaustively enumerate independent intermediate switch states
            # for each ordered channel transition, not a timed waveform.
            count=0
            excursions=0
            for a,b in product(range(1<<n),repeat=2):
                x=tuple((a>>i)&1 for i in range(n))
                y=tuple((b>>i)&1 for i in range(n))
                va,vb=(node(z,weights,shunt,75,3.3) for z in (x,y))
                for z in product(*( (i,) if i==j else (i,-1,j)
                                    for i,j in zip(x,y,strict=True))):
                    v=node(z,weights,shunt,75,3.3)
                    self.assertTrue(0<=v<=3.3)
                    count+=1
                    excursions+=not(min(va,vb)-1e-12<=v<=max(va,vb)+1e-12)
            self.assertEqual(count,8**n)
            self.assertGreater(excursions,0)
            print("DAC TRANSITION CONDITIONAL",n,count,"outside endpoint interval",excursions)
            # Settled blanking must be actively grounded, not merely open.
            self.assertEqual(node((0,)*n,weights,shunt,75,3.3),0)
            self.assertGreater(node((1,)+(0,)*(n-1),weights,shunt,75,3.3),0)
            # Use independent resistance corners: no unproven correlation.
            lo=voltage((1<<n)-1,tuple(w*1.01+13 for w in weights),
                       shunt*.99,75*.98,3.201)
            hi=voltage((1<<n)-1,tuple(w*.99 for w in weights),
                       shunt*1.01,75*1.02,3.399)
            print("MAX4619 CONDITIONAL white",n,lo,hi)
        self.assertEqual(67-2+3,68)
        print("OPEN MAX4619 CPE+ Last Time Buy; no promotion. "
              "Transition excursions require timed switch/cable model; "
              "no physical waveform or final circuit qualification.")

    def test_direct_rgb222_e24_supply_contract(self):
        # Independent Thevenin proxy endpoints, NOT guaranteed ACT08
        # output resistance. 23.3/26.7 ohm are sensitivity cases only.
        # Preserve full 4.5..5.5V rejection; narrower ranges are
        # hypothetical voltages AT the output driver supply pins.
        from itertools import product
        results={}
        for weights,rail,ron in product(
                ((806,392),(820,390)),
                ((4.5,5.5),(4.85,5.15),(4.9,5.1),(4.95,5.05)),
                (0,10,23.3,26.7)):
            levels=[]
            impedances=[]
            for code in range(4):
                values=[]
                for tolerances in product((.99,1.01),repeat=3):
                    for drivers in product((0,ron),repeat=2):
                        rs=tuple(w*t+d for w,t,d in zip(weights,tolerances[:2],drivers))
                        sh=110*tolerances[2]
                        z=parallel((*rs,sh))
                        impedances.append(z)
                        for load,vcc in product((73.5,76.5),rail):
                            values.append(voltage(code,rs,sh,load,vcc))
                levels.append((min(values),max(values)))
            step=min(b[0]-a[1] for a,b in zip(levels,levels[1:]))
            zlo,zhi=min(impedances),max(impedances)
            ok=(levels[3][0]>=.665 and levels[3][1]<=.770
                and step>.100 and zlo>=67.5 and zhi<=82.5)
            results[weights,rail,ron]=ok
            print("DIRECT RGB222 E24 CONDITIONAL",weights,rail,ron,
                  "white",levels[3],"step",step,"Z",zlo,zhi,ok)
        self.assertEqual(len(results),32)
        for weights in ((806,392),(820,390)):
            self.assertFalse(results[weights,(4.5,5.5),0])
            self.assertTrue(results[weights,(4.85,5.15),10])
            self.assertFalse(results[weights,(4.85,5.15),23.3])
            self.assertTrue(results[weights,(4.95,5.05),26.7])
        self.assertTrue(results[(806,392),(4.9,5.1),23.3])
        self.assertFalse(results[(820,390),(4.9,5.1),23.3])
        # Actual output low voltage can lift black above ideal zero.
        # Stress separately with a fixed offset, not a vendor curve.
        for weights in ((806,392),(820,390)):
            rs=tuple(w*.99 for w in weights)
            black=.44*sum(1/r for r in rs)/(sum(1/r for r in rs)+1/(110*1.01)+1/76.5)
            self.assertGreater(black,.007)
            print("DIRECT RGB222 VOL sensitivity (not black limit)",weights,black)
        print("OPEN actual ACT08 loaded I-V/VOL and local supply ripple/drop; "
              "no narrower supply contract adopted; E24 not promoted.")

    def test_first_order_settling(self):
        # These switching numbers use the datasheet test loads, plus a separately lumped load.
        before_settling_ns = 13 + 10 + 22
        ns_per_nf = -math.log(.01) * parallel((82.5, LOAD * (1 + LOAD_TOLERANCE)))
        at_400_pf = before_settling_ns + ns_per_nf * .404
        at_2000_pf = before_settling_ns + ns_per_nf * 2
        self.assertLess(at_400_pf, 128)
        self.assertGreater(at_2000_pf, 160)
        print(f"1% settling proxy: 400pF + 4pF protection proxy={at_400_pf:.2f}ns, 2nF={at_2000_pf:.2f}ns")


if __name__ == "__main__":
    unittest.main(verbosity=2)
