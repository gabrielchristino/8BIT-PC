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
