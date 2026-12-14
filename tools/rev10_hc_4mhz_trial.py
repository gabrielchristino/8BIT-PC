"""Separate 20 MHz/4 MHz mixed-family experiment; NOT a released design.

Sources: actual U103 export, rev10_hct_keyboard_trial.counter_budget(),
verify_rev9_integrated.py, simulation/test_rev10_sixmux_timing.py,
rev10_digital_raster.rom_word(), TI SN74HC574 Rev H pp5-6,
Epson SG-8101CA programmable oscillator brief. X56 value is a requested
frequency configuration, not an approved orderable MPN. No CPU firmware
retiming, physical timing/receiver/assembly signoff or purchase approval.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS mixed 4MHz trial 12 IC replacements 63 ICs 262144 raster transitions; electrical qualification BLOCKED'
COUNTERS = ('U10','U11','U12','U13','U203','U204','U205','U206','U207')
REGS = ('U30','U31','U32')
OLD_X = 'SG-8101CA 31.250000MHz TCHPB'
NEW_X = 'SG-8101CA 20.000000MHz TCHPB (experimental)'


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            key = node.get('ref'),node.get('pin')
            assert key not in pins
            pins[key] = net.get('name'),node.get('pinfunction'),node.get('pintype')
    return parts,pins


def plan(base):
    p,n = base
    assert len(p)==212 and len(n)==1432 and sum(r.startswith('U') for r in p)==63
    assert p['U103'][0]=='CD74HCT273E' and p['X56'][0]==OLD_X
    changes = {'X56':(NEW_X,p['X56'][1])}
    for r in COUNTERS:
        assert p[r][0]=='CD74ACT161E' and p[r][1].startswith('Package_DIP:')
        changes[r]=('CD74HCT161E' if r in ('U10','U11') else 'CD74HC161E',p[r][1])
    for r in REGS:
        assert p[r][0]=='SN74ACT574N' and p[r][1].startswith('Package_DIP:')
        changes[r]=('SN74HC574N',p[r][1])
    # Direct TTL ROM inputs must not be given HC thresholds. Check actual
    # driver endpoints rather than relying on symbolic net names alone.
    ttl = {v[0] for k,v in n.items() if k[0] in ('U14','U15','U20','U21','U212','U40') and v[2] in ('output','tri_state','bidirectional')}
    direct = {r for (r,pin),v in n.items() if r in COUNTERS+REGS and v[2]=='input' and v[0] in ttl}
    assert direct=={'U10','U11'},direct
    for r in REGS:
        assert all(n[r,str(i+2)][0]==f'BUS{i}' for i in range(8))
    for r in ('U10','U11','U12','U13'):
        assert n[r,'2'][0]=='PC_CLK'
    for r in COUNTERS[4:]:
        assert n[r,'2'][0].split('/')[-1]==('H_CLK' if r in ('U203','U204') else 'V_CLK')
    return changes


def audit(base,candidate):
    p,n=base
    assert candidate==(p|plan(base),n),'unexpected value, footprint or pin delta'
    counts=Counter('ACT' if '74ACT' in v else 'HCT' if '74HCT' in v else 'HC' if '74HC' in v else 'other' for r,(v,f) in candidate[0].items() if r.startswith('U'))
    assert counts=={'ACT':38,'HC':10,'HCT':5,'other':10},counts
    print('Mixed candidate:',dict(counts))


def generate(base,src,dst):
    changes=plan(base);p,_=base
    assert not dst.exists()
    shutil.copytree(src,dst)
    seen=set()
    for path in dst.glob('*.kicad_sch'):
        lines=path.read_text(encoding='utf-8').splitlines(keepends=True)
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '): continue
            m=re.search(r'\(property "Reference" "([UX]\d+)"',line)
            if not m or m[1] not in changes: continue
            r=m[1];old=f'(property "Value" "{p[r][0]}"';new=f'(property "Value" "{changes[r][0]}"'
            assert r not in seen and line.count(old)==1
            lines[i]=line.replace(old,new);seen.add(r)
        path.write_text(''.join(lines),encoding='utf-8')
    assert seen==set(changes),seen


def image(ht,visible,hs_start,hs_end):
    # U213 bit2 is active-low V_LOAD_N in the actual raster67 contract.
    return bytes(sum(int(b)<<i for i,b in enumerate((x>=ht-1,x%16==15,not(x>=ht-1 and y>=524),y%16==15,y%256==255,hs_start<=x<hs_end,490<=y<492,x<visible and y<480))) for y in range(1024) for x in range(256))


def next_state(x,y,q):
    # Model simultaneous nibble carries and active-low synchronous LOAD.
    line=bool(q&1)
    xx=0 if line else ((x+1)&15)|((((x>>4)+bool(q&2))&15)<<4)
    yy=y
    if not q&4: yy=0
    elif line:
        yy=((y+1)&15)|((((y>>4)+bool(q&8))&15)<<4)|((((y>>8)+bool(q&16))&3)<<8)
    return xx,yy


def raster_audit(rom):
    assert len(rom)==1<<18
    for y in range(1024):
        for x in range(256):
            q=rom[x|(y<<8)]
            assert next_state(x,y,q)==((0,0 if y>=524 else y+1) if x>=126 else (x+1,y)),(x,y,q)
            assert bool(q&32)==(103<=x<118) and bool(q&64)==(490<=y<492)
            assert bool(q&128)==(x<100 and y<480)
    x=y=0;counts=Counter()
    for i in range(2*127*525):
        assert (x,y)==(i%127,(i//127)%525)
        q=rom[x|(y<<8)];counts['visible']+=bool(q&128);counts['hs']+=bool(q&32);counts['vs']+=bool(q&64)
        x,y=next_state(x,y,q)
    assert (x,y)==(0,0) and counts=={'visible':2*100*480,'hs':2*15*525,'vs':2*2*127}


def timing(t,skew=21,route=5):
    # Existing per-path conditional assumptions; not full timing. PC ROM
    # keeps original conservative 70 ns allocation; BUS uses actual 55 ns
    # Flash and worst two-mux select/data arc 10.5+11 ns from sixmux table.
    return {
        'PC HCT161 ROM':4*t-13-49-70-11-2.5-1-skew-route,
        'PC HCT161 carry':5*t-53-2*40-16-3-skew-route,
        'VGA HC161 address':3*t-46-55-2-1-skew-route,
        'VGA HC161 feedback':2*t-12.3-9.5-15-1-skew-route,
        'HC574 BUS setup':4*t-13-49-55-21.5-25-skew-route,
        'HC574 ALU feedback':5*t-9-45-55-19.5-25-skew-route,
    }


def selftest(base,oldrom):
    assert oldrom==image(199,159,163,187),'baseline raster ROM differs'
    p,n=base;c=p|plan(base);audit(base,(c,n))
    for bad in ((c|{'U10':('CD74HC161E',c['U10'][1])},n),(c|{'U42':('SN74HC574N',c['U42'][1])},n),(c|{'X56':p['X56']},n),(c,n|{('U32','2'):('WRONG',*n['U32','2'][1:])})):
        try: audit(base,bad)
        except AssertionError: pass
        else: raise AssertionError('netlist negative accepted')
    rom=image(127,100,103,118);raster_audit(rom)
    for a,mask in ((103,32),(126,1),(126|(524<<8),4),(15,2)):
        bad=bytearray(rom);bad[a]^=mask
        try: raster_audit(bad)
        except AssertionError: pass
        else: raise AssertionError('raster negative accepted')
    assert timing(32)['PC HCT161 ROM']==-44.5
    assert timing(32)['HC574 BUS setup']<0 and min(timing(50).values())>0
    assert timing(50,skew=40)['HC574 BUS setup']<0
    print('32 ns:',timing(32));print('50 ns:',timing(50))
    print('4 MHz / 127 / 525:',4e6/127,4e6/(127*525),'Hz; visible 100 x 480 scan positions')
    print('Eight negative mutations rejected; timing screen only: min delays, pulse widths, mixed DC, loads, SRAM windows, firmware and physical VGA open.')
    return rom


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('base',type=Path);ap.add_argument('--base-rom',type=Path,required=True);ap.add_argument('--rom',type=Path,required=True)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--generate',nargs=2,type=Path);g.add_argument('--compare',type=Path)
    args=ap.parse_args();base=read(args.base);rom=selftest(base,args.base_rom.read_bytes())
    if args.generate:
        generate(base,*args.generate);args.rom.write_bytes(rom)
    else:
        audit(base,read(args.compare));assert args.rom.read_bytes()==rom
        print('Raster SHA256',sha256(rom).hexdigest());print(MARKER)


if __name__=='__main__': main()
