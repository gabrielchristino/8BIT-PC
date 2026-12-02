# Diário de engenharia
## 2026-12-01 — consolidação inicial
Base 6978f37. Criados documentos de continuidade sem alterar hardware ou testes. Evidências recentes: 46746997970 (matriz), 46750233336 (scan e RC), 46752516209 (integração Verilog, quatro perfis aprovados). Histórico anterior preservado em REV10_ENGINEERING.md, REV10_MEMORY.md, REV10_TIMING_STATUS.md e PROCUREMENT_BR.md; commits e logs do GitHub são fonte primária. Consolidação não é transcrição integral das conversas; decisões históricas ainda devem ser auditadas contra fontes quando necessário. Próxima etapa em CURRENT_STATE.md.

## Pipeline modular — 2026-12-01
Falha de processo: sete commits de documentação dispararam regressões redundantes. Correção: orquestrador único com paths-ignore, módulos workflow_call e execução manual, seleção explícita e relatório por SHA. Nenhum teste removido. Validação da migração pendente. Nenhum agente externo configurado.

Run 46758044235 confirmou migração modular. Limitação: todo push técnico ainda disparava tudo. Adicionado seletor por diff e testes unitários, fallback completo para caminhos desconhecidos/base ausente. Sem alteração de hardware. Pendente comprovação de execução parcial real.

Run 46760072795 passed planner and full regression. Added keyboard-only resistive screening for shared row switch under 1–16 parallel pull-ups, positive and negative cases. This also exercises real partial pipeline selection. No hardware decision yet.

Run 46762450777 confirmou seleção automática parcial de 2/10 módulos. Oito skipped, nenhum erro, consolidação correta. Modelo hipotético de pull-ups paralelos ultrapassa 0,8 V a partir de dez teclas na mesma linha; não é limite físico qualificado. Próxima etapa: dados reais dos componentes.

Reviewed TI SCHS122O, SCHS209D and SCLS225G. HCT14 hysteresis falling threshold 0.5 V requires stronger low-level margin than prior 0.8 V assumption. Added 135 scenario RC screen plus positive/negative assertions. Leakage is assumed aggregate, not datasheet-guaranteed; floating channel charge sharing, switch transients, synchronizer and physical testing remain. Sources https://www.ti.com/lit/ds/symlink/cd74hc4051.pdf https://www.ti.com/lit/ds/symlink/cd74hc4067.pdf https://www.ti.com/lit/ds/symlink/sn74hct14.pdf

Reopened TI datasheets SCHS122O pp9-10, SCHS209D p7, SCLS225G p5. Confirmed 225 ohm full-range each at 4.5V/1mA/-40..85C; leakage 4051 eight-channel test ±2uA, 4067 disabled ±8uA, HCT14 input ±1uA; conditions differ, no guaranteed aggregate from sum. 15k failures: low only6, time only2, both3; 22k low2,time8,both1. Added charge-sharing lumped model: opposite initial rails, 1/4/16 branches, no injection or distributed RC, stress negative. Sources linked above. No hardware approval.

Run 46766595964: charge-sharing recovery and envelope assertions passed; worst modeled recovery 49.83 us (10k), 77.13 us (15k), 118.42 us (22k). All exceed 20 us stress target. These are hypothetical lumped models, not measured bounds. 125 scans/s gives 125 us average per key before overhead; no qualification implied. CPU integration 272 cases/17408 writes passed.

Re-reviewed scan code and electrical models. Alias scratch address 0x80+k selects same key as k; eliminate redundant MAR_L write. Added equivalence tests for empty, all singles, all pairs, ghost triple and all keys; compare entire 256-byte modeled RAM. Blocking wait budget exposes CPU cost. Charge-sharing model is lumped stress, not a physical bound; need topology-aware dynamic model and independent selection register comparison. No schematic changes.

Run 46767931014 (d8040a4) success; individual evidence not yet inspected. Consolidator v1 embeds current-run textual artifacts (256 KiB/file cap, explicit truncation), retains module gates, requires keyboard evidence, writes JSON and Markdown. Other module evidence contracts and structured metrics/durations pending. No fabrication approval. Full regression expected for infrastructure change.

Candidate mechanical 8x8 keyboard: isolated functional model only. One-hot KSEL candidate opcode 0x20 replaces OPB immediate alias (0x00 preserved); audit ROMs before ISA change. Ideal directional diode model, all 256 masks including invalid multi-row OR, reset and two-stage sample latency, independent five-frame debounce and exhaustive bitmap packing 0–4 keys. CI pending. No actual RTL, analog timing, metastability, VGA or manufacturing qualification. Membrane baseline preserved. Next: ROM audit, exclusive hardware decode and actual RTL integration; verify gate drive and diode corners.

Run 46878881494: keyboard and keyboard-core success, eight skipped; new Python tests 5/5 in 2.278s, 679121 ideal bitmap cases, 256 masks. Added isolated functional Verilog KSEL control wrapper and two-stage input sampling, comparison against original destination/jump control for 64 opcodes and both ACC sign states, 256 masks and reset; committed/generated active ROM alias audit. CI pending. Not full CPU integration: SRAM authorization, native scan, physical clock decode and video still pending. No fabrication approval.

Run 46881905526 failed: matrix passed; legacy core 272 cases/17408 writes passed; committed and generated ROM active banks each zero KSEL alias hits. Candidate RTL did not elaborate: missing act08/act00 definitions. Add logic_buffers.v to compile list, no test changes. Re-run pending; fabrication blocked.

Run 46894064055 passed keyboard-core only: 128 opcode/sign cases, 256 masks and synchronizer values, reset, zero alias hits in both ROMs, legacy 272 cases/17408 writes. Added separate full functional core/bus candidate with 8-bit IN and KSEL; native scan ROM uses all-off then one-hot, 64 wait slots, eight scratch writes, 68 cases, 8us inertial delay proxy. Checks final OUT/OPB/KSEL and 256 SRAM bytes, not continuous VGA or all SRAM. CI pending. No original RTL or schematic change; no fabrication approval.

Run 46910392226 passed: integrated 68 cases/544 writes, 8us inertial input proxy; legacy 272 cases/17408 writes, KSEL control and ROM audit passed. Added dynamic row changes 500ns after selection, five external RUN abort phases during first row before writes, and complete restart with scratch guards. CI pending. Not reset-drain validation, near-sample bounce, physical timing or VGA coexistence. Original core unchanged; fabrication blocked.

Run 46921562395 passed dynamic eight rows, five RUN abort phases and restart. Added candidate VGA ROM patch replacing only idle slots in shared three-line routines, 8 row reads with >=55 cycles select-to-read, restores MAR_L for return. Separate unmodified ROM reference core; proposed 210000 cycle PC/OUT comparison and bitmap/guard checks. CI pending; no physical timing or full regression qualification. Fabrication blocked.
