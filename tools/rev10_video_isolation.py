"""Wide switch pin plan and dual-port collision screen, not a wired candidate."""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS wide video address isolation and dual port collision screen; electrical qualification BLOCKED'
# TI SCDS010K pp1-3: A, B1, B2 per channel, TEST low selects one path.
CHANNELS = ((1,56,55),(54,2,3),(4,53,52),(51,5,6),(7,50,49),(48,8,9),(10,47,46),(45,11,12),(15,42,41),(40,16,17),(18,39,38),(37,19,20),(21,36,35),(34,22,23),(24,33,32),(31,25,26))


def plan(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    pins={(a.get('ref'),int(a.get('pin'))):(n.get('name'),a.get('pinfunction')) for n in root.findall('./nets/net') for a in n.findall('node')}
    assert sum(r.startswith('U') for r in parts)==60 and 'U21' not in parts
    assert parts['U40']=='AS7C256C-15PCN'
    assert pins['U33',1][0]==pins['U34',1][0]=='GND'
    new=pins.copy(); switch={13:'GND',44:'GND',14:'+5V',43:'+5V',27:'GND',28:'GND',29:'VIDEO_SEL',30:'VIDEO_SEL'}
    for i,(a,b,c) in enumerate(CHANNELS):
        if i==15:
            switch.update({a:'NC',b:'GND',c:'GND'});continue
        cpu=f'MAR_L{i}' if i<8 else f'MAR_H{i-8}'
        raster=f'/Raster VGA/H{i}' if i<7 else f'/Raster VGA/V{i-5}' if i<14 else '+5V'
        assert cpu in (n for n,f in pins.values()) and raster in (n for n,f in pins.values())
        k,=[k for k,(n,f) in pins.items() if k[0]=='U40' and f==f'A{i}']
        assert pins[k][0]==cpu
        new[k]=(f'RAM_A{i}',pins[k][1]);switch.update({a:f'RAM_A{i}',b:cpu,c:raster})
    assert set(switch)==set(range(1,57))
    assert len([k for k in pins if pins[k]!=new[k]])==15
    for i in range(8):
        assert new['U34',19-i][0]==new['U12' if i<4 else 'U13',3+i%4][0]==f'MAR_H{i}'
    assert new['U16',12][0]==new['U105',5][0]=='MAR_H7'
    for i in range(8):
        assert new['U32',19-i][0]==f'OUT{i}'
    branch=tuple(new['U12' if i<4 else 'U13',3+i%4][0] for i in range(8))
    return switch,branch


def verify(switch,branch,rom):
    assert switch[27]==switch[28]=='GND' and switch[29]==switch[30]=='VIDEO_SEL'
    assert len(rom)==262144
    def select(mar,h,v,video):
        values={'GND':0,'+5V':1}
        values.update({f'MAR_L{i}':(mar>>i)&1 for i in range(8)})
        values.update({f'MAR_H{i}':(mar>>(i+8))&1 for i in range(8)})
        values.update({f'/Raster VGA/H{i}':(h>>i)&1 for i in range(7)})
        values.update({f'/Raster VGA/V{i}':(v>>i)&1 for i in range(2,9)})
        return sum(values[switch[ch[2 if video else 1]]]<<i for i,ch in enumerate(CHANNELS[:15]))
    for mar in range(65536):
        assert select(mar,99,479,False)==mar&32767
    n=0
    for v,h in product(range(525),range(127)):
        if rom[h|(v<<8)]&128:
            assert select(0xffff,h,v,True)==0x4000+(v//4)*128+h
            n+=1
    assert n==48000
    # Explicit branch isolation: PC gets original high byte, not switch output.
    for high,imm in product(range(256),repeat=2):
        values={f'MAR_H{i}':(high>>i)&1 for i in range(8)}
        values.update({f'RAM_A{i}':(0x7b>>(i-8))&1 for i in range(8,15)})
        got=sum(values[n]<<i for i,n in enumerate(branch))
        assert (got<<8)|imm==high*256+imm
    print('65536 CPU addresses, 48000 visible video addresses; 65536 branch encodings; 15 SRAM-only pin moves')


def timing():
    # 5.3ns SEL-to-A at 50pF, not total data path delay. Counter CQ39/49
    # inherited room25/wide proxies; 15 SRAM, 15/20 latch setup proxies.
    # Include explicit H_CLK/settling extra and two hypothetical guards.
    results=[]
    for width,cq,su,extra,guard in product((50,100),(39,49),(15,20),(0,15,30),(10,20)):
        slack=width-cq-5.3-15-su-extra-2*guard
        results.append((width,slack))
    assert all(s<0 for w,s in results if w==50)
    print('48 timing sensitivity cases; nonnegative',sum(s>=0 for w,s in results),'best 100ns margin',round(max(s for w,s in results if w==100),1))
    print('No 0.25ns RC claim as real delay; VIH SRAM 2.4V, slew, load, mux control, hold and write turnarounds OPEN')


def dual_port():
    # Architecture contract only: writer wins, video holds/retries on same
    # address collision. Actual BUSY arbitration/retry not implemented.
    cases=collisions=0
    for addr in range(32768):
        for vaddr in (addr,addr^1):
            for write in (False,True):
                conflict=write and addr==vaddr
                # Distinct old/new bytes, previous pixel retained on conflict.
                old,new,previous=0x12,0x34,0x56
                memory_after=new if write else old
                visible=previous if conflict else memory_after if addr==vaddr else old
                assert visible==(previous if conflict else old)
                assert memory_after==(new if write else old)
                cases+=1;collisions+=conflict
    assert (cases,collisions)==(131072,32768)
    print(cases,'dual-port policy cases;',collisions,'same-address writes require explicit arbitration')


def main(netlist,rom):
    switch,branch=plan(netlist);data=rom.read_bytes();verify(switch,branch,data)
    for pin,bad in ((27,'+5V'),(29,'GND'),(56,'MAR_L1'),(55,'/Raster VGA/H1')):
        try:verify(switch|{pin:bad},branch,data)
        except AssertionError:pass
        else:raise AssertionError(('mutation accepted',pin))
    try:verify(switch,('RAM_A8',)+branch[1:],data)
    except AssertionError:pass
    else:raise AssertionError('branch substitution accepted')
    timing();dual_port()
    print('five negative controls rejected; 62 package subtotal includes pixel latch but not OUT selection/control')
    print(MARKER)


if __name__=='__main__':main(*(Path(s) for s in argv[1:]))
