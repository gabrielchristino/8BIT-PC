# PC 74xx

Computador de 8 bits feito com CIs 74xx em 10 protoboards. Tem dois LCDs 20x4
HD44780: um é a tela e o outro serve de memória RAM (DDRAM e CGRAM). Também tem
um teclado QWERTY de 38 teclas e programas em duas EEPROMs 28C256, divididos em
bancos de 256 bytes. O próprio PC grava programas novos nelas pela IDE do menu,
sem computador.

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
- **Programas gravados pelo PC**: o bit 7 do banco escolhe a EEPROM
  (bancos 0–127 no chip do sistema, 128–255 no chip novo). O bit WR do
  microcódigo forma `/WE = NAND(WR, QA)`, baixo nas fases S1–S2, igual para as
  duas EEPROMs; só a selecionada grava. `GRV` e `LER` leem banco e byte de
  destino e o banco de volta em três células da RAM. Depois de gravar, o chip
  fica uns 10 ms sem poder ser lido, então quem grava no chip do sistema espera
  rodando no chip novo (banco 0x80) e vice-versa. Os bancos 0–15 guardam o
  sistema e a IDE; o chip novo precisa ser gravado uma vez no gravador
  (`usuario.bin`: vetores e a espera).
- **Salto com dado do LCD**: o PC só carrega na fase S3, quando o LCD de RAM
  já soltou o barramento. Por isso `RETM`, `GRV` e `LER` passam o endereço
  pelo B antes do salto.
- **Reset**: zera fases, passo e PC. O banco não tem reset, então os 3
  primeiros bytes de todos os bancos saltam para `partida`. O programa
  começa com `IN` para apagar uma tecla falsa.
- **Teclado**: um 74HC393 varre a matriz, e a varredura para enquanto houver
  tecla. O 74HCT74 guarda "tecla pronta" até `IN` ler. Shift e Fn vão
  direto nos endereços da EEPROM do teclado.
