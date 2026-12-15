"""Screen SRAM ownership transition contracts, not an implemented arbiter."""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS video SRAM turnaround contract screen; electrical qualification BLOCKED'

def audit(path):
    root=ET.parse(path).getroot()
    n={(a.get('ref'),int(a.get('pin'))):net.get('name') for net in root.findall('./nets/net') for a in net.findall('node')}
    for k,v in {('U40',20):'RAM_CE_N',('U40',22):'RAM_OE_N',('U40',27):'RAM_WE_N',('U42',1):'STORE_OE_N',('U46',6):'STORE_OE_N',('U46',8):'RAM_OE_N',('U47',6):'RAM_WE_N',('U51',19):'U51_OE_N',('U51',1):'+5V',('U55',8):'RAM_CE_N'}.items(): assert n[k]==v
    for i,p in enumerate((11,12,13,15,16,17,18,19)):
        assert n['U40',p]==n['U42',19-i]==n['U51',2+i]==f'DQ{i}'
    assert n['U47',11]==n['U47',12]==n['U47',13]=='GND'

def safe(events):
    # Events are abstract times in ns, not gate propagation predictions.
    store_off, video_addr, video_on, pixel, video_off, cpu_addr, cpu_on, we_on, we_off, next_addr=events
    return (store_off<=video_addr<=video_on and video_on+15+15<=pixel
            and pixel<=video_off and video_off+7<=cpu_addr<=cpu_on
            and cpu_addr+12<=we_off and cpu_on<=we_on and we_on+10<=we_off<=next_addr)

def main(path):
    audit(path)
    good=(10,20,25,60,70,80,100,110,125,250)
    assert safe(good)
    for i,v in ((0,30),(2,45),(4,55),(5,74),(7,126),(8,255)):
        x=list(good);x[i]=v;assert not safe(x)
    total=passed=0
    for release,select,enable,capture,disable,restore in product((0,10,20,30),(10,20,30),(20,30,40),(50,60,70),(60,70,80),(80,90,100)):
        total+=1;passed+=safe((release,select,enable,capture,disable,restore,100,110,125,250))
    # No timing guarantee from simultaneous phase transitions: late release
    # and early enable/selection are explicitly admitted by this sensitivity.
    assert 0<passed<total
    print(total,'abstract transition schedules;',passed,'satisfy necessary ordering; six negative controls rejected')
    print('U51 direction DQ->MEM_DATA; preserve CPU isolation during video; U47B unused but not an arbiter')
    print('OPEN actual gate delays, address settling, OE/WE/CE, reset, pixel hold, U51 control; no hardware approval')
    print(MARKER)

if __name__=='__main__':main(Path(argv[1]))
