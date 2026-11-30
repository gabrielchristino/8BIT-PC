from pathlib import Path
for name in ("alu_add","alu_nand","rom_op","rom_imm"):
    data=Path(name+".bin").read_bytes()
    assert len(data)==131072, name
    Path("reports",name+".hex").write_text("".join(f"{b:02x}\n" for b in data))
