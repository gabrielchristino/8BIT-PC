# Evidências e limites
## CPU e PCB
Rev9 ERC zero violações; DRC anterior 208 violações e 499 conexões faltantes (run 46525559565, consultar artefatos). Não liberado para fabricação. Inventário 49 CIs, 59 capacitores, 5 resistores, 8 conectores, 1 XO (run 46526761342). Ver REV10_TIMING_STATUS.md para evolução. Regressão original e stress de 210000 ciclos, 350/56777 escritas; LUT ADD/NAND exaustiva. Reset, barramento, clock skew, atrasos combinados e hold explorados. Run 46737873434: perfil refinado buffer_on 20–23 ns passa, 24–25 ns falha esperada em setup; 21 baterias reset (105 casos) passam. São modelos, não margens garantidas de hardware. Alguns workflows exploratórios permitem falhas: ler logs, não apenas conclusão.
## Teclado
Run [46746997970](https://github.com/gabrielchristino/8BIT-PC/actions/runs/46746997970): 679121 combinações estáticas 0–4 teclas; ghosting 0 para 0–2, 2880/41664 para 3, 126720/635376 para 4; todos os casos com ghosting detectados no modelo. 9 grupos Python aprovados.
Run [46750233336](https://github.com/gabrielchristino/8BIT-PC/actions/runs/46750233336): 11 grupos Python aprovados; 258 instruções, 64 bytes scratch, 41,28 us ideal a 6,25 MHz. Esperas 0/8/32/64/128 ciclos por tecla: 258/770/2306/4354/8450 ciclos. RC hipotético: 23/36 passam (4,7k 6/12; 10k 9/12; 22k 8/12). Não é modelo completo da matriz: faltam múltiplos pull-ups em paralelo, fuga, resistência de contato, capacitância, tolerância, limiares e transientes.
Run [46752516209](https://github.com/gabrielchristino/8BIT-PC/actions/runs/46752516209), SHA 6978f37: logs confirmam 68 casos por perfil, 4352 escritas por perfil, quatro perfis (0/0ns, 8/1000ns, 32/4000ns, 64/8000ns), total 272 casos e 17408 escritas. Verilog integrado funcional com ROM real de teste; entrada recebe bitmap observado pré-calculado e atraso proxy, não circuito analógico. Confere 256 bytes por caso, não toda SRAM. Não testa sincronizadores reais, preservação de registradores, vídeo nem atrasos de portas nesta bateria.

Pipeline modular: run 46758044235, SHA 6c9f095, 16/16 jobs, 10/10 módulos, relatório artefato 15545523929, success true. Não equivale a qualificação elétrica. Seleção automática v2 ainda não validada em execução real.

Run 46760072795 (cd51f43): all 16 jobs and eight planner unit tests passed; full_regression=true. Partial real execution pending.

Run 46762450777: planner, keyboard, keyboard-core e consolidate success; oito módulos skipped. success=true, full_regression=false. Quatro perfis de 68 casos e 4352 escritas cada. Testes parallel_pullups e single_pullup_candidate passaram; resistências hipotéticas.

Run 46764879394 success=true/full_regression=false, 2 modules, 272 CPU cases/17408 writes. RC sweep 59/135 nominal hypothetical combinations pass; not qualification. Charge-sharing model added, results pending CI.

Run 46766595964: keyboard and keyboard-core success, eight skipped, consolidation success=true/full_regression=false. ChargeSharing test_envelope and test_recovery passed; worst modeled recovery 49.83/77.13/118.42 us. Four CPU profiles passed 68 cases each. No physical qualification.

Run 46878881494: keyboard and keyboard-core success, eight skipped; new Python tests 5/5 in 2.278s, 679121 ideal bitmap cases, 256 masks. Added isolated functional Verilog KSEL control wrapper and two-stage input sampling, comparison against original destination/jump control for 64 opcodes and both ACC sign states, 256 masks and reset; committed/generated active ROM alias audit. CI pending. Not full CPU integration: SRAM authorization, native scan, physical clock decode and video still pending. No fabrication approval.

Run 46881905526 failed: matrix passed; legacy core 272 cases/17408 writes passed; committed and generated ROM active banks each zero KSEL alias hits. Candidate RTL did not elaborate: missing act08/act00 definitions. Add logic_buffers.v to compile list, no test changes. Re-run pending; fabrication blocked.

Run 46894064055 passed keyboard-core only: 128 opcode/sign cases, 256 masks and synchronizer values, reset, zero alias hits in both ROMs, legacy 272 cases/17408 writes. Added separate full functional core/bus candidate with 8-bit IN and KSEL; native scan ROM uses all-off then one-hot, 64 wait slots, eight scratch writes, 68 cases, 8us inertial delay proxy. Checks final OUT/OPB/KSEL and 256 SRAM bytes, not continuous VGA or all SRAM. CI pending. No original RTL or schematic change; no fabrication approval.

Run 46910392226 passed: integrated 68 cases/544 writes, 8us inertial input proxy; legacy 272 cases/17408 writes, KSEL control and ROM audit passed. Added dynamic row changes 500ns after selection, five external RUN abort phases during first row before writes, and complete restart with scratch guards. CI pending. Not reset-drain validation, near-sample bounce, physical timing or VGA coexistence. Original core unchanged; fabrication blocked.

Run 46921562395 passed dynamic eight rows, five RUN abort phases and restart. Added candidate VGA ROM patch replacing only idle slots in shared three-line routines, 8 row reads with >=55 cycles select-to-read, restores MAR_L for return. Separate unmodified ROM reference core; proposed 210000 cycle PC/OUT comparison and bitmap/guard checks. CI pending; no physical timing or full regression qualification. Fabrication blocked.
