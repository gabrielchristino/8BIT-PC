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

As larguras descrevem o espaço nominal das teclas. Modelo de interruptor, tolerâncias de keycaps, estabilizadores (BKSP, SHIFT, ENTER e SPACE), furos, recortes, encaixes e cabo aguardam desenho mecânico e conferência com as peças escolhidas.

## Matriz e firmware

O identificador elétrico é `8 × matrix_row + matrix_col`, de 0 a 63. As coordenadas elétricas seguem a ordem física, de cima para baixo e da esquerda para a direita, facilitando a relação entre etiqueta, bit do bitmap e numeração de referência. A linha elétrica `r` seleciona `KSEL[r]`. Após a seleção e a janela de leitura, a coluna `c` aparece como bit `c` de IN com valor 1 quando pressionada. Por exemplo, TAB usa linha 1, coluna 7. Q usa linha 2, coluna 0.

O circuito candidato usa diodo individual por tecla, com caminho de corrente de COL para ROW quando o contato fecha e o driver selecionado leva ROW a nível baixo. A ordem dos pinos do conector e a qualificação de diodo, driver e condicionamento das colunas são etapas do esquemático. O teclado fica separado da PCB principal.

O [consumidor de referência](../simulation/keyboard/mechanical_events.py) lê em fase 9, logo após a redução da linha 7. Usa o histórico em `0x80..0x9F`, estado estável em `0xA0..0xA7` e alterações em `0xA8..0xAF`. As oito aquisições ocorrem a cada 600 ciclos, com 4.200 ciclos entre as amostras das linhas 0 e 7. A política aplica-se ao último snapshot de cada linha, com essa defasagem de até 672 µs na frequência-alvo.

Uma nova pressão precisa aparecer simultaneamente no bitmap bruto, no estável e no bit de alterações. Ao observar sobreposição nos bitmaps bruto ou estável, o consumidor espera estado estável zero e quatro observações vazias por linha antes de rearmar. As regras de CAPS, SHIFT, CTRL, ALT, FN e ESC usam a mesma tradução que o legado. O consumidor rejeita fase incorreta e timestamp repetido ou anterior. Em caso de lacuna, descarta modificadores pendentes e requer soltura completa para voltar a entregar teclas. CAPS permanece até reinício ou nova pressão de CAPS. O agendamento dessa política como instruções nativas continua pendente.

O [filtro nativo](../simulation/keyboard/native_event_filter.py) acumula contagens saturadas em dois por byte para detectar mais de uma tecla no bruto ou no estável. A região `0xD0..0xD7` guarda o bitmap candidato e `0xC6` o qualifica com `0xFF` ou bloqueia com zero. O filtro conserva o bloqueio em `0xC7`. A ROM VGA gerada com `--events` inicializa suas tabelas em boot, invalida a publicação no começo de cada janela e grava a qualificação depois da redução da linha 7. O software lê uma vez por janela na fase 9 e aplica o byte de qualificação ao bitmap. A tradução final para caracteres e modificadores e a adaptação a janelas perdidas continuam na referência Python.
