"""Combine the exported all-HC/HCT and 4MHz trials; no electrical signoff.
Use prior repo limits, not a complete STA model. Flash sweep is access-time
sensitivity only, not a pinout, programming, procurement or part approval.
"""
import argparse
from collections import Counter
from pathlib import Path
import shutil
import xml.etree.ElementTree as E

MARKER='PASS bulk 4MHz HC HCT trial 53 HC HCT 63 ICs four Flash grades six negatives; electrical qualification BLOCKED'
OLD='SG-8101CA 31.250000MHz TCHPB'
NEW='SG-8101CA 20.000000MHz TCHPB (experimental)'


def read(path):
    root=E.parse(path).getroot()
    p={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n={}
    for net in root.findall('./nets/net'):
        for a in net.findall('node'):
            key=a.get('ref'),a.get('pin');assert key not in n
            n[key]=(net.get('name'),a.get('pinfunction'),a.get('pintype'))
    return p,n


def counts(p):
    return Counter('ACT' if '74ACT' in v else 'HCT' if '74HCT' in v else 'HC' if '74HC' in v else 'other' for r,(v,f) in p.items() if r.startswith('U'))


def expected(bulk,mixed):
    p,n=bulk;q,m=mixed
    assert len(p)==len(q)==212 and len(n)==1432 and n==m
    assert p.keys()==q.keys() and all(p[r][1]==q[r][1] for r in p)
    assert counts(p)=={'HC':19,'HCT':34,'other':10}
    assert counts(q)=={'ACT':35,'HC':11,'HCT':7,'other':10}
    assert p['X56'][0]==OLD and q['X56'][0]==NEW
    c=p|{'X56':q['X56']}
    delta={r for r in c if c[r]!=q[r]}
    assert delta=={r for r in q if r.startswith('U') and '74ACT' in q[r][0]} and len(delta)==35
    for r in delta:assert '74HC' in c[r][0]
    assert all(c[r]==q[r] for r in ('U14','U15','U20','U21','U212','U40','U51','U57','U58','U59'))
    return c,n


def audit(bulk,mixed,candidate):
    assert candidate==expected(bulk,mixed),'unexpected part, footprint or pin delta'


def flash(t,access,all_hc,skew=21,route=5):
    # Reuse #342 mixed bounds and #345 raster sample setup; add HCT74
    # tCQ35 instead of ACT74 13/9, HCT153 worst 43 and HCT157 31/36.
    # Isolated path budgets: do not include every new clock/control arc.
    launch=35 if all_hc else 13
    mux=43 if all_hc else 21.5
    alu_launch=35 if all_hc else 9
    alu_mux=31+43 if all_hc else 19.5
    return {'pc_rom_to_bus':4*t-launch-49-access-mux-25-skew-route,
            'alu_feedback':5*t-alu_launch-45-access-alu_mux-25-skew-route,
            'raster_decode':3*t-46-access-15-skew-route-1}


def blockers(t):
    # Raw ring HCT74 35/15/23ns and 22MHz at reference PVT/load;
    # 45% XO duty proxy, no added buffer distortion. Zero-min hold only.
    # RGB white aggregate reused from earlier HC gate screen.
    return {'ring_setup_before_route_skew':t-35-15-1,
            'raw_pulse_before_distortion':.45*t-23,
            'hc574_hold_zero_min':-5-1,
            'hc08_rgb_aggregate_mA':2*5.2-1000*.665*(1/75+1/(110*1.01))}


def selftest(bulk,mixed):
    p,n=expected(bulk,mixed);audit(bulk,mixed,(p,n))
    for bad in ((p|{'X56':bulk[0]['X56']},n),(p|{'U1':mixed[0]['U1']},n),
                (p|{'U24':('CD74HC153E',p['U24'][1])},n),
                (p|{'U59':('WRONG',p['U59'][1])},n),
                (p,n|{('U24','14'):('WRONG',*n['U24','14'][1:])})):
        try:audit(bulk,mixed,bad)
        except AssertionError:pass
        else:raise AssertionError('mutation accepted')
    for a in (55,70,90,120):
        m=flash(50,a,False);b=flash(50,a,True)
        print('Flash access',a,'ns mixed:',m,'all HC/HCT:',b)
    assert flash(50,55,False)=={'pc_rom_to_bus':10.5,'alu_feedback':70.5,'raster_decode':7}
    assert flash(50,70,False)['pc_rom_to_bus']==-4.5
    assert flash(50,70,False)['raster_decode']==-8
    assert flash(50,55,True)['pc_rom_to_bus']==-33
    assert all(v<0 for v in blockers(50).values()) # sixth negative: known blockers
    print('Zero ACT necessary-condition screens:',blockers(50))
    print('OPEN control, U101 driver, SRAM/ATX, keyboard, clock, mixed DC, PVT and receiver/loads. No promotion.')


def generate(bulk,mixed,src,dst):
    expected(bulk,mixed);assert not dst.exists();shutil.copytree(src,dst);seen=0
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if line.startswith('(symbol (lib_id ') and '(property "Reference" "X56"' in line:
                assert line.count(f'(property "Value" "{OLD}"')==1
                lines[i]=line.replace(f'(property "Value" "{OLD}"',f'(property "Value" "{NEW}"');seen+=1
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==1


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('bulk',type=Path);ap.add_argument('mixed',type=Path)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args();b,m=read(a.bulk),read(a.mixed);selftest(b,m)
    if a.generate:generate(b,m,*a.generate)
    else:audit(b,m,read(a.compare));print(MARKER)

if __name__=='__main__':main()
