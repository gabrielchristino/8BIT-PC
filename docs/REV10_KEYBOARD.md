# Teclado mecânico Rev10

O [mapa de posições](../simulation/keyboard/mechanical_layout.csv) reúne as 64 teclas do ISA-1 em cinco fileiras físicas. As fileiras de letras começam a 1,5 u, 1,75 u e 2,25 u da margem esquerda. A barra de espaço usa 6,25 u, o Enter horizontal usa 2,25 u e as setas formam um T invertido. A tecla `?` tem uma posição própria, como no conjunto aprovado.

```text
ESC 1 2 3 4 5 6 7 8 9 0 - = BKSP    DEL
 TAB Q W E R T Y U I O P [ ] \       HOME
 CAPS A S D F G H J K L ; ' ENTER    END
  SHIFT Z X C V B N M , . / ?      UP
CTRL ALT       SPACE       FN   LEFT DOWN RIGHT
```

## Geometria

Adotou-se 1 u = 19,05 mm. A origem geométrica fica na quina superior esquerda. Para posicionar o centro do interruptor, multiplique `x_quarter_u + width_quarter_u/2` por 19,05/4 mm no eixo X e `physical_row + 0,5` por 19,05 mm no eixo Y. Os campos em quartos de unidade evitam arredondamento no mapa. A envoltória nominal é de 309,56 × 95,25 mm sem margem de placa, suportes ou caixa. A convenção de coordenadas a partir da borda da tecla segue a [referência de geometria do QMK](https://docs.qmk.fm/reference_configurator_support).

As larguras descrevem o espaço nominal das teclas. Tolerâncias de keycaps, estabilizadores (BKSP, SHIFT, ENTER e SPACE), furos, recortes, encaixes e cabo aguardam desenho mecânico e conferência com as peças escolhidas. Os footprints PCB Cherry MX do KiCad 9 têm a origem no pad 1. O furo central está a `(-2,54; +5,08) mm` dessa origem nos footprints inspecionados. A colocação futura deve usar o centro do interruptor definido no CSV.

## Matriz e firmware

O identificador elétrico é `8 × matrix_row + matrix_col`, de 0 a 63. As coordenadas elétricas seguem a ordem física, de cima para baixo e da esquerda para a direita, facilitando a relação entre etiqueta, bit do bitmap e numeração de referência. A linha elétrica `r` seleciona `KSEL[r]`. Após a seleção e a janela de leitura, a coluna `c` aparece como bit `c` de IN com valor 1 quando pressionada. Por exemplo, TAB usa linha 1, coluna 7. Q usa linha 2, coluna 0.

O circuito candidato usa diodo individual por tecla, com caminho de corrente de COL para ROW quando o contato fecha e o driver selecionado leva ROW a nível baixo. O teclado fica separado da PCB principal.

## Painel passivo em KiCad

Abra [rev10_keyboard_panel.kicad_pro](../hardware/rev10_keyboard_panel/rev10_keyboard_panel.kicad_pro). O esquema usa 64 chaves, 64 diodos e um conector. A referência `SWn/Dn` corresponde ao identificador elétrico mais um. A auditoria compara cada caminho COL → pino 1 de SW → pino 2 de SW → ânodo em pino 1 de D → cátodo em pino 3 de D → ROW. O pino 2 de cada BAT54 fica isolado.

| Referência | Peça candidata | Quantidade |
| --- | --- | --- |
| SW1–SW64 | CHERRY MX2A-L1NW, fixação PCB de cinco pinos | 64 |
| D1–D64 | Nexperia BAT54, SOT23 | 64 |
| J1 | Würth 61202021621, conector polarizado vertical 2×10 | 1 |

A documentação do interruptor informa bounce típico inferior a 1 ms. O tempo máximo na montagem segue sem qualificação. O BAT54 usa o footprint SOT23 para solda manual. Sua pinagem foi conferida na tabela 2 do datasheet. O conector tem passo de 2,54 mm e o furo nominal de 1,0 mm do footprint se enquadra na recomendação de 1,1 mm ±0,15 mm do fabricante. A disponibilidade comercial ainda precisa ser conferida. [CHERRY MX2A Red](https://www.cherry.de/fileadmin/media/Industrial/Switch/MX_RED/Data_sheet_MX2A_Red.pdf) · [Nexperia BAT54](https://assets.nexperia.com/documents/data-sheet/BAT54.pdf) · [Würth 61202021621](https://www.we-online.com/components/products/datasheet/61202021621.pdf)

J1 leva ROW0–ROW7 nos pinos 1–8, COL0–COL7 nos pinos 11–18 e terra nos pinos 9, 10, 19 e 20. O painel não recebe +5 V. A placa principal deverá prover pull-ups, condicionamento, seleção de linha e proteção da interface. A PCB do painel, roteamento, cabo, posicionamento dos estabilizadores e ensaios elétricos continuam pendentes.

## Interface ativa candidata

O receptor de oito bits terá dois estágios CD74ACT273M96. A opção exercitada em RTL captura as colunas no primeiro estágio com PH1 e no segundo com FRAME_CLK. No anel lógico, PH1 sobe 32 ns após FRAME_CLK e 128 ns antes do próximo FRAME_CLK. Com 3 ns de skew reservado, até 5 ns de propagação entre encapsulamentos e as condições de 50 pF e entradas de 3 ns do datasheet, o orçamento estima 105,7 ns de setup e 27 ns de hold. No controle negativo, a captura no mesmo flanco tem −1,5 ns de hold sob 3 ns de skew, usando o limite mínimo CP→Q de 3,5 ns especificado a 50 pF. Carga, borda, skew, remoção de reset e resolução da metastabilidade seguem para qualificação da placa. [TI CD74ACT273, SCHS249C, §§ 4.6–4.7](https://www.ti.com/lit/ds/symlink/cd74act273.pdf)

Mantêm-se o inversor SN74HCT14DR para cada coluna e o MOSFET AO3400A por linha como peças candidatas. O novo rastreio compara 330 Ω ±1% de série e 100 kΩ de pull-down por gate. A corrente inicial ideal em 330 Ω é até 16,84 mA a 5,5 V. Um modelo RC com fonte fixa e 0,63 a 3 nF efetivos atravessa 2,5 V em 0,226 a 1,075 µs e desce até 0,65 V em 0,664 a 3,161 µs. São cruzamentos de tensão do modelo. A capacitância de entrada de 630 pF é típica nas condições do fabricante. Limite de corrente transitória, curva de carga, condução residual, efeitos do cabo e ESD precisam de ensaios. [TI CD74ACT273](https://www.ti.com/lit/ds/symlink/cd74act273.pdf) · [TI SN74HCT14](https://www.ti.com/lit/ds/symlink/sn74hct14.pdf) · [AOS AO3400A, rev. 3.1](https://www.aosmd.com/sites/default/files/res/datasheets/AO3400A.pdf)

Abra [rev10_keyboard_interface.kicad_pro](../hardware/rev10_keyboard_interface/rev10_keyboard_interface.kicad_pro) para a folha ativa e sua raiz de bancada. A raiz representa os 21 sinais do limite da CPU com um símbolo virtual excluído da placa e da BOM. Na folha ativa, U101 recebe IMM0–7 e comanda os oito drivers de linha. J101 tem a pinagem do painel passivo. R121–R128 elevam as colunas para +5 V e U104/U105 formam os oito sinais de entrada ativos em nível alto. U102 captura em PH1 e U103 em FRAME_CLK.

U106 força o reset dos receptores assim que RUN_N cai e permite sua liberação em PH3. No modelo lógico do anel, PH3 antecede o próximo FRAME_CLK em 64 ns e o próximo PH1 em 96 ns. A remoção em hardware depende dos atrasos, transientes de reset, skew e carga. U101 usa RUN_N diretamente e depende de KSEL_CLK inativo durante reset e inicialização. A lógica de decodificação de KSEL_CLK, fontes de clock e alimentação reais ficam nos blocos da placa principal.

O esquema de bancada inclui seis capacitores de 100 nF e um de 4,7 µF, com footprints candidatos. As 46 referências físicas passaram no ERC e na auditoria de netlist. Continuam pendentes proteção ESD da interface, componentes passivos com códigos de compra, roteamento, ensaio temporal pós-layout e medições.

## Controle KSEL candidato na CPU

A opção `--tagged-ksel` da ROM de ensaio marca os 72 comandos KSEL físicos com 0x60. Os seis bits baixos permanecem 0x20. O empacotador valida todos os 64 KiB ativos, o banco inativo e os imediatos zero ou one-hot. As imagens Rev9 de referência mantêm os bits altos em zero no banco ativo.

OP6 vai ao pino de inibição G2B da captura legada. Um segundo ACT138 seleciona KSEL apenas quando OP7:OP6 é 01, PH3 está ativo e REQ_BLOCK está baixo. A saída ativa baixa Y1 vai a um ACT74 com preset ligado a RUN_N. A saída complementar produz KSEL_CLK para U101. Uma leitura apagada 0xFF combina inibição dos destinos legados com ausência de pulso KSEL. A proteção cobre a captura de destino e a seleção de linha. O PC e a lógica de pedidos de SRAM continuam com o comportamento anterior.

No orçamento baseado na referência Rev9, a saída de seleção chega até 119 ns, com borda de captura em 128 ns. Descontados 3,5 ns de setup e 1 ns de reserva, sobram 4,5 ns. O limite usa os tempos ACT138 a 50 pF, 5 V ±0,5 V e −40 a 85 °C, com bordas de entrada conforme a ficha. Os casos de opcode ou PH3 atrasado têm margem negativa. O estágio seguinte deve integrar esta decodificação à hierarquia e conferir carga adicional, fase, caminho dos imediatos e reset no circuito real. [TI CD74ACT138, SCHS329C, §4.6](https://www.ti.com/lit/ds/symlink/cd74act138.pdf) · [TI SN74ACT74, SCAS520J, §§4.5–4.6](https://www.ti.com/lit/ds/symlink/sn74act74.pdf)

O [consumidor de referência](../simulation/keyboard/mechanical_events.py) lê em fase 9, logo após a redução da linha 7. Usa o histórico em `0x80..0x9F`, estado estável em `0xA0..0xA7` e alterações em `0xA8..0xAF`. As oito aquisições ocorrem a cada 600 ciclos, com 4.200 ciclos entre as amostras das linhas 0 e 7. A política aplica-se ao último snapshot de cada linha, com essa defasagem de até 672 µs na frequência-alvo.

Uma nova pressão precisa aparecer simultaneamente no bitmap bruto, no estável e no bit de alterações. Ao observar sobreposição nos bitmaps bruto ou estável, o consumidor espera estado estável zero e quatro observações vazias por linha antes de rearmar. As regras de CAPS, SHIFT, CTRL, ALT, FN e ESC usam a mesma tradução que o legado. O consumidor rejeita fase incorreta e timestamp repetido ou anterior. Em caso de lacuna, descarta modificadores pendentes e requer soltura completa para voltar a entregar teclas. CAPS permanece até reinício ou nova pressão de CAPS. O agendamento dessa política como instruções nativas continua pendente.

O [filtro nativo](../simulation/keyboard/native_event_filter.py) acumula contagens saturadas em dois por byte para detectar mais de uma tecla no bruto ou no estável. A região `0xD0..0xD7` guarda o bitmap candidato e `0xC6` o qualifica com `0xFF` ou bloqueia com zero. O filtro conserva o bloqueio em `0xC7`. A ROM VGA gerada com `--events` inicializa suas tabelas em boot, invalida a publicação no começo de cada janela e grava a qualificação depois da redução da linha 7. O software lê uma vez por janela na fase 9 e aplica o byte de qualificação ao bitmap. A tradução final para caracteres e modificadores e a adaptação a janelas perdidas continuam na referência Python.
