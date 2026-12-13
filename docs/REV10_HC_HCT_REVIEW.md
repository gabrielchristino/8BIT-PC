# Retomada HC/HCT — candidato 63 CIs
## 2026-12-13 — retomada HC/HCT por disponibilidade nacional
Usuário solicitou retomar qualificação HC/HCT antes de fechar compras; não reverter candidato 63 CIs #338 (b7b67c60cada6e8765521a683d534e5c07dda27a, 18/18, 975 evidências). HEAD inicial 649223853cde65856258812e741c9c6eacc22062. BOM atual 51 ACT, 2 HCT, 10 outros. Revisado tools/rev10_hct_keyboard_trial.py: U102 MAR negativo, U202 release PH0 HC/HCT negativo a skew21, HC/HCT161 VGA/ROM negativo; não repetir troca direta. U101 HCT273 + Flash55 anterior 9/9 temporização condicional, mas novos TN0702 não fecham acionamento conservador. Python 3.13.5, teste local descrito em REV10_HC_HCT_REVIEW.md: 0/5 resistores satisfazem simultaneamente proxy de 4mA (ponto DC, não limite absoluto/transiente) e desligamento 400ns com C efetiva hipotética 200pF; quatro controles passaram. Manter ACT em U101 neste cenário; sem prova de impossibilidade física, sem mudança de circuito/firmware/BOM ou CI redundante. Próxima ação: inventário por ref/pino da netlist real #338 dos 51 ACT, classificar caminhos e qualificar primeiro funções não críticas (portas, mux e registradores), preservando 63 CIs, 160ns e interfaces Flash TTL. Não comprar antes de qualificação; manter gates físicos.

## Reavaliação U101
Fontes internas: [ensaio anterior](../tools/rev10_hct_keyboard_trial.py), HANDOFF #329–331, BOM PTH #338. A Flash55 já foi integrada, mas o screen anterior de setup/hold não constitui signoff cumulativo. TN0702 Ciss 200pF especificado a VDS20V; tratar 200pF como proxy efetiva, não limite a VDS real. HCT273 endpoints de referência 5,5V inicial e 0,33V baixo, R pulldown 100k, R gate ±1%, cruzamento 0,5V (Vth min a 25C/1mA, não prova de off). 400ns desligamento, reserva 80ns dentro de 480ns. Comparar corrente instantânea ideal a 4mA de caracterização DC, não máximo transitório.
| R (ohm) | Pico proxy mA | Off proxy ns |
|---:|---:|---:|
|330|16.835|226.228|
|680|8.170|463.133|
|1000|5.556|677.044|
|1500|3.704|1006.240|
|2200|2.525|1457.042|
Python 3.13.5, teste local:
```python
import math
def screen(r,c=200):
    R=r*1.01; d=100000/(100000+R)
    hi,lo=5.5*d,.33*d
    off=R*d*c*1e-3*math.log((hi-lo)/(.5-lo))
    peak=5.5/(r*.99)*1000
    return peak,off
assert screen(330)[0]>4 and screen(330)[1]<400
assert screen(1500)[0]<4 and screen(1500)[1]>400
assert max(screen(1500,50)[0]/4,screen(1500,50)[1]/400)<1
assert screen(1500,800)[1]>400
assert not any(p<=4 and t<=400 for p,t in map(screen,(330,680,1000,1500,2200)))
```
Nenhuma aprovação de família, nenhuma nova exportação XML nesta rodada. Próxima etapa deve usar XML real e MPNs exatos, comparar datasheets PVT, margens de setup/hold, níveis, fanout, bordas e proteção. HC diretamente após Flash não presumido compatível (VOH 2,4V vs VIH HC 3,15V a 4,5V). HCT preferido nessa interface. Preservar resultados anteriores e gates de bancada.

## 2026-12-13 — U103 HCT273 isolated trial
HEAD inicial a76db57231c7e298f371b13f59a93c4531a5349b; #338 technical b7b67c60cada6e8765521a683d534e5c07dda27a. ZIP real 16696146488 SHA256 c0c0c2bbb023d8f65f72ad5755e0ef2b87622c127fc6210597f8aa006a83e269, XML radial-fit ba619ca555979df9e3aee707d4439698cd858926345461c4f2d0f45aad5636ed conferidos localmente. 51 ACT na netlist real, U103 separado do U102: oito links KEY_STAGE1 e oito IN para U24–27, cada BUS com seis ACT574 (U30–34/U42). Candidato CD74HCT273E DIP20, apenas U103 (50 ACT/3 HCT/63 total); sem promover BOM. Python 3.13.5 /tmp/isa_hc: py_compile screen.py, --generate base trial e --compare synthetic.xml passaram, cinco mutações de componentes/conectividade e uma janela temporal curta negativa; diff -qr só rev10_keyboard_frontend.kicad_sch. Blob exato 2e1bf4f35493d6604b2b5be8f27f5b27d3710ca1. Proxy 21ns skew, 5ns por rota, 1ns reserva; margens entrada setup/hold 73.7/7ns, saída setup/hold 39.1/7.5ns, reset removal 11ns, pulso nominal 7ns. Datasheet SCHS174D e ACT153 max16.4ns do screen anterior. Não é timing fechado: 58pF BUS proxy excede fixture50pF, captura real, slew, min delays, reset assertion/metastabilidade, níveis PVT e qualificação física abertos. CI nova variante ERC/XML/BOM/archive e marcador/fixture; KiCad local ausente, reexport real e CI pendentes. Próximo verificar CI; revisar caminho U103->BUS e cargas, depois selecionar outras funções HC/HCT por referência. Preservar 63 CIs, 160ns e todos gates. Nenhuma compra.
