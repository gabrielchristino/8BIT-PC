"""Electrical simulation of one RGB ladder with lumped and distributed fixtures."""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from rgb332_ladder import LOAD, RED_GREEN, RG_SHUNT, SWITCH_RESISTANCE, voltage


STEPS = ((200, 4), (360, 7), (520, 0))
RON = SWITCH_RESISTANCE[1]
REFERENCE = 3.3


def switch_control(bit, on_reference, *, initial=3, steps=STEPS, slow_bit=2,
                   extra_skew_ns=0):
    # Delay the selected highest bit by 6 ns relative to the others.
    high = bool(initial & (1 << bit)) == on_reference
    points = [('0', int(high))]
    for instant, code in steps:
        next_high = bool(code & (1 << bit)) == on_reference
        if high != next_high:
            edge = instant + (6 + extra_skew_ns if bit == slow_bit else 0) + (2 if next_high else 0)
            points.extend(((f'{edge}n', int(high)), (f'{edge + 1}n', int(next_high))))
            high = next_high
    return ' '.join(f'{when} {value}' for when, value in points)


def measure(load_pf, *, cable, length_m=5.0, weights=RED_GREEN, shunt=RG_SHUNT,
            initial=3, steps=STEPS, reference=REFERENCE,
            adapter_pf=0, adapter_ohm=0, extra_skew_ns=0,
            protection_pf=4, protection_leak_a=0):
    if cable and length_m <= 0:
        raise ValueError('Cable length must be positive')
    if protection_pf < 0:
        raise ValueError('Protection capacitance must be nonnegative')
    scale = length_m / 5.0
    lines = [
        'Rev10 switched resistor channel',
        f'VREF ref 0 {reference}',
        f'R_SHUNT driver 0 {shunt}',
        '.options method=gear reltol=1e-6',
        f'C_SOURCE driver 0 {20 + protection_pf}p',
        f'I_PROTECTION driver 0 {protection_leak_a}',
        f'R_RECEIVER output 0 {LOAD}',
        f'C_RECEIVER output 0 {load_pf}p',
    ]
    if not cable:
        lines.append('V_LINK driver output 0')
    # 5 m example, 75 ohms by sqrt(L/C), 25 ns by sqrt(L*C).
    # Retain connector delay and reflections with a distributed RLC ladder.
    sections = 64
    for section in range(sections if cable else 0):
        start = 'driver' if section == 0 else f'cable{section}'
        end = 'output' if section == sections - 1 else f'cable{section + 1}'
        lines.extend((f'R_LINE{section} {start} series{section} {.5 * scale / sections}',
                      f'L_LINE{section} series{section} {end} {1875e-9 * scale / sections}',
                      f'C_LINE{section} {end} 0 {333.333e-12 * scale / sections}'))
    for bit, weight in enumerate(weights):
        lines.extend((f'R_WEIGHT{bit} bit{bit} driver {weight}',
                      f'C_SWITCH{bit} bit{bit} 0 {20 + adapter_pf}p'))
        for suffix, source in (('h', 'ref'), ('l', '0')):
            control = switch_control(bit, suffix == 'h', initial=initial, steps=steps,
                                     slow_bit=len(weights)-1, extra_skew_ns=extra_skew_ns)
            lines.extend((f'V{bit}{suffix} control{bit}{suffix} 0 PWL({control})',
                          f'B{bit}{suffix} {source} bit{bit} '
                          f'I=V({source},bit{bit})*(1e-9+V(control{bit}{suffix})/{RON + adapter_ohm})'))
    lines.extend(('.tran 0.1n 800n 0 0.1n', '.meas tran initial FIND v(output) AT=150n'))
    for name, (instant, _) in zip(('carry', 'white', 'blank'), steps, strict=True):
        for metric in ('min', 'max'):
            lines.append(f'.meas tran {name}_{metric} {metric} v(output) FROM={instant + 128}n TO={instant + 159}n')
    lines.append('.end')
    with tempfile.TemporaryDirectory() as tmp:
        circuit = Path(tmp) / 'rgb332.cir'
        circuit.write_text('\n'.join(lines) + '\n', encoding='ascii')
        process = subprocess.run(['ngspice', '-b', str(circuit)], check=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
    matches = re.findall(r'(?m)^(initial|(?:carry|white|blank)_(?:min|max))\s*=\s*([-+\d.eE]+)', process.stdout)
    if len(matches) != 7:
        raise ValueError(process.stdout)
    return {label: float(value) for label, value in matches}


class Rgb332Spice(unittest.TestCase):
    def test_direct_rgb222_transient_contract(self):
        # Independent direct-output Thevenin fixture, NOT a switch DAC
        # and NOT a vendor ACT08 model. Three channels switch together.
        # Shared supply perturbation is imposed, not predicted PDN/SSO.
        from itertools import product
        def direct(weights, rail, rout, skew, receiver_pf, droop):
            lines=["RGB222 direct driver conditional fixture",
                   ".options method=gear reltol=1e-6",
                   f"Vrail supply 0 PWL(0 {rail} 200n {rail} 201n {rail-droop} 680n {rail-droop} 681n {rail})"]
            steps=((200,2),(360,3),(520,0))
            for channel in range(3):
                prefix=f"c{channel}"
                node=prefix+"src"
                output=prefix+"out"
                lines.extend((f"Rsh{channel} {node} 0 110",
                              f"Csrc{channel} {node} 0 24p",
                              f"Rload{channel} {output} 0 75",
                              f"Cload{channel} {output} 0 {receiver_pf}p"))
                # Same 1.5m distributed RLC fixture as the RGB332 test.
                for section in range(64):
                    start=node if section==0 else f"{prefix}n{section}"
                    end=output if section==63 else f"{prefix}n{section+1}"
                    mid=f"{prefix}m{section}"
                    lines.extend((f"R{prefix}{section} {start} {mid} {0.15/64}",
                                  f"L{prefix}{section} {mid} {end} {562.5e-9/64}",
                                  f"C{prefix}{section} {end} 0 {100e-12/64}"))
                for bit,w in enumerate(weights):
                    points=[("0",(1>>bit)&1)]
                    old=(1>>bit)&1
                    for instant,code in steps:
                        new=(code>>bit)&1
                        if new!=old:
                            edge=instant+(skew if bit==1 else 0)
                            points.extend(((f"{edge}n",old),(f"{edge+2}n",new)))
                            old=new
                    pwl=" ".join(f"{t} {v}" for t,v in points)
                    tag=f"{prefix}b{bit}"
                    lines.extend((f"V{tag} {tag}ctl 0 PWL({pwl})",
                                  f"B{tag} {tag}drv 0 V=V(supply)*V({tag}ctl)",
                                  f"R{tag} {tag}drv {node} {w+rout}"))
                for label,(instant,_) in zip(("carry","white","blank"),steps):
                    for edge in ("min","max"):
                        lines.append(f".meas tran {prefix}_{label}_{edge} {edge} v({output}) FROM={instant+128}n TO={instant+159}n")
            lines.extend((".tran 0.1n 700n 0 0.1n",".end"))
            with tempfile.TemporaryDirectory() as tmp:
                circuit=Path(tmp)/"direct.cir"
                circuit.write_text("\n".join(lines)+"\n",encoding="ascii")
                result=subprocess.run(["ngspice","-b",str(circuit)],check=True,
                                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                      text=True,timeout=30)
            matches=re.findall(r"(?m)^(c[0-2]_(?:carry|white|blank)_(?:min|max))\s*=\s*([-+\d.eE]+)",result.stdout)
            self.assertEqual(len(matches),18,result.stdout)
            errors=[]
            # Compare to undisturbed rail target; no credit for droop.
            for label,value in matches:
                code={"carry":2,"white":3,"blank":0}[label.split("_")[1]]
                target=voltage(code,tuple(w+rout for w in weights),110,75.15,rail)*75/75.15
                errors.append(abs(float(value)-target))
            return max(errors)
        for weights,rout in product(((806,392),(820,390)),(10,26.7)):
            for rail in (4.95,5.05):
                error=direct(weights,rail,rout,9,30,0)
                print("DIRECT RGB222 transient conditional",weights,rout,rail,"worst V",error)
                self.assertLessEqual(error,.007)
        # Known failing controls: sustained supply sag, excessive load.
        sag=direct((806,392),5,10,9,30,.2)
        slow=direct((806,392),5,10,9,2000,0)
        print("DIRECT RGB222 transient negatives",sag,slow)
        self.assertGreater(sag,.007)
        self.assertGreater(slow,.007)
        print("OPEN ACT08 I-V, real PDN, SSO, ESD and short qualification; "
              "three simultaneous ideal outputs do not predict rail current.")

    def test_lumped_load(self):
        results = measure(400, cable=False)
        weights = tuple(weight + RON for weight in RED_GREEN)
        def steady_voltage(code):
            return voltage(code, weights, RG_SHUNT, LOAD, REFERENCE)

        self.assertAlmostEqual(results['initial'], steady_voltage(3), delta=.001)
        for name, code in (('carry', 4), ('white', 7), ('blank', 0)):
            for edge in ('min', 'max'):
                with self.subTest(transition=name, edge=edge):
                    self.assertAlmostEqual(results[f'{name}_{edge}'], steady_voltage(code), delta=.007)
        print(f"75-ohm lumped receiver with 400pF at 128..159ns: {results}")

    def test_reference_1p5m_cable(self):
        results = measure(30, cable=True, length_m=1.5)
        weights = tuple(weight + RON for weight in RED_GREEN)
        resistance = .5 * 1.5 / 5
        errors = {}
        for name, code in (('carry', 4), ('white', 7), ('blank', 0)):
            settled = voltage(code, weights, RG_SHUNT, LOAD + resistance, REFERENCE) * LOAD / (LOAD + resistance)
            errors[name] = max(abs(results[f'{name}_{edge}'] - settled) for edge in ('min', 'max'))
        print(f'1.5m cable, 30pF receiver, errors at 128..159ns: {errors}', flush=True)
        for name, error in errors.items():
            with self.subTest(transition=name):
                self.assertLessEqual(error, .007)

    def test_reference_cable_exposes_unclosed_margin(self):
        results = measure(30, cable=True)
        weights = tuple(weight + RON for weight in RED_GREEN)
        # Account for cable conductor resistance in the DC reference.
        settled_carry = voltage(4, weights, RG_SHUNT, LOAD + .5, REFERENCE) * LOAD / (LOAD + .5)
        worst_carry_error = max(abs(results[f'carry_{edge}'] - settled_carry) for edge in ('min', 'max'))
        self.assertGreater(worst_carry_error, .007)
        print(f"5m cable, 30pF receiver exploratory negative: carry error={worst_carry_error:.6f}V")

    def test_reweighted_pth_dac_cable_and_load(self):
        # Exact resistor values of raster67-analog-pth (not a full
        # LP2950 macro-model). Rail extremes include the exploratory
        # +/-20mV transient allowance outside its static DC band.
        # Retain switch RON, break-before-make and relative bit skew.
        channels = (
            ("RG", RED_GREEN, 143, 3, ((200,4),(360,7),(520,0))),
            ("B", (437,301), 147, 1, ((200,2),(360,3),(520,0))),
        )
        for name, weights, shunt, initial, steps in channels:
            for reference in (3.201,3.399):
                for cable, length, cap in ((False,1.5,400),(True,1.5,30)):
                    with self.subTest(channel=name,reference=reference,cable=cable):
                        results = measure(cap,cable=cable,length_m=length,
                                          weights=weights,shunt=shunt,initial=initial,
                                          steps=steps,reference=reference)
                        rline = .5*length/5 if cable else 0
                        def settled(code):
                            return voltage(code,tuple(r+RON for r in weights),
                                           shunt,LOAD+rline,reference)*LOAD/(LOAD+rline)
                        errors = {}
                        for label,(_,code) in zip(("carry","white","blank"),steps,strict=True):
                            errors[label] = max(abs(results[f"{label}_{edge}"]-settled(code))
                                                for edge in ("min","max"))
                        print("PTH DAC SPICE",name,reference,"cable",cable,
                              "receiver pF",cap,"errors V",errors,flush=True)
                        for error in errors.values():
                            self.assertLessEqual(error,.007)
        # Explicit stress case: 5m cable plus excessive 2nF receiver.
        # Do not use failure of this unrealistic load as a regulator
        # diagnosis; it is a sensitivity control for settling.
        stress=measure(2000,cable=True,weights=(437,301),shunt=147,
                       initial=1,steps=((200,2),(360,3),(520,0)),reference=3.399)
        self.assertGreater(stress["blank_min"],.007)
        print("PTH DAC SPICE negative 5m/2nF blue blank",stress["blank_min"])
        print("OPEN LP2950CZ loop dynamics, noise, PSRR, physical cable and layout; "
              "ideal bounded VREF source only")

    def test_pth_output_capacitor_charge_screen(self):
        # C306 nominal 22uF + R316 0.10ohm in the isolated KiCad trial.
        # Discharge model before regulator response, ignores local
        # 100nF bypasses, ESL and loop action. This is a conditional
        # budget, not a stability or capacitor qualification.
        from itertools import product
        from rgb332_ladder import BLEED, parallel
        rail=3.399
        def current(code,weights,shunt):
            active=sum(1/(r*.99) for i,r in enumerate(weights) if code&(1<<i))
            ground=sum(1/(r*.99) for i,r in enumerate(weights) if not code&(1<<i))
            ground+=1/(shunt*.99)+1/(LOAD*.98)
            return active*ground/(active+ground)
        loads=[rail*(current(word>>5,RED_GREEN,143)
                     +current((word>>2)&7,RED_GREEN,143)
                     +current(word&3,(437,301),147)+1/(BLEED*.99))
               for word in range(256)]
        self.assertEqual(loads.index(max(loads)),255)
        step=max(loads)-rail/(BLEED*1.01)
        self.assertLess(step,.05)
        # 20mV allowance used in the reweighted DC screen. Include
        # 75mA full reserve as a separate conservative stress.
        for name, amps in (("resistive",step),("reserve",.075)):
            count=0
            for frac,esr,ns in product((.5,.8,1),(.1,.15,.2,.3,.5),(128,1000,10000)):
                ceff=22*frac
                dv=amps*(esr+(ns/1000)/ceff)
                count+=dv<=.020
            print("PTH COUT CONDITIONAL",name,"step mA",amps*1000,
                  "pass",count,"/45")
            self.assertGreater(count,0)
            self.assertLess(count,45)
        self.assertLess(step*(.15+.128/17.6),.020)
        self.assertGreater(.075*(.3+10/11),.020)
        print("OPEN actual C306 impedance and LP2950CZ closed-loop response")

    def test_reusable_switch_adapter_sensitivity(self):
        # U303/U304 TMUX1134 TSSOP-to-PTH adapters, NOT native DIP.
        # Screen assumed added capacitance/series resistance/control
        # skew. No actual adapter, extraction, or hardware promotion.
        # Compare to original bounded settled transfer, not a relaxed
        # target recalculated using the adapter's series resistance.
        profiles = ((0,0,0),(2,.1,1),(5,.25,2),(10,.5,4),(20,1,8))
        channels = (
            ("RG",RED_GREEN,143,3,((200,4),(360,7),(520,0))),
            ("B",(437,301),147,1,((200,2),(360,3),(520,0))),
        )
        passed = {}
        for pf,ohm,skew in profiles:
            errors = []
            for name,weights,shunt,initial,steps in channels:
                for rail in (3.201,3.399):
                    for cable,cap in ((False,400),(True,30)):
                        values = measure(cap,cable=cable,length_m=1.5,
                            weights=weights,shunt=shunt,initial=initial,
                            steps=steps,reference=rail,adapter_pf=pf,
                            adapter_ohm=ohm,extra_skew_ns=skew)
                        rline = .15 if cable else 0
                        for label,(_,code) in zip(("carry","white","blank"),steps,strict=True):
                            target = voltage(code,tuple(r+RON for r in weights),
                                shunt,LOAD+rline,rail)*LOAD/(LOAD+rline)
                            errors.extend(abs(values[f"{label}_{edge}"]-target)
                                          for edge in ("min","max"))
            passed[pf,ohm,skew] = max(errors)<=.007
            print("TMUX PTH ADAPTER CONDITIONAL",pf,"pF",ohm,"ohm",
                  skew,"ns skew","worst error V",max(errors),passed[pf,ohm,skew])
        self.assertTrue(passed[0,0,0],"unmodified reference")
        self.assertEqual(len(passed),5)
        # Explicit excessive-series-R fixture must fail the same
        # original transfer, independently of how many proxies pass.
        bad = measure(30,cable=True,length_m=1.5,weights=(437,301),
                      shunt=147,initial=1,steps=((200,2),(360,3),(520,0)),
                      reference=3.399,adapter_ohm=100)
        target = voltage(3,(437+RON,301+RON),147,LOAD+.15,3.399)*LOAD/(LOAD+.15)
        self.assertGreater(abs(bad["white_min"]-target),.007)
        print("PASS TMUX PTH adapter sensitivity",sum(passed.values()),"/5")
        print("OPEN actual adapter pin map, parasitics/inductance, crosstalk, "
              "supply decoupling, PVT, sourcing, assembly and physical tests")

    def test_axial_protection_loading_screen(self):
        # U306 replacement exploration: retain existing TMUX DAC,
        # source shunt, cable and gates. TPD7S019 RGB capacitance
        # 2.5pF typical (TI product page); existing conservative
        # model uses 4pF. LCE6.5A axial TVS lists 100pF, not a
        # qualified substitute: no clamp/IEC equivalence inferred.
        # https://www.ti.com/product/TPD7S019
        # https://www.mouser.com/ProductDetail/Littelfuse/LCE6.5A
        # Sweep hypothetical connector shunt capacitance at source,
        # not at receiver. No diode forward/reverse model here.
        channels = (
            ("RG",RED_GREEN,143,3,((200,4),(360,7),(520,0))),
            ("B",(437,301),147,1,((200,2),(360,3),(520,0))),
        )
        passes = []
        for cap in (4,10,30,100,220,470):
            errors = []
            for name,w,s,initial,steps in channels:
                for rail in (3.201,3.399):
                    for cable,receiver in ((False,400),(True,30)):
                        values=measure(receiver,cable=cable,length_m=1.5,
                            weights=w,shunt=s,initial=initial,steps=steps,
                            reference=rail,protection_pf=cap)
                        rline=.15 if cable else 0
                        for label,(_,code) in zip(("carry","white","blank"),
                                                 steps,strict=True):
                            target=voltage(code,tuple(r+RON for r in w),
                                s,LOAD+rline,rail)*LOAD/(LOAD+rline)
                            errors.extend(abs(values[f"{label}_{edge}"]-target)
                                          for edge in ("min","max"))
            passed=max(errors)<=.007
            passes.append(passed)
            print("AXIAL VGA PROTECTION CAP CONDITIONAL",cap,"pF",
                  "worst error V",max(errors),"pass",passed,flush=True)
        self.assertTrue(passes[0],"existing protection loading reference")
        self.assertEqual(len(passes),6)
        # Constant sink leakage is a stress proxy, NOT a guaranteed
        # leakage at RGB voltage for any TVS. Use white, not negative
        # blank voltage where the sink model would be unphysical.
        for leak in (0,10e-6,50e-6,100e-6,1e-3):
            values=measure(400,cable=False,weights=(437,301),shunt=147,
                initial=1,steps=((200,2),(360,3),(520,0)),
                reference=3.399,protection_leak_a=leak)
            target=voltage(3,(437+RON,301+RON),147,LOAD,3.399)
            error=max(abs(values[f"white_{edge}"]-target)
                      for edge in ("min","max"))
            print("AXIAL VGA PROTECTION LEAK CONDITIONAL",leak,"A",
                  "white error V",error,flush=True)
            if leak==0: self.assertLessEqual(error,.007)
            if leak==1e-3: self.assertGreater(error,.007)
        bad=measure(400,cable=False,weights=(437,301),shunt=147,
                    initial=1,steps=((200,2),(360,3),(520,0)),
                    reference=3.399,protection_pf=2000)
        self.assertGreater(bad["blank_min"],.007)
        print("PASS axial VGA protection loading screen",sum(passes),"/6")
        print("OPEN U306: RGB clamp/IEC, actual TVS capacitance vs bias, "
              "leakage vs temperature, pin/lead inductance, surge return, "
              "sync drivers/termination, power-off and national supply; "
              "no hardware promotion")

    def test_excessive_load_capacitance(self):
        results = measure(2000, cable=True)
        self.assertGreater(results['blank_min'], .007)
        print(f"5m cable, 2nF receiver negative: {results['blank_min']:.6f}V minimum at 128..159ns")


if __name__ == '__main__':
    unittest.main(verbosity=2)
