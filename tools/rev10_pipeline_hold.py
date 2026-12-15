"""Bidirectional PC/IR hold aperture and write-tag ordering screen.
Uses exported 60-IC netlist, not an exported pipeline or measured delays.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS PC IR bidirectional hold and write tag screen four negatives; pipeline electrical qualification BLOCKED'


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): c.findtext('value') for c in root.findall('./components/comp')}
    pins = {(a.get('ref'), int(a.get('pin'))): n.get('name') for n in root.findall('./nets/net') for a in n.findall('node')}
    return parts, pins


def inspect(parts, pins):
    assert sum(r.startswith('U') for r in parts) == 60
    for r in ('U10', 'U11', 'U12', 'U13'):
        assert pins[r, 2] == 'PC_CLK' and pins[r, 9] == 'PC_LOAD_N'
    for r, start in (('U10', 0), ('U11', 4)):
        assert all(pins[r, 3+i] == f'IMM{start+i}' for i in range(4))
        assert parts[r] == 'CD74HCT161E'
    expected = {('U9', 5): 'PC_CLK', ('U9', 3): 'CLK_SRAM',
                ('U16', 8): 'PC_LOAD_N', ('U45', 3): 'CLK_SRAM',
                ('U45', 2): 'WRITE_REQ', ('U45', 5): 'WRITE_SAMPLED',
                ('U44', 1): 'OP3', ('U44', 2): 'OP1', ('U44', 14): 'OP0',
                ('U44', 3): 'DST5_PRE', ('U44', 4): 'GND',
                ('U44', 5): 'DST5_PRE', ('U44', 6): 'DST5_PRE',
                ('U44', 7): 'WRITE_REQ', ('U48', 1): 'OP4',
                ('U48', 2): 'OP2', ('U48', 3): 'DST5_PRE',
                ('U45', 11): 'FRAME_CLK', ('U45', 12): 'TAG_PENDING',
                ('U54', 9): 'WRITE_SAMPLED', ('U54', 10): 'ATX_ADMIT',
                ('U42', 11): 'V_CLK', ('U201', 4): 'PH4',
                ('U201', 16): 'V_CLK', ('U3', 12): 'PH4',
                ('U3', 9): 'FRAME_CLK', ('U47', 11): 'GND'}
    assert all(pins[k] == v for k, v in expected.items())
    assert parts['U14'] == parts['U15'] == 'SST39SF020A-55-4I-NHE'
    assert all(pins['U15', p] == f'IMM{i}' for i, p in enumerate((13,14,15,17,18,19,20,21)))
    print('PC feedback, store data clock and write tag endpoints checked')


def aperture(pc_to_ir, ir_to_pc, uncertainty=0):
    # d = IR clock arrival minus PC clock arrival. HC574 D hold 5ns;
    # HCT161 parallel D hold 5ns (TI SCHS154D p7). SST39SF020A tOH=0.
    # Both minima include all applicable path delays; no credit by default.
    # One ns reserve per direction; uncertainty is +/- around nominal d.
    return 6-ir_to_pc+uncertainty, pc_to_ir-6-uncertainty


def timing():
    assert aperture(0,0) == (6,-6)
    assert aperture(12,12,3) == (-3,3)
    assert aperture(10,10,5) == (1,-1)
    feasible=0
    for a,b,u in product((0,5,10,15,20),(0,5,10,15,20),(0,3,10,21)):
        lo,hi=aperture(a,b,u);feasible+=lo<=hi
        print('hypothetical min PC->IR',a,'IR->PC',b,'uncertainty',u,'nominal skew interval',lo,hi)
    print('100 hypothetical min-delay/skew combinations;',feasible,'nonempty intervals; no guaranteed minimum inferred')
    # If both clocks share one nominal edge, required minimum delay
    # in each direction is hold+reserve+uncertainty.
    for u in (3,10,21):
        print('equal nominal clock; minimum path delay each direction',6+u,'ns at uncertainty',u)
    # Setup check for prior fetched byte; does not resolve hold.
    for name,pcq,su in (('room25',39,20),('wide',49,25)):
        print(name,'fetch setup margin at 4MHz, d=0, skew3',250-pcq-55-su-8)
    print('OPEN PC_LOAD_N and validity FF hold, capture clocks, power/reset, PVT and measured minima')


def write(op):
    return (op>>2)&7 == 5 and op&3 != 2


def decoded_write(op):
    # Actual U48 AND, U44 HCT153 enable and four input rails.
    pre=bool(op&16 and op&4)
    return not bool(op&8) and (pre,pre,False,pre)[op&3]


def tag_screen():
    # U45A samples WRITE_REQ on CLK_SRAM; U45B consumes WRITE_SAMPLED
    # at FRAME_CLK. Its old and newly sampled values must both refer to
    # retiring instruction; next opcode must not arrive before U45A sample.
    pairs=0;hazards=0
    for old,new,admit in product(range(256),range(256),range(2)):
        expected=bool(write(old) and admit)
        for sample in (write(old),decoded_write(old)):
            assert bool(sample and admit)==expected
            pairs+=1
        hazards+=bool(decoded_write(new) and admit)!=expected
    assert pairs==262144 and hazards==11136
    print(pairs,'ideal old-tag comparisons; early new-tag substitution disagrees in',hazards,'opcode/admit cases')
    assert all(write(o)==decoded_write(o) for o in range(256))
    # Store data captured at PH4 entry; new IR starts at PC_CLK later.
    # To preserve prior data, actual capture+hold must precede first
    # possible BUS change, independent of whether a STORE is admitted.
    print('U42 V_CLK and U45A CLK_SRAM must be checked against earliest new IR data; no measured edge order')


def rom_screen(directory):
    for prefix in ('digital-cpu-sram/diagnostic_rom_', 'hc-4mhz-firmware/4mhz-diag-'):
        op,imm=((directory/(prefix+s+'.bin')).read_bytes()[:65536] for s in ('op','imm'))
        assert len(op)==len(imm)==65536
        # Adjacent ROM addresses only, not an execution trace. During
        # a taken branch the already-fetched fall-through byte is present.
        branches=[i for i in range(65535) if (op[i]>>2)&7>=6]
        changed=sum(imm[i]!=imm[i+1] for i in branches)
        print(prefix,'branch encodings',len(branches),'different adjacent immediate bytes',changed)
        assert len(branches)>0


def phase_screen():
    # PC at t=0; IR samples the NEW PC word at d; execution capture
    # at 200ns (prior OP7 proxy), next PC edge at 250ns. This is a
    # different, non-speculative schedule; old IR is retained at PC edge.
    from itertools import product
    profiles = {'typical-mixed': (39,28,15,14,20),
                'room25': (39,36,29,34,20),
                'wide': (49,45,36,43,25)}
    feasible = 0
    for name,(pcq,ircq,m157,m153,su) in profiles.items():
        for skew,d in product((3,10,21),(50,100,150,200)):
            guard=skew+5
            fetch=pcq+55+su+guard
            execute=ircq+m157+55+m153+su+guard
            hold=min(d,250-d)-6-skew
            a,b=d-fetch,200-d-execute
            feasible+=min(a,b,hold)>=0
            print('PC-first',name,'skew',skew,'IR offset',d,'fetch/execute/hold proxies',a,b,hold)
    assert feasible==0
    # Even giving execution all of the remainder to the next PC edge
    # cannot close the room25 proxy: 122+182=304 > 250ns.
    assert 39+55+20+8==122 and 36+29+55+34+20+8==182
    assert 122+182>250
    # Logical event model: old IR drives jump, then fetch at updated PC.
    # Synthetic ROM, not a timing simulation or a qualified pin plan.
    def word(addr):return addr, (addr*17+5)&255, (addr*31+7)&255
    def next_pc(pc,op,imm,acc,marh):
        jump=((op>>2)&7)>=6 and (not op&4 or bool(acc&128))
        return ((marh<<8)|imm) if jump else ((pc+1)&65535)
    wrong_target=wrong_fetch=0
    for op,acc,imm,pc in product(range(256),(0,128),range(256),(0x1234,0xffff)):
        marh=0xa5
        jump=(op&0x18)==0x18 and (not op&4 or bool(acc&128))
        expected=(0xa500|imm) if jump else (pc+1)&65535
        target=next_pc(pc,op,imm,acc,marh)
        assert target==expected
        fetched=word(target)
        assert fetched[0]==expected
        wrong_target+=next_pc(pc,op,(imm+1)&255,acc,marh)!=expected
        wrong_fetch+=word(pc)!=fetched
    assert wrong_target>0 and wrong_fetch>0
    print('262144 synthetic branch/address cases; early immediate replacement and stale fetch rejected',wrong_target,wrong_fetch)
    print('36 phase/profile cases; no fixed PC-first phase closes this OP7 proxy at 4MHz; no hardware promotion')


def main(path, directory):
    p,n=read(path);inspect(p,n)
    for k,v in ((('U10',3),'FETCH_IMM0'),(('U45',2),'OP5'),(('U42',11),'PC_CLK'),(('U45',11),'PC_CLK')):
        try:inspect(p,n|{k:v})
        except AssertionError:pass
        else:raise AssertionError(('mutation accepted',k))
    timing();tag_screen();rom_screen(directory);phase_screen()
    print(MARKER)


if __name__=='__main__':main(*(Path(s) for s in argv[1:]))
