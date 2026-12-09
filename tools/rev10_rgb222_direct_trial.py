"""Isolated RGB222 direct-drive mainboard experiment. Not a release."""
import argparse
from pathlib import Path
from itertools import product
from rev10_dip_trial import read,require,patch
from simulation.video.rgb332_ladder import voltage,parallel

REMOVE={"U303","U304","U305","R307","R308","R312","R315","R316",
        "C303","C304","C305","C306","TP301"}
WEIGHTS=(806,392)
SHUNT=110
MARKER="PASS 64 CI RGB222 direct trial connectivity; electrical and fabrication BLOCKED"
GATES=((1,2,3),(4,5,6),(9,10,8),(12,13,11))
def gate_nets(index):
    nets={7:"GND",14:"+5V"}
    for i,(a,b,y) in enumerate(GATES):
        bit=index*4+i
        nets[a]=f"OUT{bit}"
        nets[b]=("VISIBLE_A","VISIBLE_B")[index] if bit<6 else "GND"
        if bit<6: nets[y]=f"RGB_BIT{bit}"
    return nets

def expected(base):
    b,p=base
    require(sum(r.startswith("U") for r in b)==67,"base CI count")
    require("ABTH245" in b["U51"][0],"ABTH base")
    require(all(r in b for r in REMOVE),"base components")
    require(all("TMUX1134" in b[r][0] for r in ("U303","U304")),"base switches")
    require(all("ACT08" in b[r][0] and b[r][1].startswith("Package_DIP:") for r in ("U301","U302")),"DIP blanking")
    c={r:v for r,v in b.items() if r not in REMOVE}
    for i in range(6): c[f"R{301+i}"]=(f"{WEIGHTS[i%2]}R",b[f"R{301+i}"][1])
    for i in range(309,312): c[f"R{i}"]=(f"{SHUNT}R",b[f"R{i}"][1])
    return c

def generate(base,dest):
    import build_rev10_video_output as out
    import build_rev10_mainboard as board
    from isa1_kicad_project import write_symbol_library
    from rev10_raster10_candidate import updated
    b,_=base
    expected(base)
    old_devices,old_ports=out.output_devices,out.PORTS
    def devices():
        for r,m,n,x,y,v in old_devices():
            if r in REMOVE: continue
            n=updated(r,n)
            if r in ("U301","U302"): n=gate_nets(int(r[-1])-1)
            elif r in {f"R{i}" for i in range(301,307)}:
                i=int(r[1:])-301
                n={1:f"RGB_BIT{i}",2:("VGA_BLUE","VGA_GREEN","VGA_RED")[i//2]}
                v=f"{WEIGHTS[i%2]}R"
            elif r in ("R309","R310","R311"): v=f"{SHUNT}R"
            yield r,m,n,x,y,v
    try:
        out.output_devices=devices
        out.PORTS=old_ports|{"VISIBLE_A","VISIBLE_B"}
        symbols=out.output_symbols()
        content=out.render_output(board.PROJECT,symbols)
        content=content.replace("RGB332","RGB222").replace(
            "OUT[7:5] vermelho • OUT[4:2] verde • OUT[1:0] azul",
            "OUT[5:4] vermelho • OUT[3:2] verde • OUT[1:0] azul")
        content=content.replace("Apagamento por VGA_VISIBLE.","Apagamento por VISIBLE_A/B.")
        content=content.replace("C305/C306 com ESR em série. Desacoplamento de U301 a U306.",
                                "Ensaio DAC direto 5V: NÃO FABRICAR. U306 preservado.")
        seen=set()
        content=patch(content,{r:b[r] for r in ("U301","U302")},seen)
        require(seen=={"U301","U302"},"DIP instance patch")
        (dest/f"{out.SHEET}.kicad_sch").write_text(content,encoding="utf-8")
        write_symbol_library(dest,out.LIBRARY,symbols)
    finally:
        out.output_devices,out.PORTS=old_devices,old_ports

def compare(base,candidate):
    b,bp=base
    c,cp=candidate
    require(c==expected(base),"component delta")
    changed=REMOVE|{"U301","U302",*(f"R{i}" for i in range(301,307))}
    require({k:v for k,v in bp.items() if k[0] not in changed}==
            {k:v for k,v in cp.items() if k[0] not in changed},"unrelated pin delta")
    def audit(p):
        def net(r,k): return p[r,str(k)][0].rsplit("/",1)[-1]
        for index,r in enumerate(("U301","U302")):
            for k,n in gate_nets(index).items():
                require(net(r,k)==n,f"direct gate {r}.{k}")
        for i in range(6):
            r=f"R{301+i}"
            driver=("U301","U302")[i//4]
            pin=str(GATES[i%4][2])
            require(net(r,1)==f"RGB_BIT{i}" and
                    net(r,2)==("VGA_BLUE","VGA_GREEN","VGA_RED")[i//2],"ladder bit mapping")
            require({k for k,v in p.items() if v[0]==p[r,"1"][0]}==
                    {(r,"1"),(driver,pin)},"exclusive DAC branch")
    audit(cp)
    for k in (("U301","2"),("U302","5"),("R301","2"),("R305","1")):
        try: audit(cp|{k:("BAD",*cp[k][1:])})
        except ValueError: print("PASS negative",k)
        else: raise ValueError("missed mutation "+str(k))
    require(sum(r.startswith("U") for r in c)==64,"64 CI count")
    colors=set()
    for word,visible in product(range(256),(0,1)):
        code=(word&63) if visible else 0
        channels=(code>>4,(code>>2)&3,code&3)
        if visible: colors.add(channels)
        else: require(channels==(0,0,0),"blank")
    require(len(colors)==64,"RGB222 palette")
    # Independent resistor and output-resistance proxy corners.
    # No ACT08 I-V guarantee; wide native rail is an explicit rejection.
    for low,high,ron,accepted in ((4.9,5.1,10,True),(4.5,5.5,10,False),
                                  (4.9,5.1,50,False)):
        bounds=[]
        for code in range(4):
            lo=tuple(w*1.01+ron if code&(1<<i) else w*.99 for i,w in enumerate(WEIGHTS))
            hi=tuple(w*.99 if code&(1<<i) else w*1.01+ron for i,w in enumerate(WEIGHTS))
            bounds.append((voltage(code,lo,SHUNT*.99,73.5,low),
                           voltage(code,hi,SHUNT*1.01,76.5,high)))
        step=min(y[0]-x[1] for x,y in zip(bounds,bounds[1:]))
        zlo=parallel((SHUNT*.99,*(w*.99 for w in WEIGHTS)))
        zhi=parallel((SHUNT*1.01,*(w*1.01+ron for w in WEIGHTS)))
        ok=bounds[3][0]>=.665 and bounds[3][1]<=.77 and step>.1 and zlo>=67.5 and zhi<=82.5
        require(ok==accepted,"conditional DC fixture")
        print("DIRECT RGB222 CONDITIONAL",low,high,ron,bounds,step,zlo,zhi,ok)
    print("OPEN actual rail 4.5..5.5V fails, ACT08 loaded I-V/VOL, settling/SSO, short, sourcing; U306 unchanged")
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
