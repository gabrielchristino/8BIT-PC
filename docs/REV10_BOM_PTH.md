# ISA-1 — BOM consolidada para planejamento de protoboard

> **Histórico #338.** A lista ativa da candidata de 64 CIs é [REV10_BUILD_64.md](REV10_BUILD_64.md) e [REV10_BOM_64_SELECTED.csv](REV10_BOM_64_SELECTED.csv), com [plano atualizado](REV10_PROTOBOARD_64_PLAN.md). Os 63 CIs, ACTs, CDC, oscilador 31,25MHz, TVS e resistores abaixo não são a cesta selecionada.

**Candidato de 63 CIs, validado logicamente; não liberado para compra, fabricação ou energização integrada.** Esta lista substitui as tabelas de quantidades e encapsulamentos históricos de [REV10_BOM_DRAFT.md](REV10_BOM_DRAFT.md) para o candidato PTH. As referências anteriores e os critérios elétricos permanecem preservados. Modelos de catálogo ainda sujeitos à qualificação, disponibilidade e custo entregue.

## Fonte de verdade

Regressão completa #338, tentativa 1, SHA técnico `b7b67c60cada6e8765521a683d534e5c07dda27a`, run [49160190071](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49160190071). Artefato rev10-inventory 16696146488, SHA256 `c0c0c2bbb023d8f65f72ad5755e0ef2b87622c127fc6210597f8aa006a83e269`. Placa raster63-radial-fit XML SHA256 `ba619ca555979df9e3aee707d4439698cd858926345461c4f2d0f45aad5636ed`, CSV `e16e7548b486f2e34855abbc810481e00e98aaebf0b6b50b9124b648ef424097`. Painel keyboard-panel-axial XML `ea05e622e8ee14e7f12dec72890d9ed8ab8af30e3031a8fbc393064fc4b52348`, CSV `9e38726badff77630c878d3903b5929e8ca9a82c7f0c7a0f0a32648acd28ade2`. Conferência independente XML/CSV: uma linha por referência, Qty=1, DNP vazio, valores e footprints idênticos. ERC 0 erros/0 avisos em ambos. Comparação com raster63-pth-to92: 68 mudanças de footprint (67 C + R3), sem mudanças de valor ou dos 1432 terminais e respectivos metadados.

## CIs (placa principal)

| MPN | Instalada | Reserva proposta | Encapsulamento |
|---|---:|---:|---|
| SN74ACT74N | 14 | 2 | DIP14 |
| CD74ACT161E | 9 | 2 | DIP16 |
| SN74ACT574N | 6 | 2 | DIP20 |
| CD74ACT153E | 5 | 2 | DIP16 |
| SN74ACT08N | 5 | 2 | DIP14 |
| SST39SF020A-55-4I-NHE | 5 | 1 | PLCC32 com soquete |
| CD74ACT273E | 4 | 2 | DIP20 |
| CD74ACT138E | 2 | 2 | DIP16 |
| CD74ACT157E | 2 | 2 | DIP16 |
| SN74ACT00N | 2 | 2 | DIP14 |
| SN74HCT14N | 2 | 2 | DIP14 |
| AS7C256C-15PCN | 1 | 1 | DIP28 |
| CD74ACT244E | 1 | 2 | DIP20 |
| SN74ACT11N | 1 | 2 | DIP14 |
| SN74ABTH245N | 1 | 2 | DIP20 |
| MCP1825S-3302E/AB | 1 | 1 | TO220 |
| CDC328AD | 1 | 1 | SOIC16 |
| MCP100-475DI/TO | 1 | 0 | TO92, U59 provisório, bloqueado |
| **Total** | **63** | **30** | |

Reservas são propostas, não instaladas; U59 permanece bloqueado. Cinco Flash PLCC usam soquete PTH, não confundir com DIP32 nativo.

## Capacitores radiais

| Valor | Instalada | Reserva proposta | Modelo candidato / requisitos |
|---|---:|---:|---|
| 100nF | 67 | 10 | Murata RDER71H104K0S1H03A, X7R 50V ±10%, corpo até 5×2,5mm, passo nominal 2,5mm |
| 4,7uF | 8 | 2 | Murata RCER71H475K3K1H03B, X7R 50V ±10%, passo 5mm |
| 22uF | 1 | 1 | Murata RDEC71E226K3K1H03B, X7S 25V ±10%, passo 5mm |
| **Total** | **76** | **13** | |

Os 67 de 100nF usam ISA1_PTH:Murata_RDE_5x2.5_P2.5; qualificar encaixe, tolerância dos terminais, ESR/ESL e PDN. C56/C58/C62 são do módulo de clock. C61 precisa de capacitância efetiva e estabilidade conforme contrato de U57. C63 não é reserva externa de hold-up. Reservas acima preservam proposta anterior.

## Resistores axiais

Todos 1%, 0,25W nominal, família candidata Yageo MFR-25, passo 7,62mm, confirmar MPNs e derating/pulsos. R3 permanece junto ao oscilador.

| Valor | Instalada | Reserva proposta |
|---|---:|---:|
| 22 Ω | 1 | 2 |
| 110 Ω | 3 | 2 |
| 330 Ω | 10 | 2 |
| 392 Ω | 3 | 2 |
| 680 Ω | 1 | 2 |
| 768 Ω | 3 | 2 |
| 1 kΩ | 1 | 2 |
| 2,2 kΩ | 1 | 2 |
| 6,8 kΩ | 8 | 2 |
| 10 kΩ | 1 | 2 |
| 47 kΩ | 2 | 2 |
| 100 kΩ | 8 | 2 |
| **Total** | **42** | **24** |

Agrupamento de 330R inclui oito resistores de gate e dois de sync. Não arredondar 768R/392R/110R por conveniência de compra.

## Outros componentes da placa e do painel

| Item | Placa | Painel | Reserva proposta | Condição |
|---|---:|---:|---:|---|
| TN0702N3-G | 8 | 0 | 2 | TO92, S1/G2/D3, gate físico pendente |
| 2N3904 | 1 | 0 | 2 | TO92, confirmar pinagem do MPN |
| TPD1E05U06DYAR | 5 | 0 | 2 | SOD523, D301–305 junto ao VGA |
| SG-8101CA 31.250000MHz TCHPB | 1 | 0 | 1 | SMD, módulo de clock |
| BAT85S | 0 | 64 | 6 | DO35, polaridade conforme painel; proposta anterior |
| MX2A-L1NW | 0 | 64 | 2 | Switches; 54×1u, 3×1,25u, 2×1,5u, 1×1,75u, 1×2u, 2×2,25u, 1×6,25u nas posições do layout; estabilizadores externos |
| 61202021621 | 1 | 1 | 1 | IDC macho 2×10 |
| A-HDF 15 A-KG/T | 1 | 0 | 1 | DE15 fêmea |
| Barra macho 1×3, 2,54mm | 2 | 0 | 2 | J8/J60 |
| Barra macho 1×5, 2,54mm | 3 | 0 | 2 | J1/J3/J4 |
| Barra macho 1×6, 2,54mm | 3 | 0 | 2 | J2/J6/J7 |
| Pad de teste (não comprar peça) | 6 | 0 | 0 | TP201–203/302–304 |

**Conferência:** placa = 63 U + 76 C + 42 R + 9 Q + 5 D + 1 X + 10 J + 6 TP = 212 refs; painel = 64 SW + 64 D + 1 J = 129 refs. Total 341 referências, 335 sem os seis pads. Não interpretar como total de itens de compra: há soquetes, reservas, cabos, suporte e materiais externos; U59 segue provisório. 7 SMD exclusivamente U58/X56/D301–305; painel sem SMD. 55 DIP, cinco Flash PLCC com soquete, dois TO e um SOIC.

## Materiais externos (não duplicar os itens instalados)

| Item | Quantidade de trabalho | Condição |
|---|---:|---|
| Soquetes PLCC32 / adaptadores para protoboard | 5 conjuntos | Soquete incluso ou separado, não duplicar; validar desenho, orientação, continuidade e temporização |
| Módulo de clock compacto | 1 conjunto | U58/X56/R3/R5/J8/C56/C58/C62 já contabilizados; R3/C agora PTH, manter montagem curta |
| Interface polarizada 2×6 do clock | 1 par | Pinagem proposta em REV10_BENCH_ACCEPTANCE.md; não assumir geometria comercial |
| Suporte local TVS + VGA | 1 conjunto | Cinco TVS e J301 já contabilizados; retorno curto |
| Fêmeas IDC 2×10 | 2 | Um cabo de 20 vias, orientação/pinagem a conferir |
| Keycaps e estabilizadores | 64 posições / conforme layout | Kit e tamanhos especiais a definir |
| Suporte do teclado | 1 conjunto | Geometria, fiação, isolação |
| Fêmeas de barras, terminais, jumpers e fios | A dimensionar | Compatibilidade 2,54mm, retornos, corrente |
| Cabo VGA | 1 se necessário | Até 1,5m; receptor/conversor real a qualificar |
| Fonte Goldentec GT200R | 1 candidata | Não qualificada |
| Chicote/adaptador ATX 20+4 | 1 conjunto | Sem cortar cabo; alimentação, controle e proteção conforme projeto |
| Programador de Flash + adaptador PLCC32 | 1 conjunto reutilizável | Compatibilidade exata SST39SF020A e readback; separado dos cinco adaptadores instalados |
| Protoboards, distribuição de alimentação, comandos reset/liga-desliga | A dimensionar | Mapear blocos e espaço, sem presumir operação nominal |
| Instrumentos/carga artificial/terminações RGB 75 Ω | Conforme ensaio; 3 terminações | Osciloscópio adequado às bordas, multímetro, analisador lógico quando útil; não usar 75Ω no sync |

As quantidades de reserva são sugestões de planejamento, não compromisso de compra. Não comprar U59 nem acrescentar reserva externa de 470uF ou TPS389001 por esta lista. Nenhum estoque, preço ou frete foi atualizado. Próximo passo: dimensionar a distribuição física por blocos e materiais, resolver contratos de fonte/supervisor e qualificar clock, PDN, VGA/backfeed e teclado conforme [REV10_BENCH_ACCEPTANCE.md](REV10_BENCH_ACCEPTANCE.md). Nenhuma liberação de fabricação, compra ou energização.
