# ISA-1 — plano de montagem em protoboards (rev10, #338)

> **Histórico #338 (63 CIs).** Para a primeira montagem selecionada de **64 CIs/4 Flash**, consultar [REV10_PROTOBOARD_64_PLAN.md](REV10_PROTOBOARD_64_PLAN.md) e [REV10_BUILD_64.md](REV10_BUILD_64.md). Não usar os MPNs, quantidade de Flash, clock, TVS ou distribuição de 3V3 deste plano como instrução atual.

Estado: proposta de ocupação e interligações, **não liberada para compra, fabricação ou energização integrada**. Não altera esquemático, ROM, componentes nem critérios de bancada. Base documental a033dbdebc84a3b5a9245b6562389a197425d8e5; SHA técnico b7b67c60cada6e8765521a683d534e5c07dda27a, [run #338](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49160190071), 18/18, 975 evidências, zero ausentes. Artefato 16696146488 SHA256 c0c0c2bbb023d8f65f72ad5755e0ef2b87622c127fc6210597f8aa006a83e269; XML raster63-radial-fit SHA256 ba619ca555979df9e3aee707d4439698cd858926345461c4f2d0f45aad5636ed, painel ea05e622e8ee14e7f12dec72890d9ed8ab8af30e3031a8fbc393064fc4b52348. Consultar [BOM PTH](REV10_BOM_PTH.md) e [gates de bancada](REV10_BENCH_ACCEPTANCE.md); prevalecem sobre este planejamento.

## 1. Distribuição exata de referências

16 protoboards candidatas de 830 pontos, 63 posições longitudinais, passo 2,54 mm, canal DIP 7,62 mm; mais duas de reserva. Escolha de engenharia preliminar: não sacrificar acesso para economizar placas. Na tabela, intervalo inclusivo de referências, sem lacunas implícitas fora dos intervalos. Reserva axial DIP = pinos/2 + 2 posições; PLCC = 20 posições provisórias por adaptador, incluindo margem (dimensão real não conhecida). TO, passivos, conectores e acesso lateral NÃO estão contados na coluna de slots. Exigir pelo menos duas tomadas livres por terminal crítico conforme necessidade de fanout, inspeção de fit e rota real; se exceder a capacidade, subdividir sem modificar netlist. Nenhuma compra antes do desenho/encaixe.

| Bloco | Função | Referências (todas) | CIs | Slots DIP/PLCC de 63 |
|---|---|---|---:|---:|
| PB01 | Fonte, POR, ATX | U55 U57 U59 U230 U231; C55 C57 C59 C60 C61 C63 C64 C65 C66 C67 C230 C231; R4 R60; J1 J60 | 5 | 27 |
| PB02 | Fases e distribuição | U1–U4 U201; C1–C4 C201; J2 J3 | 5 | 49 |
| PB03 | Captura e decode | U5–U9 U107; C5–C9 C108; J4 | 6 | 55 |
| PB04 | PC e lógica de programa | U10–U13 U16; C10–C13 C16 | 5 | 49 |
| PB05 | Flash OP/IMM | U14 U15 C14 C15 | 2 | 40 |
| PB06 | ROMs ADD/NAND | U20 U21 C20 C21 | 2 | 40 |
| PB07 | MUX A | U22–U25 C22–C25 | 4 | 40 |
| PB08 | MUX B, OPB/ACC | U26 U27 U30 U31 C26 C27 C30 C31 | 4 | 44 |
| PB09 | OUT/MAR e lógica de janelas | U32–U34 U48 U49; C32–C34 C48 C49; J6 J7 | 5 | 54 |
| PB10 | SRAM, latch e DQ | U40 U42 U51 C40 C42 C51 Q51 R51–R53 | 3 | 40 |
| PB11 | Autorização e escrita SRAM | U44–U47 U54 C44–C47 C54 | 5 | 46 |
| PB12 | Contadores raster | U203–U207 C203–C207 | 5 | 50 |
| PB13 | POR, ROM e flags raster | U202 U212 U213 U221 C202 C212 C213 C221 C224 TP201–TP203 | 4 | 50 |
| PB14 | KSEL e drivers de linha | U101 C101 C107 J101 Q101–Q108 R101–R108 R111–R118 | 1 | 12 |
| PB15 | Captura teclado e Schmitt compartilhado | U102–U105 C102–C105 R121–R128 | 4 | 42 |
| PB16 | Drivers VGA | U301 U302 C301 C302 C307 C308 | 2 | 18 |
| MCLK | Suporte compacto soldado | U58 X56 R3 R5 J8 C56 C58 C62 | 1 | externo |
| MVGA | Suporte soldado DAC/TVS e DE15 | D301–D305 R301–R306 R309–R311 R313 R314 J301 TP302–TP304 | 0 | externo |

Total 212 refs (63 U, 76 C, 42 R, 9 Q, 5 D, 1 X, 10 J, 6 TP), 62 U nas protoboards e um em MCLK. Painel separado 129 refs (64 switches, 64 diodos e J1 do painel); não confundir com J1 da mainboard. 7 SMD exclusivamente MCLK e MVGA. PB06 não é cartucho nem RAM; são as tabelas ADD/NAND. U59 permanece provisório bloqueado.

### Mecânica e acesso

- Modelo de trabalho: 165 x 55 mm por placa (confirmar desenho do fornecedor), base isolante removível em quatro quadrantes; matriz 4 x 4 sem folga = 660 x 220 mm; base inicial ~700–750 x 300–350 mm, exclui teclado, fonte e instrumentos. Não colar placas até fechar rotas. Layout não fixado: proximidade elétrica prevalece sobre grade visual. Preferir orientação consistente pino 1 e etiquetas PB/U. Passivos de desacoplamento diretamente entre alimentação/retorno do CI, com pernas curtas; não instalar todos em uma régua remota. Confirmar C60/C61 locais de U57, C67 no 3V3 local e C64–C66/C63 na distribuição +5V conforme função/PDN, podendo realocar fisicamente dentro da mesma rede após revisão. Não usar C63 como hold-up externo.
- PB03/PB09 são mais densas: reservar lado de contatos para capacitores, barramentos e fanout; J2/J3/J4/J6/J7 podem ficar em suportes laterais identificados, sem duplicar referências. PB14 reservar 8 células repetidas de aproximadamente 6 posições longitudinais, MOSFET com três redes isoladas e dois resistores; usar as duas metades para cabos/retornos, testar fit primeiro. PB15 reservar faixa para 8 pullups. PB01 precisa espaço para dois TO e capacitores maiores; PB10 para Q51 e três R. Pinos do IDC 2x10 ou 2x6 não podem ser simplesmente inseridos na mesma tira de cinco contatos; usar breakout com pinos isolados, orientação e trava. Não cortar pernas ou forçar soquetes.
- Cinco adaptadores PLCC32 removíveis, cada um com soquete e duas fileiras que permitam acesso a todos os 32 contatos. Confirmar largura, altura, posição de pino 1, passo, contato, NC, parasitas; 20 posições não é desenho aprovado. Se largura cobrir as tomadas úteis, usar placa de breakout lateral/duas protoboards adjacentes, recontar geometria. Programador e adaptador PLCC separados; readback de cada ROM aprovada e etiqueta U14/U15/U20/U21/U212.
- MCLK compacto, não adaptador genérico com longos fios entre X56 e U58. U57 permanece PB01. Interface 2x6 polarizada: 1 +5V, 3 +3V3, 5 CLK_EXT, 7 CLK_31M25, 9 CLK_CAPTURE, 11 CLK_SRAM; pares GND. Preservar R3 junto a X56, R5, C56/C58/C62 e J8, seleção somente desenergizado. Cumprir continuidade e teste nominal com instrumento adequado.
- MVGA: cinco TVS SOD523, DAC/resistores e DE15 em suporte local, retorno curto; ligação curta a PB16. Pinos 4/9/11/12/15 isolados. Não usar retorno de ESD longo nem montar TVS em adaptadores individuais longe do DE15. Não conectar monitor antes dos gates. Teclado QWERTY em suporte próprio, não 64 switches em protoboards.

## 2. Adjacências e interligações

PB02/PB03 e MCLK junto a PB01 e PB11; manter as três saídas CDC e seus sinks conforme netlist, não adicionar buffer, terminação ou cargas de diagnóstico arbitrárias. PB04 junto a PB05 (PC0..15); PB05 próximo dos mux/decoders (OP/IMM); PB06 junto a PB07/PB08 (ACC/OPB, ADD/NAND); PB07/PB08/PB09 próximos de PB10/PB11 (BUS, MAR, janelas, DQ, clocks de escrita); PB12 próximo de PB02/PB13 (H/V, SAMPLE, RELEASE, POR e endereços ROM); PB16/MVGA perto de PB09/PB13; PB15 perto de PB14 e PB01/PB11, pois U105 também condiciona PWR_OK e sync. Todos os cruzamentos de controle compartilhados permanecem; não isolar eletricamente os módulos como se fossem independentes.

Auditoria da netlist real (378 redes, 1432 nós): 63 redes com um nó, deixadas como especificadas; 3 redes de alimentação; 312 redes de sinal com >=2 nós, das quais 222 cruzam blocos. Para cada rede com n terminais e b blocos, árvore lógica mínima n-1, interna n-b, externa b-1. Total 594 ligações lógicas mínimas de sinal = 310 internas + 284 externas; não confundir com quantidade exata de jumpers, chicote, fanout ou trilhas. Alimentação +5V 205 nós em 17 blocos, GND 252 nós em 18, +3V3 6 nós em 2; 463 terminais, 426 ligações internas mínimas de alimentação (somatório n-b), distribuição em estrela/retornos adicionais separados. Painel 81 redes/276 nós, 195 ligações mínimas internas incluindo GND e conector. Os 20 condutores IDC são chicote separado. Não conectar pinos NC. Todos os números excluem ligação extra de retorno exigida por integridade de sinal.

Número de redes externas incidentes por bloco: PB01 15; PB02 29; PB03 26; PB04 39; PB05 32; PB06 32; PB07 39; PB08 44; PB09 49; PB10 37; PB11 23; PB12 28; PB13 37; PB14 18; PB15 28; PB16 18; MCLK 4; MVGA 8 (exclui alimentação). Portanto não usar pequenos conectores de 5/6 pinos existentes como suposta interface completa; são sinais específicos da netlist. Preferir fios sólidos curtos de 22 AWG compatíveis com contato, barramentos agrupados por função e numerados em ambas pontas; cores distintas para VCC/GND/3V3, clock/reset/controle e barramentos. Não usar longas cadeias Dupont ou ribbon sem retorno para clock/WE. Retornos adjacentes e trajetos críticos mínimos; confirmar continuidade, fanout, capacitância, overshoot e skew nominal. Se precisar, reorganizar módulos antes de alterar circuito.

## 3. Alimentação

Fonte candidata Goldentec GT200R, interface ATX intacta. Usar adaptador 20+4 comercial/qualificado com controle PS_ON#, saídas não usadas isoladas, proteção de corrente/fusível e desligamento acessível dimensionados só após caracterização. Sem abrir fonte, cortar cabo ou modificar rede AC. +5V principal e GND chegam aos mesmos nets J1.1/J1.2 por distribuição externa de baixa resistência, não conduzir toda corrente por um único contato de header ou por trilhos em cascata. J60.1 PWR_OK, J60.2 GND, J60.3 NC; J1.3 CLK_EXT, J1.4 RESET_REQ_N, J1.5 NC. Reset conforme circuito validado, botão externo só após confirmar lógica e sem contornar proteção. Todas as alimentações compartilham referência GND; não conectar sinal entre módulos desalimentados sem analisar backfeed. Propor bloco de distribuição >=16 ramais + retornos locais a PB01/MCLK/MVGA conforme contrato, segmentar trilhos partidos e medir continuidade; 3V3 só U57 para MCLK, não fonte paralela. Fios externos 18–20 AWG candidatos, contatos e terminais com corrente nominal verificada; distribuição por pares, aterramento local sem usar fio de sinal como retorno. Não confundir 200 W total com capacidade +5 V.

Triagem até 3 A (15 W) não é consumo calculado ou medido. Para 3 A, 15 mΩ de caminho =45 mV; 25 mΩ=75 mV. Medir caminho completo e quedas no CI, carga por bloco, ripple, degraus, sequência e temperatura; não presumir resistência das protoboards. Janela RGB e proteção SRAM/U59/ATX conforme BENCH_ACCEPTANCE, fonte não qualificada, U59 bloqueado. Não acrescentar capacitor 470uF, supervisor ou proteção não qualificada ao circuito. Planejar testes com fonte limitada em corrente e carga artificial; não energizar conjunto integrado antes da liberação aplicável.

## 4. Materiais de montagem (estimativas, não compra)

BOM instalada e reservas de CIs/passivos/teclado permanecem em REV10_BOM_PTH. Não duplicar J, TVS, resistores, clock e soquetes inclusos nos conjuntos. Propostas novas:
| Material | Quantidade de planejamento |
|---|---|
| Protoboard 830 pontos | 16 ativas + 2 reserva, verificar contatos, trilhos e geometria |
| Base isolante modular | 1, ~700–750 x 300–350 mm, ajustável; suporte teclado separado |
| Fio sólido sinal 22 AWG compatível | ~80 m total, várias cores, corte sob medida |
| Fio sólido alimentação/retornos locais | ~20 m total vermelho/preto, separado |
| Fio externo distribuição 18–20 AWG | ~5 m por cor +5V/GND, revisar após rota |
| Distribuidor alimentação e terminais | 1 conjunto, >=16 ramais; pontos para retornos adicionais e teste; proteção a dimensionar |
| Jumpers de teste removíveis | ~40–60, não substituir fiação curta crítica |
| Barras fêmea 2,54 mm | 4 x 40 vias cortáveis, adequar aos headers da BOM; reserva de conexão/teste, não todos os sinais |
| Adaptadores PLCC32 | 5 instalados, 1 reserva proposta se compatível; soquete não duplicado |
| Suporte MCLK + par 2x6 polarizado | 1 conjunto, montagem soldada compacta |
| Suporte MVGA com DE15 | 1 conjunto, soldado local |
| Breakout IDC 2x10 | 1 para J101 mainboard; painel com conector montado e isolado |
| Cabo IDC 20 vias com duas fêmeas | 1, comprimento após fit; testar pinagem e capacitância |
| Fio do painel teclado | ~25 m, confirmar tipo e rota; 64 keycaps e estabilizadores conforme BOM |
| Etiquetas/abraçadeiras removíveis | 1 kit, etiqueta em cada módulo/CI e barramento |
| Interface ATX, comandos, carga artificial | 1 conjunto cada; critérios de fonte, reset e proteção pendentes |
| Programador e adaptador PLCC | 1 conjunto reutilizável, 5 ROMs com readback |
| Terminações RGB 75R | 3 para ensaio; sync alta impedância |
| Instrumentos | multímetro, fonte limitada/carga, analisador lógico 5V compatível, osciloscópio/sondas adequados às bordas e PDN |

Estimativa de fio sinal: 310 x 0,05 m + 284 x 0,15 m = 58,1 m; +25% = 72,625 m, arredondado a 80 m. Comprimentos são médias de compra hipotéticas, não máximos admissíveis de clock/controle. Alimentação local 426 x 0,03 m x 1,25 = 15,975 m, 20 m com retornos adicionais; reavaliar após rota. Painel 195 x 0,05–0,10 m x 1,25 = 12,2–24,4 m. Parte das ligações será contato compartilhado ou trilha, outras precisarão de mais fios de retorno. Não há preços ou estoque verificados.

## 5. Sequência de construção e gates

1. Sem energia: inspecionar fonte e placa de distribuição, trilhos partidos, orientação, adaptadores vazios (CSV de continuidade #334), curtos/NC, pinagem, medir encaixe de DIP/PLCC/TO/IDC. Documentar modelo e foto. Identificar os pontos de injeção e retorno por módulo.
2. Fonte separada em carga artificial; fechar U59 e proteção de escrita/PWR_OK conforme gate, não substituir por aproximação. Testar 3V3 e desacoplamento, corrente por módulo, manter SRAM sem escrita indevida.
3. MCLK/PB01/PB02/PB03: teste controlado em frequência baixa para diagnóstico; depois nominal 31,25MHz, formas de onda, três ramos, fases, reset, relógios de captura/SRAM e margem. Instrumentos insuficientes = INCONCLUSIVO. Não aceitar teste lento como aprovação nominal.
4. PB04/PB05: PC, OP e IMM com ROMs readback e vetores da CI; PB06/PB07/PB08/PB09: ROMs ADD/NAND, seleção, registradores, BUS; usar fixture de sinais definida da netlist, sem entradas flutuantes, sem conflito de drivers.
5. PB10/PB11: leitura/escrita SRAM, encaminhamento, proteção e readback sob reset e falha de alimentação; sem testes destrutivos. Preservar guardas de #338 e contrato de drain.
6. PB12/PB13: contadores e raster/ROM com cargas de prova; PB16/MVGA: 64 códigos, blanking e sync com três cargas RGB 75R, sem monitor; medir waveform/impedância/backfeed. Usar cabo <=1,5 m só após gates. PB14/PB15/painel: continuidade das 64 teclas, polaridade BAT85S, TN0702 e transições/colunas conforme gate físico; incluir U105 compartilhado.
7. Integração por etapas somente após gates de cada interface. Sem hot-plug ou sinais para módulo desalimentado. Registrar SHA, MPN, fotos, instrumento/configuração, tensão/corrente, oscilogramas, esperado/medido e PASS/FAIL/INCONCLUSIVO. Parar em divergência.

## 6. Verificação e próxima ação

Python local (zipfile, ElementTree, collections): SHA256 do ZIP e ambos XML conferidos; cada uma das 212 refs atribuída exatamente uma vez; 63 U; 7 SMD conforme BOM; 129 painel; contagem de redes por n e b acima. Três negativos de atribuição (duplicação, omissão, ref inexistente) rejeitados; contrato MCLK exato e redes unconnected com um único terminal confirmados. Método reproduzível: expandir intervalos da tabela em mapa ref->bloco, comparar conjunto e cardinalidade com XML components/comp, percorrer nets/net e seus node ref; excluir n<2 e +5V/+3V3/GND para estatísticas de sinal; agregar n-1, n-b, b-1 e b>1. Este é teste de inventário, não roteamento, DRC, simulação elétrica ou bancada. Sem CI redundante, nenhum arquivo técnico alterado.

Próxima tarefa: gerar manifesto de fiação por net/ref/pino (incluindo retornos e NC) a partir desse mapa, otimizar adjacências e elaborar desenho de ocupação com medidas reais dos cinco adaptadores e protoboard, antes de fechar quantidades. Em paralelo manter gates de fonte/U59/clock/PDN/teclado/VGA. Não comprar ou fabricar; preservar 63 CIs, 7 SMD e referência protegida.
