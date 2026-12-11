"""Netlist-based 63-IC reliability triage, not physical qualification."""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
import xml.etree.ElementTree as E

POWER={
    'SN74ACT74N':(14,7),'CD74ACT161E':(16,8),'SN74ACT574N':(20,10),
    'SST39SF020A-55-4I-NHE':(32,16),'CD74ACT153E':(16,8),'SN74ACT08N':(14,7),
    'CD74ACT273E':(20,10),'SN74ACT00N':(14,7),'CD74ACT157E':(16,8),
    'SN74HCT14N':(14,7),'CD74ACT138E':(16,8),'AS7C256C-15PCN':(28,14),
    'SN74ACT11N':(14,7),'SN74ABTH245N':(20,10),'MCP1825S-3302E/AB':(1,2),
    'MCP100-475DI/TO':(2,3),'CD74ACT244E':(20,10),
}
REMOVED={'U306','C309','R309','R310','R311'}
CHANGED={f'R{i}' for i in range(301,307)}|{'R313','R314'}
PIN_DELTA={('U302',str(i)) for i in range(8,14)}
MARKER='PASS 63 IC reliability inventory 63 rail contracts 64 reference delta six negatives; physical qualification BLOCKED'


def read(path):
    root=E.parse(path).getroot()
    c={e.get('ref'):(e.findtext('value'),e.findtext('footprint')) for e in root.findall('./components/comp')}
    p={}
    for n in root.findall('./nets/net'):
        for x in n.findall('node'):
            k=x.get('ref'),x.get('pin')
            assert k not in p,k
            p[k]=(n.get('name'),x.get('pinfunction'),x.get('pintype'))
    return c,p


def audit(c,p,ref,rp):
    u={r:v for r,v in c.items() if r.startswith('U')}
    assert len(u)==63 and sum(r.startswith('U') for r in ref)==64
    assert set(ref)-set(c)==REMOVED and not set(c)-set(ref)
    assert {r for r in c if c[r]!=ref[r]}==CHANGED
    assert {k for k in p.keys()|rp.keys() if p.get(k)!=rp.get(k) and k[0] not in REMOVED}==PIN_DELTA
    for r,(value,fp) in u.items():
        if value=='CDC328AD': expected={11:'+5V',14:'+5V',1:'GND',4:'GND',7:'GND'}
        else:
            v,g=POWER[value];expected={v:'+5V',g:'GND'}
        actual={int(k[1]):v[0] for k,v in p.items() if k[0]==r and v[2]=='power_in'}
        assert actual==expected,(r,actual,expected)
    assert p['U57','3'][0]=='+3V3' and p['X56','4'][0]=='+3V3'
    assert not [k for k,v in p.items() if 'input' in v[2] and ('unconnected' in v[0] or 'no_connect' in v[2])]
    assert c['R313'][0]==c['R314'][0]=='68R'
    for i in range(6):assert c[f'R{301+i}'][0]==('1300R' if i%2==0 else '680R')
    for i,a,b,y,sig in ((13,9,10,8,'HSYNC'),(14,12,13,11,'VSYNC')):
        assert p['U302',str(a)][0]=='VGA_'+sig+'_N' and p['U302',str(b)][0]=='+5V'
        r='R'+str(300+i)
        assert p['U302',str(y)][0]==p[r,'1'][0] and p[r,'2'][0]==p['J301',str(i)][0]
    assert p['U8','9'][0]=='RUN_N'
    loads=Counter(v[0] for v in p.values() if v[2]=='input')
    assert loads['RUN_N']==19 and loads['CLK_CAPTURE']==7 and loads['CLK_31M25']==loads['CLK_SRAM']==6
    return u,loads


def dc(weights,shunt,rail,rout=(0,26.7)):
    # Symmetric independent ideal series-resistance proxies, zero VOL.
    # No vendor I-V, transient, package current or protection qualification.
    levels=[[] for _ in range(4)];z=[]
    for a,b,s,l,x,y in product((.99,1.01),(.99,1.01),(.99,1.01),(73.5,76.5),rout,rout):
        g=[1/(weights[0]*a+x),1/(weights[1]*b+y)]
        gs=0 if shunt is None else 1/(shunt*s)
        z.append(1/(sum(g)+gs))
        for k in range(4):levels[k].append(sum(g[i] for i in range(2) if k>>i&1)/(sum(g)+gs+1/l))
    low,high=rail
    white=(low*min(levels[3]),high*max(levels[3]))
    step=min(low*min(levels[k+1])-high*max(levels[k]) for k in range(3))
    return white,step,(min(z),max(z))


def accepted(result):
    (lo,hi),step,(zlo,zhi)=result
    return lo>=.665 and hi<=.77 and step>.1 and zlo>=67.5 and zhi<=82.5


def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('candidate',type=Path);a.add_argument('reference',type=Path);args=a.parse_args()
    c,p=read(args.candidate);r,q=read(args.reference);u,loads=audit(c,p,r,q)
    negatives=[(c,p|{('U10','16'):('GND','VCC','power_in')}),(c,p|{('U58','14'):('GND','VCC','power_in')}),(c,p|{('U302','10'):('GND','3B','input')}),(c,p|{('U10','1'):('GND','CLR#','input')}),(c|{'U306':r['U306']},p),(c|{'R301':('999R',c['R301'][1])},p)]
    for i,(cc,pp) in enumerate(negatives):
        try:audit(cc,pp,r,q)
        except AssertionError:print('PASS topology negative',i+1)
        else:raise AssertionError('negative accepted')
    print('MPN count',len(set(v[0] for v in u.values())))
    print('Packages',dict(Counter(v[1].split(':')[0] for v in u.values())))
    caps=Counter((v[0],tuple(sorted(n[0] for k,n in p.items() if k[0]==ref))) for ref,v in c.items() if ref.startswith('C'))
    print('Rail capacitors',dict(caps))
    print('Highest signal input counts',[(n,k) for n,k in loads.most_common(15) if n not in ('GND','+5V')])
    # Input count is not a capacitive timing or DC fanout limit.
    for name,w,s in [('63 actual',(1300,680),None),('64 protected reference',(806,392),110),('63 hypothetical shunt',(768,392),110)]:
        for rail in ((4.9,5.1),(4.5,5.5)):
            result=dc(w,s,rail);print(name,rail,result,'pass',accepted(result))
    assert not accepted(dc((1300,680),None,(4.9,5.1)))
    assert accepted(dc((768,392),110,(4.9,5.1)))
    assert not accepted(dc((768,392),110,(4.5,5.5)))
    # Stiff-source worst-case screening, not a prediction of actual fault current.
    current=5.5/68;power=5.5**2/68
    print('SYNC 68R stiff source short proxy A/W',current,power)
    assert current>.024 and power>.25
    print('OPEN actual output I-V, ESD, backfeed, fault current, supply, SRAM and clock timing, physical decoupling and packaging')
    print(MARKER)

if __name__=='__main__':main()
