"""Screen direct synchronous PC clock with recycled U44/U58; no schematic edit.
Uses rev10_room_timing room25 and rev10_hct_keyboard_trial counter_budget.
Not STA: the room25 propagation and wide counter setup are separate
published constraints, used together only for a conservative screen.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS synchronous PC enable screen 6144 stable cases four functional negatives; candidate BLOCKED'


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    pins = {(a.get('ref'),a.get('pin')): n.get('name') for n in root.findall('./nets/net') for a in n.findall('node')}
    return parts,pins


def plan(base):
    p,n = base
    assert sum(r.startswith('U') for r in p)==63
    assert all(p[r]=='CD74HCT161E' for r in ('U10','U11'))
    assert all(p[r]=='CD74HC161E' for r in ('U12','U13'))
    assert p['U9']=='SN74HCT74N' and p['U44']=='CD74HCT153E'
    assert p['U58']=='SN74HCT244N' and p['U16']=='SN74HCT00N'
    assert p['U54']=='SN74HC08N' and p['U14']=='SST39SF020A-55-4I-NHE'
    assert n['U9','1']=='RUN_N' and n['U9','2']=='PC_STEP' and n['U9','3']=='CLK_SRAM'
    assert n['U54','5']=='EXEC_ALLOW' and n['U54','6']=='PC_STEP'
    assert n['U16','8']=='PC_LOAD_N' and n['U16','9']=='JUMP_OK'
    assert n['U44','2']=='OP1' and n['U44','14']=='OP0'
    assert {k for k,v in n.items() if v=='PC_CLK'}=={('U9','5'),('J2','6')}|{(r,'2') for r in ('U10','U11','U12','U13')}
    edits={('U54','4'):('PH4','PH3'),('U9','5'):('PC_CLK','PC_EN'),
           ('U9','6'):('unconnected-(U9-~{Q1}-Pad6)','PC_EN_N'),
           ('U58','8'):('GND','CLK_SOURCE'),('U58','12'):('unconnected-(U58-1Y4-Pad12)','PC_CLK'),
           ('U44','9'):('unconnected-(U44-YB-Pad9)','GATED_JUMP_GROUP'),
           ('U44','15'):('+5V','PC_EN_N'),('U16','10'):('JUMP_GROUP','GATED_JUMP_GROUP')}
    edits.update({('U44',str(k)):('GND','JUMP_GROUP') for k in range(10,14)})
    for r in ('U10','U11','U12','U13'):
        assert n[r,'9']=='PC_LOAD_N'
        edits[r,'7']=('+5V','PC_EN')
    for k,(old,new) in edits.items(): assert n[k]==old and old!=new
    assert len(edits)==16
    print('16 proposed pin changes; U44 YB gates jump group, U58 spare output clocks PC; no hardware generated')
    return edits


def step(pc,op,acc7,imm,high,enable,load_gate=True,count_gate=True,wrong_jump=False):
    # 161 synchronous parallel load overrides ENP. JUMP_OK=NAND(OP2,~ACC7).
    group=(op&0x18)==0x18
    jump=group and (not (op&4) or bool(acc7))
    if wrong_jump: jump=not jump
    if jump and (enable or not load_gate): return (high<<8)|imm
    if enable or not count_gate: return (pc+1)&0xffff
    return pc


def reference(pc,op,acc7,allow):
    return step(pc,op,acc7,0x5a,0xa5,True) if allow else pc


def trial(pc,op,acc7,allow3,allow4,mutant=None):
    # Stable control assumed for equivalence. Direct clock samples OLD Q.
    q=False
    for ph in range(5):
        pc=step(pc,op,acc7,0x5a,0xa5,q,mutant!='ungated-load',mutant!='ungated-count',mutant=='wrong-jump')
        q=(ph==(4 if mutant=='late-enable' else 3)) and (allow3 if ph==3 else allow4)
    return pc


def test():
    pcs=(0,0xf,0xff,0xfff,0xffff,0x1234)
    cases=list(product(pcs,range(256),range(2),range(2)))
    for pc,op,acc,allow in cases:
        assert reference(pc,op,acc,allow)==trial(pc,op,acc,allow,allow)
    assert len(cases)==6144
    for mutant in ('ungated-load','ungated-count','late-enable','wrong-jump'):
        assert any(reference(pc,op,acc,allow)!=trial(pc,op,acc,allow,allow,mutant) for pc,op,acc,allow in cases),mutant
    # A late change of EXEC_ALLOW differs from the baseline. Not a claim
    # that this is reachable without further analysis of U8/POR/reset.
    assert trial(0,0,0,1,0)!=reference(0,0,0,0)
    assert trial(0,0,0,0,1)!=reference(0,0,0,1)
    print('6144 stable-control cases; four functional mutants rejected; two late-allow counterexamples')


def timing():
    for cpu,skew in product((4,5,6.25),(3,10,21)):
        t=1000/(5*cpu)
        original=4*t-28-39-55-29-34-20-skew-5
        direct=original+28
        # Wide HCT161 ENP setup16, LOAD setup15, room25 HCT74 CQ28.
        # Remaining budget BEFORE U44 enable arc + U16 NAND; do not
        # substitute the mux data arc for its enable arc.
        enp=t-28-16-skew-5
        load=t-28-15-skew-5
        print(f'{cpu:g} MHz skew {skew}: OP5 {original:+.2f} -> {direct:+.2f} ns; ENP {enp:+.2f} ns; remaining LOAD gate budget {load:+.2f} ns')
    assert 200-39-55-29-34-20-3-5==15
    assert 50-28-15-3-5==-1
    print('BLOCKED: load gate budget negative even before two gates; late allow/reset, PC counter fmax/hold, and extra clock branch remain open')


if __name__=='__main__':
    plan(read(Path(argv[1])));test();timing();print(MARKER)
