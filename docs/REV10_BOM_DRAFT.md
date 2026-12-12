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
