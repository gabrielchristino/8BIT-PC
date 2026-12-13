"""All-ACT substitution stress trial, not an electrical or purchase approval."""
import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS bulk HC HCT trial 50 replacements 63 ICs eight negative controls; electrical qualification BLOCKED'
MODELS = {
    'SN74ACT74N': ('SN74HCT74N','SN74HCT74N',14),
    'CD74ACT161E': ('CD74HC161E','CD74HCT161E',9),
    'SN74ACT574N': ('SN74HC574N','SN74HCT574N',6),
    'CD74ACT153E': ('CD74HC153E','CD74HCT153E',5),
    'SN74ACT08N': ('SN74HC08N','SN74HCT08N',5),
    'CD74ACT273E': ('CD74HCT273E','CD74HCT273E',3),
    'CD74ACT138E': ('CD74HC138E','CD74HCT138E',2),
    'CD74ACT157E': ('CD74HC157E','CD74HCT157E',2),
    'SN74ACT00N': ('SN74HC00N','SN74HCT00N',2),
    'CD74ACT244E': ('SN74HC244N','SN74HCT244N',1),
    'SN74ACT11N': ('SN74HC11N','SN74HC11N',1),
}
TTL_REFS={'U10','U11','U16','U22','U23','U24','U25','U26','U27','U44','U48','U101','U213','U4','U107'}


def read(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins={}
    for net in root.findall('./nets/net'):
        for n in net.findall('node'):
            k=n.get('ref'),n.get('pin')
            assert k not in pins
            pins[k]=net.get('name'),n.get('pinfunction'),n.get('pintype')
    return parts,pins


def plan(base):
    p,n=base
    assert len(p)==212 and len(n)==1432 and sum(r.startswith('U') for r in p)==63
    assert p['U103'][0]=='CD74HCT273E'
    act={r:v for r,(v,f) in p.items() if r.startswith('U') and '74ACT' in v}
    assert Counter(act.values())==Counter({v:t[2] for v,t in MODELS.items()})
    drivers=defaultdict(set)
    for (r,pin),(net,_,kind) in n.items():
        if kind in ('output','tri_state','bidirectional') and p[r][0].startswith(('SST39','AS7C','SN74ABT')):
            drivers[net].add(r)
    ttl=defaultdict(set)
    for (r,pin),(net,_,kind) in n.items():
        if r in act and kind=='input' and net in drivers:
            ttl[r].add(net)
    assert set(ttl)==TTL_REFS
    changes={}
    for r,v in act.items():
        hc,hct,_=MODELS[v]
        # HCT where direct memory/ABT input, or external reset on U231.
        # FF and 273 use HCT for consistency with existing sourcing/screens.
        model=hct if r in ttl or r=='U231' else hc
        assert p[r][1].startswith('Package_DIP:')
        assert r not in ttl or '74HCT' in model
        changes[r]=(model,p[r][1])
    return changes,ttl


def audit(base,candidate):
    changes,_=plan(base)
    p,n=base
    assert candidate==(p|changes,n),'unexpected part or pin delta'
    counts=Counter('HCT' if '74HCT' in v else 'HC' if '74HC' in v else 'other' for r,(v,f) in candidate[0].items() if r.startswith('U'))
    assert counts['HC']+counts['HCT']==53 and counts['other']==10
    print('Bulk candidate:',dict(counts))


def known_blockers():
    # Prior repo screens: HCT74 fmax 22 MHz at 4.5V, -40..85C, 50pF;
    # HC/HCT161 VGA address at 96 ns, HC tCQ46ns/HCT49ns;
    # TI HC/HCT mux max data/select per prior mux_timing(); white current.
    # Isolated necessary conditions, NOT full combined timing or PVT proof.
    margins={'HCT74 raw clock MHz':22-31.25,
             'HC161 raster address ns':96-46-55-2-1-3-5,
             'HCT161 raster address ns':96-49-55-2-1-3-5,
             'HCT mux cascade ns':27.5-36-43,
             'HC08 RGB aggregate mA':2*5.2-1000*.665*(1/75+1/(110*1.01))}
    assert all(x<0 for x in margins.values())
    for k,v in margins.items(): print('KNOWN ISOLATED NEGATIVE',k,round(v,3))
    print('U101 drive, U102 MAR, U202 reset, SRAM protection, mixed-family levels and hold remain open.')
    return margins


def selftest(base):
    p,n=base; changes,ttl=plan(base); c=p|changes
    audit(base,(c,n))
    k=('U24','14')
    for bad in ((c|{'U1':p['U1']},n),
                (c|{'U24':('CD74HC153E',c['U24'][1])},n),
                (c|{'U103':('CD74ACT273E',c['U103'][1])},n),
                (c|{'U59':('WRONG',c['U59'][1])},n),
                (c,n|{k:('WRONG_NET',*n[k][1:])}),
                ({r:v for r,v in c.items() if r!='U59'},n),
                (c|{'U1':(c['U1'][0],'WRONG_FP')},n)):
        try: audit(base,bad)
        except AssertionError: pass
        else: raise AssertionError('mutation accepted')
    disconnected={k:('GND',*v[1:]) for k,v in n.items() if k[0]=='U4' and v[2]=='input'}
    try: plan((p,n|disconnected))
    except AssertionError: pass
    else: raise AssertionError('TTL classification mutation accepted')
    known_blockers()


def generate(base,source,dest):
    changes,_=plan(base); p,_=base
    assert not dest.exists()
    shutil.copytree(source,dest)
    seen=set()
    for path in dest.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '): continue
            m=re.search(r'\(property "Reference" "(U\d+)"',line)
            if not m or m[1] not in changes: continue
            r=m[1]; old=p[r][0]; new=changes[r][0]
            assert r not in seen and line.count(f'(property "Value" "{old}"')==1
            lines[i]=line.replace(f'(property "Value" "{old}"',f'(property "Value" "{new}"')
            seen.add(r)
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==set(changes)


def main():
    a=argparse.ArgumentParser(description=__doc__); a.add_argument('base',type=Path)
    g=a.add_mutually_exclusive_group(required=True)
    g.add_argument('--generate',nargs=2,type=Path); g.add_argument('--compare',type=Path)
    a.add_argument('--manifest',type=Path); args=a.parse_args()
    base=read(args.base); selftest(base)
    if args.generate: generate(base,*args.generate)
    else:
        audit(base,read(args.compare))
        if args.manifest:
            changes,ttl=plan(base)
            with args.manifest.open('w',encoding='utf-8',newline='') as f:
                w=csv.writer(f); w.writerow(['ref','old','trial','footprint','direct_ttl_nets','status'])
                for r,(v,fp) in sorted(changes.items()):
                    w.writerow([r,base[0][r][0],v,fp,';'.join(sorted(ttl[r])),'experimental only'])
        print(MARKER)


if __name__=='__main__': main()
