from pathlib import Path
p=[(0,0),(16,0),(8,0x95)]
for row in range(8):
    p += [(32,0),(32,1<<row),(12,128+row)]
    p += [(0,0)]*64
    p += [(7,0),(21,0)]
p += [(32,0)]
end=len(p)
p += [(16,(end+1)>>8),(24,(end+1)&255)]
for name,index in (("rom_op",0),("rom_imm",1)):
    data=bytes(x[index] for x in p)
    Path("reports/"+name+".hex").write_text("".join(f"{b:02x}\n" for b in data+bytes([255])*(131072-len(data))))
print("Candidate scan program",len(p),"instructions")
