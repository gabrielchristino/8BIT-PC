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
