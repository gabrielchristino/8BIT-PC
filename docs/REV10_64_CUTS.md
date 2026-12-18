# ISA-1 • Quais cortes compensam na primeira montagem?

18/12/2026 · Estudo sobre o HEAD `23577502d2df7049fafb215b567c6fd47148a424` e os [terminais #377](proto64/terminals.csv). A referência [raster64-discrete-nand](REV10_BUILD_64.md) segue intacta. Os cenários são independentes. A [CI #380](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49941796462) validou o projeto anterior a este estudo.

## Prioridade de montagem

**Investigar U57 antes de perder teclas ou cores.** A rede +3V3 contém exatamente U57.3, C61.1 e C67.1. Nenhuma entrada ou conector recebe essa alimentação no manifesto. A projeção sem o MCP1825S-3302E/AB e os dois capacitores de 4,7 µF deixa 63 CIs, 203 referências e 1.411 terminais. É uma variante de quatro Flash distinta da antiga 63/5. C60 continua em +5V, assim como U59. Não há mudança proposta ao supervisor, SRAM ou ATX. Antes de retirar componentes, gerar o esquema separado, conferir alimentação externa e partida, comparar XML e BOM, rodar ERC e regressão e rever os testes de alimentação. A contagem é uma projeção estática.

## Teclado

O número de teclas depende do uso. Para bancada, uma linha com oito teclas permite quatro direções, duas ações, Enter e Esc. A matriz pode ser preenchida aos poucos. Para digitação, 48 é uma escolha de ergonomia com letras, algarismos, espaço, Enter, Backspace, Shift, Fn, Esc, Tab, Ctrl e setas. Símbolos e acentos exigem mapeamento por camada. Com 40, letras, algarismos e quatro controles já ocupam tudo. Nenhuma dessas opções é um limite elétrico obrigatório.

| Linhas × 8 colunas | Teclas | Switches e diodos poupados, de cada | MOSFETs e resistores poupados se omitir drivers | CIs poupados |
|---|---:|---:|---:|---:|
| 8 × 8 | 64 | 0 | 0 e 0 | 0 |
| 6 × 8 | 48 | 16 | 2 e 4 | 0 |
| 5 × 8 | 40 | 24 | 3 e 6 | 0 |
| 4 × 8 | 32 | 32 | 4 e 8 | 0 |

Remover só as teclas mantém os drivers disponíveis para expansão. Omitir as duas últimas linhas também na placa suprime Q107–108, R107–108 e R117–118. U101/U107 selecionam as linhas, U102/U103 amostram a entrada, U104/U105 condicionam as colunas. U105 também participa de ATX e HSYNC. O bit 7 compartilha a sincronização. Manter diodos e conferir firmware, reset, combinações de teclas, níveis e tempos. Se o kit de switches tiver preço fixo, reduzir a população pode não alterar o desembolso.

## VGA

U301/U302 usam seis portas para RGB222 e duas para sincronismos. Reduzir a três bits RGB ainda requer cinco portas se os dois sincronismos forem mantidos no mesmo estágio. A Flash U212 gera sinais de varredura, inclusive os carries e a área visível. Sua função independe da paleta.

**Experimento RGB121** com 16 cores e um HC08 a menos. No modelo lógico, U301 recebe OUT1, OUT2, OUT3 e OUT5 com VGA_VISIBLE direto. U48D e U49C, que antes distribuíam a visibilidade, passam a repetir HSYNC e VSYNC respectivamente. U302 e C302 sairiam. Os sinais coincidem com a projeção das quatro linhas escolhidas e o apagamento lógico. Há perda de informação nos jogos e imagens. O DAC de vermelho e azul, corrente, carga de U213, atrasos, pulsos, cabos, reset, acoplamento com SRAM em U49 e compatibilidade visual exigem novo projeto e ensaio. O ganho bruto de um HC08 é R$ 3,20, se a quantidade comprada cair em uma unidade. Manter RGB222.

## Flash e lógica

- U14 e U15 entregam dois bytes em paralelo a partir do mesmo PC. Uma memória ×8 maior não fornece os dois bytes simultaneamente. U212 usa 18 linhas de endereço, oito saídas e não armazena cores.
- U21/U29 já implementam NAND com duas HC00. A alternativa arquivada de [ULA discreta](../tools/rev10_discrete_alu.py) substitui U20 por dois CD74HC283E. São 65 CIs, três Flash e um capacitor adicional em relação à montagem ativa. A comparação anterior de 131.072 resultados lógicos passou. O caminho de carry soma 85/107 ns nas duas condições estudadas contra 55 ns da Flash. A margem estimada de realimentação na faixa ampla foi de −44 a −62 ns. Economiza dinheiro apenas se o conjunto Flash e adaptador custar mais do que as novas peças e a temporização for resolvida. [TI SCHS176E](https://www.ti.com/lit/ds/symlink/cd74hc283.pdf).
- A [variante experimental de 60 CIs](../tools/rev10_alu4_bank.py) usa quatro Flash com operações selecionadas por banco. Acesso em série por OP5/7 piora a estimativa em 26 ns e altera aliases de opcode. Não tratar como versão pronta.
- U14/U15/U20 requerem 16 entradas e oito saídas cada. U212 requer 18 e oito. O [ATmega328P](https://www.microchip.com/en-us/product/ATmega328p) tem 23 E/S e 32 KiB de Flash, o [ATtiny85](https://ww1.microchip.com/downloads/en/devicedoc/atmel-2586-avr-8-bit-microcontroller-attiny25-attiny45-attiny85_datasheet.pdf) tem seis E/S. Mesmo com pinos adicionais, a 20 MHz a instrução [LPM](https://onlinedocs.microchip.com/oxy/GUID-0B644D8F-67E7-49E6-82C9-1B2B9ABE6A0D-en-US-23/GUID-8E62E026-A675-4FD4-98BA-F0B9D26504F3.html) sozinha leva 150 ns, sem ler endereço nem dirigir saídas. A [Flash paralela](https://ww1.microchip.com/downloads/en/DeviceDoc/20005022C.pdf) selecionada leva até 55 ns de acesso. Calcular ADD em firmware dispensaria LPM, ainda exigindo a interface e tempo de resposta. Um AVR pode auxiliar na programação ou em um periférico lento, como o [adaptador do Gigatron](https://gigatronttl.eu/media/pluggy-manual.pdf). Usá-lo na partida para carregar SRAM exigiria memória, isolamento e sequenciamento próprios.

## Mult Comercial

[Busca fornecida](https://www.multcomercial.com.br/catalogsearch/result/?q=74hc+dip), cruzada com 21 páginas de [ofertas](REV10_MULT_64_CART.json). Preços unitários normais em reais antes de frete e descontos. Saldo anunciado em 18/12/2026, sujeito a alteração. A tabela considera a primeira oferta de cada grupo com saldo. É uma cotação por função e família. Preservar a [qualificação de fabricante e lote](REV10_MULT_64_QUALIFICATION.md). Em especial, a página do HC244 anuncia SN74HC244N ST enquanto o endereço e a análise anterior indicam M74HC244B1R. Confirmar marcações reais.

| Modelo anunciado | Instalado | Cotado | Saldo | R$ por peça |
|---|---:|---:|---:|---:|
| [74HC161](https://www.multcomercial.com.br/circuito-integrado-gd74hc161-dip-16-cod-loja-790-lgs.html) | 7 | 10 | 184 | 1,20 |
| [74HC00](https://www.multcomercial.com.br/circuito-integrado-sn74hc00n-dip-14-cod-loja-475-texas.html) | 3 | 4 | 224 | 2,50 |
| [74HC08](https://www.multcomercial.com.br/circuito-integrado-sn74hc08n-dip14-texas-1.html) | 3 | 4 | 350 | 3,20 |
| [74HC11](https://www.multcomercial.com.br/circuito-integrado-sn74hc11n-dip-14-cod-loja-445-nxp.html) | 1 | 2 | 21 | 3,50 |
| [74HC244](https://www.multcomercial.com.br/circuito-integrado-m74hc244b1r-dip-20-st.html) | 1 | 2 | 415 | 6,50 |
| [74HCT153](https://www.multcomercial.com.br/circuito-integrado-sn74hct153-dip16-cod-loja-1733-philips.html) | 5 | 10 | 89 | 3,80 |
| [74HCT138](https://www.multcomercial.com.br/circuito-integrado-sn74hct138n-dip-16-cod-loja-1485-texas.html) | 2 | 3 | 200 | 4,50 |
| [74HCT273](https://www.multcomercial.com.br/circuito-integrado-sn74hct273n-dip-20-cod-loja-3879-texas.html) | 4 | 6 | 1340 | 2,85 |
| [74HCT157](https://www.multcomercial.com.br/circuito-integrado-cd74hct157e-dip16-cod-loja-1735-harris.html) | 2 | 3 | 405 | 1,50 |
| [74HCT14](https://www.multcomercial.com.br/circuito-integrado-74hct14an-dip-14.html) | 2 | 3 | 22 | 5,25 |
| [74HCT74](https://www.multcomercial.com.br/circuito-integrado-sn74hct74n-dip-14-cod-loja-1488-nxp.html) | 14 | 16 | 323 | 3,60 |
| [74HCT00](https://www.multcomercial.com.br/circuito-integrado-sn74hct00n-dip14-cod-loja-1728-texas.html) | 1 | 2 | 300 | 2,50 |
| [74HCT08](https://www.multcomercial.com.br/circuito-integrado-sn74hct08n-dip14-cod-loja-1483-national.html) | 2 | 3 | 45 | 3,00 |
| **Total** | **47** | **68** | | |

Para esses mesmos 13 grupos, apenas as instaladas custam R$ 147,30. Uma reserva por modelo leva a 60 peças e R$ 191,20. A cesta anterior de 68 custa R$ 215,25. Diferenças de R$ 67,95 e R$ 24,05 respectivamente. Nenhuma mudança de carrinho ou da política de reservas.

| Fora do subtotal | Instaladas | Situação |
|---|---:|---|
| SN74HC574N | 6 | [Anúncio 1](https://www.multcomercial.com.br/circuito-integrado-sn74hc574n-dip-20-cod-loja-2825-texas.html) sem estoque |
| CD74HCT161E | 2 | [Anúncio 1](https://www.multcomercial.com.br/circuito-integrado-sn74hct161-dip16-cod-loja-1762-philips.html) e [Anúncio 2](https://www.multcomercial.com.br/circuito-integrado-74hct161n-dip-16-texas.html) sem estoque |
| SN74HCT244N | 1 | [Anúncio 1](https://www.multcomercial.com.br/circuito-integrado-sn74hct244-dip-20-cod-loja-2519-nxp.html) e [Anúncio 2](https://www.multcomercial.com.br/circuito-integrado-sn74hct244n-dip20-texas.html) sem estoque |
| SN74ABTH245N | 1 | U51 fora de HC/HCT. ACT245 reprovado como troca direta por retenção de barramento e isolamento na alimentação. |

O [SN74HCT574N](https://www.multcomercial.com.br/circuito-integrado-sn74hct574n-dip-20-cod-loja-3470-texas.html) tinha três unidades a R$ 3,50. A família difere e o saldo não cobre as seis posições. Avaliar tempos, níveis e habilitação de U42 separadamente. U10/U11 recebem IMM da Flash e U58 distribui clock. Não trocar por HC161 e HC244 sem comprovar níveis e temporização. Fora dos 57 CIs de lógica ainda há quatro Flash, SRAM, regulador e supervisor.

## Reprodução

Python 3.12.16, comando `python3 docs/examples/isa1_64_cuts.py` na raiz. [Script](examples/isa1_64_cuts.py) sobre os CSV de blocos e terminais e a matriz comercial. Testados 47.104 casos ideais de tecla única e máscara de seleção, 2.048 combinações de OUT, visibilidade e sincronismos, projeção estática de alimentação e subtotais. Três mutações rejeitadas, com consumidor adicional em +3V3, bit azul incorreto e VSYNC invertido. Sem ensaio analógico, simulação de firmware novo, nova exportação KiCad ou autorização de compra e fabricação.
