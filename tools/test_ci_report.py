import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from ci_report import build

class Report(unittest.TestCase):
    def test_evidence_and_gate(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            needs={"plan":{"result":"success"},"keyboard":{"result":"success"},"digital":{"result":"skipped"}}
            self.assertFalse(build(needs,["keyboard"],root)["success"])
            (root/"keyboard-matrix").mkdir()
            (root/"keyboard-matrix/test.txt").write_text("expected negative case")
            self.assertTrue(build(needs,["keyboard"],root)["success"])
            self.assertFalse(build(needs,["keyboard","unknown"],root)["success"])
            needs["keyboard"]["result"]="failure"
            self.assertFalse(build(needs,["keyboard"],root)["success"])

    def test_video_artifact_is_required(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            needs = {"plan": {"result": "success"}, "video": {"result": "success"}}
            self.assertEqual(build(needs, ["video"], root)["missing_required_evidence"], ["video"])
            (root / "rev10-video").mkdir()
            (root / "rev10-video" / "video-raster.txt").write_text("raster evidence")
            self.assertTrue(build(needs, ["video"], root)["success"])

    def test_raster67_replay_must_complete(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            needs={"plan":{"result":"success"},"inventory":{"result":"success"}}
            p=root/"rev10-inventory"/"raster67-replay.txt"
            p.parent.mkdir()
            for content in (None,"","Traceback (most recent call last):\nValueError: missing unique driver RGB_SEL0\n",
                            "PASS raster67 XML two frames and POR restart: 209350 positions\n"):
                if content is not None: p.write_text(content)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-replay",report["missing_required_evidence"])
            p.write_text("PASS raster67 independent XML replay; electrical qualification BLOCKED\n")
            q=p.parent/"raster67-electrical-screen.txt"
            for content in (None,"","ValueError: buffer input RST_A_N\n",
                            "PASS 53 actual raster/clock/Flash nets; capacitances are proxies\n"):
                if content is not None: q.write_text(content)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-electrical-screen",report["missing_required_evidence"])
            q.write_text("PASS raster67 screening only; electrical qualification BLOCKED\n")
            r=p.parent/"raster67-flash-contract.txt"
            for content in (None,"","ValueError: readback mismatch\n"):
                if content is not None: r.write_text(content)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-flash-contract",report["missing_required_evidence"])
            r.write_text("PASS raster67 Flash provisioning screen; fabrication BLOCKED\n")
            self.assertIn("inventory/raster67-dip-audit",build(needs,["inventory"],root)["missing_required_evidence"])
            (p.parent/"raster67-dip-audit.txt").write_text("PASS 67 CI package trial, 51 native DIP; electrical and fabrication qualification BLOCKED\n")
            self.assertIn("inventory/raster67-factored-vga",build(needs,["inventory"],root)["missing_required_evidence"])
            (p.parent/"raster67-factored-vga.txt").write_text("PASS raster67 factored VGA logic equivalence; exploratory only\n")
            self.assertIn("inventory/raster67-otp-audit",build(needs,["inventory"],root)["missing_required_evidence"])
            (p.parent/"raster67-otp-audit.txt").write_text("PASS raster67 OTP alternatives exhaustive comparison; electrical and fabrication qualification BLOCKED\n")
            self.assertIn("inventory/raster67-hct-audit",build(needs,["inventory"],root)["missing_required_evidence"])
            (p.parent/"raster67-hct-audit.txt").write_text("PASS raster67 HCT keyboard stage trial; electrical and fabrication qualification BLOCKED\n")
            mux=p.parent/"raster67-muxdip-audit.txt"
            for text in (None,"","PASS 67 CI six-mux package trial, 57 DIP\n"):
                if text is not None: mux.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-muxdip-audit",report["missing_required_evidence"])
            mux.write_text("PASS 67 CI six-mux package trial, 57 DIP; timing and fabrication BLOCKED\n")
            pair=p.parent/"raster67-mux157-audit.txt"
            for text in (None,"","PASS 67 CI ACT157-only package trial, 53 DIP\n"):
                if text is not None: pair.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-mux157-audit",report["missing_required_evidence"])
            pair.write_text("PASS 67 CI ACT157-only package trial, 53 DIP; electrical and fabrication BLOCKED\n")
            pth=p.parent/"raster67-pth-audit.txt"
            for text in (None,"","PASS 67 CI trial, 57 DIP plus one TO-92\n"):
                if text is not None: pth.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-pth-audit",report["missing_required_evidence"])
            pth.write_text("PASS 67 CI trial, 57 DIP plus one TO-92; electrical and fabrication BLOCKED\n")
            wr=p.parent/"raster67-write153-audit.txt"
            for text in (None,"","PASS 67 CI WRITE_REQ ACT153 trial, 58 DIP plus one TO-92\n"):
                if text is not None: wr.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-write153-audit",report["missing_required_evidence"])
            wr.write_text("PASS 67 CI WRITE_REQ ACT153 trial, 58 DIP plus one TO-92; timing and fabrication BLOCKED\n")
            reg=p.parent/"raster67-regulator-audit.txt"
            for text in (None,"","PASS 67 CI digital LDO TO-220 trial, 60 PTH\n"):
                if text is not None: reg.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-regulator-audit",report["missing_required_evidence"])
            reg.write_text("PASS 67 CI digital LDO TO-220 trial, 60 PTH; electrical and fabrication BLOCKED\n")
            ram=p.parent/"raster67-ram-audit.txt"
            for text in (None,"","PASS 67 CI Alliance SRAM DIP trial, 60 PTH\n"):
                if text is not None: ram.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-ram-audit",report["missing_required_evidence"])
            ram.write_text("PASS 67 CI Alliance SRAM DIP trial, 60 PTH; electrical and fabrication BLOCKED\n")
            flash=p.parent/"raster67-flash5-audit.txt"
            for text in (None,"","PASS 67 CI five identical Flash socket trial\n"):
                if text is not None: flash.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-flash5-audit",report["missing_required_evidence"])
            flash.write_text("PASS 67 CI five identical Flash socket trial; electrical and fabrication BLOCKED\n")
            clk=p.parent/"raster67-clock244-audit.txt"
            for text in (None,"","PASS 67 CI active CD74ACT244E clock-buffer trial\n"):
                if text is not None: clk.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-clock244-audit",report["missing_required_evidence"])
            clk.write_text("PASS 67 CI active CD74ACT244E clock-buffer trial; electrical and fabrication BLOCKED\n")
            analog=p.parent/"raster67-analog-pth-audit.txt"
            for text in (None,"","PASS 67 CI analog LP2950CZ TO92 trial\n"):
                if text is not None: analog.write_text(text)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster67-analog-pth-audit",report["missing_required_evidence"])
            analog.write_text("PASS 67 CI analog LP2950CZ TO92 trial, 62 PTH; electrical and fabrication BLOCKED\n")
            abth=p.parent/"raster67-abth245-audit.txt"
            for text in (None,"","PASS incomplete ABTH trial\n"):
                if text is not None: abth.write_text(text)
                self.assertIn("inventory/raster67-abth245-audit",build(needs,["inventory"],root)["missing_required_evidence"])
            abth.write_text("PASS 67 CI ABTH245 DIP trial, 63 PTH positions; electrical and fabrication BLOCKED\n")
            rgb=p.parent/"raster64-rgb222-audit.txt"
            for content in (None,"","PASS 64 CI RGB222 direct trial connectivity\n",
                            "ValueError: exclusive DAC branch\n"):
                if content is not None: rgb.write_text(content)
                report=build(needs,["inventory"],root)
                self.assertFalse(report["success"])
                self.assertIn("inventory/raster64-rgb222-audit",report["missing_required_evidence"])
            rgb.write_text("PASS 64 CI RGB222 direct trial connectivity; electrical and fabrication BLOCKED\n")
            passive=p.parent/"raster63-passive-vga-audit.txt"
            for content in (None,"","PASS 63 CI passive VGA comparison connectivity\n","ValueError: sync mapping\n"):
                if content is not None: passive.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-passive-vga-audit",result["missing_required_evidence"])
            passive.write_text("PASS 63 CI passive VGA comparison connectivity; electrical and fabrication BLOCKED\n")
            tuned=p.parent/"raster63-tuned-vga-audit.txt"
            for content in (None,"","PASS 63 CI tuned passive VGA resistor delta\n","ValueError: unintended component or pin delta\n"):
                if content is not None: tuned.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-tuned-vga-audit",result["missing_required_evidence"])
            tuned.write_text("PASS 63 CI tuned passive VGA resistor delta; electrical and fabrication BLOCKED\n")
            digital=p.parent/"raster63-digital-vga-audit.txt"
            for content in (None,"","PASS Digital v0.31 tuned VGA logic\n","no test cases given\n"):
                if content is not None: digital.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-vga-audit",result["missing_required_evidence"])
            digital.write_text("PASS Digital v0.31 tuned VGA logic 1024 vectors and swapped-input negative; functional only\n")
            out=p.parent/"raster63-digital-out-audit.txt"
            for content in (None,"","PASS Digital v0.31 U32 OUT register\n","no test cases given\n"):
                if content is not None: out.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-out-audit",result["missing_required_evidence"])
            out.write_text("PASS Digital v0.31 U32 OUT register 1024 sequence rows and swapped-bit negative; functional only\n")
            integrated=p.parent/"raster63-digital-out-vga-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated U32 OUT and VGA\n","no test cases given\n"):
                if content is not None: integrated.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-out-vga-audit",result["missing_required_evidence"])
            integrated.write_text("PASS Digital v0.31 integrated U32 OUT and VGA 2048 rows and swapped-bit negative; functional only\n")
            bank=p.parent/"raster63-digital-register-bank-audit.txt"
            for content in (None,"","PASS Digital v0.31 five-register bank\n","no test cases given\n"):
                if content is not None: bank.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-register-bank-audit",result["missing_required_evidence"])
            bank.write_text("PASS Digital v0.31 five-register bank 5120 rows and two functional negatives\n")
            mux=p.parent/"raster63-digital-mux-bank-audit.txt"
            for content in (None,"","PASS Digital v0.31 six-mux register bank\n","no test cases given\n"):
                if content is not None: mux.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-mux-bank-audit",result["missing_required_evidence"])
            mux.write_text("PASS Digital v0.31 six-mux register bank 5120 rows and two functional negatives\n")
            decoder=p.parent/"raster63-digital-decode-bank-audit.txt"
            for content in (None,"","PASS Digital v0.31 registered decoder bank\n","no test cases given\n"):
                if content is not None: decoder.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-decode-bank-audit",result["missing_required_evidence"])
            decoder.write_text("PASS Digital v0.31 registered decoder bank 4608 rows and two functional negatives\n")
            alu=p.parent/"raster63-digital-alu-bank-audit.txt"
            for content in (None,"","PASS Digital v0.31 ALU feedback bank\n","no test cases given\n"):
                if content is not None: alu.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-alu-bank-audit",result["missing_required_evidence"])
            alu.write_text("PASS Digital v0.31 ALU feedback bank 18432 rows and two functional negatives\n")
            pc=p.parent/"raster63-digital-pc-rom-audit.txt"
            for content in (None,"","PASS Digital v0.31 PC ROM\n","no test cases given\n"):
                if content is not None: pc.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-pc-rom-audit",result["missing_required_evidence"])
            pc.write_text("PASS Digital v0.31 PC ROM 3168 rows and two functional negatives\n")
            cpu=p.parent/"raster63-digital-cpu-program-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated CPU program\n","no test cases given\n"):
                if content is not None: cpu.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-cpu-program-audit",result["missing_required_evidence"])
            cpu.write_text("PASS Digital v0.31 integrated CPU program 25344 rows and two interconnect negatives\n")
            sram=p.parent/"raster63-digital-sram-path-audit.txt"
            for content in (None,"","PASS Digital v0.31 SRAM path\n","no test cases given\n"):
                if content is not None: sram.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-sram-path-audit",result["missing_required_evidence"])
            sram.write_text("PASS Digital v0.31 SRAM path 32768 addresses 266408 rows and four functional negatives\n")
            control=p.parent/"raster63-digital-sram-control-audit.txt"
            for content in (None,"","PASS Digital v0.31 SRAM authorization\n","no test cases given\n"):
                if content is not None: control.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-sram-control-audit",result["missing_required_evidence"])
            control.write_text("PASS Digital v0.31 SRAM authorization 29696 rows and three functional negatives\n")
            cpuram=p.parent/"raster63-digital-cpu-sram-audit.txt"
            for content in (None,"","PASS Digital v0.31 CPU SRAM\n","no test cases given\n"):
                if content is not None: cpuram.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-cpu-sram-audit",result["missing_required_evidence"])
            cpuram.write_text("PASS Digital v0.31 CPU SRAM 3721 rows 120 instructions 25 writes 45 read captures and three functional negatives\n")
            phase=p.parent/"raster63-digital-phase-clock-audit.txt"
            for content in (None,"","PASS Digital v0.31 phase PC clock\n","no test cases given\n"):
                if content is not None: phase.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-phase-clock-audit",result["missing_required_evidence"])
            phase.write_text("PASS Digital v0.31 phase PC clock 5208 rows 256 frames and three functional negatives\n")
            clocked=p.parent/"raster63-digital-clocked-cpu-audit.txt"
            for content in (None,"","PASS Digital v0.31 clocked CPU SRAM\n","no test cases given\n"):
                if content is not None: clocked.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-clocked-cpu-audit",result["missing_required_evidence"])
            clocked.write_text("PASS Digital v0.31 clocked CPU SRAM 4202 rows 120 instructions 25 writes 45 read captures and two functional negatives\n")
            reset=p.parent/"raster63-digital-reset-chain-audit.txt"
            for content in (None,"","PASS Digital v0.31 reset chain\n","no test cases given\n"):
                if content is not None: reset.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-reset-chain-audit",result["missing_required_evidence"])
            reset.write_text("PASS Digital v0.31 reset chain 3465 rows 15 interruption cases and three functional negatives\n")
            reset_cpu=p.parent/"raster63-digital-reset-cpu-audit.txt"
            for content in (None,"","PASS Digital v0.31 reset CPU SRAM\n","no test cases given\n"):
                if content is not None: reset_cpu.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-reset-cpu-audit",result["missing_required_evidence"])
            reset_cpu.write_text("PASS Digital v0.31 reset CPU SRAM 2950 rows 82 scheduled instructions 17 writes 29 read captures and two functional negatives\n")
            cpu_vga=p.parent/"raster63-digital-cpu-vga-audit.txt"
            for content in (None,"","PASS Digital v0.31 CPU VGA\n","no test cases given\n"):
                if content is not None: cpu_vga.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-cpu-vga-audit",result["missing_required_evidence"])
            cpu_vga.write_text("PASS Digital v0.31 CPU VGA 2950 rows seven program colors and three functional negatives\n")
            raster=p.parent/"raster63-digital-raster-audit.txt"
            for content in (None,"","PASS Digital v0.31 raster full frame\n","no test cases given\n"):
                if content is not None: raster.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-raster-audit",result["missing_required_evidence"])
            raster.write_text("PASS Digital v0.31 raster full frame 417916 rows and CPU raster 2950 rows four functional negatives\n")
            keyboard=p.parent/"raster63-digital-keyboard-audit.txt"
            for content in (None,"","PASS Digital v0.31 keyboard latch\n","no test cases given\n"):
                if content is not None: keyboard.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-keyboard-audit",result["missing_required_evidence"])
            keyboard.write_text("PASS Digital v0.31 keyboard latch 15360 rows and three functional negatives\n")
            matrix=p.parent/"raster63-digital-keyboard-matrix-audit.txt"
            for content in (None,"","PASS Digital v0.31 keyboard matrix\n","no test cases given\n"):
                if content is not None: matrix.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-keyboard-matrix-audit",result["missing_required_evidence"])
            matrix.write_text("PASS Digital v0.31 keyboard matrix 12672 rows 1152 cases and three functional negatives\n")
            ksel=p.parent/"raster63-digital-ksel-audit.txt"
            for content in (None,"","PASS Digital v0.31 KSEL opcode matrix\n","no test cases given\n"):
                if content is not None: ksel.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-ksel-audit",result["missing_required_evidence"])
            ksel.write_text("PASS Digital v0.31 KSEL opcode matrix 9248 rows 544 cases and three functional negatives\n")
            system=p.parent/"raster63-digital-system-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated system\n","no test cases given\n"):
                if content is not None: system.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-system-audit",result["missing_required_evidence"])
            system.write_text("PASS Digital v0.31 integrated system 6516 rows 198 instructions 30 writes 30 reads and three functional negatives\n")
            interactive=p.parent/"raster63-digital-interactive-audit.txt"
            for content in (None,"","PASS Digital v0.31 manual interactive panel\n","no test cases given\n"):
                if content is not None: interactive.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-interactive-audit",result["missing_required_evidence"])
            interactive.write_text("PASS Digital v0.31 manual interactive panel 72 inputs 203 outputs original regression and VSYNC negative\n")
            frame=p.parent/"raster63-digital-system-frame-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated frame\n","no test cases given\n"):
                if content is not None: frame.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-system-frame-audit",result["missing_required_evidence"])
            frame.write_text("PASS Digital v0.31 integrated frame 1567191 rows 104475 positions 52236 CPU reads 398 VSYNC-low positions and two functional negatives\n")
            rom=p.parent/"raster63-digital-system-rom-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated legacy ROM\n","no test cases given\n"):
                if content is not None: rom.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-system-rom-audit",result["missing_required_evidence"])
            rom.write_text("PASS Digital v0.31 integrated legacy ROM 30786 rows 2048 instructions 4 writes 3 reads and two functional negatives\n")
            keyboard_rom=p.parent/"raster63-digital-system-keyboard-rom-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated tagged keyboard ROM\n","no test cases given\n"):
                if content is not None: keyboard_rom.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-system-keyboard-rom-audit",result["missing_required_evidence"])
            keyboard_rom.write_text("PASS Digital v0.31 integrated tagged keyboard ROM 579591 rows 38635 instructions 32 selections one accepted press overlap blocked and two functional negatives\n")
            sync_rom=p.parent/"raster63-sync-firmware-audit.txt"
            for content in (None,"","PASS sync firmware\n","no test cases given\n"):
                if content is not None: sync_rom.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-sync-firmware-audit",result["missing_required_evidence"])
            # #293: successful script prints hashes after its PASS line.
            sync_log = "PASS sync firmware 104475 abstract phases, 11 actual boot replays, both residues, max 215935 cycles, two negatives\nop 3c1226a6a79e40cf145c44e766bfa7bb56e1eca246eab35d661245062a086287\nimm f831c1c9e521f71837da8bfff51c8df0f170749e2f5e112db0032275fb33fcd1\n"
            sync_rom.write_text(sync_log)
            result=build(needs,["inventory"],root)
            self.assertFalse(result["success"])
            self.assertIn("inventory/raster63-sync-firmware-audit",result["missing_required_evidence"])
            sync_rom.write_text(sync_log+"PASS sync firmware 104475 abstract phases, 11 actual boot replays, both residues, max 215935 cycles, two negatives\n")
            digital_sync=p.parent/"raster63-digital-system-sync-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated synchronized ROM\n","no test cases given\n","PASS Digital v0.31 integrated synchronized ROM 3137301 rows 209149 instructions entry 208950 first OUT at raster origin and two functional negatives\nerror\n"):
                if content is not None: digital_sync.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-system-sync-audit",result["missing_required_evidence"])
            digital_sync.write_text("PASS Digital v0.31 integrated synchronized ROM 3137301 rows 209149 instructions entry 208950 first OUT at raster origin and two functional negatives\n")
            rgb222=p.parent/"raster63-rgb222-firmware-audit.txt"
            for content in (None,"","PASS RGB222\n","PASS RGB222 native firmware 64 colors 6 frames 3 panels 584 OUT sites 3 negatives exact DAC mapping\nerror\n"):
                if content is not None: rgb222.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-rgb222-firmware-audit",result["missing_required_evidence"])
            rgb222.write_text("PASS RGB222 native firmware 64 colors 6 frames 3 panels 584 OUT sites 3 negatives exact DAC mapping\n")
            digital_rgb222=p.parent/"raster63-digital-rgb222-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated RGB222 ROM\n","PASS Digital v0.31 integrated RGB222 ROM 104475 positions 64 colors 80 keyboard samples 80 sample writes and two functional negatives\nerror\n"):
                if content is not None: digital_rgb222.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-rgb222-audit",result["missing_required_evidence"])
            digital_rgb222.write_text("PASS Digital v0.31 integrated RGB222 ROM 104475 positions 64 colors 80 keyboard samples 80 sample writes and two functional negatives\n")
            reliability=p.parent/"raster63-reliability-audit.txt"
            for content in (None,"","PASS 63 IC reliability inventory\n","PASS 63 IC reliability inventory 63 rail contracts 64 reference delta six negatives; physical qualification BLOCKED\nerror\n"):
                if content is not None: reliability.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-reliability-audit",result["missing_required_evidence"])
            reliability.write_text("PASS 63 IC reliability inventory 63 rail contracts 64 reference delta six negatives; physical qualification BLOCKED\n")
            u58_dip=p.parent/"raster63-u58-dip-audit.txt"
            for content in (None,"","PASS U58 DIP feasibility\n","PASS U58 DIP feasibility 19 clock sinks 7 direct FF paths four negatives; replacement BLOCKED\nerror\n"):
                if content is not None: u58_dip.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-u58-dip-audit",result["missing_required_evidence"])
            u58_dip.write_text("PASS U58 DIP feasibility 19 clock sinks 7 direct FF paths four negatives; replacement BLOCKED\n")
            cdc_adapter=p.parent/"raster63-cdc-adapter-audit.txt"
            for content in (None,"","PASS CDC328AD adapter screen\n","PASS CDC328AD adapter screen 19 sinks 7 FF paths 4 load profiles 5 negatives; physical qualification BLOCKED\nerror\n"):
                if content is not None: cdc_adapter.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-cdc-adapter-audit",result["missing_required_evidence"])
            cdc_adapter.write_text("PASS CDC328AD adapter screen 19 sinks 7 FF paths 4 load profiles 5 negatives; physical qualification BLOCKED\n")
            reset_load=p.parent/"raster63-reset-load-audit.txt"
            for content in (None,"","PASS 63 IC reset load screen\n","no test cases given\n"):
                if content is not None: reset_load.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-reset-load-audit",result["missing_required_evidence"])
            reset_load.write_text("PASS 63 IC reset load screen 14 pin contracts 19 RUN_N inputs five negatives; physical qualification BLOCKED\n")
            shutdown=p.parent/"raster63-sram-shutdown-audit.txt"
            for content in (None,"","PASS 63 IC SRAM shutdown screen\n","no test cases given\n"):
                if content is not None: shutdown.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-sram-shutdown-audit",result["missing_required_evidence"])
            shutdown.write_text("PASS 63 IC SRAM shutdown screen 6 topology negatives 8 normal 64 async proxy corners; physical qualification BLOCKED\n")
            power_hold=p.parent/"raster63-power-hold-audit.txt"
            for content in (None,"","PASS 63 IC power hold screen\n","no test cases given\n"):
                if content is not None: power_hold.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-power-hold-audit",result["missing_required_evidence"])
            power_hold.write_text("PASS 63 IC power hold screen 73 rail capacitors 324 proxy corners five topology negatives; physical qualification BLOCKED\n")
            warning_budget=p.parent/"raster63-warning-budget-audit.txt"
            for content in (None,"","PASS 63 IC external warning screen\n","no test cases given\n"):
                if content is not None: warning_budget.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-warning-budget-audit",result["missing_required_evidence"])
            warning_budget.write_text("PASS 63 IC external warning screen 10 net contracts 108 rail corners five leads two targets five negatives; physical qualification BLOCKED\n")
            warning_strict=p.parent/"raster63-warning-strict-audit.txt"
            for content in (None,"","PASS 63 IC original warning window\n","no test cases given\n"):
                if content is not None: warning_strict.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-warning-strict-audit",result["missing_required_evidence"])
            warning_strict.write_text("PASS 63 IC original warning window 108 rail corners five leads six negatives; physical qualification BLOCKED\n")
            supervisor=p.parent/"raster63-supervisor-envelope-audit.txt"
            for content in (None,"","PASS 63 IC supervisor envelope\n","no test cases given\n"):
                if content is not None: supervisor.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-supervisor-envelope-audit",result["missing_required_evidence"])
            supervisor.write_text("PASS 63 IC supervisor envelope 144 design corners six negatives; physical qualification BLOCKED\n")
            dc_source=p.parent/"raster63-dc-source-budget-audit.txt"
            for content in (None,"","PASS 63 IC DC source budget\n","no test cases given\n"):
                if content is not None: dc_source.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-dc-source-budget-audit",result["missing_required_evidence"])
            dc_source.write_text("PASS 63 IC DC source budget 324 design corners six negatives; physical qualification BLOCKED\n")
            pdn=p.parent/"raster63-pdn-audit.txt"
            for content in (None,"","PASS 63 IC PDN screen\n","no test cases given\n"):
                if content is not None: pdn.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-pdn-audit",result["missing_required_evidence"])
            pdn.write_text("PASS 63 IC PDN screen 64 supply pin allocations 216 transient proxies six negatives; physical qualification BLOCKED\n")
            vga_termination=p.parent/"raster63-vga-termination-audit.txt"
            for content in (None,"","PASS 63 IC VGA termination screen\n","no test cases given\n"):
                if content is not None: vga_termination.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-vga-termination-audit",result["missing_required_evidence"])
            vga_termination.write_text("PASS 63 IC VGA termination screen 2048 DC evaluations six negatives; physical qualification BLOCKED\n")
            vga_reflection=p.parent/"raster63-vga-reflection-audit.txt"
            for content in (None,"","PASS 63 IC VGA reflection screen\n","no test cases given\n"):
                if content is not None: vga_reflection.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-vga-reflection-audit",result["missing_required_evidence"])
            vga_reflection.write_text("PASS 63 IC VGA reflection screen 1296 transitions six controls; physical qualification BLOCKED\n")
            vga_rlc=p.parent/"raster63-vga-rlc-audit.txt"
            for content in (None,"","PASS 63 IC VGA RLC screen\n","no test cases given\n"):
                if content is not None: vga_rlc.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-vga-rlc-audit",result["missing_required_evidence"])
            vga_rlc.write_text("PASS 63 IC VGA RLC screen 2592 transitions convergence controls; physical qualification BLOCKED\n")
            vga_driver=p.parent/"raster63-vga-driver-audit.txt"
            for content in (None,"","PASS 63 IC VGA driver DC screen\n","no test cases given\n"):
                if content is not None: vga_driver.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-vga-driver-audit",result["missing_required_evidence"])
            vga_driver.write_text("PASS 63 IC VGA driver DC screen 6144 palette cases six controls; physical qualification BLOCKED\n")
            vga_sync_series=p.parent/"raster63-vga-sync-series-audit.txt"
            for content in (None,"","PASS 63 IC VGA sync series screen\n","no test cases given\n"):
                if content is not None: vga_sync_series.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-vga-sync-series-audit",result["missing_required_evidence"])
            vga_sync_series.write_text("PASS 63 IC VGA sync series screen 216 RC corners six controls; physical qualification BLOCKED\n")
            terminated_vga=p.parent/"raster63-terminated-vga-audit.txt"
            for content in (None,"","PASS 63 IC terminated VGA variant\n","no test cases given\n"):
                if content is not None: terminated_vga.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-terminated-vga-audit",result["missing_required_evidence"])
            terminated_vga.write_text("PASS 63 IC terminated VGA variant exact eight resistor changes three shunts; physical qualification BLOCKED\n")
            esd_vga=p.parent/"raster63-esd-vga-audit.txt"
            for content in (None,"","PASS 63 IC VGA TVS variant\n","no test cases given\n"):
                if content is not None: esd_vga.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-esd-vga-audit",result["missing_required_evidence"])
            esd_vga.write_text("PASS 63 IC VGA TVS variant five diode branches two sync changes; physical qualification BLOCKED\n")
            pth_passives=p.parent/"raster63-pth-passives-audit.txt"
            for content in (None,"","PASS PTH trial 91 footprint changes\n","no test cases given\n"):
                if content is not None: pth_passives.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-pth-passives-audit",result["missing_required_evidence"])
            pth_passives.write_text("PASS PTH trial 91 footprint changes exact connectivity five negatives; physical qualification BLOCKED\n")
            pth_bulk=p.parent/"raster63-pth-bulk-audit.txt"
            for content in (None,"","PASS radial bulk trial\n","no test cases given\n"):
                if content is not None: pth_bulk.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-pth-bulk-audit",result["missing_required_evidence"])
            pth_bulk.write_text("PASS radial bulk trial nine footprint changes exact connectivity six negatives; physical qualification BLOCKED\n")
            axial_panel=p.parent/"keyboard-panel-axial-audit.txt"
            for content in (None,"","PASS axial BAT85S panel\n","no test cases given\n"):
                if content is not None: axial_panel.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/keyboard-panel-axial-audit",result["missing_required_evidence"])
            axial_panel.write_text("PASS axial BAT85S panel 64 paths 20 connector pins four negatives; physical qualification BLOCKED\n")
            to92=p.parent/"keyboard-interface-to92-audit.txt"
            for content in (None,"","PASS TN0702 TO92 interface\n","no test cases given\n"):
                if content is not None: to92.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/keyboard-interface-to92-audit",result["missing_required_evidence"])
            to92.write_text("PASS TN0702 TO92 interface eight row drivers exact pin contract six negatives; physical qualification BLOCKED\n")
            integrated_to92=p.parent/"raster63-pth-to92-audit.txt"
            for content in (None,"","PASS integrated PTH TO92 trial\n","no test cases given\n"):
                if content is not None: integrated_to92.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-pth-to92-audit",result["missing_required_evidence"])
            integrated_to92.write_text("PASS integrated PTH TO92 trial eight MOSFETs exact logical connectivity six negatives; physical qualification BLOCKED\n")
            manifest=p.parent/"raster63-adapter-manifest-audit.txt"
            for content in (None,"","PASS PTH assembly manifest\n","no test cases given\n"):
                if content is not None: manifest.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-adapter-manifest-audit",result["missing_required_evidence"])
            manifest.write_text("PASS PTH assembly manifest 63 ICs 212 board refs 129 panel refs 11 SMD 5 PLCC six negatives; physical qualification BLOCKED\n")
            continuity=p.parent/"raster63-adapter-continuity-audit.txt"
            for content in (None,"","PASS assembly continuity plan\n","no test cases given\n"):
                if content is not None: continuity.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-adapter-continuity-audit",result["missing_required_evidence"])
            continuity.write_text("PASS assembly continuity plan 160 Flash contacts 12 clock contacts 10 TVS paths 5 VGA NC six negatives; physical qualification BLOCKED\n")
            clock_pth=p.parent/"raster63-clock-pth-audit.txt"
            for content in (None,"","PASS clock PTH four changes\n","no test cases given\n"):
                if content is not None: clock_pth.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-clock-pth-audit",result["missing_required_evidence"])
            clock_pth.write_text("PASS clock PTH four changes six negatives; VGA alternatives not selected; physical qualification BLOCKED\n")
            radial_fit=p.parent/"raster63-radial-fit-audit.txt"
            for content in (None,"","PASS radial fit trial\n","no test cases given\n"):
                if content is not None: radial_fit.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-radial-fit-audit",result["missing_required_evidence"])
            radial_fit.write_text("PASS radial fit trial 64 footprint changes 67 matching capacitors five negatives; physical qualification BLOCKED\n")
            u103_hct=p.parent/"raster63-u103-hct-audit.txt"
            for content in (None,"","PASS U103 HCT273 trial\n","no test cases given\n"):
                if content is not None: u103_hct.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-u103-hct-audit",result["missing_required_evidence"])
            u103_hct.write_text("PASS U103 HCT273 trial 63 ICs exact pin delta six negatives; physical qualification BLOCKED\n")
            hc_gate=p.parent/"raster63-hc-gate-audit.txt"
            for content in (None,"","PASS 50 ACT inventory\n","no test cases given\n"):
                if content is not None: hc_gate.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-gate-audit",result["missing_required_evidence"])
            hc_gate.write_text("PASS 50 ACT inventory eight gate packages RGB HC HCT current screen five negatives; physical qualification BLOCKED\n")
            hc_bulk=p.parent/"raster63-hc-bulk-audit.txt"
            for content in (None,"","PASS bulk HC HCT trial\n","no test cases given\n"):
                if content is not None: hc_bulk.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-bulk-audit",result["missing_required_evidence"])
            hc_bulk.write_text("PASS bulk HC HCT trial 50 replacements 63 ICs eight negative controls; electrical qualification BLOCKED\n")
            hc_mixed=p.parent/"raster63-hc-4mhz-audit.txt"
            for content in (None,"","PASS mixed 4MHz trial\n","no test cases given\n"):
                if content is not None: hc_mixed.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-audit",result["missing_required_evidence"])
            hc_mixed.write_text("PASS mixed 4MHz trial 12 IC replacements 63 ICs 262144 raster transitions; electrical qualification BLOCKED\n")
            hc_u213=p.parent/"raster63-hc-4mhz-u213-audit.txt"
            for content in (None,"","PASS mixed 4MHz U213 HCT trial\n","no test cases given\n"):
                if content is not None: hc_u213.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-u213-audit",result["missing_required_evidence"])
            hc_u213.write_text("PASS mixed 4MHz U213 HCT trial 13 replacements 63 ICs six negatives; electrical qualification BLOCKED\n")
            hc_u16=p.parent/"raster63-hc-4mhz-u16-audit.txt"
            for content in (None,"","PASS mixed 4MHz U16 HCT trial\n","no test cases given\n"):
                if content is not None: hc_u16.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-u16-audit",result["missing_required_evidence"])
            hc_u16.write_text("PASS mixed 4MHz U16 HCT trial 14 replacements 63 ICs six negatives; electrical qualification BLOCKED\n")
            hc_u33=p.parent/"raster63-hc-4mhz-u33-audit.txt"
            for content in (None,"","PASS mixed 4MHz U33 HC trial\n","no test cases given\n"):
                if content is not None: hc_u33.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-u33-audit",result["missing_required_evidence"])
            hc_u33.write_text("PASS mixed 4MHz U33 HC trial 15 replacements 63 ICs six negatives; hold qualification BLOCKED\n")
            hc_bulk4=p.parent/"raster63-hc-4mhz-bulk-audit.txt"
            for content in (None,"","PASS bulk 4MHz HC HCT trial\n","no test cases given\n"):
                if content is not None: hc_bulk4.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-bulk-audit",result["missing_required_evidence"])
            hc_bulk4.write_text("PASS bulk 4MHz HC HCT trial 53 HC HCT 63 ICs four Flash grades six negatives; electrical qualification BLOCKED\n")
            hc_selective=p.parent/"raster63-hc-4mhz-selective-audit.txt"
            for content in (None,"","PASS selective 4MHz batch\n","no test cases given\n"):
                if content is not None: hc_selective.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-selective-audit",result["missing_required_evidence"])
            hc_selective.write_text("PASS selective 4MHz batch 35 ACT 18 HC HCT 63 ICs; electrical qualification BLOCKED\n")
            room_timing=p.parent/"raster63-room-timing-audit.txt"
            for content in (None,"","PASS room timing sensitivity\n","no test cases given\n"):
                if content is not None: room_timing.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-room-timing-audit",result["missing_required_evidence"])
            room_timing.write_text("PASS room timing sensitivity 48 scenarios; electrical qualification BLOCKED\n")
            pth_bulk=p.parent/"raster63-hc-4mhz-pth-bulk-audit.txt"
            for content in (None,"","PASS full PTH bulk trial\n","no test cases given\n"):
                if content is not None: pth_bulk.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-pth-bulk-audit",result["missing_required_evidence"])
            pth_bulk.write_text("PASS full PTH bulk trial zero ACT 63 ICs 61 native DIP; electrical qualification BLOCKED\n")
            pth_recovery=p.parent/"raster63-hc-4mhz-pth-recovery-audit.txt"
            for content in (None,"","PASS PTH recovery trial\n","no test cases given\n"):
                if content is not None: pth_recovery.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-pth-recovery-audit",result["missing_required_evidence"])
            pth_recovery.write_text("PASS PTH recovery trial nine ACT 63 ICs 61 native DIP eight negatives; electrical qualification BLOCKED\n")
            vga_simple=p.parent/"raster63-hc-4mhz-pth-vga-simple-audit.txt"
            for content in (None,"","PASS zero ACT zero SMD domestic VGA trial\n","no test cases given\n"):
                if content is not None: vga_simple.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-pth-vga-simple-audit",result["missing_required_evidence"])
            vga_simple.write_text("PASS zero ACT zero SMD domestic VGA trial exact delta eight negatives; electrical qualification BLOCKED\n")
            opcode55=p.parent/"raster63-hc-4mhz-opcode55-audit.txt"
            for content in (None,"","PASS opcode Flash55 socket trial\n","no test cases given\n"):
                if content is not None: opcode55.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-opcode55-audit",result["missing_required_evidence"])
            opcode55.write_text("PASS opcode Flash55 socket trial exact delta phase screen six negatives; electrical qualification BLOCKED\n")
            flash55=p.parent/"raster63-hc-4mhz-flash55-audit.txt"
            for content in (None,"","PASS five Flash55 sockets\n","no test cases given\n"):
                if content is not None: flash55.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-flash55-audit",result["missing_required_evidence"])
            flash55.write_text("PASS five Flash55 sockets 160 pin contracts eight negatives; electrical qualification BLOCKED\n")
            wait_phase=p.parent/"raster63-hc-wait-phase-audit.txt"
            for content in (None,"","PASS six phase wait trial\n","no test cases given\n"):
                if content is not None: wait_phase.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-wait-phase-audit",result["missing_required_evidence"])
            wait_phase.write_text("PASS six phase wait trial exact pin delta ideal control and raster eight negatives; electrical qualification BLOCKED\n")
            wait_sequence=p.parent/"raster63-hc-wait-sequence-audit.txt"
            for content in (None,"","PASS five six phase sequential control trace\n","no test cases given\n"):
                if content is not None: wait_sequence.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-wait-sequence-audit",result["missing_required_evidence"])
            wait_sequence.write_text("PASS five six phase sequential control trace 4096 cycles four negatives; electrical qualification BLOCKED\n")
            speed_screen=p.parent/"raster63-hc-speed-screen-audit.txt"
            for content in (None,"","PASS HC speed screen\n","no test cases given\n"):
                if content is not None: speed_screen.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-speed-screen-audit",result["missing_required_evidence"])
            speed_screen.write_text("PASS HC speed screen 192 cases exact phase and load audit four negatives; electrical qualification BLOCKED\n")
            pc_enable=p.parent/"raster63-hc-pc-enable-screen-audit.txt"
            for content in (None,"","PASS synchronous PC enable screen\n","no test cases given\n"):
                if content is not None: pc_enable.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-pc-enable-screen-audit",result["missing_required_evidence"])
            pc_enable.write_text("PASS synchronous PC enable screen 6144 stable cases four functional negatives; candidate BLOCKED\n")
            pc_aperture=p.parent/"raster63-hc-pc-aperture-audit.txt"
            for content in (None,"","PASS PC advance tag\n","no test cases given\n"):
                if content is not None: pc_aperture.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-pc-aperture-audit",result["missing_required_evidence"])
            pc_aperture.write_text("PASS PC advance tag and six sink aperture screen four negatives; hardware unchanged\n")
            parallel_screen=p.parent/"raster63-parallel-screen-audit.txt"
            for content in (None,"","PASS parallel architecture screen\n","no test cases given\n"):
                if content is not None: parallel_screen.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-parallel-screen-audit",result["missing_required_evidence"])
            parallel_screen.write_text("PASS parallel architecture screen real diagnostic trace and SRAM pin audit; hardware unchanged\n")
            alu4_bank=p.parent/"raster60-alu4-bank-audit.txt"
            for content in (None,"","PASS 60 IC four bank ALU\n","no test cases given\n"):
                if content is not None: alu4_bank.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster60-alu4-bank-audit",result["missing_required_evidence"])
            alu4_bank.write_text("PASS 60 IC four bank ALU exact pin delta legacy ROM audit four negatives; electrical qualification BLOCKED\n")
            pipeline_hold=p.parent/"raster63-pipeline-hold-audit.txt"
            for content in (None,"","PASS PC IR bidirectional hold\n","no test cases given\n"):
                if content is not None: pipeline_hold.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-pipeline-hold-audit",result["missing_required_evidence"])
            pipeline_hold.write_text("PASS PC IR bidirectional hold and write tag screen four negatives; pipeline electrical qualification BLOCKED\n")
            autonomous=p.parent/"raster63-autonomous-video-audit.txt"
            for content in (None,"","PASS autonomous video\n","no test cases given\n"):
                if content is not None: autonomous.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-autonomous-video-audit",result["missing_required_evidence"])
            autonomous.write_text("PASS autonomous video address mapping and three-package ownership screen; electrical qualification BLOCKED\n")
            isolation=p.parent/"raster63-video-isolation-audit.txt"
            for content in (None,"","PASS wide video address\n","no test cases given\n"):
                if content is not None: isolation.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-video-isolation-audit",result["missing_required_evidence"])
            isolation.write_text("PASS wide video address isolation and dual port collision screen; electrical qualification BLOCKED\n")
            retime=p.parent/"raster63-video-retime-audit.txt"
            for content in (None,"","PASS raster only retiming\n","no test cases given\n"):
                if content is not None: retime.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-video-retime-audit",result["missing_required_evidence"])
            retime.write_text("PASS raster only retiming and output selection screen; electrical qualification BLOCKED\n")
            phase_contract=p.parent/"raster63-video-phase-contract-audit.txt"
            for content in (None,"","PASS physical raster phase\n","no test cases given\n"):
                if content is not None: phase_contract.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-video-phase-contract-audit",result["missing_required_evidence"])
            phase_contract.write_text("PASS physical raster phase and registered SRAM window contract; electrical qualification BLOCKED\n")
            turnaround=p.parent/"raster63-video-turnaround-audit.txt"
            for content in (None,"","PASS video SRAM turnaround\n","no test cases given\n"):
                if content is not None: turnaround.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-video-turnaround-audit",result["missing_required_evidence"])
            turnaround.write_text("PASS video SRAM turnaround contract screen; electrical qualification BLOCKED\n")
            alu4_pipeline=p.parent/"raster63-alu4-pipeline-audit.txt"
            for content in (None,"","PASS 63 IC pipeline\n","no test cases given\n"):
                if content is not None: alu4_pipeline.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-alu4-pipeline-audit",result["missing_required_evidence"])
            alu4_pipeline.write_text("PASS 63 IC pipeline pin plan retirement and branch bubbles four negatives; electrical qualification BLOCKED\n")
            logic_alu=p.parent/"raster63-logic-alu-audit.txt"
            for content in (None,"","PASS logic ALU\n","no test cases given\n"):
                if content is not None: logic_alu.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-logic-alu-audit",result["missing_required_evidence"])
            logic_alu.write_text("PASS logic ALU three candidates exhaustive vectors four negatives; hardware unchanged\n")
            discrete_nand=p.parent/"raster64-discrete-nand-audit.txt"
            for content in (None,"","PASS nand discrete HC ALU\n","no test cases given\n"):
                if content is not None: discrete_nand.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster64-discrete-nand-audit",result["missing_required_evidence"])
            discrete_nand.write_text("PASS nand discrete HC ALU exact connectivity and exhaustive arithmetic; electrical qualification BLOCKED\n")
            mouser=p.parent/"raster64-mouser-audit.txt"
            for content in (None,"","PASS 64 IC Mouser\n","no test cases given\n","PASS 64 IC Mouser oscillator VGA exact pin delta seven negatives; electrical and physical qualification BLOCKED\nextra\n"):
                if content is not None: mouser.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster64-mouser-audit",result["missing_required_evidence"])
            mouser.write_text("PASS 64 IC Mouser oscillator VGA exact pin delta seven negatives; electrical and physical qualification BLOCKED\n")
            self.assertNotIn("inventory/raster64-mouser-audit",build(needs,["inventory"],root)["missing_required_evidence"])
            mult=p.parent/"raster64-mult-audit.txt"
            marker="PASS Mult 64 procurement matrix topology and differential screens; electrical qualification BLOCKED"
            for content in (None,"","PASS Mult 64\n","no test cases given\n",marker+"\nextra\n"):
                if content is not None: mult.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster64-mult-audit",result["missing_required_evidence"])
            mult.write_text(marker+"\n")
            self.assertNotIn("inventory/raster64-mult-audit",build(needs,["inventory"],root)["missing_required_evidence"])
            for trial in ("documented","act-rejected"):
                key=f"raster64-mult-{trial}-audit"
                variant=p.parent/(key+".txt")
                marker=f"PASS {trial} trial exact MPN-only BOM delta, 64 ICs, unchanged 1418 endpoints; NOT approved"
                for content in (None,"","PASS trial\n",marker+"\nextra\n"):
                    if content is not None: variant.write_text(content)
                    self.assertIn("inventory/"+key,build(needs,["inventory"],root)["missing_required_evidence"])
                variant.write_text(marker+"\n")
                self.assertNotIn("inventory/"+key,build(needs,["inventory"],root)["missing_required_evidence"])
            discrete_both=p.parent/"raster65-discrete-alu-audit.txt"
            for content in (None,"","PASS both discrete HC ALU\n","no test cases given\n"):
                if content is not None: discrete_both.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster65-discrete-alu-audit",result["missing_required_evidence"])
            discrete_both.write_text("PASS both discrete HC ALU exact connectivity and exhaustive arithmetic; electrical qualification BLOCKED\n")
            discrete_digital=p.parent/"raster-discrete-alu-digital-audit.txt"
            for content in (None,"","PASS Digital discrete HC ALU\n","no test cases given\n"):
                if content is not None: discrete_digital.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster-discrete-alu-digital-audit",result["missing_required_evidence"])
            discrete_digital.write_text("PASS Digital discrete HC ALU integrated unchanged-oracle replay; electrical qualification BLOCKED\n")
            discrete_timing=p.parent/"raster-discrete-alu-timing-audit.txt"
            for content in (None,"","PASS discrete HC ALU comparative timing\n","no test cases given\n"):
                if content is not None: discrete_timing.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster-discrete-alu-timing-audit",result["missing_required_evidence"])
            discrete_timing.write_text("PASS discrete HC ALU comparative timing and topology screen; electrical qualification BLOCKED\n")
            hc_firmware=p.parent/"raster63-hc-4mhz-firmware-audit.txt"
            for content in (None,"","PASS 4MHz sync diagnostic\n","no test cases given\n"):
                if content is not None: hc_firmware.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-hc-4mhz-firmware-audit",result["missing_required_evidence"])
            hc_firmware.write_text("PASS 4MHz sync diagnostic 66675 phases 11 boots two frames 64 colors four negatives; production firmware BLOCKED\n")
            digital_4mhz=p.parent/"raster63-digital-4mhz-audit.txt"
            for content in (None,"","PASS Digital v0.31 integrated 4MHz diagnostic\n","no test cases given\n"):
                if content is not None: digital_4mhz.write_text(content)
                result=build(needs,["inventory"],root)
                self.assertFalse(result["success"])
                self.assertIn("inventory/raster63-digital-4mhz-audit",result["missing_required_evidence"])
            digital_4mhz.write_text("PASS Digital v0.31 integrated 4MHz diagnostic 66675 positions 64 colors 133350 boot cycles two functional negatives; electrical qualification BLOCKED\n")
            self.assertTrue(build(needs,["inventory"],root)["success"])
            needs["inventory"]["result"]="failure"
            self.assertFalse(build(needs,["inventory"],root)["success"])

if __name__=="__main__": unittest.main()
