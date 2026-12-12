"""Stage connector TVS diodes on a separate terminated RGB222 candidate."""
import argparse
from decimal import Decimal
from pathlib import Path
import re
import shutil
import uuid
from rev10_vga_terminated_trial import read, FP

MODEL='TPD1E05U06DYAR'
DIODE_FP='Diode_SMD:D_SOD-523'
DATASHEET='https://www.ti.com/lit/ds/symlink/tpd1e05u06.pdf'
PORTS={'D301':('RED','1'),'D302':('GREEN','2'),'D303':('BLUE','3'),
       'D304':('HSYNC','13'),'D305':('VSYNC','14')}
MARKER='PASS 63 IC VGA TVS variant five diode branches two sync changes; physical qualification BLOCKED'
SHEET='rev10_video_output.kicad_sch'
LIB='Video_Output.kicad_sym'


def symbol(text, prefix):
    original=next(s for s in text.splitlines() if s.startswith(f'(symbol "{prefix}Resistor"'))
    return (original.replace('Resistor',MODEL).replace('(property "Reference" "R"','(property "Reference" "D"')
            .replace('(name "1"','(name "IO"').replace('(name "2"','(name "GND"'))


def patch(text):
    assert MODEL not in text
    lines=text.splitlines(keepends=True); template=None; seen=set()
    for i,line in enumerate(lines):
        if not line.startswith('(symbol (lib_id "Video_Output:Resistor")'): continue
        ref=re.search(r'\(property "Reference" "(R\d+)"',line)[1]
        if ref=='R309':
            template=''.join(lines[i:i+5])
            assert template.count('(wire ')==2 and '(label "VGA_RED"' in template and '(global_label "GND"' in template
        if ref in ('R313','R314'):
            assert '(property "Value" "240R"' in line and FP in line
            lines[i]=line.replace('"240R"','"330R"'); seen.add(ref)
    assert template is not None and len(seen)==2
    result=''.join(lines).replace('(lib_symbols\n','(lib_symbols\n'+symbol(text,'Video_Output:')+'\n',1)
    extra=[]
    for i,(ref,(signal,_)) in enumerate(PORTS.items()):
        block=(template.replace('Video_Output:Resistor','Video_Output:'+MODEL)
               .replace('"R309"',f'"{ref}"').replace('"110R"',f'"{MODEL}"')
               .replace(FP,DIODE_FP).replace('(property "Datasheet" ""',f'(property "Datasheet" "{DATASHEET}"')
               .replace('(label "VGA_RED"',f'(label "VGA_{signal}"'))
        dx=Decimal('99.06'); dy=Decimal('25.4')*i
        block=re.sub(r'\((at|xy) (-?[0-9.]+) (-?[0-9.]+)',lambda m:f'({m[1]} {Decimal(m[2])+dx:g} {Decimal(m[3])+dy:g}',block)
        block=re.sub(r'\(uuid "([a-f0-9-]+)"\)',lambda m:f'(uuid "{uuid.uuid5(uuid.NAMESPACE_URL,"isa1-esd-"+ref+m[1])}")',block)
        extra.append(block)
    result=result.rstrip()[:-1]+''.join(extra)+')\n'
    ids=re.findall(r'\(uuid "([a-f0-9-]+)"\)',result)
    assert len(ids)==len(set(ids))
    return result


def expected(base):
    c,p=base; d=c.copy(); q=p.copy()
    assert sum(r.startswith('U') for r in c)==63 and 'U306' not in c
    for r in ('R313','R314'):
        assert c[r]==('240R',FP); d[r]=('330R',FP)
    for r,(_,pin) in PORTS.items():
        assert r not in c
        d[r]=(MODEL,DIODE_FP)
        q[r,'1']=(p['J301',pin][0],'IO','passive')
        q[r,'2']=('GND','GND','passive')
    for pin in ('4','9','11','12','15'):
        assert p['J301',pin][0].startswith('unconnected-')
    return d,q


def audit(base,variant):
    assert variant==expected(base),'unexpected netlist delta'


def selftest(base):
    d,q=expected(base); audit(base,(d,q))
    for bad in ((d|{'U999':('extra','DIP')},q),(d,q|{('D301','1'):q['D302','1']}),
                (d,q|{('D304','2'):('+5V','GND','passive')}),(d|{'R313':base[0]['R313']},q)):
        try: audit(base,bad)
        except AssertionError: pass
        else: raise AssertionError('negative accepted')
    # Illustrative stiff-source current at VCC=0, zero clamp drop; absolute
    # 20mA clamp stress is NOT a permitted operating condition or isolation.
    assert 5.25/(240*.99)>.020>5.25/(330*.99)
    print('PASS synthetic delta four negatives and sync clamp stress comparison')
    print('OPEN ACT08 unpowered backfeed; TVS to ground is not isolation.')


from collections import Counter, defaultdict


def draft_bom(parts):
    """Group installed references, not a release or procurement approval."""
    import re
    classes = Counter()
    groups = defaultdict(list)
    for ref, (value, footprint) in parts.items():
        match = re.fullmatch(r'([A-Z]+)[0-9]+', ref)
        assert match and value and footprint, ref
        kind = match[1]
        classes[kind] += 1
        groups[kind, value, footprint].append(ref)
    assert classes == {'U':63,'X':1,'C':76,'R':42,'Q':9,'D':5,'J':10,'TP':6}, classes
    assert {r for r in parts if r.startswith('D')} == {'D301','D302','D303','D304','D305'}
    assert sum(v=='SST39SF020A-55-4I-NHE' for v,f in parts.values()) == 5
    assert parts['U59'][0] == 'MCP100-475DI/TO'
    rows=[]
    for (kind,value,footprint),refs in sorted(groups.items()):
        # Only IC reserves proposed here. Non-IC spares, sockets, adapters,
        # keyboard, PSU and fixture are outside this installed inventory.
        reserve = (1 if value in ('SST39SF020A-55-4I-NHE','AS7C256C-15PCN','MCP1825S-3302E/AB','CDC328AD') else 2) if kind=='U' and 'U59' not in refs else 0
        status = 'PROVISIONAL_U59' if 'U59' in refs else 'EXPLORATORY_NOT_PURCHASE_APPROVED'
        rows.append((kind,value,footprint,len(refs),reserve,status,','.join(sorted(refs))))
    assert sum(row[3] for row in rows)==len(parts)==212
    assert sum(row[3] for row in rows if row[0]=='U')==63
    return rows


def bom_selftest(parts):
    rows=draft_bom(parts)
    for bad in ({r:v for r,v in parts.items() if r!='U59'}, parts|{'D999':parts['D301']}, parts|{'U59':('unknown',parts['U59'][1])}, parts|{'C1':(parts['C1'][0],'')}):
        try: draft_bom(bad)
        except AssertionError: pass
        else: raise AssertionError('invalid draft BOM accepted')
    print('PASS draft BOM 212 references 63 ICs four negatives; purchase and fabrication BLOCKED')
    print('kind\tvalue\tfootprint\tinstalled\tproposed_IC_reserve\tstatus\treferences')
    for row in rows: print('\t'.join(map(str,row)))


def passive_contract(parts, pins):
    """Installed passive specification; no physical or procurement release."""
    caps = {'100nF': ('0805',67), '4.7uF': ('1206',8), '22uF': ('1206',1)}
    expected_rails = {('100nF','+5V'):66, ('100nF','+3V3'):1,
                      ('4.7uF','+5V'):6, ('4.7uF','+3V3'):2, ('22uF','+5V'):1}
    counts = Counter()
    for ref,(value,fp) in parts.items():
        if not ref.startswith('C'): continue
        assert value in caps and fp == {'0805':'Capacitor_SMD:C_0805_2012Metric','1206':'Capacitor_SMD:C_1206_3216Metric'}[caps[value][0]], ref
        assert pins[ref,'2'][0]=='GND', ref
        counts[value,pins[ref,'1'][0]] += 1
    assert counts == expected_rails
    for ref,rail in [('C56','+3V3'),('C58','+5V'),('C62','+5V'),('C60','+5V'),('C61','+3V3'),('C67','+3V3'),('C63','+5V')]:
        assert pins[ref,'1'][0]==rail
        assert parts[ref][0]==('100nF' if ref in ('C56','C58','C62') else '22uF' if ref=='C63' else '4.7uF')
    groups = {'SMD':{'22R':1,'10k':1,'47k':2,'330R':8,'100k':8,'6.8k':8},
              'THT':{'1k':1,'2.2k':1,'680R':1,'768R':3,'392R':3,'110R':3,'330R':2}}
    fps={'SMD':'Resistor_SMD:R_0805_2012Metric','THT':'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'}
    values = Counter()
    watts = {}
    for ref,(value,fp) in parts.items():
        if not ref.startswith('R'): continue
        kind = next((k for k,v in fps.items() if v==fp),None)
        assert kind in groups and value in groups[kind],ref
        values[kind,value]+=1
        r=float(value[:-1])*(1000 if value.endswith('k') else 1)
        if ref=='R3':
            # Imposed 15pF, 3.6V, 31.25MHz charge/discharge energy proxy.
            # Not a bound for reflections, DC contention or peak pulse stress.
            assert value=='22R' and {pins[ref,p][0] for p in ('1','2')}=={'XO_OUT','XO_DAMPED'}
            power=15e-12*3.6**2*31.25e6
        elif ref in ('R309','R310','R311'):
            # No external driving source; passive divider with two high drivers.
            assert value=='110R' and pins[ref,'2'][0]=='GND'
            net=pins[ref,'1'][0]
            feeders=[v for k,(v,f) in parts.items() if k.startswith('R') and k!=ref and any(pins[k,p][0]==net for p in ('1','2'))]
            assert sorted(feeders)==['392R','768R']
            parallel=1/(1/(392*.99)+1/(768*.99))
            vmax=5.25*(110*1.01)/(parallel+110*1.01)
            power=vmax**2/(110*.99)
        else:
            # Conservative full rail difference at 1% minimum resistance.
            power=5.25**2/(r*.99)
        rating=.125 if kind=='SMD' else .25
        assert power < rating,ref
        watts[ref]=power
    assert values=={(k,v):n for k,g in groups.items() for v,n in g.items()}
    assert len(watts)==42
    # U57 minimum effective output capacitance: 1uF; C61 local allocation
    # at 50% nominal is illustrative, not a measured DC bias/temperature bound.
    assert 4.7*.5>1 and 4.7*.2<1
    print('Passive contract 76 capacitors, 42 resistors; max illustrative resistor mW',round(max(watts.values())*1000,3))
    print('OPEN DC bias, ageing, temperature, pulse/ESL/ESR and physical placement; no procurement approval')


def passive_selftest(parts,pins):
    passive_contract(parts,pins)
    for c,p in ((parts|{'C61':('22uF',parts['C61'][1])},pins),
                (parts,pins|{('C56','1'):('+5V',*pins['C56','1'][1:])}),
                (parts|{'R3':('22R',parts['R301'][1])},pins),
                (parts|{'R309':('100R',parts['R309'][1])},pins),
                (parts,pins|{('R302','2'):('GND',*pins['R302','2'][1:])})):
        try: passive_contract(c,p)
        except AssertionError: pass
        else: raise AssertionError('invalid passive configuration accepted')
    print('PASS passive contract 118 references five negatives; physical qualification BLOCKED')


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    g=sub.add_parser('generate'); g.add_argument('source',type=Path); g.add_argument('dest',type=Path)
    t=sub.add_parser('selftest'); t.add_argument('base',type=Path)
    c=sub.add_parser('compare'); c.add_argument('base',type=Path); c.add_argument('variant',type=Path)
    a=p.parse_args()
    if a.cmd=='generate':
        assert not a.dest.exists()
        sch=patch((a.source/SHEET).read_text(encoding='utf-8'))
        lib=(a.source/LIB).read_text(encoding='utf-8'); lib=lib.rstrip()[:-1]+symbol(lib,'')+'\n)\n'
        shutil.copytree(a.source,a.dest)
        (a.dest/SHEET).write_text(sch,encoding='utf-8'); (a.dest/LIB).write_text(lib,encoding='utf-8')
        print('VIRTUAL ONLY: five connector TVS branches, powered-off isolation still open')
    elif a.cmd=='selftest': selftest(read(a.base))
    else:
        variant=read(a.variant)
        audit(read(a.base),variant)
        bom_selftest(variant[0])
        passive_selftest(*variant)
        print(MARKER)


if __name__=='__main__': main()
