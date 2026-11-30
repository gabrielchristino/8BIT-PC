"""Independent architectural reference for the original ROM; compare PC and OUT."""
from pathlib import Path
op, imm = (Path(n).read_bytes() for n in ("rom_op.bin","rom_imm.bin"))
pc=0
acc=opb=out=ml=mh=None
ram={}
count=0
for line in Path("reports/cpu-trace.csv").read_text().splitlines():
    cycle,p,o,a,b,l,h=line.split(",")
    assert int(cycle)==count
    code=op[pc]&63
    src=code&3
    dst=(code>>2)&7
    address=None if mh is None or ml is None else ((mh&127)<<8)|ml
    data=(imm[pc] if src==0 else ((~(acc&opb) if code&32 else acc+opb)&255) if src==1 else ram[address] if src==2 else 0)
    target=None if mh is None else (mh<<8)|imm[pc]
    jump=dst==6 or (dst==7 and bool(acc&128))
    if dst==0: opb=data
    elif dst==1: acc=data
    elif dst==2: out=data
    elif dst==3: ml=data
    elif dst==4: mh=data
    elif dst==5 and src!=2: ram[address]=data
    pc=target if jump else (pc+1)&65535
    assert (int(p,16),int(o,16))==(pc,out), (count,p,o,hex(pc),hex(out))
    for name, observed, expected in zip(("ACC","OPB","MAR_L","MAR_H"),(a,b,l,h),(acc,opb,ml,mh)):
        if expected is None:
            assert observed.lower()=="xx", (count,name,observed,"uninitialized")
        else:
            assert int(observed,16)==expected, (count,name,observed,expected)
    count+=1
assert count==210000,count
print("PASS independent Python PC/OUT/ACC/OPB/MAR trace: 210000 cycles")
