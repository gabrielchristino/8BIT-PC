"""Consolidate current-run evidence without interpreting arbitrary log text as PASS."""
import json, os
from pathlib import Path
from ci_status import inventory

def build(needs, selected, root):
    rows={k:v["result"] for k,v in needs.items() if k!="plan"}
    valid=isinstance(selected,list) and len(selected)==len(set(selected)) and set(selected)<=set(rows)
    ok=valid and needs["plan"]["result"]=="success" and all(v==("success" if k in selected else "skipped") for k,v in rows.items())
    evidence={}
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in (".txt",".json",".md",".csv",".log"):
            size=p.stat().st_size
            with p.open("rb") as f:
                raw=f.read(262144)
            evidence[p.relative_to(root).as_posix()]={"bytes":size,"truncated":size>len(raw),"text":raw.decode("utf-8",errors="replace")}
    missing=[]
    for module,artifact in {"keyboard":"keyboard-matrix","keyboard-core":"keyboard-core","video":"rev10-video"}.items():
        if module in selected and not any(k.startswith(artifact+"/") for k in evidence):
            missing.append(module)
    if "inventory" in selected:
        # Additional completeness gates; job success is still mandatory.
        for name,marker in (
            ("raster67-replay","PASS raster67 independent XML replay; electrical qualification BLOCKED"),
            ("raster67-electrical-screen","PASS raster67 screening only; electrical qualification BLOCKED"),
            ("raster67-flash-contract","PASS raster67 Flash provisioning screen; fabrication BLOCKED"),
            ("raster67-dip-audit","PASS 67 CI package trial, 51 native DIP; electrical and fabrication qualification BLOCKED"),
            ("raster67-factored-vga","PASS raster67 factored VGA logic equivalence; exploratory only"),
            ("raster67-otp-audit","PASS raster67 OTP alternatives exhaustive comparison; electrical and fabrication qualification BLOCKED"),
            ("raster67-analog-pth-audit","PASS 67 CI analog LP2950CZ TO92 trial, 62 PTH; electrical and fabrication BLOCKED"),
            ("raster67-abth245-audit","PASS 67 CI ABTH245 DIP trial, 63 PTH positions; electrical and fabrication BLOCKED"),
            ("raster64-rgb222-audit","PASS 64 CI RGB222 direct trial connectivity; electrical and fabrication BLOCKED"),
            ("raster63-passive-vga-audit","PASS 63 CI passive VGA comparison connectivity; electrical and fabrication BLOCKED"),
            ("raster63-tuned-vga-audit","PASS 63 CI tuned passive VGA resistor delta; electrical and fabrication BLOCKED"),
            ("raster63-digital-vga-audit","PASS Digital v0.31 tuned VGA logic 1024 vectors and swapped-input negative; functional only"),
            ("raster63-digital-out-audit","PASS Digital v0.31 U32 OUT register 1024 sequence rows and swapped-bit negative; functional only"),
            ("raster63-digital-out-vga-audit","PASS Digital v0.31 integrated U32 OUT and VGA 2048 rows and swapped-bit negative; functional only"),
            ("raster63-digital-register-bank-audit","PASS Digital v0.31 five-register bank 5120 rows and two functional negatives"),
            ("raster63-digital-mux-bank-audit","PASS Digital v0.31 six-mux register bank 5120 rows and two functional negatives"),
            ("raster63-digital-decode-bank-audit","PASS Digital v0.31 registered decoder bank 4608 rows and two functional negatives"),
            ("raster63-digital-alu-bank-audit","PASS Digital v0.31 ALU feedback bank 18432 rows and two functional negatives"),
            ("raster63-digital-pc-rom-audit","PASS Digital v0.31 PC ROM 3168 rows and two functional negatives"),
            ("raster63-digital-cpu-program-audit","PASS Digital v0.31 integrated CPU program 25344 rows and two interconnect negatives"),
            ("raster63-digital-sram-path-audit","PASS Digital v0.31 SRAM path 32768 addresses 266408 rows and four functional negatives"),
            ("raster63-digital-sram-control-audit","PASS Digital v0.31 SRAM authorization 29696 rows and three functional negatives"),
            ("raster63-digital-cpu-sram-audit","PASS Digital v0.31 CPU SRAM 3721 rows 120 instructions 25 writes 45 read captures and three functional negatives"),
            ("raster63-digital-phase-clock-audit","PASS Digital v0.31 phase PC clock 5208 rows 256 frames and three functional negatives"),
            ("raster63-digital-clocked-cpu-audit","PASS Digital v0.31 clocked CPU SRAM 4202 rows 120 instructions 25 writes 45 read captures and two functional negatives"),
            ("raster63-digital-reset-chain-audit","PASS Digital v0.31 reset chain 3465 rows 15 interruption cases and three functional negatives"),
            ("raster63-digital-reset-cpu-audit","PASS Digital v0.31 reset CPU SRAM 2950 rows 82 scheduled instructions 17 writes 29 read captures and two functional negatives"),
            ("raster63-digital-cpu-vga-audit","PASS Digital v0.31 CPU VGA 2950 rows seven program colors and three functional negatives"),
            ("raster63-digital-raster-audit","PASS Digital v0.31 raster full frame 417916 rows and CPU raster 2950 rows four functional negatives"),
            ("raster63-digital-keyboard-audit","PASS Digital v0.31 keyboard latch 15360 rows and three functional negatives"),
            ("raster63-digital-keyboard-matrix-audit","PASS Digital v0.31 keyboard matrix 12672 rows 1152 cases and three functional negatives"),
            ("raster63-digital-ksel-audit","PASS Digital v0.31 KSEL opcode matrix 9248 rows 544 cases and three functional negatives"),
            ("raster63-digital-system-audit","PASS Digital v0.31 integrated system 6516 rows 198 instructions 30 writes 30 reads and three functional negatives"),
            ("raster63-digital-interactive-audit","PASS Digital v0.31 manual interactive panel 72 inputs 203 outputs original regression and VSYNC negative"),
            ("raster63-digital-system-frame-audit","PASS Digital v0.31 integrated frame 1567191 rows 104475 positions 52236 CPU reads 398 VSYNC-low positions and two functional negatives"),
            ("raster63-digital-system-rom-audit","PASS Digital v0.31 integrated legacy ROM 30786 rows 2048 instructions 4 writes 3 reads and two functional negatives"),
            ("raster63-digital-system-keyboard-rom-audit","PASS Digital v0.31 integrated tagged keyboard ROM 579591 rows 38635 instructions 32 selections one accepted press overlap blocked and two functional negatives"),
            ("raster63-sync-firmware-audit","PASS sync firmware 104475 abstract phases, 11 actual boot replays, both residues, max 215935 cycles, two negatives"),
            ("raster63-digital-system-sync-audit","PASS Digital v0.31 integrated synchronized ROM 3137301 rows 209149 instructions entry 208950 first OUT at raster origin and two functional negatives"),
            ("raster63-rgb222-firmware-audit","PASS RGB222 native firmware 64 colors 6 frames 3 panels 584 OUT sites 3 negatives exact DAC mapping"),
            ("raster63-digital-rgb222-audit","PASS Digital v0.31 integrated RGB222 ROM 104475 positions 64 colors 80 keyboard samples 80 sample writes and two functional negatives"),
            ("raster63-reliability-audit","PASS 63 IC reliability inventory 63 rail contracts 64 reference delta six negatives; physical qualification BLOCKED"),
            ("raster63-u58-dip-audit","PASS U58 DIP feasibility 19 clock sinks 7 direct FF paths four negatives; replacement BLOCKED"),
            ("raster63-cdc-adapter-audit","PASS CDC328AD adapter screen 19 sinks 7 FF paths 4 load profiles 5 negatives; physical qualification BLOCKED"),
            ("raster63-reset-load-audit","PASS 63 IC reset load screen 14 pin contracts 19 RUN_N inputs five negatives; physical qualification BLOCKED"),
            ("raster63-sram-shutdown-audit","PASS 63 IC SRAM shutdown screen 6 topology negatives 8 normal 64 async proxy corners; physical qualification BLOCKED"),
            ("raster63-power-hold-audit","PASS 63 IC power hold screen 73 rail capacitors 324 proxy corners five topology negatives; physical qualification BLOCKED"),
            ("raster63-warning-budget-audit","PASS 63 IC external warning screen 10 net contracts 108 rail corners five leads two targets five negatives; physical qualification BLOCKED"),
            ("raster63-warning-strict-audit","PASS 63 IC original warning window 108 rail corners five leads six negatives; physical qualification BLOCKED"),
            ("raster63-supervisor-envelope-audit","PASS 63 IC supervisor envelope 144 design corners six negatives; physical qualification BLOCKED"),
            ("raster63-dc-source-budget-audit","PASS 63 IC DC source budget 324 design corners six negatives; physical qualification BLOCKED"),
            ("raster63-pdn-audit","PASS 63 IC PDN screen 64 supply pin allocations 216 transient proxies six negatives; physical qualification BLOCKED"),
            ("raster63-vga-termination-audit","PASS 63 IC VGA termination screen 2048 DC evaluations six negatives; physical qualification BLOCKED"),
            ("raster63-vga-reflection-audit","PASS 63 IC VGA reflection screen 1296 transitions six controls; physical qualification BLOCKED"),
            ("raster63-vga-rlc-audit","PASS 63 IC VGA RLC screen 2592 transitions convergence controls; physical qualification BLOCKED"),
            ("raster63-vga-driver-audit","PASS 63 IC VGA driver DC screen 6144 palette cases six controls; physical qualification BLOCKED"),
            ("raster63-vga-sync-series-audit","PASS 63 IC VGA sync series screen 216 RC corners six controls; physical qualification BLOCKED"),
            ("raster63-terminated-vga-audit","PASS 63 IC terminated VGA variant exact eight resistor changes three shunts; physical qualification BLOCKED"),
            ("raster63-esd-vga-audit","PASS 63 IC VGA TVS variant five diode branches two sync changes; physical qualification BLOCKED"),
            ("raster63-pth-passives-audit","PASS PTH trial 91 footprint changes exact connectivity five negatives; physical qualification BLOCKED"),
            ("raster63-pth-bulk-audit","PASS radial bulk trial nine footprint changes exact connectivity six negatives; physical qualification BLOCKED"),
            ("keyboard-panel-axial-audit","PASS axial BAT85S panel 64 paths 20 connector pins four negatives; physical qualification BLOCKED"),
            ("keyboard-interface-to92-audit","PASS TN0702 TO92 interface eight row drivers exact pin contract six negatives; physical qualification BLOCKED"),
            ("raster63-pth-to92-audit","PASS integrated PTH TO92 trial eight MOSFETs exact logical connectivity six negatives; physical qualification BLOCKED"),
            ("raster63-adapter-manifest-audit","PASS PTH assembly manifest 63 ICs 212 board refs 129 panel refs 11 SMD 5 PLCC six negatives; physical qualification BLOCKED"),
            ("raster63-adapter-continuity-audit","PASS assembly continuity plan 160 Flash contacts 12 clock contacts 10 TVS paths 5 VGA NC six negatives; physical qualification BLOCKED"),
            ("raster63-clock-pth-audit","PASS clock PTH four changes six negatives; VGA alternatives not selected; physical qualification BLOCKED"),
            ("raster63-radial-fit-audit","PASS radial fit trial 64 footprint changes 67 matching capacitors five negatives; physical qualification BLOCKED"),
            ("raster63-u103-hct-audit","PASS U103 HCT273 trial 63 ICs exact pin delta six negatives; physical qualification BLOCKED"),
            ("raster63-hc-gate-audit","PASS 50 ACT inventory eight gate packages RGB HC HCT current screen five negatives; physical qualification BLOCKED"),
            ("raster63-hc-bulk-audit","PASS bulk HC HCT trial 50 replacements 63 ICs eight negative controls; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-audit","PASS mixed 4MHz trial 12 IC replacements 63 ICs 262144 raster transitions; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-u213-audit","PASS mixed 4MHz U213 HCT trial 13 replacements 63 ICs six negatives; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-u16-audit","PASS mixed 4MHz U16 HCT trial 14 replacements 63 ICs six negatives; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-u33-audit","PASS mixed 4MHz U33 HC trial 15 replacements 63 ICs six negatives; hold qualification BLOCKED"),
            ("raster63-hc-4mhz-bulk-audit","PASS bulk 4MHz HC HCT trial 53 HC HCT 63 ICs four Flash grades six negatives; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-selective-audit","PASS selective 4MHz batch 35 ACT 18 HC HCT 63 ICs; electrical qualification BLOCKED"),
            ("raster63-room-timing-audit","PASS room timing sensitivity 48 scenarios; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-pth-bulk-audit","PASS full PTH bulk trial zero ACT 63 ICs 61 native DIP; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-pth-recovery-audit","PASS PTH recovery trial nine ACT 63 ICs 61 native DIP eight negatives; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-pth-vga-simple-audit","PASS zero ACT zero SMD domestic VGA trial exact delta eight negatives; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-opcode55-audit","PASS opcode Flash55 socket trial exact delta phase screen six negatives; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-flash55-audit","PASS five Flash55 sockets 160 pin contracts eight negatives; electrical qualification BLOCKED"),
            ("raster63-hc-wait-phase-audit","PASS six phase wait trial exact pin delta ideal control and raster eight negatives; electrical qualification BLOCKED"),
            ("raster63-hc-wait-sequence-audit","PASS five six phase sequential control trace 4096 cycles four negatives; electrical qualification BLOCKED"),
            ("raster63-hc-speed-screen-audit","PASS HC speed screen 192 cases exact phase and load audit four negatives; electrical qualification BLOCKED"),
            ("raster63-hc-pc-enable-screen-audit","PASS synchronous PC enable screen 6144 stable cases four functional negatives; candidate BLOCKED"),
            ("raster63-hc-pc-aperture-audit","PASS PC advance tag and six sink aperture screen four negatives; hardware unchanged"),
            ("raster63-parallel-screen-audit","PASS parallel architecture screen real diagnostic trace and SRAM pin audit; hardware unchanged"),
            ("raster60-alu4-bank-audit","PASS 60 IC four bank ALU exact pin delta legacy ROM audit four negatives; electrical qualification BLOCKED"),
            ("raster63-pipeline-hold-audit","PASS PC IR bidirectional hold and write tag screen four negatives; pipeline electrical qualification BLOCKED"),
            ("raster63-autonomous-video-audit","PASS autonomous video address mapping and three-package ownership screen; electrical qualification BLOCKED"),
            ("raster63-video-isolation-audit","PASS wide video address isolation and dual port collision screen; electrical qualification BLOCKED"),
            ("raster63-video-retime-audit","PASS raster only retiming and output selection screen; electrical qualification BLOCKED"),
            ("raster63-video-phase-contract-audit","PASS physical raster phase and registered SRAM window contract; electrical qualification BLOCKED"),
            ("raster63-video-turnaround-audit","PASS video SRAM turnaround contract screen; electrical qualification BLOCKED"),
            ("raster63-alu4-pipeline-audit","PASS 63 IC pipeline pin plan retirement and branch bubbles four negatives; electrical qualification BLOCKED"),
            ("raster63-logic-alu-audit","PASS logic ALU three candidates exhaustive vectors four negatives; hardware unchanged"),
            ("raster64-discrete-nand-audit","PASS nand discrete HC ALU exact connectivity and exhaustive arithmetic; electrical qualification BLOCKED"),
            ("raster64-mouser-audit","PASS 64 IC Mouser oscillator VGA exact pin delta seven negatives; electrical and physical qualification BLOCKED"),
            ("raster64-mult-audit","PASS Mult 64 procurement matrix topology and differential screens; electrical qualification BLOCKED"),
            ("raster64-mult-documented-audit","PASS documented trial exact MPN-only BOM delta, 64 ICs, unchanged 1418 endpoints; NOT approved"),
            ("raster64-mult-act-rejected-audit","PASS act-rejected trial exact MPN-only BOM delta, 64 ICs, unchanged 1418 endpoints; NOT approved"),
            ("raster65-discrete-alu-audit","PASS both discrete HC ALU exact connectivity and exhaustive arithmetic; electrical qualification BLOCKED"),
            ("raster-discrete-alu-digital-audit","PASS Digital discrete HC ALU integrated unchanged-oracle replay; electrical qualification BLOCKED"),
            ("raster-discrete-alu-timing-audit","PASS discrete HC ALU comparative timing and topology screen; electrical qualification BLOCKED"),
            ("raster63-hc-4mhz-firmware-audit","PASS 4MHz sync diagnostic 66675 phases 11 boots two frames 64 colors four negatives; production firmware BLOCKED"),
            ("raster63-digital-4mhz-audit","PASS Digital v0.31 integrated 4MHz diagnostic 66675 positions 64 colors 133350 boot cycles two functional negatives; electrical qualification BLOCKED"),
            ("raster67-clock244-audit","PASS 67 CI active CD74ACT244E clock-buffer trial; electrical and fabrication BLOCKED"),
            ("raster67-flash5-audit","PASS 67 CI five identical Flash socket trial; electrical and fabrication BLOCKED"),
            ("raster67-ram-audit","PASS 67 CI Alliance SRAM DIP trial, 60 PTH; electrical and fabrication BLOCKED"),
            ("raster67-regulator-audit","PASS 67 CI digital LDO TO-220 trial, 60 PTH; electrical and fabrication BLOCKED"),
            ("raster67-write153-audit","PASS 67 CI WRITE_REQ ACT153 trial, 58 DIP plus one TO-92; timing and fabrication BLOCKED"),
            ("raster67-pth-audit","PASS 67 CI trial, 57 DIP plus one TO-92; electrical and fabrication BLOCKED"),
            ("raster67-mux157-audit","PASS 67 CI ACT157-only package trial, 53 DIP; electrical and fabrication BLOCKED"),
            ("raster67-muxdip-audit","PASS 67 CI six-mux package trial, 57 DIP; timing and fabrication BLOCKED"),
            ("raster67-hct-audit","PASS raster67 HCT keyboard stage trial; electrical and fabrication qualification BLOCKED"),
        ):
            item=evidence.get(f"rev10-inventory/{name}.txt",{})
            lines=item.get("text","").splitlines()
            if item.get("truncated",True) or not lines or lines[-1]!=marker:
                missing.append(f"inventory/{name}")
    return dict(selected=selected,results=rows,success=bool(ok and not missing),full_regression=valid and set(selected)==set(rows),missing_required_evidence=missing,evidence=evidence,fabrication_approved=False)

def main():
    needs=json.loads(os.environ["RESULTS"])
    selected=json.loads(os.environ.get("SELECTED") or "[]")
    report=build(needs,selected,Path("evidence"))
    report.update(sha=os.environ["GITHUB_SHA"],run_id=os.environ["GITHUB_RUN_ID"],attempt=os.environ["GITHUB_RUN_ATTEMPT"])
    # Optional inventory metadata is based on actual exported XML, not log text.
    report["netlist_counts"]=inventory(Path("evidence"),report["results"])
    out=Path("reports");out.mkdir(exist_ok=True)
    (out/"validation.json").write_text(json.dumps(report,indent=2)+"\n")
    lines=["## ISA-1 validation","SHA: `"+report["sha"]+"`","", "| Module | Result |","|---|---|"]
    lines += [f"| {k} | {v} |" for k,v in report["results"].items()]
    lines += ["",f"Success: {report['success']}",f"Evidence files: {len(report['evidence'])}",f"Missing required evidence: {report['missing_required_evidence']}","Fabrication: BLOCKED","", "Evidence text is embedded in validation.json; not independently qualified."]
    md="\n".join(lines)+"\n"
    (out/"validation.md").write_text(md)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:f.write(md)
    print(md)
    return 0 if report["success"] else 1

if __name__=="__main__":
    raise SystemExit(main())
