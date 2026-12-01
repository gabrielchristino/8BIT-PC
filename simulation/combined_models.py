from pathlib import Path
import sys
p,c,m,half=map(int,sys.argv[1:5])
read_delay=int(sys.argv[5]) if len(sys.argv)>5 else None
out=Path("reports")
for name in ("cpu_core","cpu_core_reset"):
    s=Path("simulation/"+name+".v").read_text()
    s=s.replace(" wire [7:0] opcode",f" wire phase_clk,capture_clk,memory_clk; assign #{p} phase_clk=clk; assign #{c} capture_clk=clk; assign #{m} memory_clk=clk;\n wire [7:0] opcode")
    s=s.replace("phases(clk,","phases(phase_clk,").replace("u9(clk,","u9(memory_clk,").replace("control(clk,run,ph[3]","control(capture_clk,run,ph[3]").replace("memory_control(clk,","memory_control(memory_clk,")
    old="act244 u41(store,{2{store_oe_n}},dq);"
    assert old in s
    s=s.replace(old,"wire [7:0] cpu_drive; act244 u41(store,{2{store_oe_n}},cpu_drive); assign dq=cpu_drive;")
    if read_delay is not None:
        s=s.replace("act244 u51","lvth_read u51")
        s+=f"\nmodule lvth_read(input wire [7:0] a,input wire [1:0] oe_n,output wire [7:0] y); assign #{read_delay} y=a; endmodule\n"
    (out/(name+".v")).write_text("`timescale 1ns/1ps\n"+s)
for name in ("tb_cpu_core","tb_reset_delayed"):
    s=Path("simulation/"+name+".v").read_text()
    s=s.replace("always #16 clk",f"always #{half} clk")
    s=s.replace("@(posedge frame_clk);#2;","@(posedge frame_clk);#26;").replace("#40;run=1;","#200;run=1;")
    monitor="""wire [7:0] cpu_driver=dut.cpu_drive, ram_driver=dut.u40.drive;
 always @(cpu_driver or ram_driver)
  if(run && cpu_driver!==8'bz && ram_driver!==8'bz) $fatal(1,"combined driver overlap");
"""
    s=s.replace("endmodule",monitor+"endmodule")
    if name=="tb_reset_delayed":
        s=s.replace("integer j,writes=0,before_count;","integer j,writes=0,before_count; integer offset=2; initial if($value$plusargs(\"offset=%d\",offset)) begin end")
        s=s.replace("ph==(5'b1<<j)); #2;","ph==(5'b1<<j)); #(offset);")
    (out/(name+".v")).write_text(s)
