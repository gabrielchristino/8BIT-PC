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
