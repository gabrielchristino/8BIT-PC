"""Separate five-Flash55 socket trial, with exact topology and conditional timing.
No change to ROM contents, phase or reference schematics; no electrical signoff.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET

MARKER = 'PASS five Flash55 sockets 160 pin contracts eight negatives; electrical qualification BLOCKED'
FLASH = ('U14', 'U15', 'U20', 'U21', 'U212')
OLD = ('SST39SF020A-70-4C-PHE', 'Package_DIP:DIP-32_W15.24mm')
NEW = ('SST39SF020A-55-4I-NHE', 'Package_LCC:PLCC-32_THT-Socket')
IMAGES = {
    'hc-4mhz-firmware/4mhz-diag-op.bin': (131072, 'c1bea14b6a9bd8256695f9c1b1766ab3a059265d5dc05ce20f248220cfd4ed4f'),
    'hc-4mhz-firmware/4mhz-diag-imm.bin': (131072, 'a02dfdcee5cc56dfc5d2d9b9d182bfd06ad4e2e87ca8d5c443b2d0633e958556'),
}


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): (c.findtext('value'), c.findtext('footprint')) for c in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            k = node.get('ref'), node.get('pin')
            assert k not in pins
            pins[k] = net.get('name'), node.get('pinfunction'), node.get('pintype')
    return parts, pins


def expected(base, reference):
    p,n = base; q,m = reference
    assert len(p) == 204 and len(n) == 1420
    assert sum(r.startswith('U') for r in p) == 63
    assert not any('74ACT' in v or '_SMD:' in f for v,f in p.values())
    assert p['U14'] == NEW and all(p[r] == OLD for r in FLASH[1:])
    for r in FLASH:
        assert q[r] == NEW
        a = {k:v for k,v in n.items() if k[0] == r}
        b = {k:v for k,v in m.items() if k[0] == r}
        assert len(a) == 32 and a == b
        assert n[r,'31'][0] == n[r,'32'][0] == '+5V'
        assert all(n[r,i][0] == 'GND' for i in ('16','22','24'))
    result = p | {r:NEW for r in FLASH}
    assert sum(r.startswith('U') and f.startswith('Package_DIP:') for r,(v,f) in result.items()) == 56
    return result,n


def audit(base, reference, candidate):
    assert candidate == expected(base, reference), 'unexpected part, footprint or pin delta'


def timing():
    # Reuse room25 OP5, prior wide ULA and raster proxy; independent path
    # bounds, not combined STA. The unchanged capture/launch phases are used.
    for skew in (3,10,21):
        for access in (70,55):
            op5 = 200-28-39-access-29-34-20-skew-5
            ula = 250-35-45-access-31-43-25-skew-5
            raster = 150-46-access-15-skew-5-1
            print('access',access,'skew',skew,'OP5 room25',op5,'ULA wide proxy',ula,'raster proxy',raster,'HC574 hold zero-min',-6)
    assert 200-28-39-55-29-34-20-3-5 == -13
    assert 250-35-45-55-31-43-25-21-5 == -10
    assert 150-46-55-15-21-5-1 == 7
    print('OPEN OP5, ULA at high skew, full hold, load/slew, SRAM, keyboard, physical readback, and PVT')


def images(root):
    for name,(size,digest) in IMAGES.items():
        data = (root/name).read_bytes()
        assert len(data) == size and sha256(data).hexdigest() == digest
        print(name,len(data),digest)
    data = (root/'raster63-hc-4mhz.bin').read_bytes()
    assert len(data) == 262144
    for y in range(1024):
        for x in range(256):
            expected_byte = sum(int(b)<<i for i,b in enumerate((x>=126,x%16==15,not(x>=126 and y>=524),y%16==15,y%256==255,103<=x<118,490<=y<492,x<100 and y<480)))
            assert data[x|(y<<8)] == expected_byte
    print('raster image 262144 bytes',sha256(data).hexdigest())


def selftest(base, reference):
    p,n = expected(base,reference)
    audit(base,reference,(p,n))
    bads = [(p|{r:OLD},n) for r in FLASH]
    bads += [(p,n|{('U20','31'):('GND',*n['U20','31'][1:])}), (p,n|{('U212','2'):n['U212','30']}), (p|{'U58':('SN74ACT244N',p['U58'][1])},n)]
    for bad in bads:
        try:
            audit(base,reference,bad)
        except AssertionError:
            pass
        else:
            raise AssertionError('negative accepted')
    timing()


def generate(base, reference, src, dest):
    expected(base,reference)
    assert not dest.exists()
    shutil.copytree(src,dest)
    seen = set()
    for path in dest.glob('*.kicad_sch'):
        lines = path.read_text(encoding='utf-8').splitlines(keepends=True)
        changed = False
        for i,line in enumerate(lines):
            if not line.startswith('(symbol (lib_id '):
                continue
            match = re.search(r'\(property "Reference" "(U\d+)"',line)
            if not match or match[1] not in FLASH[1:]:
                continue
            assert match[1] not in seen
            seen.add(match[1]); changed = True
            for key,old,new in zip(('Value','Footprint'),OLD,NEW):
                a,b = f'(property "{key}" "{old}"',f'(property "{key}" "{new}"'
                assert line.count(a) == 1
                line = line.replace(a,b)
            lines[i] = line
        if changed:
            path.write_text(''.join(lines),encoding='utf-8')
    assert seen == set(FLASH[1:])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('base',type=Path); ap.add_argument('reference',type=Path)
    ap.add_argument('--images',type=Path,required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--generate',nargs=2,type=Path); g.add_argument('--compare',type=Path)
    a = ap.parse_args(); base,reference = read(a.base),read(a.reference)
    selftest(base,reference); images(a.images)
    if a.generate:
        generate(base,reference,*a.generate)
    else:
        audit(base,reference,read(a.compare)); print(MARKER)
