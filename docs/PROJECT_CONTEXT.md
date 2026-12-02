# Contexto do ISA-1
Consolidação inicial em 2026-12-01. ISA-1 homenageia Isabel e Instruction Set Architecture. Objetivo: computador caseiro de 8 bits com lógica discreta 74HC/ACT/HCT, CPU própria, memória, teclado e vídeo; confiabilidade e funcionalidade antes de redução de CIs. Alvo de animação ~24 FPS, sincronismo contínuo, VGA RGB332. Protótipo DIP em protoboard; produto final PCB única SOIC, soldagem caseira. Monitor disponível Arzopa USB-C/mini-HDMI; conversão VGA ainda a qualificar.
## Arquitetura existente (Rev9, não confundir com objetivo)
XO 31,25 MHz, anel de cinco fases de 32 ns, ciclo 160 ns (6,25 MHz). PC 16 bits. Flash separadas de opcode e imediato, duas Flash de LUT ADD/NAND; SRAM 32 KiB endereçada por MAR_H[6:0]:MAR_L. Opcode de 6 bits: fonte bits 1:0 IMM/ALU/RAM/IN; destino bits 4:2 OPB/ACC/OUT/MAR_L/MAR_H/STORE/JMP/JCC; bit5 seleciona ADD/NAND conforme implementação. STORE de fonte RAM proibido (0x16). JCC usa ACC7. Conferir simulation/cpu_core.v, cpu_bus.v, cpu_control.v, sram_control.v e netlist. IN possui 2 bits; OUT possui 6 bits de cor e 2 de sync, portanto ainda NÃO atende RGB332. Pilha e flags completas não demonstradas na arquitetura atual; reconciliar requisitos anteriores antes de fechar ISA. Flash WE# alto e A16 baixo: save interno ainda não implementado.

O esquema CPU Rev10 candidato conecta as oito entradas do teclado mecânico e o controle KSEL. A Rev9 continua como referência de regressão. Veja [REV10_ENGINEERING.md](REV10_ENGINEERING.md) para módulos, ensaios e limites do novo esquema.
## Teclado
Atual: 64 teclas mecânicas, matriz elétrica 8×8 e cinco fileiras físicas em QWERTY escalonado. O mapa Rev10 e seu contrato elétrico estão em [REV10_KEYBOARD.md](REV10_KEYBOARD.md).

Referência histórica:
Quatro membranas 4x4 lado a lado, matriz 4x16, sem diodos por tecla. Layout aprovado:
```
1 2 3 4 | 5 6 7 8 | 9 0 - = | ESC TAB CAPS DEL
Q W E R | T Y U I | O P [ ] | SHIFT CTRL ALT FN
A S D F | G H J K | L ; ' / | HOME UP END BKSP
Z X C V | B N M , | SPACE . ? \\ | LEFT DOWN RIGHT ENTER
```
Modificadores sequenciais, CAPS persistente, FN+1..0 F1..F10. Bloquear sobreposição até liberação estável; cinco scans de debounce no modelo. Sem necessidade de acordes simultâneos. Sem mouse. Candidato: HC4051 seleciona linha aterrada, HC4067 coluna, MAR_L[5:4]/[3:0], IN bit0; demais linhas flutuantes, pull-ups nas colunas. Ainda não aprovado eletricamente.


2026-12-02: User approved replacing membrane 4x16 with 64 mechanical keys, electrical 8x8 matrix and conventional staggered physical QWERTY layout (not an 8x8 physical grid). Exact key mapping and diode/electrical qualification pending. Preserve legacy regression only. Run 46925692130 (9b2753c) failed at bitmap cycle 1199 row 0; prior scan/control/dynamic tests passed. Source inspection identifies MAR_H retained from VGA routine page, so candidate scratch writes target wrong SRAM page. Candidate patch clears MAR_H in an idle slot before scan; original return sequence preserved. Test adds write address checks, counts and all 32768-byte guard. CI pending; no fabrication approval.

## 2026-12-02 — comprimento de cabo VGA de referência
Usuário definiu cabo de 1,5 m como requisito de uso, não 5 m. Modelo de linha distribuída de 75 Ω escalado linearmente de 5 m para 1,5 m: R=0,15 Ω, L=562,5 nH, C≈100 pF, atraso nominal 7,5 ns; 64 seções e receptor de 30 pF. Novo teste exige erro máximo de 7 mV nas três transições existentes, janela 128..159 ns, sem relaxar amplitude ou precisão. Mantidos integralmente controles negativos de 5 m e 2 nF; 5 m exploratório, não requisito de uso. CI ainda pendente; não inferir aprovação pelo comprimento. Modelo de um canal, não valida cabo real, conversor, ESD ou todos os cantos. Run anterior 46994853661 SHA fa0562288c74717dea96ca7c591e3302107983cb: vídeo e consolidação aprovados; quatro testes candidato 10 CIs, 262144 transições, 208950 ciclos, margens condicionais 9/22,4/52 ns; dez módulos omitidos. Fabricação bloqueada.
