# PC 74xx mini

Computador de 8 bits com 22 CIs em 5 protoboards (mais uma para o gravador).
Tem um LCD 20x4 HD44780 como tela, um teclado QWERTY de 38 teclas lido pelo
próprio programa, 256 bytes de RAM (62256) e programas em duas EEPROMs 28C256,
divididos em bancos de 256 bytes. A ALU e o microcódigo também ficam em
EEPROMs. A IDE do menu cria e altera os programas em mnemônicos, e o próprio
computador grava na EEPROM, sem PC.

O projeto original, com 45 chips, 10 protoboards e dois LCDs (um deles usado
como RAM), está na branch `pc74xx`. A Rev. 9 (VGA, 74ACT, PCB) ficou na branch
`archive/rev9-main-2026-12-23` e na tag `rev9-final`.

## Pastas

| Pasta | O que tem |
|---|---|
| `emulador/` | Emulador no nível do microcódigo, montador, programas (`programas.asm`), testes e a página do navegador (`index.html`) |
| `hardware/` | Pinagens (`pecas.py`), o circuito completo (`projeto.py`), o gerador do KiCad e o verificador |
| `hardware/kicad/` | Esquema gerado (não edite à mão: mude `projeto.py` e rode `gerar_kicad.py`) |
| `simulacao/` | Simulador do netlist chip por chip, comparado com o emulador |
| `lista/` | Lista de compras com preços por loja |
| `montagem/` | Guia de montagem: arrumação das protoboards na mesa, posição de cada peça e cada fio, inclusive do gravador (`hardware/montagem.py` gera e confere com o esquema) |
| `gravador/` | Gravador das EEPROMs: programa do Arduino Nano (`gravador.ino`) e `gravar.py`, que manda um `.bin` pelo USB e confere |

## Os 22 chips

| Protoboard | Chips |
|---|---|
| Relógio | 74HC14 (oscilador, botões, inversores), 74HCT74 (fases), 74HC138 (pulsos), 74HC161 (passo), 74HCT377 (IR) |
| Controle | 2 EEPROMs de microcódigo, 74HCT377 (banco), 74HCT574 (retorno L) |
| Programa | 2× 74HC161 (PC), EEPROM do sistema, EEPROM dos programas novos, pull-ups do barramento, LCD |
| RAM | 62256, 2× 74HC161 (ponteiro), 74HC541 (A no barramento), 74LS156 (linhas do teclado) |
| ALU | 2 EEPROMs (nibble baixo e alto), 74HCT377 (A), 74HCT377 (flags C e Z) |

## Como o circuito é testado

O GitHub Actions (`.github/workflows/pc74xx.yml`) roda tudo sem precisar de
nada instalado no PC:

1. **Emulador**: confere a ALU dividida nas duas EEPROMs, monta os programas
   e testa menu, calculadora, notas, desenho, pontos, teste de RAM (com uma
   célula defeituosa de propósito), a IDE e os limites de relógio. Grava os
   `.bin` das 6 EEPROMs como artefato.
2. **Esquema**: confere se `hardware/kicad/` é exatamente o que `projeto.py`
   gera e roda o ERC do KiCad 9. Depois exporta netlist, BOM, PDF e SVG.
3. **Verificador** (`hardware/verificar.py`): compara o netlist do KiCad com
   `projeto.py`. Também confere alimentação, desacoplamento, entradas soltas,
   saídas em conflito, pull-ups, quem dirige o barramento, os pinos das
   EEPROMs de microcódigo contra o emulador e as colunas de cada protoboard.
   Seis defeitos plantados de propósito precisam ser detectados.
4. **Simulação** (`simulacao/testes.js`): simula o netlist do KiCad chip por chip
   e compara com o emulador:
   - 1500 instruções iguais na partida (banco, PC, A, ponteiro, C, Z);
   - contas da calculadora digitadas pela matriz de teclas, com os diodos;
   - partida com lixo nos registradores, na RAM e no banco;
   - a IDE digitando um programa, gravando nas duas EEPROMs e rodando com F1;
   - um fio trocado de propósito, que precisa ser percebido.

Os relatórios, o PDF e os SVGs do esquema ficam no artefato `esquema` de
cada execução.

Para rodar localmente: `node emulador/testes.js`,
`python hardware/gerar_kicad.py`, `python hardware/verificar.py` e
`node simulacao/testes.js` (uns 12 minutos). O ERC e o netlist exportado pelo
KiCad só rodam no Actions.

## Decisões do circuito

- **Fases**: um contador Johnson (74HCT74) divide cada passo em 4 fases:
  - S0: o passo muda e o microcódigo estabiliza;
  - S1: o 74HC138 dá um pulso: E do LCD, gravação da RAM, gravação da
    EEPROM ou captura do retorno L (um por passo, escolhido por 3 bits);
  - S2: A, flags, IR e banco gravam;
  - S3: o PC e o ponteiro da RAM mudam.

  Uma instrução não pode carregar o ponteiro da RAM com um byte do programa
  (`RO MI`) no mesmo passo em que o PC muda; o construtor do microcódigo
  confere isso.
- **Microcódigo**: 16 bits em 2 EEPROMs. Os sinais ativos em nível baixo vão
  gravados invertidos (`HW_BITS` em `emulador/core.js`), sem inversores.
- **ALU em EEPROMs**: os 4 bits baixos do opcode escolhem a operação (soma,
  subtração com e sem carry, lógicas, deslocamentos, comparação, passagem).
  A EEPROM baixa calcula os bits 0–3 e passa o carry e o "zero até aqui" para
  a alta, que dá os bits 4–7 e as flags novas. `PASS` mantém as flags, então
  carregar um valor não estraga uma comparação.
- **RAM**: a 62256 usa só 256 bytes (A8–A14 no GND). O ponteiro é um par de
  74HC161 que carrega do barramento ou conta. `LDA`, `STA`, `LJMP` e `CALL`
  mexem nele (os dois últimos usam a célula 0xFF de rascunho), então o
  ponteiro é carregado logo antes de `LDN`, `STN`, `LER` e `GRV`.
- **Duas EEPROMs de programa**: o bit 7 do banco escolhe o chip, e as duas
  recebem o mesmo `/WE`. A do sistema (bancos 0x00–0x7F) guarda a partida, o
  menu, a IDE, a rotina do teclado (banco 19), o catálogo (banco 22) e a
  tabela das teclas (banco 23); os bancos 24–127 são para programas. A nova
  (0x80–0xFF) é toda de programas, menos o banco 0x80, a ponte de gravação.
  Os programas de fábrica (Calculadora, Notas, Desenho, Pontos e Teste) vêm na
  nova (`usuario.bin`), e a IDE pode alterá-los.
- **Gravação**: `GRV` grava um byte e volta por um banco guardado na RAM. Como
  não dá para buscar instruções num chip que está gravando (~10 ms de DATA
  polling), a espera de uma gravação na EEPROM do sistema roda na ponte
  (banco 0x80 da nova), e a de uma gravação na nova roda no sistema.
- **Teclado por software**: `KEY` põe em nível baixo a linha escolhida pelos
  3 bits baixos de A (74LS156, coletor aberto) e lê as 5 colunas direto no
  barramento. Cada tecla tem um diodo Schottky em série (coluna → tecla →
  diodo → linha): sem ele, duas teclas da mesma linha (como Shift e Fn, que
  formam F1–F10) ligariam dois bits do barramento e dariam curto quando
  outro chip escrevesse nele. A rotina `tc_tecla` varre as 8 linhas, só
  aceita uma tecla nova depois de duas varreduras sem nenhuma (filtro de
  repique) e traduz pela tabela de 160 bytes (Shift e Fn são teclas da matriz).
- **Reset**: zera fases, passo e PC. O banco não tem reset, então os 3
  primeiros bytes de todos os bancos saltam para `partida`.
- **Gravar as EEPROMs**: carregue `gravador/gravador.ino` no Arduino Nano,
  instale o pyserial (`pip install pyserial`), rode `node emulador/gerar-bins.js`,
  ponha a EEPROM no ZIF e rode
  `python gravador/gravar.py COM5 emulador/bins/programa.bin`, trocando a porta
  e o arquivo. Cada arquivo vai num chip: `programa.bin` → U12,
  `usuario.bin` → U13, `microcodigo0/1.bin` → U6/U7 e `alu_baixa/alta.bin`
  → U19/U20. Marque cada chip com o nome do arquivo.
- **IDE**: menu → IDE. A lista mostra os programas do catálogo e "+ Novo"; C
  copia e A apaga. No editor cada linha é uma instrução em mnemônicos
  (`03>LDI   05`); textos seguidos aparecem juntos (`PRT  "Ola!"`). Digitar
  abre uma linha nova antes do cursor, e Enter a grava (operandos em
  hexadecimal ou `'c'`, `LJMP bb:aa`, `PRT "texto"`), Fn+⌫ apaga a linha,
  → entra no banco de um `LJMP`, F1 roda e Esc volta. Inserir ou apagar
  linhas corrige os saltos do banco.
