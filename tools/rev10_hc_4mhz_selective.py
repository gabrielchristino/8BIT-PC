"""Batch ACT restoration from real 4MHz bulk XML. Experimental only.
Prior limits: rev10_hc_4mhz_bulk.py, rev10_hct_keyboard_trial.py,
simulation/test_rev10_sixmux_timing.py. No physical or electrical signoff.
"""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS selective 4MHz batch 35 ACT 18 HC HCT 63 ICs; electrical qualification BLOCKED'
GROUPS = {
    'phase_capture_control': ('U1','U2','U3','U4','U5','U6','U7','U8','U9','U107','U201'),
    'bus_and_alu': ('U22','U23','U24','U25','U26','U27'),
    'sram_and_atx': ('U33','U34','U42','U44','U45','U46','U47','U48','U49','U54','U55','U230','U231'),
    'keyboard_and_raster': ('U101','U102','U221'),
    'rgb_drive': ('U301','U302'),
}


def read(path):
    root = ET.parse(path).getroot()
    p = {c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    n = {}
    for net in root.findall('./nets/net'):
        for a in net.findall('node'):
            k = a.get('ref'),a.get('pin')
            assert k not in n
            n[k] = net.get('name'),a.get('pinfunction'),a.get('pintype')
    return p,n


def counts(p):
    return Counter('ACT' if '74ACT' in v else 'HCT' if '74HCT' in v else 'HC' if '74HC' in v else 'other' for r,(v,f) in p.items() if r.startswith('U'))


def topology(n):
    def link(a,b,net):
        assert n[a][0]==n[b][0] and n[a][0].split('/')[-1]==net, (a,b,net)
        assert n[a][2] in ('output','tri_state') and n[b][2]=='input'
    # OP5 changes with the program ROM, not just ALU feedback.
    for r in ('U22','U23'):
        sinks=[k for k,v in n.items() if k[0]==r and v[1]=='S']
        assert len(sinks)==1
        src=[k for k,v in n.items() if k[0]=='U14' and v[0]=='OP5' and v[2]=='output']
        assert len(src)==1
        link(src[0],sinks[0],'OP5')
    for i in range(8):
        net=f'ALU_SEL{i}'
        a=[k for k,v in n.items() if k[0]==('U22' if i<4 else 'U23') and v[0]==net and v[2]=='output']
        b=[k for k,v in n.items() if k[0]==f'U{24+i//2}' and v[0]==net and v[2]=='input']
        assert len(a)==len(b)==1
        link(a[0],b[0],net)
    link(('U202','5'),('U202','12'),'POR_STAGE1_N')
    for pin in ('3','11'):
        link(('U201','7'),('U202',pin),'RELEASE_CLK')
    for pin in ('15','17'):
        link(('U202','9'),('U201',pin),'LOCAL_POR_N')
    assert n['U202','1'][0]==n['U202','13'][0]=='POR_N'
    assert n['U201','13'][0]=='PH0'


def expected(bulk,ref):
    p,n=bulk; q,m=ref
    assert len(p)==len(q)==212 and len(n)==1432 and n==m
    assert p.keys()==q.keys() and all(p[r][1]==q[r][1] for r in p)
    assert counts(p)=={'HC':19,'HCT':34,'other':10}
    assert counts(q)=={'ACT':36,'HC':10,'HCT':7,'other':10}
    restore=[r for g in GROUPS.values() for r in g]
    assert len(restore)==len(set(restore))==35
    assert {r for r in p if p[r]!=q[r]}==set(restore)|{'U202'}
    assert p['X56']==q['X56'] and '20.000000MHz' in p['X56'][0]
    assert all('74ACT' in q[r][0] and '74HC' in p[r][0] for r in restore)
    assert p['U202'][0]=='SN74HCT74N' and q['U202'][0]=='SN74ACT74N'
    topology(n)
    c=p|{r:q[r] for r in restore}
    assert counts(c)=={'ACT':35,'HC':10,'HCT':8,'other':10}
    return c,n


def audit(bulk,ref,candidate):
    assert candidate==expected(bulk,ref),'unexpected value, footprint or pin delta'


def mux_screen(t,access,slow157,slow153,skew=21,route=5):
    # Actual OP5 -> 157 select -> 153 data; OP0/1 -> 153 select.
    # Keep separate ALU launch and program launch, worst HC574 setup 25.
    d157,s157=(31,36) if slow157 else (8.5,10.5)
    d153,s153=(43,43) if slow153 else (11,13.5)
    pc=4*t-13-49-access-25-skew-route
    alu=5*t-9-45-access-25-skew-route
    return {'pc_immediate':pc-d153,'pc_op01':pc-s153,
            'pc_op5':pc-s157-d153,'alu_feedback':alu-d157-d153,
            'raster':3*t-46-access-15-skew-route-1}


def reset_screen(t,skew=21,route=5):
    # Same conditional allocations as reset_ff_budget, now at 50ns.
    # Zero minimum tCQ cannot prove same-edge hold. Do not credit it.
    return {'sample_release':2*t-skew-35-10-route-2-1,
            'count_release':4*t-skew-35-10-route-5.3-1,
            'stage_setup':5*t-35-route-2.5-15-1,
            'stage_hold_zero_min':-2.5-1,'pulse_proxy':t-23}


def selftest(bulk,ref):
    p,n=expected(bulk,ref);audit(bulk,ref,(p,n))
    bads=((p|{'U1':bulk[0]['U1']},n),(p|{'U33':bulk[0]['U33']},n),
          (p|{'U202':ref[0]['U202']},n),(p|{'U301':bulk[0]['U301']},n),
          (p|{'U58':('WRONG',p['U58'][1])},n),(p,n|{('U202','12'):('WRONG',*n['U202','12'][1:])}))
    for bad in bads:
        try: audit(bulk,ref,bad)
        except AssertionError: pass
        else: raise AssertionError('netlist negative accepted')
    for a,b in product((False,True),repeat=2):
        for access in (55,70,90,120):
            print('MUX slow157/153/access',a,b,access,mux_screen(50,access,a,b))
    assert mux_screen(50,55,False,False)['pc_op5']==10.5
    assert mux_screen(50,55,True,False)['pc_op5']==-15
    assert mux_screen(50,55,False,True)['pc_op5']<0
    assert mux_screen(50,70,False,False)['pc_op5']==-4.5
    assert reset_screen(50)['sample_release']==26
    assert reset_screen(32)['sample_release']==-10
    assert reset_screen(50)['stage_hold_zero_min']==-3.5
    print('U202 HCT conditional',reset_screen(50))
    for group,refs in GROUPS.items(): print('RESTORE',group,*refs)
    print('Candidate',dict(counts(p)), '; six netlist negatives; mux and reset timing discrimination')
    print('OPEN U202 assertion/hold/slew, U30-32 hold, keyboard MAR timing, SRAM async shutdown, fanout/DC/PVT. No promotion.')


def generate(bulk,ref,src,dst):
    c,_=expected(bulk,ref);p,_=bulk
    changes={r for r in p if p[r]!=c[r]}
    assert not dst.exists();shutil.copytree(src,dst);seen=set()
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '): continue
            m=re.search(r'\(property "Reference" "(U\d+)"',line)
            if not m or m[1] not in changes: continue
            r=m[1];old=f'(property "Value" "{p[r][0]}"';new=f'(property "Value" "{c[r][0]}"'
            assert r not in seen and line.count(old)==1
            lines[i]=line.replace(old,new);seen.add(r)
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==changes


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('bulk',type=Path);ap.add_argument('ref',type=Path)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    a=ap.parse_args();b,r=read(a.bulk),read(a.ref);selftest(b,r)
    if a.generate:generate(b,r,*a.generate)
    else:audit(b,r,read(a.compare));print(MARKER)


if __name__=='__main__': main()
