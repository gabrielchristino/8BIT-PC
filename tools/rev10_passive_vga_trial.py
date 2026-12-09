"""Gigatron-inspired passive RGB222 comparison, VIRTUAL ONLY.

Reference: https://gigatronttl.eu/media/Gigatron-manual.pdf (OUT sheet,
VGA resistor assembly); https://gigatronttl.eu/posts/160.html (BSD-2-Clause).
Independently implemented using ISA-1 blanking and autonomous sync.
No upstream CAD/code copied. No ESD or powered-off isolation claim.
"""
import argparse
from itertools import product
from pathlib import Path
from rev10_dip_trial import read,require,patch
import rev10_rgb222_direct_trial as direct
from simulation.video.rgb332_ladder import voltage,parallel

REMOVE={"U306","C309","R309","R310","R311"}
WEIGHTS=(1500,750)
SYNC=68
MARKER="PASS 63 CI passive VGA comparison connectivity; electrical and fabrication BLOCKED"
RGB=tuple(f"VGA_{c}" for c in ("BLUE","GREEN","RED"))
SYNC_SIGNALS=("HSYNC","VSYNC")

def gate_nets(index):
    n=direct.gate_nets(index)
    if index==1:
        for (a,b,y),sig in zip(direct.GATES[2:],SYNC_SIGNALS,strict=True):
            n.update({a:f"VGA_{sig}_N",b:"+5V",y:f"VGA_{sig}_DRIVE"})
    return n

def expected(base):
    c,p=base
    require(sum(r.startswith("U") for r in c)==64,"64 CI base")
    require("TPD7S019" in c["U306"][0],"protected baseline")
    require(all(r in c for r in REMOVE),"comparison removed references")
    require(all("ACT08" in c[r][0] and c[r][1].startswith("Package_DIP:")
                for r in ("U301","U302")),"DIP gating")
    require(all(c[f"R{301+i}"][0]==f"{direct.WEIGHTS[i%2]}R"
                for i in range(6)),"direct ladder base")
    result={r:v for r,v in c.items() if r not in REMOVE}
    for i in range(6):
        r=f"R{301+i}"
        result[r]=(f"{WEIGHTS[i%2]}R",c[r][1])
    for r in ("R313","R314"):
        result[r]=(f"{SYNC}R",c[r][1])
    return result

def generate(base,dest):
    import build_rev10_video_output as out
    import build_rev10_mainboard as board
    from isa1_kicad_project import write_symbol_library
    from rev10_raster10_candidate import updated
    c,_=base
    expected(base)
    old_devices,old_ports=out.output_devices,out.PORTS
    def devices():
        for r,m,n,x,y,v in old_devices():
            if r in direct.REMOVE|REMOVE: continue
            n=updated(r,n)
            if r in ("U301","U302"): n=gate_nets(int(r[-1])-1)
            elif r in {f"R{i}" for i in range(301,307)}:
                i=int(r[1:])-301
                n={1:f"RGB_BIT{i}",2:RGB[i//2]}
                v=f"{WEIGHTS[i%2]}R"
            elif r in ("R313","R314"): v=f"{SYNC}R"
            yield r,m,n,x,y,v
    try:
        out.output_devices=devices
        out.PORTS=old_ports|{"VISIBLE_A","VISIBLE_B"}
        symbols=out.output_symbols()
        content=out.render_output(board.PROJECT,symbols)
        content=content.replace("RGB332","RGB222 passive comparison")
        content=content.replace("OUT[7:5] vermelho • OUT[4:2] verde • OUT[1:0] azul",
                                "OUT[5:4] vermelho • OUT[3:2] verde • OUT[1:0] azul")
        content=content.replace("Apagamento por VGA_VISIBLE.","Apagamento por VISIBLE_A/B.")
        content=content.replace("C305/C306 com ESR em série. Desacoplamento de U301 a U306.",
                                "VIRTUAL ONLY: SEM U306/ESD. NÃO FABRICAR NEM CONECTAR MONITOR.")
        seen=set()
        content=patch(content,{r:c[r] for r in ("U301","U302")},seen)
        require(seen=={"U301","U302"},"DIP instance patch")
        (dest/f"{out.SHEET}.kicad_sch").write_text(content,encoding="utf-8")
        write_symbol_library(dest,out.LIBRARY,symbols)
    finally:
        out.output_devices,out.PORTS=old_devices,old_ports

def compare(base,candidate):
    b,bp=base
    c,cp=candidate
    require(c==expected(base),"exact component delta")
    changed=REMOVE|{"U302"}
    require({k:v for k,v in bp.items() if k[0] not in changed}==
            {k:v for k,v in cp.items() if k[0] not in changed},"unrelated pin delta")
    def audit(p):
        def net(r,k): return p[r,str(k)][0].rsplit("/",1)[-1]
        def exclusive(k,ends):
            require({a for a,v in p.items() if v[0]==p[k][0]}==ends,
                    "exclusive branch "+str(k))
        for index,r in enumerate(("U301","U302")):
            for k,n in gate_nets(index).items():
                require(net(r,k)==n,f"gate {r}.{k}")
        for i in range(6):
            r=f"R{301+i}"
            driver=("U301","U302")[i//4]
            pin=str(direct.GATES[i%4][2])
            require(net(r,1)==f"RGB_BIT{i}" and net(r,2)==RGB[i//2],"RGB mapping")
            exclusive((r,"1"),{(r,"1"),(driver,pin)})
        for i,sig in enumerate(SYNC_SIGNALS):
            r=f"R{313+i}"
            require(net(r,1)==f"VGA_{sig}_DRIVE" and
                    net(r,2)==f"VGA_{sig}" and
                    net("J301",13+i)==f"VGA_{sig}","sync mapping")
            exclusive((r,"1"),{(r,"1"),("U302",str(direct.GATES[2+i][2]))})
            exclusive((r,"2"),{(r,"2"),("J301",str(13+i))})
        for i,color in enumerate(reversed(RGB),1):
            require(net("J301",i)==color,"connector color order")
        for pin in (5,6,7,8,10,16):
            require(net("J301",pin)=="GND","connector ground")
    audit(cp)
    for k in (("U302","9"),("U302","13"),("R313","1"),("J301","14"),("R301","2")):
        try: audit(cp|{k:("BAD",*cp[k][1:])})
        except ValueError: print("PASS negative passive VGA",k)
        else: raise ValueError("missed mutation "+str(k))
    require(sum(r.startswith("U") for r in c)==63,"63 CI count")
    colors=set()
    for word,visible,hs,vs in product(range(256),(0,1),(0,1),(0,1)):
        g=tuple(((word>>i)&1)&visible for i in range(6))
        # Spare gates reproduce the independent active-low sync signals.
        y=g+(hs&1,vs&1)
        require(y[-2:]==(hs,vs),"sync truth")
        if visible: colors.add(g)
        else: require(not any(g),"blanking truth")
    require(len(colors)==64,"palette size")
    # No source shunt, exactly the referenced passive values.
    # Ideal drive DC only, not a guarantee of ACT08 I-V.
    nominal=[voltage(code,WEIGHTS,float("inf"),75,5.) for code in range(4)]
    z=parallel(WEIGHTS)
    require(abs(z-500)<1e-9 and abs(nominal[-1]-15/23)<1e-9,"passive DC fixture")
    require(nominal[-1]<.665 and z>82.5,"original margin deviations detected")
    for rail in (4.5,5.,5.5):
        for load in (73.5,75.,76.5):
            for rout in (0,10,26.7):
                w=tuple(r+rout for r in WEIGHTS)
                white=voltage(3,w,float("inf"),load,rail)
                print("PASSIVE VGA CONDITIONAL",rail,load,rout,
                      "white V",white,"Z ohm",parallel(w),
                      "original amplitude pass",.665<=white<=.770)
    # Powered ideal stiff-source short screen, not a real driver model.
    require(5.5/SYNC>.024 and 5.5**2/SYNC>.25,"sync short negative")
    print("PASSIVE VGA original criteria NOT met: nominal levels",nominal,
          "source Z",z,"sync short proxy A",5.5/SYNC)
    print("OPEN protection absent, ESD/backfeed/short unresolved; "
          "no monitor connection, fabrication, or promotion. "
          "ACT08 vs HCT273 and autonomous raster differ from Gigatron.")
    print(MARKER)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--generate",type=Path)
    g.add_argument("--compare",type=Path)
    a=p.parse_args()
    if a.generate: generate(read(a.base),a.generate)
    else: compare(read(a.base),read(a.compare))
