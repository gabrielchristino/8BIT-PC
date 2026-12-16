#!/usr/bin/env python3
"""Differential U40 screen, #377 only. Documented SRAM envelopes; no electrical signoff.

Use physical netlist to check current logical ownership. Phase/delay sensitivities
are not guaranteed HCT/HC delay or actual measurements. Different vendor AC
fixtures must not be treated as interchangeable physical load guarantees.
"""
import argparse
import hashlib
import itertools
import xml.etree.ElementTree as ET
from pathlib import Path

EXPECTED = "198f53bc1d46a9a7c58263b2a8da7a02bb9d49f66d5a959096756885a9b77f1d"
ADDR = (10,9,8,7,6,5,4,3,25,24,21,23,2,26,1)
DATA = (11,12,13,15,16,17,18,19)
BASE = dict(aa=15, ce=15, oe=7, oe_hiz=7, ce_hiz=7, ce_lz=4, hold=3, we_lz=4, we_hiz=8, dw=8, wp=10)
ISSI = dict(aa=15, ce=15, oe=7, oe_hiz=7, ce_hiz=8, ce_lz=3, hold=2, we_lz=0, we_hiz=7, dw=9, wp=10)
# From the already documented manufacturer grades in REV10_BOM_64_PROCUREMENT_BR:
# Alliance AS7C256C-15PCN Rev1.0 June 2024; ISSI SR020-10 24 May 1999.
PINS = {
    "U55": {1:"POWER_GOOD_N",8:"RAM_CE_N",9:"POR_N",13:"POWER_GOOD_N"},
    "U231": {11:"ATX_POR_B_N",12:"POR_N",13:"+5V"},
    "U8": {9:"RUN_N",13:"ATX_POR_B_N"},
    "U45": {1:"RUN_N",8:"PENDING_N",9:"PENDING",11:"FRAME_CLK",13:"RUN_N"},
    "U46": {1:"RUN_N",2:"WRITE_WINDOW_D",3:"CLK_SRAM",6:"STORE_OE_N",8:"RAM_OE_N",11:"CLK_SRAM",12:"READ_WINDOW_D",13:"RUN_N"},
    "U47": {1:"RUN_N",2:"WE_WINDOW_D",3:"CLK_SRAM",6:"RAM_WE_N"},
    "U48": {4:"PENDING",5:"PH1",6:"WE_WINDOW_D"},
    "U49": {1:"PH0_N",2:"PH4_N",3:"PH0_N",4:"PH4_N",5:"PENDING_N",6:"READ_WINDOW_D",12:"WRITE_WINDOW_D",13:"PENDING"},
    "U40": {14:"GND",20:"RAM_CE_N",22:"RAM_OE_N",27:"RAM_WE_N",28:"+5V"},
    "U42": {1:"STORE_OE_N",11:"V_CLK",20:"+5V"},
    "U51": {1:"+5V",10:"GND",19:"U51_OE_N",20:"+5V"},
}
for i,pin in enumerate(ADDR):
    PINS["U40"][pin]=("MAR_L" if i<8 else "MAR_H")+str(i%8)
    PINS.setdefault("U33" if i<8 else "U34",{})[19-i%8]=PINS["U40"][pin]
for i,pin in enumerate(DATA):
    PINS["U40"][pin]=PINS["U42"][19-i]=PINS["U51"][i+2]=f"DQ{i}"

def audit(parts,nets):
    assert sum(x.startswith("U") for x in parts)==64
    assert parts["U40"]==("AS7C256C-15PCN","Package_DIP:DIP-28_W7.62mm")
    assert all(parts[x][0]=="SN74HCT74N" for x in ("U45","U46","U47","U55","U8"))
    assert parts["U48"][0]=="SN74HCT08N" and parts["U49"][0]=="SN74HC11N"
    assert all(parts[x][0]=="SN74HC574N" for x in ("U33","U34","U42"))
    assert parts["U51"][0]=="SN74ABTH245N"
    assert len(PINS["U40"])==28
    for ref, pp in PINS.items():
        for pn,n in pp.items(): assert nets[ref,pn]==n,(ref,pn,n)
    for i,p in enumerate(DATA):
        endpoints={k for k,v in nets.items() if v==f"DQ{i}"}
        assert endpoints=={("U40",p),("U42",19-i),("U51",2+i)},endpoints
    for pin,source,sp in ((20,"U55",8),(22,"U46",8),(27,"U47",6)):
        assert {k for k,v in nets.items() if v==nets["U40",pin]}=={("U40",pin),(source,sp)}
    # Verify one address bus order and pins, not only signal labels.
    assert [nets["U40",p] for p in ADDR]==[("MAR_L" if i<8 else "MAR_H")+str(i%8) for i in range(15)]

def active(sampled_phase,pending,run):
    # Exact settled AND3/AND2 connections, U46/U47 inverted Q outputs.
    win=sampled_phase!=0 and sampled_phase!=4
    return bool(run and win and not pending),bool(run and win and pending),bool(run and sampled_phase==1 and pending)

def logic():
    cases=0
    for phase,pending,run in itertools.product(range(5),(0,1),(0,1)):
        r,s,w=active(phase,pending,run)
        assert not(r and s) and (not w or (s and not r))
        assert run or not(r or s or w)
        assert (r,s,w)==(bool(run and phase in (1,2,3) and not pending),bool(run and phase in (1,2,3) and pending),bool(run and phase==1 and pending))
        cases+=1
    # Same FRAME boundary: both channels off over sample PH4 and PH0.
    for before,after in ((0,1),(1,0)):
        seq=[active(i,before,1) for i in (1,2,3,4)]+[active(i,after,1) for i in (0,1,2,3,4)]
        assert seq[3]==seq[4]==(False,False,False)
        assert not any(r and s for r,s,w in seq)
    return cases

def margins(d,lo,hi,settle,store_disable,tick=50,reserve=1):
    # Nominal phase separation from settled model: release sampled PH4,
    # next enable sampled PH1 => 2 ticks. WE asserted at sample PH1 and
    # released at PH2. Equal event ranges are hypothetical, not STA.
    return dict(
        read_to_store=2*tick+lo-hi-d["oe_hiz"]-reserve,
        store_to_read=2*tick+lo-hi-store_disable-reserve, # zero SRAM OE-LZ credit
        we_pulse=tick+lo-hi-d["wp"]-reserve,
        write_data=tick+lo-hi-settle-d["dw"]-reserve,
    )

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("xml",type=Path); a=ap.parse_args()
    assert hashlib.sha256(a.xml.read_bytes()).hexdigest()==EXPECTED,"not approved #377 XML"
    root=ET.parse(a.xml).getroot()
    parts={c.get("ref"):(c.findtext("value"),c.findtext("footprint")) for c in root.findall("components/comp")}
    nets={(n.get("ref"),int(n.get("pin"))):net.get("name") for net in root.findall("nets/net") for n in net.findall("node") if n.get("pin").isdigit()}
    audit(parts,nets)
    for key,wrong in ((("U40",27),"GND"),(("U40",23),"MAR_H1"),(("U51",2),"DQ1"),(("U46",8),"STORE_OE_N"),(("U49",5),"PENDING"),(("U55",8),"GND")):
        try: audit(parts,nets|{key:wrong})
        except AssertionError: pass
        else: raise AssertionError(("mutation accepted",key))
    print("64 U; all 28 U40 pins, address/DQ/control owners, six topology negatives PASS")
    print("Settled logical control:",logic(),"phase/pending/run combinations; both ownership transitions idle for two sample ticks")
    # Differential only: no new read-latency claim beyond identical data
    # sheet numbers; tOH matters after address change, CE-LZ/WE-LZ when
    # OE is active, OE-HZ for normal release. 1 ns reserves are illustrative.
    for k in BASE: print(k,BASE[k],ISSI[k],ISSI[k]-BASE[k])
    assert all(ISSI[k]==BASE[k] for k in ("aa","ce","oe","oe_hiz","wp"))
    assert ISSI["ce_hiz"]-BASE["ce_hiz"]==1 and ISSI["we_lz"]-BASE["we_lz"]==-4
    assert BASE["hold"]-ISSI["hold"]==1 and ISSI["dw"]-BASE["dw"]==1
    for lo,hi in ((3,14),(0,25),(0,45)):
        for settle,dis in ((10,10),(20,20),(35,35)):
            b=margins(BASE,lo,hi,settle,dis); c=margins(ISSI,lo,hi,settle,dis)
            assert b.keys()==c.keys()
            assert all(c[k]==b[k]-(k=="write_data") for k in b)
            print("proxy events/settle/disable",lo,hi,settle,dis,"base",b,"ISSI",c)
    # A 1 ns difference can actually change pass to fail; never treat
    # zero as a positive reserve or imply a known exact physical margin.
    b=margins(BASE,0,25,15,15);c=margins(ISSI,0,25,15,15)
    assert b["write_data"]==1 and c["write_data"]==0
    assert margins(ISSI,0,45,35,35)["write_data"]<0
    print("PASS boundary negative: 1 ns write-data margin becomes 0 with ISSI; stress remains negative")
    print("OPEN actual phase/clock skew, address/data launch, OE/LZ and DQ analog hold, CE/WE async shutdown, PDN, vendor fixtures/lots and national stock")
    print("SCREEN PASS; no physical signoff, circuit unchanged, ISSI conditional candidate only")

if __name__=="__main__": main()
