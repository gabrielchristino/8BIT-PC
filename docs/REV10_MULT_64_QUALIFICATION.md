# ISA-1 — Triagem em lote Mult Comercial (2026-12-16)

Referência selecionada: #377, 64 CIs, quatro Flash SST39SF020A-55-4I-NHE, clock 20 MHz/CPU 4 MHz, RGB222, teclado 8×8. HEAD inicial 73e5e092d3e918504909ba13ef8b9ca6607d7540. Última regressão #379 (49873003013 / e136fafe73246afe1a233bdc8c6d23613a48ef56), 18/18 jobs, 1060 evidências, sem ausentes, fabricação bloqueada. Não substituir BOM, referência, firmware, ISA, clock ou proteções; não comprar automaticamente. A solicitação mais recente combina Mult e Mouser para reduzir custo entregue, FB Componentes aguardando cotação.

## Lista comercial e decisão

[Manifesto comercial JSON](REV10_MULT_64_CART.json) preserva os 21 links, os 17 grupos sem duplicação, fabricantes anunciados, MPNs de referência e candidatos, quantidade, DIP e referências instaladas. Dados de carrinho/estoque fornecidos pelo usuário, não conferência de estoque ou autenticidade: 13/68 unidades R$215,25 (PIX R$193,73 sem frete); 3/13 reposição; U51 1/2 em estudo. Total 17/83; 57 CIs instalados de lógica, 7 especializados fora deste lote. Quantidade comercial de HCT153 e HC161 acima da reserva mínima é deliberada. Nenhuma compra.

| Modelo | Qtde | Resultado do primeiro lote |
|---|---:|---|
| HC161 LGS | 10 | GD74HC161: faltou datasheet original rastreável; foto da marca, sufixo e lote, limites CLK/RCO/load/reset antes de promover. |
| HC00 TI | 4 | SN74HC00N é MPN idêntico; sem revisão elétrica de fabricante necessária se genuíno. |
| HC08 TI | 4 | SN74HC08N idêntico, mesma condição. |
| HC11 NXP/Texas | 2 | SN74HC11N anunciado como NXP; HD74HC11N anunciado como Texas. Renesas REJ03D0539-0200 identifica DIP HD74HC11P, não N. Resolver foto e datasheet do lote; preferir TI SN74HC11N confirmado. |
| HC244 ST | 2 | M74HC244B1R DIP20 documentado, variante isolada de U201/ERC e comparações favoráveis em 25°C; carga, skew e procedência ainda abertos. |
| HCT153 Philips | 10 | Designação SN74HCT153 inconsistente com nomenclatura Philips 74HCT153; confirmar DIP/MPN e revisão histórica. Família compatível, não fechar OP5/ULA. |
| HCT138 TI | 3 | SN74HCT138N DIP16 vs CD74HCT138E. +1ns limite de endereço, habilitação deve ser auditada por sinal. Variante isolada ERC; não promover ainda. |
| HCT273 TI | 6 | SN74HCT273N DIP20 vs CD74HCT273E. Setup e recuperação CLR mais exigentes; manter referência até avaliar margens. |
| HCT157 Harris | 3 | CD74HCT157E é MPN exato histórico; TI SCHS153C declara adquirido da Harris e lista PDIP16. Confirmação genuíno, lote e condições da revisão histórica ainda necessárias. |
| HCT14 | 3 | 74HCT14AN fabricante não indicado; SN74HCT14N anunciado Renesas. Confirmar logo/sufixo, limiares Schmitt e histerese, teclado e pulso. |
| HCT74 NXP | 16 | SN74HCT74N anunciado NXP; datasheet Nexperia atual de família não qualifica automaticamente DIP legado. Identificar real MPN; relógios, pulso, hold e POR críticos. |
| HCT00 TI | 2 | SN74HCT00N idêntico, condicionado à autenticidade. |
| HCT08 National | 3 | anúncio SN74HCT08N; National tinha MM74HCT08, datasheet posterior onsemi. Não inferir MPN do anúncio. |
| HC574 TI (reposição) | 8 | SN74HC574N idêntico, aguardar estoque/procedência. |
| HCT161 Philips/TI (reposição) | 3 | SN74HCT161/74HCT161N incompletos ou ambíguos; exigir marca e datasheet. |
| HCT244 NXP/TI (reposição) | 2 | Priorizar SN74HCT244N genuíno TI (idêntico); NXP SN74HCT244 precisa identificação. Não repetir downgrade CD74HCT244E. |
| ACT245 TI | 2 | Rejeitado como drop-in U51 por perda de garantias elétricas (abaixo). Manter ABTH245N. |

Status JSON: exact = MPN e fabricante anunciados iguais à referência (não autenticação física); legacy = MPN histórico com origem documentada; identity = identidade/datasheet exato não resolvido; screen = comparativa parcial documentada; blocked = não promove. Não converter nenhuma alternativa em componente oficial por um PASS de software. As 3 linhas exatas disponíveis representam 10 unidades; as 2 exatas em reposição, 10 unidades. A opção Harris é adicional, não mera troca de fabricante arbitrária.

## Comparações com fontes primárias

- ST M74HC244B1R, datasheet julho 2001 pp1,3,4,7 ([ST](https://www.st.com/resource/en/datasheet/cd00002535.pdf)): DIP20, CMOS 2–6V, VIH/VIL 3,15/1,35V a 4,5V, VOH≥4,13V e VOL≤0,33V a ±6mA no intervalo -40..85°C, Ci≤10pF, Ioz≤5µA, data max 18/23ns (25°C/-40..85°C, 4,5V/50pF), 26/33ns a 150pF, enable 25/31 e disable 25/31ns a 50pF. Obsoleto. [TI SN74HC244 SCLS130I](https://www.ti.com/lit/ds/symlink/sn74hc244.pdf) 4,5V/50pF 25°C max 23ns data/30ns enable/disable; também caracteriza 150pF. U201 ambas OE GND; clock e reset principais exigem min/skew não fornecidos. Sem crédito por "mais rápido".
- TI [CD74HCT138 SCHS147J](https://www.ti.com/lit/ds/symlink/cd74hct138.pdf) p6 vs [SN74HCT138 SCLS171F](https://www.ti.com/lit/ds/symlink/sn74hct138.pdf) p5, 4,5V/50pF: endereço→Y max CD 35/44 vs SN 36/45ns (25°C/wide); SN enable 33/42ns. Ci≤10pF em ambos, TTL 2,0/0,8V, SN ±4mA. O CD tem tabelas de strobe distintas; não tratar todos enable como uma única diferença.
- TI [CD74HCT273 SCHS174D](https://www.ti.com/lit/ds/symlink/cd74hct273.pdf) pp6–7 vs [SN74HCT273 SCLS068H](https://www.ti.com/lit/ds/symlink/sn74hct273.pdf) pp5–6, 4,5V: CD/SN setup 12/20ns (25°C), 15/25ns wide; hold 3/0ns; CLK width 20/20ns, 25/25 wide; CLR width 12/16, 15/20 wide; CLR→CLK removal/setup 10/20, 13/25 wide; Ci≤10pF. CD clock→Q 30/38ns @50pF; SN switching table labels CLR twice, so do not assume confirmed distinct CLK→Q bound without clarifying. SN ±4mA with VOH≥3,84/VOL≤0,33 wide. U102→U103 eight links and different derived clocks; U213 clocks from U201. 18–27°C planned does not turn 25°C guarantee into full temperature interval.
- [TI/Harris SCHS153C](https://www.ti.com/lit/ds/symlink/cd74hc157.pdf), Sept 1997 revised Oct 2003, origin Harris; orderable CD74HCT157E DIP16. [TI current CD74HCT157E](https://www.ti.com/product/CD74HCT157/part-details/CD74HCT157E). Reference unchanged; confirm authentic historical lot.
- [Philips 1996 Concise Catalogue, p27 PDF](https://bitsavers.trailing-edge.com/components/philips/_dataBooks/1996_Philips_Concise_Catalog.pdf): DIP HCT153 and HCT161 families, not proof of the advertised SN prefix. [Nexperia HCT153](https://assets.nexperia.com/documents/data-sheet/74HC_HCT153.pdf), [HCT74](https://assets.nexperia.com/documents/data-sheet/74HC_HCT74.pdf), [HCT244](https://assets.nexperia.com/documents/data-sheet/74HC_HCT244.pdf), [HCT14](https://assets.nexperia.com/documents/data-sheet/74HC_HCT14.pdf): current family data, not automatically old DIP grades. [Renesas HD74HC11](https://www.renesas.com/en/document/dst/hd74hc11-datasheet?r=524096) p1 ordering, DIP P. [onsemi MM74HCT08](https://www.onsemi.com/pdf/datasheet/mm74hct08-d.pdf) distinguishes MM nomenclature. Original GD74HC161, actual brand of 74HCT14AN and unexplained markings remain open.

## U51 ACT245 versus ABTH245, real netlist

Sources [TI ABTH SCBS663D pp1,3–5](https://www.ti.com/lit/ds/symlink/sn74abth245.pdf) and [TI ACT SCAS452H pp4–6,9](https://www.ti.com/lit/ds/symlink/sn74act245.pdf). Both DIP20, DIR=1 for A→B, OE active low, TTL input 2.0/0.8V. U51.1 and .20 on +5V, .10 GND, .19 Q51 collector + R53 680Ω pull-up; A connects only to U40/U42 DQ, B only to HCT153 U24–27. U51 does not drive shared DQ. Read/write owners are U40/U42; both idle during the two sample ticks of break-before-make, including reset. No data pull/keeper resistors on DQ/MEM_DATA, verified 16 net endpoint sets.

| Parameter | ABTH | ACT |
|---|---:|---:|
| Drive IOH/IOL | −32/+64mA | −24/+24mA |
| Data tpd max wide | 3.9ns | 9ns |
| OE enable max wide | 6.2ns | 12ns |
| OE disable max wide | 5.9ns | 11ns |
| Cio typical (not max) | 8pF | 15pF |
| Ci control typical | 4pF | 4.5pF |
| Bus hold | yes | no |
| Ioff VCC=0, VI/VO≤4.5V | ±100µA max | not specified |
| IOZPU/IOZPD VCC 0..2.1V, VO 0.5..2.7V | ±50µA max | not specified |

ABTH at 4,5V delivers VOH≥2,5V at −3mA, VOL≤0,55V at 64mA; ACT at 4,5V publishes VOH≥3,76V/VOL≤0,44V at ±24mA, adequate TTL static levels under indicated loads. Different fixtures (50pF each but different resistive conditions), not board guarantees. ACT recommends OE pullup; existing R53 is useful but not equivalent to Ioff or guaranteed isolation at partial supply. ACT recommended VI=0..VCC, input transition ≤8ns/V, positive clamp, no retention; cannot guarantee idle input voltage, power ramp/backfeed or protection parity. At 4,5V–5,5V/−40..85°C maxima penalties +5,1/+5,8/+5,1ns. Historical receiver ACT153 read/store proxy 28/24,5→22,9/19,4 ns only (not current HC/HCT timing). DQ contention depends on U40/U42; isolation delay on MEM_DATA is distinct. Do not "solve" bus hold by ignoring floating inputs or installing resistors without analyzing startup, loading and power-off. Keep ABTH245N for purchase; ACT variant exists as rejected counterexample only.

## Tests and limitations

- Local Python 3.12.16: downloaded #377 artifact 16948667488, XML SHA256 198f53bc1d46a9a7c58263b2a8da7a02bb9d49f66d5a959096756885a9b77f1d (matches manifest script). 64/21 CI models; 206 components, 1418 endpoints, 380 nets; 57 logic ICs mapped, 21 offers, 8 negatives; 20 settled SRAM control combinations, both handovers, 65536 byte pairs mapped. No physical timing model from these vectors.
- Local KiCad 10.0.8 separate **documented** variant (U201 ST, U4/U107 SN HCT138, U101/U102/U103/U213 SN HCT273; seven MPN-only changes) and **act-rejected** (U51 only). Both ERC zero violations; exported BOM and XML, 64 ICs, all 1418 endpoints match, no passive delta. KiCad 10 prepends no changes to connectivity but appends _<pin> to pinfunction; verified all 1418 exact expected strings. CI KiCad 9 reruns on generated candidate. No schematic from these variants replaces selected design.
- Load proxy counts actual input endpoints; 10pF/input +5/10/15pF parasitic sensitivity, lists all other endpoints separately (not measured or universal guaranteed C). U201 V_CLK 4 inputs →45/50/55pF, H_CLK two + connector, U58 branches 6/7/6 →65–85pF. Cannot close at 50pF. Keep SN HCT244 and test skew/pulse. U213 CLK and reset vary concurrently with U201; SN HCT273 raises setup by 8/10ns and reset recovery by 10/12. 20MHz at 45% gives 22,5ns (only sensitivity; actual 273 has derived clock), below wide 25ns by 2,5. No combined closure until vendor envelopes/min delays/real load known. Existing OP5, ULA, raster and hold gates unchanged. U101 resistive row loads explicitly listed; supply and power-up analog still open.
- Local planner/controller regression: test_ci_select.py (12), test_ci_report.py (3 incl new missing/invalid marker controls), test_ci_status.py (9). CI executes existing full inventory/Digital and relevant regression using same hardware connectivity; vendor timing not represented by Digital. Did not rerun Digital locally. No inference that an integrated baseline PASS is physical proof for substitutions.
- Commands: `python3 tools/rev10_mult64_screen.py --xml <approved XML>`; `--trial documented|act-rejected --generate <base> <dest>`; export ERC, XML and BOM; `--trial ... --compare <trial XML>`. `python3 tools/test_ci_report.py`. Entire unknown-brand batch gated by identity, not dropped.
- Required next: await one full CI; ask Mult for photos/markings and actual datasheets/lots of uncertain options, verify stock; characterize all unresolved dynamic parameters and combine paths with established model at applicable conditions; confirm price/freight and physical gates. No purchase, fabrication, energization or change to selected BOM authorized by this screen.
