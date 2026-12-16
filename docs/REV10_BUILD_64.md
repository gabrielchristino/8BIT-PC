# ISA-1 — referência única da primeira montagem (64 CIs)

2026-12-16 — candidato ativo `raster64-discrete-nand`; revisão independente e planejamento. Repositório é fonte técnica de verdade. Não transformar referência histórica em BOM ativa. [#377](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49685639898) SHA técnico `7ace1b3c8f9f985b3305400b3c20eaaabff888cd`: 18/18 jobs, 11 módulos, 1058 evidências, zero obrigatórias ausentes; ERC 0/0. HEAD documental de partida `350325e2a04da7cec3f88ee73e0e62c412b3bd5d`. Última regressão funcional, **não qualificação elétrica nem autorização de fabricação**. O CI_STATUS automático também registra 72/70/67 como referências de inventário; não é contagem da candidata selecionada.

## Escopo e arquitetura

PC de 8 bits próprio, sem CPU pronta/FPGA, PC 16 bits, cinco fases/20MHz XO/4MHz CPU experimental, SRAM 32KiB AS7C256C-15PCN, quatro Flash SST39SF020A-55-4I-NHE regraváveis (opcode, imediato, ADD e raster). NAND em duas HC00. Referência alternativa 63/5 Flash e fallback seis fases/3,333MHz preservadas, 65/3 arquivada. VGA RGB222, 64 cores, raster 127×525 posições, 100×480 visíveis, ~60Hz; resolução lógica de aplicação depende de firmware, não declarar 160×120 no candidato de 4MHz. Teclado mecânico QWERTY 64 teclas/matriz elétrica 8×8, firmware diagnóstico não equivale a firmware de produção. Vídeo completamente autônomo, armazenamento interno gravável, sistema operacional final e desempenho físico não demonstrados. Primeiro protoboard, depois PCB reaproveitando peças. Sem importação direta; estoque/expedição nacional, MPN e quantidade efetiva a confirmar.

## BOM consolidada

[CSV selecionado](REV10_BOM_64_SELECTED.csv) (21 MPNs U, 64 instalados +27 reservas =91), conferido nesta rodada contra XML #377: 206/206 refs, valores e footprints idênticos. [Cotação nacional](REV10_BOM_64_PROCUREMENT_BR.md) é a referência de andamento comercial; nenhuma conclusão nova de estoque. Não confundir peças propostas para substituição com equivalência qualificada.

| MPN | Instalação | Reserva | Cotação |
|---|---:|---:|---:|
| AS7C256C-15PCN | 1 | 1 | 2 |
| CD74HC161E | 7 | 2 | 9 |
| CD74HCT138E | 2 | 1 | 3 |
| CD74HCT153E | 5 | 2 | 7 |
| CD74HCT157E | 2 | 1 | 3 |
| CD74HCT161E | 2 | 1 | 3 |
| CD74HCT273E | 4 | 2 | 6 |
| MCP100-475DI/TO | 1 | 1 | 2 |
| MCP1825S-3302E/AB | 1 | 1 | 2 |
| SN74ABTH245N | 1 | 1 | 2 |
| SN74HC00N | 3 | 1 | 4 |
| SN74HC08N | 3 | 1 | 4 |
| SN74HC11N | 1 | 1 | 2 |
| SN74HC244N | 1 | 1 | 2 |
| SN74HC574N | 6 | 2 | 8 |
| SN74HCT00N | 1 | 1 | 2 |
| SN74HCT08N | 2 | 1 | 3 |
| SN74HCT14N | 2 | 1 | 3 |
| SN74HCT244N | 1 | 1 | 2 |
| SN74HCT74N | 14 | 2 | 16 |
| SST39SF020A-55-4I-NHE | 4 | 2 | 6 |
| **Total** | **64** | **27** | **91** |

21 HC + 35 HCT + 8 outros; zero ACT; 58 DIP nativos, 4 PLCC32 em soquete/adaptador, 2 TO. U51 ABTH245 é exceção de família; HCT245 não é troca direta. MCP100 e MCP1825S permanecem conforme esquema. Os 27 excedentes são opção escolhida pelo usuário para futuros projetos; não instalar as reservas.

| Resistores axiais 1%, 1/4W | Instalados | Cotar (2 reservas por valor) |
|---|---:|---:|
| 100k | 8 | 10 |
| 10k | 1 | 3 |
| 1500R | 3 | 5 |
| 1k | 1 | 3 |
| 2.2k | 1 | 3 |
| 22R | 1 | 3 |
| 330R | 10 | 12 |
| 47k | 2 | 4 |
| 6.8k | 8 | 10 |
| 680R | 1 | 3 |
| 750R | 3 | 5 |
| Total | 39 | 61 |

| Passivos e demais componentes | Instalados | Cotar (proposta) |
|---|---:|---:|
| 100nF cerâmico radial X7R 50V ±10%, passo 2,5mm | 68 | 100 |
| 4,7uF cerâmico radial X7R 50V ±10%, passo 5mm | 8 | 10 |
| 22uF cerâmico radial X7S 25V ±10%, passo 5mm | 1 | 2 |
| TN0702N3-G TO92 | 8 | 10 |
| 2N3904 TO92 | 1 | 3 |
| HO13C20000NT20 ativo 20MHz/5V, DIP14, confirmar exemplar | 1 | 2 |
| IDC macho 2×10 2,54mm (mainboard + painel) | 2 | 2 |
| VGA DE15 fêmea | 1 | 1 |
| Headers mainboard macho (2×1x3, 3×1x5, 3×1x6 = 39 pinos) | 8 | 2 barras de 40 pinos |
| BAT85S axial (painel) | 64 | 70 |
| Switch MX2A-L1NW ou compatível qualificado | 64 | 66 |

A placa principal soma 64 U+77 C+39 R+9 Q+10 J+1 X=200 posições compráveis, mais 6 pads TP=206 refs. O painel axial soma 129 refs (64 SW+64 D+1 J). Total 335 refs, 329 posições sem pads; não é quantidade da cesta externa. Sem TVS externos nesta variante, sem CDC328AD, sem quinta Flash; preservar histórico, não incluir os itens antigos automaticamente. U57 3V3 e U59 continuam no esquema. Passivos: conferir dielétrico/tolerância/derating, capacitância efetiva, passo real e PDN, não substituir valores DAC. Reservas de passivos e demais quantidades externas são propostas, não instalação adicional.

## Materiais de montagem e bancada

[Plano de protoboards #377](REV10_PROTOBOARD_64_PLAN.md) e manifesto [componentes](proto64/blocks.csv) / [terminais](proto64/terminals.csv) prevalecem sobre o plano de 63 CIs. 16 protoboards ativas +2 reservas, com dois suportes compactos PTH para clock e VGA; se usar placas de 830 pontos para ambos, até 18 ativas +2 reservas, condicionado a fit e integridade de sinais. Não tratar como quantidade liberada sem geometria real. 588 ligações mínimas de sinal e 417 internas de alimentação na mainboard, 195 no painel; sem confundir com número efetivo de fios.

| Material externo (não duplicar BOM) | Quantidade proposta |
|---|---|
| Protoboard 830 pontos | 16 + 2 reserva (alternativa 18+2), dimensionamento pendente |
| Base isolante modular | 1, referência ~700–750×300–350mm para grade 4×4, suportes externos |
| Fio rígido de sinal AWG22 multicor | ~80m total, valor de planejamento |
| Fio alimentação/retornos locais | ~20m total |
| Fio painel separado | ~25m |
| Fio distribuição externa 18–20 AWG | ~5m por cor (+5V/GND) |
| Distribuição/terminais e proteção | 1 conjunto, >=16 ramais + suportes, corrente/fusível a dimensionar |
| Jumpers removíveis de teste | 40–60; não substituir ligações críticas |
| Barras fêmea 2,54mm | 4×40 vias (proposta; não todos os sinais) |
| Shunts de configuração e comando reset/liga-desliga | conforme pinagem e qualificação (não contornar supervisão) |
| Adaptadores PLCC32 acessíveis p/ protoboard | 4 instalados + 1 reserva proposta, soquete incluso ou separado, não duplicar |
| Suporte compacto PTH MCLK e MVGA | 1 cada, já contabilizados os componentes da BOM |
| Breakout IDC 2×10 | 1 mainboard, conexões isoladas |
| Cabo 20 vias com 2 fêmeas IDC 2×10 | 1, validar pinagem e geometria |
| Keycaps e estabilizadores | 64 keycaps: 54×1u, 3×1,25u, 2×1,5u, 1×1,75u, 1×2u, 2×2,25u, 1×6,25u; 4 estabilizadores conforme montagem |
| Suporte do teclado | 1, conferir geometria mecânica |
| Fonte ATX Goldentec GT200R | 1 candidata, qualificação pendente |
| Adaptador ATX 20+4, distribuição e carga de ensaio | 1 conjunto, fonte intacta |
| Cabo VGA ≤1,5m | 1 |
| Conversor ativo VGA→HDMI e alimentação USB | 1, qualificar com receptor |
| Cabo HDMI→mini-HDMI | 1 se necessário (Arzopa já disponível) |
| Programador Flash paralela + adaptador PLCC32 | 1 conjunto reutilizável, confirmar exato MPN e readback |
| Instrumentação | multímetro, fonte limitada/carga, analisador lógico 5V compatível, osciloscópio adequado às bordas; 3 terminações RGB 75Ω para ensaio (não sync) |
| Etiquetas, ferramentas, solda/fluxo, fixação removível | conforme existente/necessário |

Nenhuma necessidade de adicionar soquetes DIP comuns à montagem inicial nas protoboards; para PCB futura dimensionar separadamente. Não confundir 24MHz de amostragem de um analisador lógico com capacidade de medir bordas, skew ou integridade de clock de 20MHz.

## Estado e revisão independente

1. A candidata tem aprovação funcional, não física. Conferir margem OP5/hold, carga, slew, distribuição, U51/turnaround e segurança SRAM/POR, fonte, PDN, teclado de produção, VGA/ESD e conversor. Em particular, proxy OP5 room25/skew3 −13ns e hold sem crédito mínimo −6ns são alertas em aberto, não medições. Não creditar margem típica como garantida.
2. MPN nacional exato da Flash, SRAM, ABTH245, clock e HCT153 ainda não está confirmado como cesta completa; alternativas ISSI, Flash040-70 e HCT245 devem ser qualificadas antes de substituir. Não disparar novo ciclo de vídeo/ULA/overclock sem necessidade concreta.
3. Revisar arquivos AGENTS, HANDOFF, CI_STATUS, CSV atual, XML/BOM/ROM e artefatos de #377. A revisão independente deve identificar erros concretos, evidência, gravidade e ação verificável; não presumir que a CI garante a montagem nem que documentos históricos são atuais.
4. Próxima ação física de planejamento: medir protoboard/adaptadores e fechar a ocupação/rotas e materiais, continuar cotação nacional e resolver os gates técnicos. Nenhuma alteração de hardware, ROM, RTL ou testes da pipeline nesta consolidação.
