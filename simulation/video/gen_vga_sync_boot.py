"""Generate isolated RTL/ROM for the native VSYNC acquisition candidate.

Do not modify the baseline CPU or committed production ROM. The post-receiver
mux is an experimental placement; real pin allocation and timing remain open.
"""
import argparse
from pathlib import Path
from build_roms import build_alu, ROM_SIZE
from test_vga_sync_input import build_sync_program

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--no-padding",action="store_true")
    args=ap.parse_args()
    out=Path("reports")
    src=(out/"direct-store/cpu_core_ksel_candidate.v").read_text()
    replacements=(
        ("module cpu_core_ksel_candidate #(", "module cpu_core_sync_candidate #("),
        ("parameter PHASED_INPUT=0,TAGGED_KSEL=0)", "parameter PHASED_INPUT=0,TAGGED_KSEL=0, MUX_DELAY=0)"),
        ("input wire clk,run,input wire [7:0] columns,", "input wire clk,run,por_n,vs_n,input wire [7:0] columns,"),
        ("phase_ring phases(clk,run,ph,frame_clk);", "phase_ring phases(clk,por_n,ph,frame_clk);"),
        ("cpu_bus_ksel_candidate datapath(opcode[5:0],imm,mem_data,in_data,", """// Registered VSYNC selects IN7 after the existing keyboard receiver.
 wire mode_n,key_n,vs_mux_n;
 wire [7:0] sync_in_data;
 not #(MUX_DELAY) mode_inv(mode_n,mar_h[7]);
 nand #(MUX_DELAY) key_gate(key_n,in_data[7],mode_n);
 nand #(MUX_DELAY) sync_gate(vs_mux_n,vs_n,mar_h[7]);
 nand #(MUX_DELAY) select_gate(sync_in_data[7],key_n,vs_mux_n);
 assign sync_in_data[6:0]=in_data[6:0];
 cpu_bus_ksel_candidate datapath(opcode[5:0],imm,mem_data,sync_in_data,"""),
    )
    for old,new in replacements:
        assert src.count(old)==1,old
        src=src.replace(old,new)
    (out/"cpu_core_sync_candidate.v").write_text("`timescale 1ns/1ps\n"+src)
    p=build_sync_program(skip_padding=not args.no_padding)
    # After phase marker, demonstrate real IN/OUT and tagged one-hot KSEL.
    suffix={0x0100:(0x07,0),0x0101:(0x0b,0),0x0102:(0x60,4),
            0x0103:(0x60,0),0x0104:(0x18,4)}
    assert not p.keys() & suffix.keys()
    p.update(suffix)
    op=bytearray([0])*65536+bytearray([255])*65536
    imm=bytearray([255])*ROM_SIZE
    for addr,(opcode,data) in p.items():
        op[addr]=opcode
        imm[addr]=data
    add,nand=build_alu()
    for name,data in (("rom_op",op),("rom_imm",imm),("alu_add",add),("alu_nand",nand)):
        assert len(data)==ROM_SIZE
        (out/(name+".hex")).write_text("".join(f"{b:02x}\n" for b in data))
    print(f"Generated isolated native sync ROM, {len(p)} words, padding={not args.no_padding}")

if __name__=="__main__":
    main()
