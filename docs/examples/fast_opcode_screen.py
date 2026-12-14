"""Local experiment: faster OTP opcode ROM and HC574 timing sensitivity.
Inputs: #352 netlist and firmware archive. No hardware or production ROM changes.
Microchip DS20006752A pp3,7-9; Toshiba TC74HC574AP/AF 2014-03-01 pp2,5-6;
TI SCLS148H p5. The -45 OTP test edges <5 ns, 1.5 V reference; actual timing
and threshold crossing need checking. Toshiba timing only for exact qualified part.
"""
import argparse
import hashlib
from itertools import product
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

# Independent datasheet physical pin tables, ordered A0..15 and D0..7.
FLASH_A=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3)
OTP_A=(10,9,8,7,6,5,4,3,25,24,21,23,2,26,27,1)
FLASH_D=(13,14,15,17,18,19,20,21)
OTP_D=(11,12,13,15,16,17,18,19)
DESTS=('U30','U31','U32','U33','U34','U42')

def read(path):
    x=ET.parse(path).getroot()
    p={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in x.findall('./components/comp')}
    n={}
    for net in x.findall('./nets/net'):
        for a in net.findall('node'):
            k=(a.get('ref'),int(a.get('pin')));assert k not in n
            n[k]=(net.get('name'),a.get('pinfunction'),a.get('pintype'))
    return p,n

def map_otp(p,n):
    assert p['U14'][0]=='SST39SF020A-70-4C-PHE'
    assert sum(r.startswith('U') for r in p)==63
    assert all('74ACT' not in v for r,(v,f) in p.items() if r.startswith('U'))
    for i,old in enumerate(FLASH_A):assert n['U14',old][0]==f'PC{i}'
    for i,old in enumerate(FLASH_D):
        sig=f'OP{i}';assert n['U14',old][0]==sig
        receivers=[r for (r,pin),(net,name,kind) in n.items() if net==sig and r.startswith('U') and r!='U14']
        assert receivers and all('74HCT' in p[r][0] for r in receivers)
        print(sig,'HCT loads',len(receivers),'maximum summed input pF',10*len(receivers))
    for i in (2,30,16,22,24):assert n['U14',i][0]=='GND'
    for i in (31,32):assert n['U14',i][0]=='+5V'
    assert n['U14',1][2]=='no_connect'
    m={new:n['U14',old][0] for old,new in zip(FLASH_A+FLASH_D,OTP_A+OTP_D)}
    m.update({14:'GND',20:'GND',22:'GND',28:'+5V'})
    assert set(m)==set(range(1,29))
    return m

def verify_pinmap(m):
    # Read via the separately documented physical pins. No tied upper bits.
    assert set(m)==set(range(1,29))
    assert [m[x] for x in (1,2,3,4,5,6,7,8,9,10)]==['PC15','PC12','PC7','PC6','PC5','PC4','PC3','PC2','PC1','PC0']
    assert [m[x] for x in (11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28)]==['OP0','OP1','OP2','GND','OP3','OP4','OP5','OP6','OP7','GND','PC10','GND','PC11','PC9','PC8','PC13','PC14','+5V']

def check_image(data,image,m):
    assert len(data)>=65536 and len(image)==65536
    verify_pinmap(m)
    for pc in range(65536):
        addr=sum(((pc>>int(m[pin][2:]))&1)<<i for i,pin in enumerate(OTP_A))
        assert addr==pc and image[addr]==data[pc]

def reject(fn):
    try:fn()
    except AssertionError:return
    raise AssertionError('negative accepted')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('netlist',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args()
    p,n=read(a.netlist);m=map_otp(p,n);verify_pinmap(m)
    for r in DESTS:
        assert p[r][0]=='SN74HC574N'
        assert all(n[r,i][0]==f'BUS{i-2}' for i in range(2,10))
    with ZipFile(a.artifact) as z:
        data=z.read('hc-4mhz-firmware/4mhz-diag-op.bin')
    img=data[:65536];check_image(data,img,m)
    print('65536 reachable opcode bytes unchanged; SHA256',hashlib.sha256(img).hexdigest())
    reject(lambda:verify_pinmap(m|{1:'PC14'}))
    reject(lambda:verify_pinmap(m|{22:'+5V'}))
    reject(lambda:verify_pinmap(m|{17:'OP4'}))
    reject(lambda:check_image(data,img[:32768],m))
    reject(lambda:check_image(data,bytes([img[0]^1])+img[1:],m))
    bad=n|{('U14',30):('PC15',*n['U14',30][1:])}
    reject(lambda:map_otp(p,bad))
    print('Six negative controls rejected')
    # Prior OP5 budget: no change to actual clocks. Extra edge penalty is
    # sensitivity only, not an assumed datasheet conversion.
    def margin(rom,setup,skew,extra):return 200-28-39-rom-29-34-setup-skew-5-extra
    for rom,setup,skew,extra in product((70,45),(20,15),(3,10,21),(0,3,5,10)):
        print('OP5',rom,setup,skew,extra,margin(rom,setup,skew,extra))
    assert margin(70,20,3,0)==-28
    assert margin(45,20,3,0)==-3
    assert margin(45,15,3,0)==2
    assert margin(45,15,10,0)==-5
    assert margin(45,15,3,3)==-1
    # DS20006752A Fig 4-3: -45 tested at 30pF (not 100pF).
    counts=[]
    for i in range(8):
        count=sum(r.startswith('U') and r!='U14' and v[0]==f'OP{i}' for (r,pin),v in n.items())
        corners=[count*cin+wire for cin,wire in product((3,5,10),(2,5,10,20))]
        counts.append(sum(c<=30 for c in corners))
        print(f'OP{i} load <=30pF',counts[-1],'/12; max proxy',max(corners),'pF')
    assert counts==[5,5,7,7,7,11,11,12],counts
    print('96 load cases; OP0/1 cannot claim 45ns across these proxies')
    print('48 timing cases; 0ns hold requirement still needs positive actual path margin')
    print('OPEN OTP cannot be erased, programmer/readback, actual <5ns input slew and output threshold, bus load, hold, SRAM, raster and supply. No signoff.')
if __name__=='__main__':main()
