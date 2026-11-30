"""Independent architectural reference for the original ROM; compare PC and OUT."""
from pathlib import Path
import sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('.')
op, imm = ((root/n).read_bytes() for n in ("rom_op.bin","rom_imm.bin"))
pc=0
acc=opb=out=ml=mh=None
ram={}
expected_writes=[]
count=0
conditional=[0,0]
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
    if dst==7:
        conditional[int(jump)]+=1
    if dst==0: opb=data
    elif dst==1: acc=data
    elif dst==2: out=data
    elif dst==3: ml=data
    elif dst==4: mh=data
    elif dst==5 and src!=2:
        assert address is not None
        ram[address]=data
        expected_writes.append((address,data))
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

actual_writes=[tuple(int(v,16) for v in line.split(",")) for line in Path("reports/sram-writes.csv").read_text().splitlines()]
# A store issued in the last instruction may still be pending at trace end.
if dst==5 and src!=2:
    expected_writes.pop()
assert actual_writes==expected_writes, (len(actual_writes),len(expected_writes),next(((i,a,b) for i,(a,b) in enumerate(zip(actual_writes,expected_writes)) if a!=b),None))
print(f"PASS SRAM write address/data sequence: {len(actual_writes)} writes")

if len(sys.argv)>1:
    assert all(conditional), conditional
    print(f"PASS conditional branch coverage: not taken={conditional[0]}, taken={conditional[1]}")
