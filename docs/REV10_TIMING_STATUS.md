# Rev10 timing status — 2026-12-01

## Verified simulation results
- Run 46634340356: eight hold scenarios, 210000 cycles each, 56777 writes each; 1/5/10/20 ns hold checks passed in medium/high illustrative profiles. Negative 1000 ns detected violations.
- Run 46638119037: four asymmetric driver profiles, 2000 cycles and 539 writes each, zero overlap events; negative profile 718 overlap events.
- Run 46640581061: seven of eight skew profiles passed independent CPU trace. Profile 0:3:6 failed at sample 18 ns.
- Run 46646854053: same profile passed at samples 20/22/26/30 ns; 18 ns reproduced failure. Evidence of observation-window issue, not physical signoff.
- Run 46659382702: nine delayed reset profiles, five phases each, passed. Single test ROM and stored location; external POR, no power loss model.

## Remaining gates
- Reconcile exact component datasheet limits, loading, voltage and temperature. LVTH244 electrical behavior is not modeled.
- Verify reset timing across asynchronous request offsets and different data/address patterns.
- Combine asymmetric driver timing with clock skew and full trace comparison.
- Physical clock distribution, decoupling, DQ loading and breadboard measurements.
- Keyboard 4x16 and VGA RGB332 are not yet integrated in this revision.
- Do not release fabrication on these simulations alone. Retain 6.25 MHz as target, not guaranteed operating frequency.

## 2026-12-03 — integração 70 CIs aprovada; auditoria de carga e reset real
Run 47191799491 tentativa 1 falhou na instalação KiCad 9.0.9 por HTTP503/remote closed (exit100), sem execução de inventory. Tentativa 2 mesmo SHA ffda88857c49fbebbe501f8393c8de60f86733b0: 17/17 jobs success, consolidação SHA exato, todos onze módulos selecionados. Inventory 144570988111: ERC0, 70 CIs/222 refs/84 caps, delta de pinos e U47 preservado, oito negativos de conectividade, replay físico por pinos XML+ROM 209000 posições+200 POR, nove negativos detectados, BOM e tar exportados. Aprovação lógica, não elétrica. Novo auditor de fanout lê os dois XML reais, exige ownership e deltas exatos para PH1/3/4, FRAME, POR/local POR, clocks e resets do raster; FRAME +U208.3, H_CLK -U208.3, RELEASE +U213.11, RST_C +U213.1; demais endpoints iguais. Relata cada sink, capacitância e hipótese; ACT161/273 10pF de referência; demais ACT/HCT 8pF proxy, desconhecidos/probes 10pF proxy, PCB10pF não extraído. Referência 50pF não é máximo absoluto. Esperado H30/V40/release36/RST_A40/RST_B38/RST_C44pF; FRAME +8pF; valores globais a medir no XML. Quatro mutações de clock/reset. Novo risco: U202B libera reset de U213 a partir do MESMO flanco RELEASE_CLK; recuperação até próximo PH1 não prova removal no flanco atual. Valores anteriores TI ACT74 min3/max13ns, ACT244 min1.5/max10ns, ACT273 removal2ns; 2.5ns skew local e reserva1ns => removal condicional -1ns; próximo PH1 126.5ns; primeiro PH4 após PH1 40.7ns recuperação ACT161 (5.3ns); INIT próximo FRAME 78ns janela antes de recovery FF não especificado no modelo. Min a CL referência não garantido em carga real. Manter bloqueio explícito; não confundir teste que identifica risco com aprovação. Alternativas futuras: liberação de MR em outra fase ou redistribuição de reset com FF livre, sem aumentar CI se possível; antes verificar endpoints reais, FRAME e skew, evitar acoplamento SRAM. Nenhuma mudança de esquema/ROM/RTL/BOM nesta rodada; 70 CIs candidato principal de integração, 69 referência preservada. Script novo não executado localmente; CI pendente. DAC, ABI, armazenamento e qualificação física continuam abertos; fabricação bloqueada.
