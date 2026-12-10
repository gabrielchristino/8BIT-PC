# Simulação local antes do commit

Decisão de Gabriel, 2026-12-09: priorizar a exploração local para reduzir ciclos de CI, mantendo a CI como validação oficial. O repositório continua a fonte técnica de verdade.

## Protocolo

1. Confirmar HEAD e HANDOFF; obter somente os arquivos necessários na revisão exata. Usar uma cópia temporária sem alterar branch ou baseline.
2. Verificar ferramentas realmente disponíveis (Python, NumPy/SciPy, ngspice, Icarus, KiCad, futuramente Digital). Preferir os testes existentes e executar em ambiente local. Se faltarem ferramentas, usar modelo independente explícito ou registrar a limitação; nunca apresentar um resultado não executado.
3. Para exploração elétrica, definir topologia, modelos/datasheets, parâmetros, unidades, cantos, condição inicial, estímulos, critérios e controles negativos. Distinguir dados de fabricante, hipóteses e medições. Para modelos numéricos, conferir convergência de passo e malha quando pertinente; não chamar isso de validação física.
4. Registrar comando, versões, SHA de origem, script e saída. Comparar alternativas e registrar reprovações; priorizar poucos commits de engenharia com resultados úteis.
5. Levar testes duráveis para a suíte e executar CI apropriada pelo SHA. Não criar execução redundante enquanto a relevante estiver em andamento. Não editar CI_STATUS manualmente. Resultado local não promove candidato nem libera fabricação.
6. Digital é uma futura camada funcional/visual, não substitui modelos analógicos, PVT, ESD, integridade de sinais, ERC/DRC nem ensaio físico.

## Exemplo executado no ambiente local

2026-12-09, SHA técnico de origem 50aa8d7db625bc39e7d8e629efbb918ed98c206e. Python com NumPy 2.3.5, SciPy 1.17.0 disponíveis; ngspice, iverilog e kicad-cli não encontrados no PATH desta sessão. Modelo linear independente: drivers Thevenin 5 V/10 ohm, bordas 2 ns, atraso relativo 9 ns, transições 1->2->3->0, cabo RLC de 64 seções, 75 ohm no receptor, 24pF de fonte protegida e 20pF na comparação passiva. Cabo de 5m modelado por R=.5 ohm, L=1875nH, C=333.333pF; escala linear por comprimento. Integração exata por exponencial matricial com entrada linear por intervalo. Medir erro em 128..159 ns após cada transição contra DC final com resistência do cabo. Comparar amostragem 0.1/0.05 ns; isso não demonstra convergência de malha nem precisão do modelo de driver.

Executar o exemplo exploratório, sem depender de CI:

```sh
OPENBLAS_NUM_THREADS=1 python docs/examples/local_vga_screen.py
```

Resultados efetivamente reproduzidos (erro máximo em mV; branco em V):

| Candidato | Cabo m | Carga pF | Erro mV | Branco V |
|---|---:|---:|---:|---:|
| 64 | 1.5 | 30 | 1.609091 | .709603 |
| 63 | 1.5 | 30 | 4.246223 | .645772 |
| 64 | 5 | 30 | 15.964571 | .707986 |
| 63 | 5 | 30 | 35.112653 | .645383 |
| 64 | 1.5 | 400 | 1.279051 | .709603 |
| 63 | 1.5 | 400 | 21.929746 | .645772 |

Maior diferença entre passos: 0.011607 mV. Caso curto 30pF passa o critério condicional de acomodação 7mV em ambos; cabo longo é controle negativo exploratório. Branco passivo abaixo de .665 V, impedância, I-V real, SSO, proteção, curto e backfeed ainda abertos. 63 é somente comparação virtual e não pode ser conectado a monitor físico. Cabo até 1.5m é a condição de uso planejada; a validação dos extremos de comprimento, conector e monitor reais continua necessária. O exemplo em docs é uma ferramenta de exploração, não uma evidência obrigatória da CI.

## Varredura local de DAC e clock

Execute `OPENBLAS_NUM_THREADS=1 python docs/examples/local_vga_clock_sweep.py` (reusa o modelo RLC anterior). 2026-12-09 — Local-only exploration while #265 still in progress (API checked). Origin technical 50aa8d7; docs HEAD 138386f. Executed Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0; ngspice, iverilog, kicad-cli absent in PATH, Java present. RGB passive E24 grid 138 pairs x 8 rail/Rout conditions x 64 corner combinations; 1300/680 best near 2:1, 4.9..5.1V and independent Rout 0..26.7ohm gives white .668115.. .752459V, step .173089V, source Z 442..465.554ohm (FAIL original Z criterion); 4.5..5.5V gives zero acceptable pairs. 32 RLC fixtures, nominal 5V/10ohm, 9ns relative skew, 2ns edges, 64 sections. 1300/680 nominal white .71144V at 1.5m; errors mV at .3/.5/1/1.5m: 30pF .4225/.6961/2.5407/4.4471, 100pF .7821/2.2207/6.9542/9.3981. Six refinement runs 32/64/128 sections x .1/.05ns at 1.5m/30pF errors 4.081..4.665mV, mesh not converged to a certified bound. Prefer 0.5m cable in practical trial, planned 1.5m reference unchanged. Clock exact periodic RC screen 36 XO + 720 final branch corners + 3 narrow pulse stresses: XO one input <=15pF in 6/9 cases, three/five/eight inputs 0/9; worst low valid window at final branch 0/22/33/39/47ohm =12.784/10.425/9.246/8.603/7.745ns using 4.5V, assumed Rout 5..30ohm, 4..6 sinks 3..10pF plus 2..10pF, ideal 16ns high/low. These are threshold windows (VIH=2V, VIL=.8V), not actual tWH/tWL or line model. Retain CDC328; no new IC or schematic change. Scripts documented in docs/examples/local_vga_clock_sweep.py; results exploratory, no CI invocation, no protection/criterion relaxation, 63 virtual only. Next after #265 inspect actual XML/logs and integrate 1300/680 comparison in a distinct variant or parameter sweep; continue genuine protection/rail and Digital work.

## Variante passiva ajustada preparada

Após #265 aprovada, mover o script para tools e integrar ao inventário, preservando os artefatos originais. Exemplo com a cópia de esquemático extraída de raster63-passive-vga-kicad.tar.gz:

```sh
python docs/examples/stage_tuned_passive_vga.py selftest
python docs/examples/stage_tuned_passive_vga.py generate /tmp/isa1-passive /tmp/isa1-tuned
kicad-cli sch erc --severity-all --exit-code-violations -o tuned-erc.rpt /tmp/isa1-tuned/rev10_mainboard.kicad_sch
kicad-cli sch export netlist --format kicadxml -o tuned.xml /tmp/isa1-tuned/rev10_mainboard.kicad_sch
kicad-cli sch export bom -o tuned-bom.csv /tmp/isa1-tuned/rev10_mainboard.kicad_sch
python docs/examples/stage_tuned_passive_vga.py compare reports/raster63-passive-vga-netlist.xml tuned.xml
```

2026-12-09 — User requests staging tuned schematic for after #265. Added docs/examples/stage_tuned_passive_vga.py: exact six resistor instance value changes R301/R303/R305 1500R->1300R, R302/R304/R306 750R->680R in separate copy of raster63-passive-vga; original topology, footprints and virtual-only warning preserved. XML audit checks exact component delta and identical net/pin metadata, 63 U count and U306 absent. Executed local Python 3.13.5 selftest: synthetic positive and six negatives pass. Independently enumerated 32 resistor/load/Rout corners: 4.9..5.1V white .668114595.. .752459016V, adjacent min step .173089142V; 4.5..5.5V white .613574628.. .811475410V fails; Z442..465.554ohm fails original criterion. No KiCad CLI available, no actual schematic export/ERC yet. Stage in docs avoids new CI while #265 in progress. NEXT after confirming #265: if successful integrate staged script into inventory after baseline step, run selftest, generate copy, ERC/XML/BOM and audit, add mandatory report marker and negative fixture, then publish technical commit; if failed fix baseline first. Keep 67/64 and original 63 trial. No physical VGA connection or fabrication, unresolved protection and rail.

Atualização após #265: a variante ajustada passou a ser gerada e auditada pela CI via `tools/rev10_tuned_passive_vga_trial.py`. O exemplo em docs permanece como estágio histórico; não é fonte da execução oficial.

## Digital disponível localmente (2026-12-10)

2026-12-10 — #268 full success (a2aefef0ae252e44770d5199f467c574f9a551c6, run 48508730228), 18/18 jobs, 804 evidence, none missing. Inventory step 45 confirms U32 positive passed and swapped bit negative 50%, matching the local result. User supplied Digital.zip; SHA256 12f014c8b99140554f8f7464ebc771bbe3de6af39c83c20463492bcb892afc69 (observed uploaded archive, not independent publisher signature), JAR manifest Build-SCM-Revision v0.31, OpenJDK 21.0.12.1. Safely extracted archive to a temporary local directory; actual Java headless CLI executed offline. Local U32 exporter git blob hash 163c3a39a79d0ead3015d1f5e54fcfdc29bfee21 matches repository; selftest passed, render using audited expected pin mapping (not fresh XML export): positive 1024 rows exit 0, swapped input negative 50% exit 1. Local VGA render using same audited expected mapping and truth/render functions: positive 1024 rows exit 0, swapped input negative 25% exit 1. Actual netlist-backed checks independently confirmed by #267/#268. No binary committed; temporary extraction may need recreating from conversation attachment or local user-supplied copy. No new CI for this docs-only checkpoint. Next integrate U32 and VGA in one circuit using verified netlist, run locally before commit, then expand CPU. Electrical protection/clock and physical gates remain open.

Com o ZIP v0.31 fornecido pelo usuário, conferir o SHA256 acima e manifesto, extrair em diretório temporário após verificar os caminhos do ZIP. Não depender de rede local nem armazenar JAR no Git. Usar o arquivo já anexado quando acessível. Se o ambiente for novo, verificar novamente disponibilidade; não afirmar persistência do diretório temporário. Com os geradores na revisão correta e netlist exportada pela CI, executar:

```sh
python tools/rev10_digital_out.py --selftest
python tools/rev10_digital_out.py --netlist /caminho/raster63-tuned-vga-netlist.xml --output /tmp/isa1-out
java -Djava.awt.headless=true -cp /caminho/Digital/Digital.jar CLI test /tmp/isa1-out/isa1-out.dig
java -Djava.awt.headless=true -cp /caminho/Digital/Digital.jar CLI test /tmp/isa1-out/isa1-out-mutant.dig
```

O mutante deve falhar por divergência funcional, não por erro de carregamento. Para VGA, usar `tools/rev10_digital_vga.py` e seus arquivos `.dig`. Sem XML real local, a renderização com mapeamento esperado é ensaio isolado, não auditoria da netlist. CI continua confirmação oficial.

## Integração OUT + VGA e cache do Digital

2026-12-10 — HEAD ccb3f14, #268 last full approved. Integrated U32 OUT -> U301/U302 VGA functional cone from existing validated extractors. Local Digital v0.31 (user-supplied ZIP SHA256 12f014c8b99140554f8f7464ebc771bbe3de6af39c83c20463492bcb892afc69) executed actual generated .dig with audited expected pin mapping, not fresh XML: 2048 rows, 256 captures, 64 colors, eight D_FF + eight AND; positive ISA1_OUT_VGA passed exit 0, swapped BUS0/BUS1 negative failed 50% exit 1. Local oracle selftest passed (1024 predicted mismatches); first unknown register state ignored, no analog/power timing claim. CI generates from actual tuned XML, reuses jar, enforces positive and negative, mandatory evidence marker and fixture. User requested storing ZIP on Git; local direct git access fails DNS; connector exposes text/base64 blob methods but no supported local-file binary transfer or release asset upload. Do not claim ZIP committed. Added CI cache for upstream v0.31 archive pinned by observed user archive SHA256 and checks before execution, no binary in history; cache may expire and remote archive hash equivalence remains to be confirmed by CI. No schematic change. Next inspect integrated Digital and hash/cache result, expand netlist-backed CPU bus/mux or ACC register, continue electrical protection/clock qualification. Fabrication blocked.

Origem oficial: https://github.com/hneemann/Digital/releases/download/v0.31/Digital.zip (projeto GPLv3; não redistribuído neste commit). O cache da CI é descartável, não um backup permanente. Para executar offline, preservar o ZIP fornecido e conferir `sha256sum Digital.zip`. O hash é o do arquivo recebido, não uma assinatura independente do fabricante. `tools/rev10_digital_out_vga.py --selftest` valida o oráculo e gera via `--netlist ... --output ...`; `java -Djava.awt.headless=true -cp Digital.jar CLI test isa1-out-vga.dig` deve passar, e o mutante deve falhar por divergência lógica.

## Banco de registradores no Digital

2026-12-10 — #269 full success a52f41a (run 48513594230), 18/18 jobs, 807 evidence, no missing. Inventory actual XML-backed integrated OUT+VGA positive passed, swapped bits failed 50%, SHA256 verification succeeded on upstream ZIP; initial cache miss. HEAD documentary 1433ad5. Added separate shared BUS register bank U30..U34 OPB/ACC/OUT/MAR_L/MAR_H. Grounded OE, power, all 100 pins, unique canonical net names, ACT574 and tuned 63 variant guard. Read actual rev10_bus.kicad_sch pin labels at HEAD. Local /mnt/data/Digital.zip SHA256 12f014c8b99140554f8f7464ebc771bbe3de6af39c83c20463492bcb892afc69, Java 21.0.12.1 Python 3.13.5. Exact locally tested generator git blob e5d596ad8e4d4757a71135a97cecf49d8b729972. Commands: python rev10_digital_register_bank.py --selftest; python -c 'import rev10_digital_register_bank as b; from pathlib import Path; b.generate(b.expected(),Path("local-bank"))'; java -Djava.awt.headless=true -cp Digital/Digital.jar CLI test local-bank/bank.dig (passed); same CLI bank-data.dig (failed 50%, exit 1), bank-clock.dig (failed 99%, exit 1). 5120 rows, 1280 capture events, all 256 values per register, 40 D_FF, five synthetic pin-map negatives. Only one clock pulsed per write, all other registers hold; unknown initial outputs ignored. Local expected schematic pin map, not fresh actual XML. CI actual netlist extraction, mandatory marker and missing-evidence fixture, same cached jar. No hardware change. Next verify CI, integrate source-selection mux and instruction decoder with bank, then ROM/ALU/SRAM. Actual clock generation, electrical/analog, power-up and fabrication still unqualified.

## 2026-12-10 — six-mux bank functional integration
#270 full success, SHA 64340d202dc2dd4f3234da5a8118815dd62aa121, run 48531503696, 18/18 jobs, 811 evidence, actual XML bank positive passed and data/clock negatives failed 50%/99%. HEAD documentary ba85607. Added U22..U27 source mux integration with U30..U34, five external data sources, OP0/OP1/OP5 select and ideal register clocks. Pin contract from tools/rev10_six_mux_candidate.py; check all mux pins, ACT157/153, grounded enables, absent U28/U29 and existing bank/63 tuned guard against actual XML in CI. Local Python 3.13.5, Java 21.0.12.1, Digital.zip SHA256 12f014c8b99140554f8f7464ebc771bbe3de6af39c83c20463492bcb892afc69. Commands: python tools/rev10_digital_mux_bank.py --output out (local expected mapping); java -Djava.awt.headless=true -cp Digital/Digital.jar CLI test out/mux-bank.dig (passed, exit 0), same CLI mux-select.dig (failed 23%, exit 1), mux-source.dig (failed 35%, exit 1). 5120 rows, 1280 captures, all opcode values iterated but only three select bits modeled; 40 FF, 32 logical two-input mux primitives representing six ICs. No hardware changes. CI actual XML and required evidence pending. Next integrate instruction decoder and clock selection, then ROM/ALU/SRAM; timing, analog, reset/power-up and fabrication unqualified.

## 2026-12-10 — registered destination decoder integration
#271 full success, SHA 0792a7c50c5730673ff451e158d9fe0b5418a6ad run 48535763493, 18/18 jobs, 815 evidence, mux bank passed actual XML, select/source mutants failed 23%/35%. HEAD documentary e40f994. Added U4 destination ACT138 and five registered ACT74 capture clocks U5/U6/U7A to prior six-mux/five-register model. Pin contract derived from build_rev9_divider.py capture_components, build_rev9_integrated.py main and cumulative candidate sources; actual XML check pending. RUN_N held high (normal operation), PH3 and CLK_CAPTURE ideal external inputs; active-low decode and complement registered outputs; OP6 and REQ_BLOCK inhibit capture, OP7 independently swept, destinations 5..7 do not clock these five registers. No claim on other destinations or PC/STORE/KSEL/reset. Local Python 3.13.5, Java 21.0.12.1, Digital.zip SHA256 12f014c8b99140554f8f7464ebc771bbe3de6af39c83c20463492bcb892afc69; prior mux module blob e53895dcb9191045acb143b3c81e006cb0d8cf56 confirmed locally. New script blob 2f888886568d6e384e6f6538e6d080b2a7543381. Commands: python rev10_digital_decode_bank.py --output out; java -Djava.awt.headless=true -cp Digital/Digital.jar CLI test out/decode-bank.dig (passed exit 0); same CLI decode-address.dig (failed 98% exit 1), decode-enable.dig (failed 99% exit 1). 4608 rows, 256 opcodes x 2 block states x 9 rows, 80 capture events. Initial trial failed because ideal Digital FF Qbar starts high; first row clocks unknown, first inactive sample establishes known clocks, register outputs unknown until intended captures. No power-up claim. CI actual pin contract and required marker pending; no hardware changes. Next integrate ALU Flash ADD/NAND feedback into bank, then program ROM/PC, SRAM/store, reset/phase generation and keyboard/VGA, preserving timing/physical gates. Fabrication blocked.
