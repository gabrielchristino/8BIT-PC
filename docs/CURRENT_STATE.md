# Estado atual — 2026-12-01
Branch rev10/development. Baseline de evidência 6978f37bebf0656c02ec2f91e8f8ea36a6e78406. Última consulta: integração teclado CPU aprovada (46752516209), reset, skew, assimetria, combinado e diagnóstico aprovados; inventário e digital ainda sem conclusão naquela consulta. Reconsultar antes de agir.
BOM oficial núcleo 49 CIs. Candidato teclado +2. Sem alteração de esquemático nesta rodada. Fabricação bloqueada.
## Próxima tarefa
1. Conferir todos os resultados do HEAD e os logs, incluindo falhas exploratórias.
2. Qualificar HC4051/HC4067 com datasheets oficiais de fabricantes e MPN DIP/SOIC. Modelar pior caso de múltiplas teclas e pull-ups paralelos, corrente, R_on, contato, fuga, RC, limiares ACT e necessidade de Schmitt/sincronizador. Testar transições durante scan e recuperação; não pressupor estabilidade de toda matriz.
3. Executar scan com modelos atrasados e sincronização IN; testar preservação de MAR/ACC/OPB ou definir ABI de clobber e rotina chamadora. Área scratch reservada; não alegar que toda SRAM foi testada.
4. Medir coexistência com VGA, testar 125/250/500 Hz e considerar bitmap de 8 bytes apenas se vantajoso.
Não avançar para fabricação. Atualizar este arquivo e log com evidências após cada rodada.

## Pipeline modular
Baseline 2bab011: 7/7 workflows disparados concluídos com sucesso. Migração para orquestrador único, 10 módulos reutilizáveis; validação da nova infraestrutura pendente. Próxima tarefa: conferir execução completa e seleção parcial antes de retomar elétrica do teclado.

Run 46758044235, SHA 6c9f095: 16/16 jobs, 10/10 módulos, consolidação success true, 15 artefatos. Seleção automática conservadora implementada; próxima execução valida seletor e regressão completa; teste parcial real ainda pendente. Fabricação bloqueada.

Run 46760072795: 16/16 jobs, 8/8 planner tests, success=true, full_regression=true. Next isolated keyboard change tests parallel pull-up loading and single pull-up candidate; only keyboard and keyboard-core expected. Analog values hypothetical, qualification pending.

Run 46762450777 (1b0854b): seleção parcial real aprovada, keyboard e keyboard-core success, oito módulos skipped, consolidação success=true/full_regression=false. 272 cenários CPU e 17408 escritas; dois testes resistivos passaram. Próximo: qualificar multiplexadores por datasheets e avaliar pull-up único, fugas, capacitância e sincronização. Sem autorização de fabricação.

Single pull-up corner screening added to keyboard test. TI HC4051/4067 full-range RON 225 ohm each at 4.5 V, -40..85 C, 1 mA; HCT14 falling threshold minimum 0.5 V and rising max 2.1 V across 4.5/5.5 V. Candidate 15k alongside 10k; no selection until CI and physical leakage/contact/capacitance measurement. Two inverters preserve active-low. No schematic change.

Run 46764879394 passed 2/10 modules, 69 seconds. RC sweep 59/135 pass: 0,15,16,16,12 of 27. Added lumped charge sharing screen; 15k and 22k remain candidates, no physical qualification. Next dynamic scan/synchronizer and actual membrane measurements.

Run 46766595964 (7292eab) passed in 72 s, 2 modules, 8 skipped, success=true/full_regression=false. Worst lumped charge-sharing recovery 49.83/77.13/118.42 us for 10/15/22k respectively. Next: dynamic scan and synchronizer, explicit capacitance/contact/leakage budgets and CPU/video scheduling. No resistor approved.

Optimized instruction-level scan candidate uses MAR_L=128+k for both selection and storage (upper two bits ignored). 194 vs 258 instructions; 64 vs 128 MAR_L writes. Existing RTL integration unchanged; new candidate not yet tested in RTL. Added blocking wait budget using previous modeled recovery and hypothetical two-cycle synchronization allowance. No VGA qualification.

Run 46767931014 (d8040a4) success; individual evidence not yet inspected. Consolidator v1 embeds current-run textual artifacts (256 KiB/file cap, explicit truncation), retains module gates, requires keyboard evidence, writes JSON and Markdown. Other module evidence contracts and structured metrics/durations pending. No fabrication approval. Full regression expected for infrastructure change.

Candidate mechanical 8x8 keyboard: isolated functional model only. One-hot KSEL candidate opcode 0x20 replaces OPB immediate alias (0x00 preserved); audit ROMs before ISA change. Ideal directional diode model, all 256 masks including invalid multi-row OR, reset and two-stage sample latency, independent five-frame debounce and exhaustive bitmap packing 0–4 keys. CI pending. No actual RTL, analog timing, metastability, VGA or manufacturing qualification. Membrane baseline preserved. Next: ROM audit, exclusive hardware decode and actual RTL integration; verify gate drive and diode corners.

Run 46878881494: keyboard and keyboard-core success, eight skipped; new Python tests 5/5 in 2.278s, 679121 ideal bitmap cases, 256 masks. Added isolated functional Verilog KSEL control wrapper and two-stage input sampling, comparison against original destination/jump control for 64 opcodes and both ACC sign states, 256 masks and reset; committed/generated active ROM alias audit. CI pending. Not full CPU integration: SRAM authorization, native scan, physical clock decode and video still pending. No fabrication approval.

Run 46881905526 failed: matrix passed; legacy core 272 cases/17408 writes passed; committed and generated ROM active banks each zero KSEL alias hits. Candidate RTL did not elaborate: missing act08/act00 definitions. Add logic_buffers.v to compile list, no test changes. Re-run pending; fabrication blocked.

Run 46894064055 passed keyboard-core only: 128 opcode/sign cases, 256 masks and synchronizer values, reset, zero alias hits in both ROMs, legacy 272 cases/17408 writes. Added separate full functional core/bus candidate with 8-bit IN and KSEL; native scan ROM uses all-off then one-hot, 64 wait slots, eight scratch writes, 68 cases, 8us inertial delay proxy. Checks final OUT/OPB/KSEL and 256 SRAM bytes, not continuous VGA or all SRAM. CI pending. No original RTL or schematic change; no fabrication approval.

Run 46910392226 passed: integrated 68 cases/544 writes, 8us inertial input proxy; legacy 272 cases/17408 writes, KSEL control and ROM audit passed. Added dynamic row changes 500ns after selection, five external RUN abort phases during first row before writes, and complete restart with scratch guards. CI pending. Not reset-drain validation, near-sample bounce, physical timing or VGA coexistence. Original core unchanged; fabrication blocked.

Run 46921562395 passed dynamic eight rows, five RUN abort phases and restart. Added candidate VGA ROM patch replacing only idle slots in shared three-line routines, 8 row reads with >=55 cycles select-to-read, restores MAR_L for return. Separate unmodified ROM reference core; proposed 210000 cycle PC/OUT comparison and bitmap/guard checks. CI pending; no physical timing or full regression qualification. Fabrication blocked.


2026-12-02: User approved replacing membrane 4x16 with 64 mechanical keys, electrical 8x8 matrix and conventional staggered physical QWERTY layout (not an 8x8 physical grid). Exact key mapping and diode/electrical qualification pending. Preserve legacy regression only. Run 46925692130 (9b2753c) failed at bitmap cycle 1199 row 0; prior scan/control/dynamic tests passed. Source inspection identifies MAR_H retained from VGA routine page, so candidate scratch writes target wrong SRAM page. Candidate patch clears MAR_H in an idle slot before scan; original return sequence preserved. Test adds write address checks, counts and all 32768-byte guard. CI pending; no fabrication approval.


Run 46928919403 (48d8e11) confirmed from job logs: 210000 PC/OUT cycles, 349 bitmap checks, 2800 keyboard writes, 350 return writes, full 32 KiB final guard; legacy 272 cases/17408 writes and KSEL 68 cases/544 writes, dynamic/reset passed. Two modules selected, eight skipped, consolidate success. Fixed MAR_H defect; no electrical qualification. Next candidate low-side 2N7002, BAT54 diode per key, HCT14 column inverter, ACT273 KSEL. Official manufacturer references: https://www.diodes.com/part/view/2N7002 ; https://www.nexperia.com/product/BAT54 ; https://www.ti.com/product/SN74HCT14 ; https://www.ti.com/product/CD74ACT273 . Added illustrative DC/RC sensitivity tests, NOT datasheet-guaranteed bounds: assumed diode Vf, leakage, MOSFET resistance, contact, capacitance; HCT14 threshold screen 0.5/2.1 V with 0.1/0.2 V margins; 8 us release budget, not full timing closure. 600 cycles = 96us per scan at 6.25MHz; five scans only 480us, debounce must use time-based policy. No component or resistor selected; CI pending. Need temperature-dependent diode curves/bounds, floating row dynamics, gate/reset behavior, switch/contact and cable capacitance, fall time and full timing before schematic promotion. Fabrication blocked.
