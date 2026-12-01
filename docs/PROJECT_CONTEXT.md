# Contexto do ISA-1
Consolidação inicial em 2026-12-01. ISA-1 homenageia Isabel e Instruction Set Architecture. Objetivo: computador caseiro de 8 bits com lógica discreta 74HC/ACT/HCT, CPU própria, memória, teclado e vídeo; confiabilidade e funcionalidade antes de redução de CIs. Alvo de animação ~24 FPS, sincronismo contínuo, VGA RGB332. Protótipo DIP em protoboard; produto final PCB única SOIC, soldagem caseira. Monitor disponível Arzopa USB-C/mini-HDMI; conversão VGA ainda a qualificar.
## Arquitetura existente (Rev9, não confundir com objetivo)
XO 31,25 MHz, anel de cinco fases de 32 ns, ciclo 160 ns (6,25 MHz). PC 16 bits. Flash separadas de opcode e imediato, duas Flash de LUT ADD/NAND; SRAM 32 KiB endereçada por MAR_H[6:0]:MAR_L. Opcode de 6 bits: fonte bits 1:0 IMM/ALU/RAM/IN; destino bits 4:2 OPB/ACC/OUT/MAR_L/MAR_H/STORE/JMP/JCC; bit5 seleciona ADD/NAND conforme implementação. STORE de fonte RAM proibido (0x16). JCC usa ACC7. Conferir simulation/cpu_core.v, cpu_bus.v, cpu_control.v, sram_control.v e netlist. IN possui 2 bits; OUT possui 6 bits de cor e 2 de sync, portanto ainda NÃO atende RGB332. Pilha e flags completas não demonstradas na arquitetura atual; reconciliar requisitos anteriores antes de fechar ISA. Flash WE# alto e A16 baixo: save interno ainda não implementado.
## Teclado
Quatro membranas 4x4 lado a lado, matriz 4x16, sem diodos por tecla. Layout aprovado:
```
1 2 3 4 | 5 6 7 8 | 9 0 - = | ESC TAB CAPS DEL
Q W E R | T Y U I | O P [ ] | SHIFT CTRL ALT FN
A S D F | G H J K | L ; ' / | HOME UP END BKSP
Z X C V | B N M , | SPACE . ? \\ | LEFT DOWN RIGHT ENTER
```
Modificadores sequenciais, CAPS persistente, FN+1..0 F1..F10. Bloquear sobreposição até liberação estável; cinco scans de debounce no modelo. Sem necessidade de acordes simultâneos. Sem mouse. Candidato: HC4051 seleciona linha aterrada, HC4067 coluna, MAR_L[5:4]/[3:0], IN bit0; demais linhas flutuantes, pull-ups nas colunas. Ainda não aprovado eletricamente.
