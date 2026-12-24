# PC 74xx

Computador de 8 bits feito com CIs 74xx em 10 protoboards. Tem dois LCDs 20x4
HD44780: um é a tela e o outro serve de memória RAM (DDRAM e CGRAM). Também tem
um teclado QWERTY de 38 teclas e programas em duas EEPROMs 28C256, divididos em
bancos de 256 bytes. A IDE do menu cria e altera os programas em mnemônicos e o
próprio PC grava na EEPROM, sem computador.

A Rev. 9 deste repositório (VGA, 74ACT, PCB) ficou guardada na branch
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

## Como o circuito é testado

O GitHub Actions (`.github/workflows/pc74xx.yml`) roda tudo sem precisar de
nada instalado no PC:

1. **Emulador**: monta os programas e testa menu, calculadora, notas, desenho,
   teste de RAM e limites de relógio. Grava os `.bin` das 6 EEPROMs como artefato.
2. **Esquema**: confere se `hardware/kicad/` é exatamente o que `projeto.py`
   gera e roda o ERC do KiCad 9. Depois exporta netlist, BOM, PDF e SVG.
3. **Verificador** (`hardware/verificar.py`): compara o netlist do KiCad com
   `projeto.py`. Também confere alimentação, desacoplamento, entradas soltas,
   saídas em conflito, pull-ups de coletor aberto e de saídas LS em entradas HC,
   e quem dirige o barramento. Confere ainda os pinos das EEPROMs de
   microcódigo contra o emulador e as colunas de cada protoboard. Seis defeitos
   plantados de propósito precisam ser detectados.
4. **Simulação** (`simulacao/testes.js`): simula o netlist do KiCad chip por chip
   e compara com o emulador:
   - 1200 instruções iguais na partida;
   - menu e contas da calculadora digitadas pela matriz de teclas;
   - partida com lixo nos registradores;
   - um fio trocado de propósito, que precisa ser percebido.

Os relatórios, o PDF e os SVGs do esquema ficam no artefato `esquema` de
cada execução.

Para rodar localmente: `node emulador/testes.js`,
`python hardware/gerar_kicad.py`, `python hardware/verificar.py` e
`node simulacao/testes.js`. O ERC e o netlist exportado pelo KiCad só rodam
no Actions.

## Decisões do circuito

- **Fases**: um contador Johnson (74HCT74) divide cada passo em 4 fases, sem
  glitches:
  - S0: o passo muda;
  - S1: pulso E dos LCDs e captura do registrador de retorno L;
  - S2: os registradores gravam;
  - S3: o PC e o banco mudam.
- **EEPROMs**: os sinais ativos em nível baixo vão gravados invertidos nas
  EEPROMs (`HW_BITS` em `emulador/core.js`), sem inversores. O carry de
  entrada é calculado no microcódigo (`CC ? C : SU`), e HLT congela o contador
  de passos.
- **Duas EEPROMs de programa**: o bit 7 do banco escolhe o chip, e as duas
  recebem o mesmo `/WE`. A do sistema (bancos 0x00–0x7F) guarda a partida, o
  menu, a IDE (bancos 0–21) e o catálogo de programas (banco 22); os bancos
  23–127 são para programas. A nova (0x80–0xFF) é toda de programas, menos o
  banco 0x80, a ponte de gravação. Os programas de fábrica (Calculadora,
  Notas, Desenho, Pontos e Teste) vêm na nova (`usuario.bin`, gravado uma vez
  no gravador) e a IDE pode alterá-los. Um programa novo vai para o primeiro
  banco livre: primeiro os do sistema, depois os da nova.
- **Gravação**: o bit WR do microcódigo forma `/WE = NAND(WR, QA)`, baixo nas
  fases S1–S2. `GRV` e `LER` leem banco e byte de destino e o banco de volta
  em três células da RAM. Toda gravação passa pela rotina `grava` (banco 18):
  depois de gravar, ela lê o mesmo endereço até o byte voltar certo (durante
  os ~10 ms a X28C256 devolve o bit 7 invertido, o DATA polling). Como não dá
  para buscar instruções num chip que está gravando, a espera de uma gravação
  na EEPROM do sistema roda na ponte (banco 0x80 da nova); a de uma gravação
  na nova roda no sistema. Só o software protege os bancos 0–21.
- **Gravar as EEPROMs**: carregue `gravador/gravador.ino` no Arduino Nano
  (IDE do Arduino, placa "Arduino Nano"), instale o pyserial
  (`pip install pyserial`), ponha a EEPROM no ZIF e rode
  `python gravador/gravar.py COM5 emulador/bins/programa.bin`, trocando a porta
  e o arquivo. Ele desliga a proteção de escrita da X28C256, grava só os
  bytes que mudaram e confere tudo no fim. Cada arquivo vai num chip:
  `programa.bin` → U9, `usuario.bin` → U45, `microcodigo0/1/2.bin` →
  U12/U13/U14 e `teclado.bin` → U20. Marque cada chip com o nome do arquivo.
- **IDE**: menu → IDE. A lista mostra os programas do catálogo e "+ Novo"; C
  copia e A apaga. No editor cada linha é uma instrução em mnemônicos
  (`03>LDI   05`); textos seguidos aparecem juntos (`PRT  "Ola!"`). Digitar
  abre uma linha nova antes do cursor (Enter também abre uma vazia), e Enter
  a grava (operandos em hexadecimal ou `'c'`,
  `LJMP bb:aa`, `PRT "texto"`), Fn+⌫ apaga a linha, → entra no banco de um
  `LJMP`, F1 roda e Esc volta. Inserir ou apagar linhas corrige os saltos do
  banco (`JMP`, `Jcc`, `CALL` e `LJMP` para o próprio banco). Cada linha nova
  leva cerca de 1 s a 10 kHz, por causa dos bytes deslocados.
- **Salto com dado do LCD**: o PC só carrega na fase S3, quando o LCD de RAM
  já soltou o barramento. Por isso `RETM`, `GRV` e `LER` passam o endereço
  pelo B antes do salto.
- **Reset**: zera fases, passo e PC. O banco não tem reset, então os 3
  primeiros bytes de todos os bancos saltam para `partida`. O programa
  começa com `IN` para apagar uma tecla falsa.
- **Teclado**: um 74HC393 varre a matriz, e a varredura para enquanto houver
  tecla. O 74HCT74 guarda "tecla pronta" até `IN` ler. Shift e Fn vão
  direto nos endereços da EEPROM do teclado.
