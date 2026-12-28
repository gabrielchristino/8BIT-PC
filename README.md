# PC 74xx mini

Computador de 8 bits com 20 CIs soldados numa placa padrão de 20 × 30 cm, com
o teclado na mesma placa (o gravador das EEPROMs fica numa protoboard).
Tem dois LCDs 20x4 HD44780: um é a tela e o outro é a RAM (80 bytes na tela
e 64 nas figuras, a CGRAM), então dá para ver os programas guardando dados.
Tem também um teclado QWERTY de 38 teclas lido pelo próprio programa, um
buzzer e
programas em duas EEPROMs 28C256,
divididos em bancos de 256 bytes. A ALU e o microcódigo também ficam em
EEPROMs. A IDE do menu cria e altera os programas em mnemônicos, e o próprio
computador grava na EEPROM, sem PC. Para programas maiores, o emulador tem um
compilador de uma linguagem no estilo C/JS que gera os mesmos comandos.

O projeto original, com 45 chips e 10 protoboards, está na branch `pc74xx`.
A primeira versão do mini, com 22 chips e uma RAM 62256 no lugar do segundo
LCD, está no commit `cf52640` desta branch. A Rev. 9 (VGA, 74ACT, PCB) ficou na branch
`archive/rev9-main-2026-12-23` e na tag `rev9-final`.

## Pastas

| Pasta | O que tem |
|---|---|
| `emulador/` | Emulador no nível do microcódigo, montador, programas (`programas.asm`), compilador C/JS (`compilador.js`) e exemplos (`exemplos.js`), testes e a página do navegador (`index.html`) |
| `hardware/` | Pinagens (`pecas.py`), o circuito completo (`projeto.py`), o gerador do KiCad, o verificador e os geradores da montagem |
| `hardware/kicad/` | Esquema gerado (não edite à mão: mude `projeto.py` e rode `gerar_kicad.py`) |
| `simulacao/` | Simulador do netlist chip por chip (`netsim.js`), comparado com o emulador; também roda na página, no modo "Fios e pinos" |
| `lista/` | Lista de compras com preços por loja |
| `montagem/` | Guia de montagem: a placa de 20 × 30 cm em 6 etapas com teste, com o teclado (chaves tácteis 12 × 12, montado como teclado feito à mão) e os fios em ângulo reto, todos por baixo (`hardware/definitiva.py`), e o gravador na protoboard (`hardware/montagem.py`); os dois geradores conferem com o esquema |
| `hardware/REVISAO.md` | Revisão para montagem: o que é conferido automaticamente, o que mudou em 24/12/2026 e o roteiro de teste na bancada, etapa por etapa |
| `gravador/` | Gravador das EEPROMs: programa do Arduino Nano (`gravador.ino`) e `gravar.py`, que manda um `.bin` pelo USB e confere |

## Os 20 chips

| Bloco | Chips |
|---|---|
| Relógio | 74HC14 (oscilador, botões, inversores), 74HCT74 (fases), 74HCT138 (pulsos), 74HC161 (passo), 74HCT377 (IR) |
| Controle | 2 EEPROMs de microcódigo, 74HCT377 (banco), 74HCT574 (retorno L), pull-ups do microcódigo |
| Programa | 2× 74HC161 (PC), EEPROM do sistema, EEPROM dos programas novos, pull-ups do barramento, LCD da tela |
| RAM | LCD de RAM, 74HC299 (registrador B), 74HC541 (A no barramento), 74LS156 (linhas do teclado) |
| ALU | 2 EEPROMs (nibble baixo e alto), 74HCT377 (A), 74HCT377 (flags C e Z) |

## Como o circuito é testado

O GitHub Actions (`.github/workflows/pc74xx.yml`) roda tudo sem precisar de
nada instalado no PC:

1. **Emulador**: confere a ALU dividida nas duas EEPROMs, monta os programas
   e testa menu, calculadora, notas (o texto aparece no LCD de RAM), desenho
   (com a cópia das figuras no LCD de RAM), pontos, teste de RAM (com uma
   célula defeituosa de propósito), a IDE, o compilador C/JS e os limites de relógio (até 20 kHz;
   a 40 kHz o LCD de RAM não acompanha e o emulador avisa). Grava os
   `.bin` das 6 EEPROMs como artefato.
2. **Esquema**: confere se `hardware/kicad/` é exatamente o que `projeto.py`
   gera e roda o ERC do KiCad 9. Depois exporta netlist, BOM, PDF e SVG.
3. **Verificador** (`hardware/verificar.py`): compara o netlist do KiCad com
   `projeto.py`. Também confere alimentação, desacoplamento, entradas soltas,
   saídas em conflito, pull-ups, quem dirige o barramento, os pinos das
   EEPROMs de microcódigo contra o emulador e o desacoplamento de cada bloco.
   Seis defeitos plantados de propósito precisam ser detectados.
4. **Simulação** (`simulacao/testes.js`): simula o netlist do KiCad chip por chip
   e compara com o emulador:
   - 1500 instruções iguais na partida (banco, PC, A, C, Z) e o LCD de RAM
     igual ao do emulador;
   - os pulsos do buzzer no Y6 do 74HCT138: o bipe de partida e um clique por
     tecla, iguais aos do emulador;
   - contas da calculadora digitadas pela matriz de teclas, com os diodos, e o
     teste dos 144 bytes do LCD de RAM;
   - partida com lixo nos registradores, na RAM e no banco;
   - a IDE digitando um programa, gravando nas duas EEPROMs e rodando com F1;
   - um fio trocado de propósito, que precisa ser percebido;
   - a placa do modo "Fios e pinos" da página (`emulador/placa.js`): partidas
     com lixo sem avisos, a calculadora pela fila de teclas e a Estrada jogada
     segurando ← e →.

Os relatórios, o PDF e os SVGs do esquema ficam no artefato `esquema` de
cada execução.

Para rodar localmente: `node emulador/testes.js`,
`python hardware/gerar_kicad.py`, `python hardware/verificar.py` e
`node simulacao/testes.js` (cerca de 1 minuto). O ERC e o netlist exportado pelo
KiCad só rodam no Actions.

## Decisões do circuito

- **Fases**: um contador Johnson (74HCT74) divide cada passo em 4 fases:
  - S0: o passo muda e o microcódigo estabiliza;
  - S1: o 74HCT138 dá um pulso: E da tela, E do LCD de RAM, gravação da
    EEPROM, captura do retorno L ou leitura do teclado (um por passo,
    escolhido por 3 bits);
  - S2: A, flags, IR, banco e B gravam;
  - S3: o PC muda.
- **Microcódigo**: 16 bits em 2 EEPROMs, até 16 passos por instrução (o
  quarto bit do contador de passo vai ao A13). Os sinais ativos em nível
  baixo vão gravados invertidos (`HW_BITS` em `emulador/core.js`), sem
  inversores.
- **ALU em EEPROMs**: os 4 bits baixos do opcode escolhem a operação (soma,
  subtração com e sem carry, lógicas, deslocamentos, comparação, passagem).
  A EEPROM baixa calcula os bits 0–3 e passa o carry e o "zero até aqui" para
  a alta, que dá os bits 4–7 e as flags novas. `PASS` mantém as flags, então
  carregar um valor não estraga uma comparação.
- **RAM no LCD**: a memória de dados é o segundo HD44780. O ponteiro é o
  contador de endereço dele, e o endereço de uma célula é o próprio comando
  que o posiciona: `r(n)` = `0x80 | endereço na DDRAM` (n = 0–79, na ordem
  da tela) e `cg(n)` = `0x40 | n` (CGRAM, as variáveis do sistema). RS e RW
  vêm do microcódigo (bits `RS2` e `RW2`) e o E é um pulso do 74HCT138
  passando por um inversor livre do 74HC14. `LDA m` é `RO E2 CE` (posiciona)
  e `E2 RS2 RW2 AI` (lê); o ponteiro avança sozinho, então `LDN`, `STN` e
  `CPN` andam pela memória. Os caracteres 0–7 na linha 4 do LCD de RAM
  mostram a própria CGRAM: dá para ver as variáveis do sistema mudando.
- **Registrador B** (74HC299): o LCD só dirige o barramento durante o pulso
  E, que acaba na borda RCLK, mas o PC carrega em S3. Saltos que vêm da RAM
  (`RETM`, `JBM`, `LER`, `GRV`) e `PTRM` passam por B; `LJMP` e `CALL` também
  guardam o operando em B, sem gastar RAM. O 74HC299 tem carga habilitável
  (S0 = S1 = BI) e saída 3-state no mesmo chip.
- **Velocidade**: cada acesso ao LCD de RAM leva 37–43 µs, então o relógio vai
  até uns 20 kHz (o emulador avisa quando o LCD não acompanharia).
- **Duas EEPROMs de programa**: o bit 7 do banco escolhe o chip, e as duas
  recebem o mesmo `/WE`. A do sistema (bancos 0x00–0x7F) guarda a partida, o
  menu, a IDE, a rotina do teclado (banco 19), o catálogo (banco 22) e a
  tabela das teclas (banco 23); os bancos 24–127 são para programas. A nova
  (0x80–0xFF) é toda de programas, menos o banco 0x80, a ponte de gravação.
  Os programas de fábrica (Calculadora, Notas, Desenho, Pontos e Teste) vêm na
  nova (`usuario.bin`), e a IDE pode alterá-los.
- **Gravação**: `GRV` grava um byte e volta por um banco guardado na RAM
  (três células seguidas da CGRAM: banco, byte e banco de volta). Como
  não dá para buscar instruções num chip que está gravando (~10 ms de DATA
  polling), a espera de uma gravação na EEPROM do sistema roda na ponte
  (banco 0x80 da nova), e a de uma gravação na nova roda no sistema.
- **Teclado por software**: `KEY` (um pulso do 74HCT138) põe em nível baixo a linha escolhida pelos
  3 bits baixos de A (74LS156, coletor aberto) e lê as 5 colunas direto no
  barramento. Cada tecla tem um diodo Schottky em série (coluna → tecla →
  diodo → linha): sem ele, duas teclas da mesma linha (como Shift e Fn, que
  formam F1–F10) ligariam dois bits do barramento e dariam curto quando
  outro chip escrevesse nele. A rotina `tc_tecla` varre as 8 linhas, só
  aceita uma tecla nova depois de duas varreduras sem nenhuma (filtro de
  repique) e traduz pela tabela de 160 bytes (Shift e Fn são teclas da matriz).
- **Buzzer**: um disco piezo entre o +5 V e a saída livre Y6 do 74HCT138, com
  1 kΩ em série. `BIP` dá um pulso de um quarto de passo, que é um clique. Num
  laço (`BIP`, `SUI 1`, `JNZ`) são 6 passos por clique: a 8 mil passos/s, cerca
  de 1,4 kHz, e o potenciômetro do relógio muda o tom. A partida dá um bipe de
  80 cliques, e cada tecla nova dá um clique. Na página do emulador, marque
  "Som do buzzer" para ouvir.
- **Reset**: zera fases, passo e PC. O banco não tem reset, então os 3
  primeiros bytes de todos os bancos saltam para `partida`.
- **Gravar as EEPROMs**: carregue `gravador/gravador.ino` no Arduino Nano,
  instale o pyserial (`pip install pyserial`), rode `node emulador/gerar-bins.js`,
  ponha a EEPROM no lugar dela na protoboard (no soquete torneado fixo nela, pino 1 marcado) e rode
  `python gravador/gravar.py COM5 emulador/bins/programa.bin`, trocando a porta
  e o arquivo. Cada arquivo vai num chip: `programa.bin` → U12,
  `usuario.bin` → U13, `microcodigo0/1.bin` → U6/U7 e `alu_baixa/alta.bin`
  → U17/U18. Marque cada chip com o nome do arquivo.
- **IDE**: menu → IDE. A lista mostra os programas do catálogo e "+ Novo"; C
  copia e A apaga. No editor cada linha é uma instrução em mnemônicos
  (`03>LDI   05`); textos seguidos aparecem juntos (`PRT  "Ola!"`). Digitar
  abre uma linha nova antes do cursor, e Enter a grava (operandos em
  hexadecimal ou `'c'`, `LJMP bb:aa`, `PRT "texto"`; o `:` é Shift + `.` e o
  `;` é Shift + `,`), Fn+⌫ apaga a linha,
  → entra no banco de um `LJMP`, F1 roda e Esc volta. Inserir ou apagar
  linhas corrige os saltos do banco.
- **Compilador C/JS**: na página do emulador, "Programa em C/JS". Variáveis
  de 8 bits (`var x = 5;`, `var lista[8];`, `const N = 3;`), `if`/`else`,
  `while`, `for`, `do`/`while`, funções com parâmetros e `return`, contas
  (`+ - * / % & | ^ ~ << >>`), comparações e `&& || !`, e as prontas `cls()`,
  `print("texto", x)`, `putc(c)`, `cursor(linha, coluna)`, `key()`,
  `waitkey()`, `beep()`, `tone(periodo, vezes)`, `delay(n)`, `rnd()`,
  `exit()`, `pressed(tecla)` (a tecla está segurada agora? para jogos) e
  `lcd(comando)` (por exemplo, desenhar figuras na CGRAM do LCD principal). "Compilar e carregar" põe o programa nos bancos livres, com uma
  entrada no catálogo: ele aparece no menu e a IDE do PC o abre. As variáveis
  ficam no LCD de RAM (72 células), não há recursão (cada função tem células
  fixas) e programas grandes ocupam vários bancos, com `LJMP` entre eles.
  Um otimizador limpa o código gerado: tira `LDA`/`LDI`/`STA` que não mudam
  nada, `CPI 0` quando a última conta já deixou a flag Z certa, saltos para a
  linha seguinte e código que nunca roda; multiplica por número fixo com
  deslocamentos e somas, escreve números fixos direto com `PRT` e põe no
  lugar da chamada as rotinas prontas usadas uma vez só. Um `for` de
  contagem fixa é desenrolado, e aí `a[i]` vira célula direta.
- **Exemplos do compilador** (`emulador/exemplos.js`, no seletor da página):
  "Contar", "Corrida" e "Estrada". A Corrida é um jogo de pixels grandes no estilo dos primeiros
  consoles. A estrada de 20 × 8 pixels (4 figuras da CGRAM: nada, pixel de
  cima, de baixo, os dois) anda para a esquerda com curvas, e o seu carro
  desvia dos outros segurando as setas. Cada quadro leva cerca de 0,2 s a
  10 kHz e fica mais rápido conforme os pontos sobem. A "Estrada" é a mesma
  ideia vista de trás do carro, em perspectiva: a estrada se estreita até o
  horizonte, faz curvas que empurram o carro para fora e os outros carros
  crescem ao se aproximar. As bordas e a faixa são figuras da CGRAM
  redesenhadas a cada quadro, com listras que descem. No emulador, segurar
  uma tecla do seu teclado a mantém apertada no PC até soltar, como no
  teclado de verdade.
- **Tela gráfica ST7920 (opcional)**: um LCD
  gráfico de 128 × 64 ligado junto com a LCD de 20 × 4, no mesmo barramento
  e nos mesmos RS = IR0 e RW = IR1, com o enable vindo do Y7 do 74HCT138, o
  único código de pulso que sobrava (E3). Seis instruções novas nos opcodes
  livres: `OUTC3`, `OUT3`, `CMD3 n`, `PRT3 n` escrevem; `STAT3` e `IN3`
  leem para a RAM pelo B, porque os opcodes livres com RW = 1 não têm a
  operação PASS da ALU. O sistema continua todo na LCD de texto; o
  compilador ganhou `gcls`, `gpos`/`gbyte` (8 pixels por vez),
  `pixel(x, y)` e o texto de 16 × 4 da tela gráfica (`gcursor`, `gprint`,
  `gputc`). No exemplo "Gráficos", a moldura sai com `gbyte`, as
  montanhas ponto a ponto e o carrinho anda com as setas. Medido a 10 kHz:
  apagar tudo 0,25 s, a tela inteira byte a byte 0,6 s (laço desenrolado),
  um ponto com `pixel` 25 ms (lê e grava 16 pixels). No hardware, o Y7 é
  ativo em nível baixo e o E do ST7920 é ativo em alto: como as 6 portas do
  74HC14 estão em uso, quem inverte é um BC547 (Q1) com R8 de 10 kΩ na base
  e R9 de 10 kΩ de pull-up no coletor. A tela fica em cima da placa, entre
  a LCD de texto e a de RAM (as três lado a lado), sobre apoios e ligada por
  20 jumpers à barra J_LCD3 (PSB em +5 V para o modo paralelo; contraste no
  trimpot do próprio módulo). Está
  no esquema, na placa definitiva (etapa "Tela gráfica (preparação)"), no
  modo "Fios e pinos" e na lista de compras (segunda compra, no Mercado
  Livre: a Mult não tem o ST7920). Sem a tela, nada muda; com ela, é só
  regravar o microcódigo.
- **Fios e pinos** (seletor de modo na página): em vez do emulador rápido,
  roda o próprio esquema do KiCad. Os 20 CIs, os 2 LCDs, a tela gráfica e o Q1 são simulados pela
  tabela do datasheet (`simulacao/netsim.js`), ligados pelas 153 redes de
  `hardware/projeto.json`; o oscilador vira a cada meio período, as teclas
  fecham as chaves da matriz (com os diodos) e o buzzer, os registradores e o
  barramento são lidos dos fios. Um painel mostra qualquer CI como um DIP
  visto de cima, com o nível de cada pino, a rede ligada nele e quem está
  dirigindo; "Meio período" avança o oscilador meio ciclo. "A placa ao vivo"
  desenha a placa definitiva do guia de montagem (`montagem/definitiva.js`)
  vista através: os 459 fios acendem conforme o tempo que a rede de cada um
  passou em 1 desde o último quadro, os pinos idem, a tecla apertada afunda e
  o buzzer pisca a cada clique (`emulador/vista.js`). Dá para aproximar 2× ou
  3×, passar o mouse num pino para ver a rede e clicar num chip para abrir os
  pinos dele. Roda a uns 60 mil
  passos/s num computador comum, então os jogos andam no tempo da placa
  (10 a 20 kHz). As EEPROMs são as mesmas do modo rápido: o que se compila
  ou grava na IDE vale nos dois.
  Para o PC de verdade, "Baixar programa.bin e usuario.bin" entrega as duas
  EEPROMs de programa como estão no emulador, para o gravador. Recompilar
  com o mesmo nome substitui o programa; apagar na IDE libera só o primeiro
  banco de um programa de vários bancos.
