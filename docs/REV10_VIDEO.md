# Vídeo Rev10

O candidato separa HSYNC e VSYNC dos oito bits de cor. OUT fornece R[2:0] em OUT[7:5], G[2:0] em OUT[4:2] e B[1:0] em OUT[1:0]. O caminho digital força preto durante o apagamento. Os pulsos de sincronismo são ativos baixos e continuam durante reset funcional da CPU.

## Cadência candidata

Com FRAME_CLK de 6,25 MHz, a referência de 640×480 a aproximadamente 60 Hz (DMT 04h) tem o melhor ajuste inteiro em 199 ciclos por linha. O erro nominal de frequência horizontal é −0,1961%. As janelas horizontais são os arredondamentos para o ciclo de 160 ns das janelas de referência, incluindo as bordas nos respectivos intervalos escuros. O raster tem 159 instantes de cor por linha ativa. A referência usa 640 amostras de imagem e clock de pixel de 25,175 MHz. A comparação de cadência serve como triagem de compatibilidade. A aceitação pelo conversor e pelo monitor depende de ensaio físico. [VESA DMT 1.0 rev. 13, p. 21](https://glenwing.github.io/docs/VESA-DMT-1.13.pdf#page=21)

| Janela | Horizontal em ciclos | Tempo horizontal | Vertical em linhas |
| --- | ---: | ---: | ---: |
| Ativa | 159 | 25,44 µs | 480 |
| Antes do pulso | 4 | 0,64 µs | 10 |
| Pulso | 24 | 3,84 µs | 2 |
| Após o pulso | 12 | 1,92 µs | 33 |
| Total | 199 | 31,84 µs | 525 |

O raster nominal resulta em 31,407 kHz e 59,8229 Hz. A temporização anterior baseada em 200 instruções por linha permanece como regressão da ROM. Nessa frequência, 200 ciclos resultam em desvio nominal de −0,695% na taxa horizontal. A separação de sincronismo permite preservar as 10.800 instruções entre observações do teclado sem vincular a cadência do teclado a um número de linhas.

## Modelo e próximos ensaios

O [modelo funcional](../simulation/video/vga_raster_199.v) usa cinco contadores ACT161, dois horizontais e três verticais. As cargas síncronas encerram a linha em 198 e o quadro na linha 524. HSYNC, VSYNC e a janela ativa entram em registradores ACT74 amostrados em PH3, nominalmente 96 ns após FRAME_CLK. POR_N comanda o reset local do raster. RUN_N pertence à CPU. O controle negativo liga RUN_N ao reset do raster e reproduz a perda de posição em um reset funcional.

O ensaio local conferiu 208.950 ciclos, 1.050 linhas, 2 quadros e os 256 códigos RGB332, incluindo resets funcionais nas regiões visível e de VSYNC e reinício de alimentação no modelo. Os orçamentos de clock e DAC são detalhados a seguir. A leitura de estado do raster pelo software e a geração de imagens e animações continuam pendentes.

## DAC candidato para 75 Ω

OUT[7:0] passa por dois SN74ACT08DR. Cada porta combina um bit com o sinal registrado de janela ativa. Dois TMUX1134PWR, alimentados pelo mesmo 3,3 V local usado como referência de cor, ligam cada resistência ponderada a 3,3 V quando o bit filtrado é um e a GND quando é zero. A referência local vem de LP5907MFX-3.3/NOPB. A resistência de 3,01 kΩ de 3,3 V a GND mantém a corrente mínima de 1 mA usada na faixa garantida pelo fabricante. O apagamento seleciona GND nos oito canais. Isso mantém a terminação resistiva durante o apagamento.

| Canal | Resistências dos bits, do menos ao mais significativo | Resistência para GND | Branco em 75 Ω | Impedância de fonte | Menor passo estimado na mesma referência |
| --- | --- | --- | --- | --- | --- |
| R e G | 1,24 kΩ, 619 Ω, 309 Ω | 130 Ω | 0,663–0,725 V | 74,15–76,39 Ω | 64,9 mV |
| B | 453 Ω, 301 Ω | 130 Ω | 0,648–0,712 V | 74,87–77,26 Ω | 111,8 mV |

O modelo DC usa as tolerâncias de 1% dos resistores e da carga de teste, referência de 3,3 V ±2%, e 0–9,8 Ω por chave em série. Para cada código, os extremos seguem a monotonicidade da equação do nó com as condutâncias para a referência e para GND. A comparação de códigos vizinhos fixa a mesma referência e permite extremos independentes nas resistências. Os limites de triagem de branco são 0,63–0,77 V e os de impedância de fonte são 67,5–82,5 Ω. Os limites são critérios internos em torno de 0,7 V e 75 Ω. [Analog Devices, AN-2543](https://www.analog.com/en/resources/app-notes/an-2543.html)

A TI especifica até 9,8 Ω para TMUX1134 a 3,3 V ±10%, com 10 mA e temperatura de −40 a 125 °C. Todos os ramos da carga de teste ficaram abaixo de 10 mA no cálculo. O modelo usa esse limite de resistência como envelope de engenharia. A corrente com a saída em curto ao terra ficou abaixo de 11,30 mA por ramo e 58,41 mA no conjunto, por resistores. Com reserva de 75 mA no regulador, entrada de 5,5 V e ambiente de 85 °C, a estimativa térmica é 118,3 °C de junção usando o RθJA da placa de referência. A saída do LP5907 exige capacitância efetiva de 0,7 a 10 µF com ESR especificada, considerando polarização, temperatura e tolerância. VOH e VOL do ACT08 à carga de entrada das chaves são compatíveis com VIH de 1,35 V e VIL de 0,8 V das chaves. A abordagem direta com ACT244 ligado à alimentação de 4,5–5,5 V falhou na triagem de branco mesmo com valores E96 ajustados. [TI TMUX1134, SCDS412B, §§ 6.3 e 6.6](https://www.ti.com/lit/ds/symlink/tmux1134.pdf) · [TI LP5907, SNVS798Q, §§ 5.3 a 5.6](https://www.ti.com/lit/ds/symlink/lp5907.pdf) · [TI SN74ACT08, SCAS535E, § 4](https://www.ti.com/lit/ds/symlink/sn74act08.pdf) · [TI SN74ACT244, SCAS517G](https://www.ti.com/lit/ds/symlink/sn74act244.pdf)

No ngspice, um canal R/G com chaves de condutância comandadas, 75 Ω e 400 pF concentrados reproduziu as transições 3→4, 4→7 e 7→0 dentro de ±7 mV do valor de equilíbrio na janela de 128 a 159 ns. A simulação distribuída exploratória com 64 seções RLC, cabo nominal de 75 Ω/25 ns, 20 pF na fonte e 30 pF no receptor excedeu essa tolerância. A transição 3→4 desviou até 15,1 mV na janela, com sensibilidade à discretização. O controle com 2 nF no receptor manteve pelo menos 0,120 V após comandar preto. O teste preserva o limite de ±7 mV e registra ambos os casos como margens abertas. Os modelos não incorporam o regulador dinâmico, a proteção do conector ou a resposta de um monitor. Para a integração do KiCad faltam a temporização do raster físico, a interface VGA de sincronismo, o conector e sua proteção. A resposta distribuída, o degrau na alimentação local e o teste com cabo e monitor precisam de fechamento antes da fabricação.

## Temporização do raster discreto

Cinco CD74ACT161M96 contam em FRAME_CLK. O caminho de scan usa CD74ACT20M96, CD74ACT02M96, SN74ACT00DR, SN74ACT04DR e SN74ACT32DR. Em PH3, oito seções de SN74ACT74DR capturam HSYNC, VSYNC, apagamento, as duas cargas síncronas e três habilitações de estágios superiores. A saída complementar da carga horizontal habilita a contagem vertical. Os controles registrados ficam estáveis no flanco de contagem seguinte. A habilitação do contador vertical alto usa RCO do primeiro CD74ACT161 e os quatro bits do contador médio, sem encadear o RCO que já recebe uma habilitação registrada. Isso mantém a interpretação de 198 e 524 inclusive nas passagens de nibble. O reset local de vídeo cai com POR_N e é liberado por duas seções ACT74 em PH1. [TI CD74ACT161, SCHS298B, pp. 7–8](https://www.ti.com/lit/ds/symlink/cd54act161.pdf) · [TI SN74ACT74, SCAS520J, §§ 4.5–4.6](https://www.ti.com/lit/ds/symlink/sn74act74.pdf)

O orçamento usa 5 V ±0,5 V, −40 a 85 °C, carga de referência de 50 pF, bordas de ensaio dos fabricantes, 20 ns de diferença relativa entre clocks locais e 5 ns de percurso adicional de dados. PH3 fica nominalmente 96 ns após FRAME_CLK e 64 ns antes do próximo. As margens estimadas de setup são 6,2 ns para HSYNC, 19,0 ns para VSYNC, 6,6 ns para apagamento, 30,2 ns para carga vertical e 28,0 ns para carry vertical alto. A carga síncrona tem 20,7 ns de setup no próximo FRAME_CLK. As janelas de hold com reserva de 1 ns são 43 ns para captura em PH3 e 75 ns para os controles no contador. O fabricante lista setup de LOAD e hold de ENP/ENT, mas não explicita todas as combinações de setup/hold desses controles. A separação das bordas fornece margem de projeto. O pulso alto estimado é ≥11 ns nas hipóteses do teste. [TI ACT00, Rev. F](https://www.ti.com/lit/ds/symlink/sn74act00.pdf) · [TI ACT04, SCAS518F](https://www.ti.com/lit/ds/symlink/sn74act04.pdf) · [TI CD74ACT20, SCHS320](https://www.ti.com/lit/ds/symlink/cd74act20.pdf) · [TI CD74ACT02, SCHS309B](https://www.ti.com/lit/ds/symlink/cd74act02.pdf) · [TI ACT32, Rev. E](https://www.ti.com/lit/ds/symlink/sn74act32.pdf)

Um SN74ACT244DWR candidato separa oito ramos locais. São dois de FRAME_CLK (2 e 3 contadores), dois de PH3 (4 seções ACT74 cada), um de PH1 (2 seções ACT74) e três para reset local (3 contadores + 1 ACT74, 2 contadores + 2 ACT74 e 5 ACT74). Os ramos ficam entre 26 e 50 pF com 10 pF de placa, 10 pF por entrada ACT161 e orçamento de 8 pF por entrada ACT74. ACT74 tem capacitância típica de 3 pF a 5 V. A netlist atual tem cinco destinos em FRAME_CLK, quatro destinos lógicos em PH3 mais J2 e três destinos lógicos em PH1 mais J2. Os taps acrescentam respectivamente dois, dois e um pinos de entrada ACT244. O reset da CPU passa a atender dois pinos CLR de ACT74 para o sincronizador. A análise conserva a margem estimada dos ramos locais sob suas premissas. Os taps do clock original, a recuperação dos pinos de reset, a diferença de borda entre os dois estágios e o efeito sobre KSEL precisam ser conferidos no esquema integrado, na extração da PCB e em bancada. [TI ACT244, SCAS517G, §§ 5.3 e 5.5–5.6](https://www.ti.com/lit/ds/symlink/sn74act244.pdf)

A simulação com atrasos de propagação exercitou os mesmos 208.950 ciclos, dois quadros, 256 cores, reset funcional e reinício de POR. Uma versão que captura em PH2 com 20 ns de atraso no clock dos contadores perdeu a janela de apagamento em x=128, y=0. O modelo digital usa atrasos inerciais, e o teste de janela calcula margens separadamente. O resultado cobre o raster e seus controles sob os atrasos injetados. A resposta da porta VGA completa e os atrasos reais de placa continuam pendentes.

## Folha de raster no KiCad

A hierarquia da placa principal inclui a folha Raster VGA. U201 divide FRAME_CLK, PH3, PH1 e o reset local. U202 sincroniza a liberação de POR. U203–U207 contam, U208–U211 registram os controles e o sincronismo e U212–U223 realizam a decodificação. C201–C223 são locais por CI e C224 reserva capacitância de entrada. TP201–TP203 expõem HSYNC_N, VSYNC_N e janela ativa para ensaio. O esquema mantém OUT disponível para a folha de saída RGB332.

A exportação KiCad 9 passou no ERC e na leitura independente da netlist. O auditor conferiu os oito ramos, a pinagem das contagens e o estado das portas em 104.475 posições alcançáveis. As mutações de reset funcional, fase errada e decodificação de fim de linha foram rejeitadas. Trata-se de revisão da implementação lógica e elétrica no esquema. A interface de saída, o layout e a extração de atrasos seguem pendentes.
