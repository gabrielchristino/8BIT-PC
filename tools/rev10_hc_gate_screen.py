"""Inventory ACT gates and test necessary RGB output-current condition.

TI SN74HC08 / SN74HCT08 product ratings: 5.2 / 4 mA output drive.
Use these generous per-output bounds, not absolute maximum ratings.
Existing white minimum 0.665 V into 75 ohm; 110 ohm local shunt 1%.
This necessary-condition screen is not a physical output model.
"""
import argparse
import csv
from pathlib import Path
from rev10_u103_hct_trial import read

MARKER = 'PASS 50 ACT inventory eight gate packages RGB HC HCT current screen five negatives; physical qualification BLOCKED'
GATES = {'U16','U48','U49','U54','U221','U231','U301','U302'}


def inventory(base):
    p,n=base
    assert len(p)==212 and len(n)==1432 and sum(r.startswith('U') for r in p)==63
    act={r for r,(v,f) in p.items() if r.startswith('U') and '74ACT' in v}
    assert len(act)==50 and p['U103'][0]=='CD74HCT273E'
    gates={r for r in act if p[r][0] in ('SN74ACT00N','SN74ACT08N','SN74ACT11N')}
    assert gates==GATES
    def net(k): return n[k][0]
    def nodes(k): return {a for a in n if net(a)==net(k)}
    for i,(r,pin) in enumerate((('U301',3),('U301',6),('U301',8),('U301',11),('U302',3),('U302',6))):
        res=f'R{301+i}'
        assert p[res][0]==('768R' if i%2==0 else '392R')
        a=(r,str(pin)); b=(res,'1')
        assert nodes(a)=={a,b} and n[a][2]=='output'
    for i,(shunt,channel,conn) in enumerate((('R311','BLUE','3'),('R310','GREEN','2'),('R309','RED','1'))):
        a=(shunt,'1'); b=(f'R{301+2*i}','2'); c=(f'R{302+2*i}','2')
        assert p[shunt][0]=='110R' and net((shunt,'2'))=='GND'
        assert net(a).rsplit('/',1)[-1]=='VGA_'+channel
        assert {a,b,c,('J301',conn)}<=nodes(a)
    return act


def required_current(voltage=.665,termination=75,shunt=110*1.01):
    return 1000*voltage*(1/termination+1/shunt)


def screen(base):
    act=inventory(base)
    p,n=base
    for bad in ((p|{'R311':('220R',p['R311'][1])},n),
                (p,n|{('R309','2'):('WRONG',*n['R309','2'][1:])}),
                (p|{'U301':('SN74HCT08N',p['U301'][1])},n),
                (p,n|{('R301','1'):n['R302','1']})):
        try: inventory(bad)
        except AssertionError: pass
        else: raise AssertionError('negative accepted')
    current=required_current()
    assert current>2*5.2 and current>2*4
    assert required_current(termination=1000,shunt=1000)<2*4
    print(f'White minimum: {current:.6f} mA/channel; >= {current/2:.6f} mA on at least one output')
    for name,drive in [('HC08',5.2),('HCT08',4),('ACT08',24)]:
        print(name,'necessary aggregate current margin mA',round(2*drive-current,6))
    print('Keep U301/U302 ACT; ACT current screen alone is not VGA signoff.')
    return act


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('base',type=Path); a.add_argument('output',type=Path); args=a.parse_args()
    base=read(args.base); act=screen(base); p,n=base
    with args.output.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f); w.writerow(['ref','mpn','pin','net','pinfunction','pintype','peer_count'])
        for (r,pin),v in sorted(n.items()):
            if r in act: w.writerow([r,p[r][0],pin,*v,sum(x[0]==v[0] for x in n.values())-1])
    print(MARKER)


if __name__=='__main__': main()
