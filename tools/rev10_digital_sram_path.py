"""Netlist guard for the compact Digital U40/U42/U51 functional path."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
from rev10_digital_sram_model import render, addresses, vectors

ADDR=(10,9,8,7,6,5,4,3,25,24,21,23,2,26,1)
DATA=(11,12,13,15,16,17,18,19)


def expected():
    return {
        'U40':{14:'GND',28:'+5V',20:'RAM_CE_N',22:'RAM_OE_N',27:'RAM_WE_N',**dict(zip(ADDR,[f'MAR_L{i}' for i in range(8)]+[f'MAR_H{i}' for i in range(7)])),**dict(zip(DATA,[f'DQ{i}' for i in range(8)]))},
        'U42':{1:'STORE_OE_N',10:'GND',11:'V_CLK',20:'+5V',**{2+i:f'BUS{i}' for i in range(8)},**{19-i:f'DQ{i}' for i in range(8)}},
        'U51':{1:'+5V',10:'GND',19:'U51_OE_N',20:'+5V',**{2+i:f'DQ{i}' for i in range(8)},**{18-i:f'MEM_DATA{i}' for i in range(8)}},
        'Q51':{1:'GND',2:'U51_OE_BASE',3:'U51_OE_N'},
        'R51':{1:'POR_N',2:'U51_OE_BASE'},'R52':{1:'U51_OE_BASE',2:'GND'},'R53':{1:'+5V',2:'U51_OE_N'},
    }


def audit(root):
    comps={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    if sum(r.startswith('U') for r in comps)!=63 or 'U306' in comps: raise ValueError('candidate count')
    if any(comps.get(f'R{301+i}')!=('1300R' if i%2==0 else '680R') for i in range(6)): raise ValueError('DAC candidate')
    for ref,model in {'U40':'AS7C256C-15PCN','U51':'SN74ABTH245N','Q51':'2N3904','R51':'1k','R52':'2.2k','R53':'680R'}.items():
        if comps.get(ref)!=model: raise ValueError(f'{ref} model')
    if 'ACT574' not in comps.get('U42',''): raise ValueError('U42 model')
    pins={}; names={}; endpoints={}
    for net in root.findall('./nets/net'):
        full=net.get('name'); n=full.rsplit('/',1)[-1]
        for node in net.findall('node'):
            ref=node.get('ref'); pin=node.get('pin')
            if not pin.isdigit(): continue
            key=(ref,int(pin))
            if key in pins: raise ValueError(f'duplicate pin {key}')
            pins[key]=full; endpoints.setdefault(full,set()).add(key)
    def check(ref,pin,name):
        full=pins.get((ref,pin),'')
        if full.rsplit('/',1)[-1]!=name or names.setdefault(name,full)!=full: raise ValueError(f'pin/net {ref}.{pin} {name}')
    for r,p in expected().items():
        if {k[1] for k in pins if k[0]==r}!=set(p): raise ValueError(f'pin set {r}')
        for k,n in p.items(): check(r,k,n)
    for r,p,n in [('U55',8,'RAM_CE_N'),('U55',9,'POR_N'),('U46',8,'RAM_OE_N'),('U47',6,'RAM_WE_N'),('U46',6,'STORE_OE_N'),('U201',16,'V_CLK')]: check(r,p,n)
    for i,p in enumerate(ADDR): check('U33' if i<8 else 'U34',19-i%8,f'MAR_L{i}' if i<8 else f'MAR_H{i-8}')
    for i,p in enumerate(DATA):
        if endpoints[names[f'DQ{i}']]!={('U40',p),('U42',19-i),('U51',2+i)}: raise ValueError(f'DQ{i} ownership')
        # ACT153 source mux channel 2 accepts MEM_DATA on C2.
        check(f'U{24+i//2}',(4,12)[i%2],f'MEM_DATA{i}')
    for n,ends in [('U51_OE_N',{('U51',19),('Q51',3),('R53',2)}),('U51_OE_BASE',{('Q51',2),('R51',2),('R52',1)})]:
        if endpoints[names[n]]!=ends: raise ValueError(f'{n} ownership')
    print('PASS SRAM U40/U42/U51 exact pin maps, DQ ownership, control endpoints and ABTH POR OE topology')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--netlist',type=Path); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    if a.netlist: audit(ET.parse(a.netlist).getroot())
    a.output.mkdir(parents=True,exist_ok=True)
    for n,m in [('sram',None),('sram-ce','ce'),('sram-clock','clock'),('sram-overlap','overlap'),('sram-rx','rx')]:
        ET.ElementTree(render(m)).write(a.output/f'{n}.dig',encoding='utf-8',xml_declaration=True)
    ET.ElementTree(render(full=True)).write(a.output/'sram-full.dig',encoding='utf-8',xml_declaration=True)
    print(len(addresses()),'sampled addresses',len(vectors()),'rows; 32768 addresses',len(vectors(True)),'full rows')

if __name__=='__main__': main()
