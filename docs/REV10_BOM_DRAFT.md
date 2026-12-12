# ISA-1 Rev10 — BOM preliminar de montagem (63 CIs)

**Não liberada para compra ou fabricação.** Variante exploratória raster63-esd-vga. Fonte: netlist e BOM KiCad do inventário #322, SHA técnico 59cac4b0647db6aa679664eaf01e8a1260cd27e4, run 49007892848, artefato 16632291276. Conferência local: 212 referências idênticas em XML e CSV (valores e footprints), todas com quantidade 1 e DNP vazio. SHA256 ZIP 561b7e4c81cd57ee02baec4d9b8abb28191b5d7fe34793c9010000f8ffc35d80; XML 085afdd7d11ac6db7bed2d0ccbb1bd254d6f3041d7ef77b98542714de29c4950; CSV ba7d8d0eb3dec08b907841bdb24952a496cdde101f587fc133b90d7b3cc756b1.

## CIs instalados e reservas propostas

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
| MCP100-475DI/TO | 1 | 0 | TO92 provisório U59 |
| **Total** | **63** | **30** | |

55 DIP, 5 Flash PLCC, 2 TO (U57/U59) e 1 SOIC (U58). Reservas não fazem parte da contagem do circuito. Reserva de U59 suspensa até decisão de proteção. Nenhum estoque/preço foi revalidado nesta rodada.

## Demais referências

| Tipo | Quantidade |
|---|---:|
| Capacitor 100nF (0805) | 67 |
| Capacitor 4.7uF (1206) | 8 |
| Capacitor 22uF (1206) | 1 |
| Resistores 0805: 22R/10k/47k/330R/100k/6.8k | 1/1/2/8/8/8 |
| Resistores axiais: 1k/2.2k/680R/768R/392R/110R/330R | 1/1/1/3/3/3/2 |
| MOSFET AO3400A | 8 |
| BJT 2N3904 | 1 |
| TVS TPD1E05U06DYAR | 5 |
| Oscilador SG-8101CA 31.250000MHz TCHPB | 1 |
| Conectores 1x3 / 1x5 / 1x6 | 2/3/3 |
| Conector teclado 61202021621 | 1 |
| Conector VGA A-HDF 15 A-KG/T | 1 |
| Pontos de teste (pads, não peças de compra) | 6 |
| **Total de referências incluindo 63 CIs** | **212** |

Os footprints SMD foram preservados; não presumir equivalentes THT nem aprovação de adaptadores para MOSFETs/passivos. Definir montagem física, ESR/ESL, tolerância, tensão, derating e MPNs dos passivos antes de compra. A netlist contabiliza os cinco Flash com footprint de soquete; contabilizar separadamente 5 soquetes PLCC32 e adaptadores para protoboard, o módulo de clock proposto e seus conectores, materiais de montagem, teclado 8x8, cabo/monitor e fonte. Não são referências adicionais da placa atual. A reserva externa de 470uF e TPS389001 são estudos, não itens instalados nem selecionados. Não substituir U59 ou comprar o MCP100 com base nesta tabela.

## Reprodutibilidade

A comparação da variante ESD em tools/rev10_vga_esd_trial.py agora emite a tabela de referências agrupada por classe/valor/footprint no relatório de auditoria, com quatro negativos de inventário e estado explícito de bloqueio. Não equivale a BOM de compra: faltam qualificação de componentes, fornecedor nacional, preço, montagem, alimentação/supervisor e aprovação física. Preservar 64 CIs protegidos e demais referências. Próximo passo: identificar fonte real e fechar proteção independente; depois consolidar lista de compra e montagem.

## Especificação preliminar de passivos — 2026-12-12

Netlist real de #323 (artefato 16635722267) confirma 118 passivos, sem mudanças de valor ou footprint. Referências de catálogo para cotação, não qualificação nem estoque nacional confirmado:

| Valor e quantidade | Família/modelo candidato | Requisitos |
|---|---|---|
| 100nF ×67 | Murata GRM21BR71H104KA01 (sufixo de embalagem a confirmar) | 0805, 50V, X7R, ±10%; 66 em +5V, 1 em +3V3 |
| 4.7uF ×8 | Murata GRM31CR71E475KA88 | 1206, 25V, X7R, ±10%; 6 em +5V, 2 em +3V3 |
| 22uF ×1 | Murata GRM31CZ71C226ME15 | 1206, 16V, X7R conforme classificação Murata, ±20%; C63 +5V |
| Resistores SMD ×28 | Yageo RC0805FR ou equivalente documentado | 0805, ±1%, 0,125W a 70°C; R3 22R requer avaliação de pulso e ringing |
| Resistores axiais ×14 | Yageo MFR-25 ±1% ou equivalente documentado | 0,25W, passo conforme footprint; 768R/392R/110R preservados exatamente para DAC |

Fontes de catálogo: [Murata lista de MLCC](https://www.murata.com/-/media/webrenewal/tool/library/common-pdf/dynamic-model/component-list-d-mlcc-2608e.ashx?la=en-sg), [Yageo RC0805FR exemplo da série](https://www.yageogroup.com/component-documentation/download/specsheet/RC0805FR-071ML), [MFR-25 768R](https://www.digikey.com/en/products/detail/yageo/MFR-25FBF52-768R/12989), [392R](https://www.digikey.com/en/products/detail/yageo/MFR-25FBF52-392R/12919), [110R](https://www.digikey.com.br/pt/products/detail/yageo/MFR-25FBF52-110R/12804), [Microchip MCP1825S](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP1825-Family-Data-Sheet-DS20002056.pdf). Consultados 2026-12-12; confirmar sufixos, disponibilidade e curvas reais antes de seleção final.

Triagem de potência: 5,25V sobre resistência mínima a 1% (exceto R3 e shunts). R3: modelo de carga capacitiva 15pF/3,6V/31,25MHz, CV²f=6,075mW, não cobre contenção, picos nem ringing. Shunts 110R: divisor com dois drivers altos, sem fonte externa; não aprova backfeed. Máxima potência média/proxy do conjunto 84,366mW, abaixo das potências nominais propostas; derating, pulsos e temperatura reais ainda abertos. Não aplicar curto intencional. U57 exige mínimo efetivo de 1uF na saída; C61=4,7uF local, 50% nominal daria 2,35uF, 20% daria 0,94uF (não atende sozinho). C67 adicional no mesmo rail não substitui automaticamente desacoplamento local. Capacitâncias nominais não equivalem a efetivas: verificar DC bias, temperatura, envelhecimento, ESR/ESL, posição e desempenho com carga. Manter 50nF efetivos como hipótese da triagem PDN, não garantia do MPN. Não comprar C63 como solução de hold-up externo. Não adicionar o 470uF hipotético à BOM.

Reservas preliminares sugeridas para passivos baratos: 10 de 100nF, 2 de 4,7uF, 1 de 22uF e 2 por grupo de resistor (26 no total); separados da placa. Conservar footprints SMD na PCB. Para protoboard, desacoplamento local com placas adaptadoras junto aos pinos ou equivalente THT de desempenho demonstrado; não usar fios longos em série com capacitores/TVS. R3/C56/C58/C62 ficam no módulo de clock; não duplicar. Adaptadores PLCC32 e SOIC16, conectores e fixação precisam de pinagem/continuidade e avaliação elétrica própria. Goldentec GT200R segue candidata única, U59 não qualificado. Sem compra/fabricação.
