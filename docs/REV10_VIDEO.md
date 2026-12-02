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

O [modelo funcional](../simulation/video/vga_raster_199.v) usa cinco contadores ACT161, dois horizontais e três verticais. As cargas síncronas encerram a linha em 198 e o quadro na linha 524. HSYNC, VSYNC e a janela ativa entram em registradores ACT74 amostrados em PH2, nominalmente 64 ns após FRAME_CLK. POR_N reinicia o raster. RUN_N pertence à CPU. O controle negativo liga RUN_N ao reset do raster e reproduz a perda de posição em um reset funcional.

O ensaio local conferiu 208.950 ciclos, 1.050 linhas, 2 quadros e os 256 códigos RGB332, incluindo resets funcionais nas regiões visível e de VSYNC e reinício de alimentação no modelo. O próximo ciclo qualifica os caminhos digitais, a carga dos clocks e o DAC para 75 Ω antes da integração no KiCad. A leitura de estado do raster pelo software e a geração de imagens e animações continuam pendentes.

## DAC candidato para 75 Ω

OUT[7:0] passa por dois SN74ACT08DR. Cada porta combina um bit com o sinal registrado de janela ativa. Dois TMUX1134PWR, alimentados pelo mesmo 3,3 V local usado como referência de cor, ligam cada resistência ponderada a 3,3 V quando o bit filtrado é um e a GND quando é zero. A referência local vem de LP5907MFX-3.3/NOPB. A resistência de 3,01 kΩ de 3,3 V a GND mantém a corrente mínima de 1 mA usada na faixa garantida pelo fabricante. O apagamento seleciona GND nos oito canais. Isso mantém a terminação resistiva durante o apagamento.

| Canal | Resistências dos bits, do menos ao mais significativo | Resistência para GND | Branco em 75 Ω | Impedância de fonte | Menor passo estimado na mesma referência |
| --- | --- | --- | --- | --- | --- |
| R e G | 1,24 kΩ, 619 Ω, 309 Ω | 130 Ω | 0,663–0,725 V | 74,15–76,39 Ω | 64,9 mV |
| B | 453 Ω, 301 Ω | 130 Ω | 0,648–0,712 V | 74,87–77,26 Ω | 111,8 mV |

O modelo DC usa as tolerâncias de 1% dos resistores e da carga de teste, referência de 3,3 V ±2%, e 0–9,8 Ω por chave em série. Para cada código, os extremos seguem a monotonicidade da equação do nó com as condutâncias para a referência e para GND. A comparação de códigos vizinhos fixa a mesma referência e permite extremos independentes nas resistências. Os limites de triagem de branco são 0,63–0,77 V e os de impedância de fonte são 67,5–82,5 Ω. Os limites são critérios internos em torno de 0,7 V e 75 Ω. [Analog Devices, AN-2543](https://www.analog.com/en/resources/app-notes/an-2543.html)

A TI especifica até 9,8 Ω para TMUX1134 a 3,3 V ±10%, com 10 mA e temperatura de −40 a 125 °C. Todos os ramos da carga de teste ficaram abaixo de 10 mA no cálculo. O modelo usa esse limite de resistência como envelope de engenharia. A corrente com a saída em curto ao terra ficou abaixo de 11,30 mA por ramo e 58,41 mA no conjunto, por resistores. Com reserva de 75 mA no regulador, entrada de 5,5 V e ambiente de 85 °C, a estimativa térmica é 118,3 °C de junção usando o RθJA da placa de referência. A saída do LP5907 exige capacitância efetiva de 0,7 a 10 µF com ESR especificada, considerando polarização, temperatura e tolerância. VOH e VOL do ACT08 à carga de entrada das chaves são compatíveis com VIH de 1,35 V e VIL de 0,8 V das chaves. A abordagem direta com ACT244 ligado à alimentação de 4,5–5,5 V falhou na triagem de branco mesmo com valores E96 ajustados. [TI TMUX1134, SCDS412B, §§ 6.3 e 6.6](https://www.ti.com/lit/ds/symlink/tmux1134.pdf) · [TI LP5907, SNVS798Q, §§ 5.3 a 5.6](https://www.ti.com/lit/ds/symlink/lp5907.pdf) · [TI SN74ACT08, SCAS535E, § 4](https://www.ti.com/lit/ds/symlink/sn74act08.pdf) · [TI SN74ACT244, SCAS517G](https://www.ti.com/lit/ds/symlink/sn74act244.pdf)

No ngspice, um canal R/G com chaves de condutância comandadas, 75 Ω e 400 pF concentrados reproduziu as transições 3→4, 4→7 e 7→0 dentro de ±7 mV do valor de equilíbrio na janela de 128 a 159 ns. A simulação distribuída exploratória com 64 seções RLC, cabo nominal de 75 Ω/25 ns, 20 pF na fonte e 30 pF no receptor excedeu essa tolerância. A transição 3→4 desviou até 15,1 mV na janela, com sensibilidade à discretização. O controle com 2 nF no receptor manteve pelo menos 0,120 V após comandar preto. O teste preserva o limite de ±7 mV e registra ambos os casos como margens abertas. Os modelos não incorporam o regulador dinâmico, a proteção do conector ou a resposta de um monitor. Para a integração do KiCad faltam a temporização do raster físico, a interface VGA de sincronismo, o conector e sua proteção. A resposta distribuída, o degrau na alimentação local e o teste com cabo e monitor precisam de fechamento antes da fabricação.
