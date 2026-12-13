# ISA-1 Rev10 — BOM preliminar de montagem (63 CIs)

**Atualização #338:** para quantidades e encapsulamentos atuais do candidato PTH, consultar [REV10_BOM_PTH.md](REV10_BOM_PTH.md). As tabelas abaixo são histórico de evolução, não lista vigente de compra.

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

## Escopo integral de compras e prioridade PTH (decisão do usuário, 2026-12-12)

**Nenhum componente do ISA-1 foi comprado ainda.** Não descontar teclas, diodos, conectores, barras de pinos, adaptadores, fonte ou CIs como itens já disponíveis. A tabela instalada de 212 referências permanece a fonte de contagem da placa; acrescentar os itens externos em grupos separados, sem duplicar os componentes transferidos para módulos. O usuário confirma que os modelos de CIs já escolhidos devem ser preservados, mantendo U59 provisório e gates elétricos. Priorizar PTH para todo o restante sempre que a equivalência for demonstrada; esta decisão altera a preferência anterior de conservar todos os footprints passivos SMD na PCB, não altera ainda a netlist.

### Alocação alvo para a migração, ainda não implementada

| Grupo | Instalada atual | Alvo exploratório | Condição |
|---|---:|---|---|
| 100nF | 67 SMD | 64 radiais + 3 SMD (C56/C58/C62) | X7R, terminais curtos, capacitância efetiva, PDN; C56/C58/C62 no módulo de clock |
| 4,7uF | 8 SMD | 8 radiais | Capacitância efetiva, ESR/ESL, estabilidade de U57, transientes; não presumir equivalência de eletrolítico |
| 22uF | 1 SMD | 1 radial | C63, desacoplamento/reserva local, não reserva externa |
| Resistores | 28 SMD + 14 axiais | 41 axiais + R3 22R SMD | Valores originais, 1%, potência/derating, R3 permanece no módulo de clock; preservar 768R/392R/110R e sync 330R |
| AO3400A | 8 SOT23 | 8 TO92 se houver equivalente | Verificar Rds(on) garantida em Vgs real, carga de gate, tempos, leakage, pinagem, rollover e margens; 2N7000/BS170 são hipóteses, não aprovados |
| 2N3904 | 1 TO92 | manter | Pinagem exata |
| TVS TPD1E05U06DYAR | 5 SOD523 | manter até equivalente comprovado | Capacitância, clamp, retorno curto junto ao VGA; sem assumir backfeed resolvido |
| X56, U58 | 1 oscilador + 1 CI SMD | módulo compacto | Sem duplicar CIs/passivos; preservar #319/#320 |
| Conectores | 10 PTH | manter e especificar contrapartes | IDC e VGA exigem interface física na protoboard |

Alvo acima reduz 100 dos 104 passivos SMD de placa (73 capacitores e 27 resistores) caso todos sejam qualificados; ficam quatro passivos no módulo de clock. Isso não é aprovação de PTH, nem obrigação de trocar um componente sem margem. Se os oito MOSFETs forem qualificados em TO92, restariam sete peças SMD fora dos quatro passivos: os cinco TVS, X56 e U58. Não alterar a lista de 63 CIs nem a quantidade de referências por mudança de footprint.

### Materiais externos — incluir na cotação, todos ainda não comprados

| Item | Quantidade de planejamento | Observação |
|---|---:|---|
| Switches mecânicos | 64 + 4 reservas propostas | Matriz elétrica 8x8, disposição física QWERTY; definir modelo, montagem e força |
| Keycaps | 64 posições | Kit/layout, tamanhos especiais e estabilizadores a definir; não contar como switches |
| Diodos de teclado | 64 + 6 reservas propostas | Um por tecla; Schottky axial de baixa Vf e capacitância, modelo e polaridade conforme contrato elétrico. Não adotar 1N4148 automaticamente |
| Suporte/placa do teclado e fios | 1 conjunto | Fixação, espaçamento, estabilizadores se necessários, fiação e isolamento |
| J101 (IDC 2x10 macho) | já contado na placa: 1 | Conector fêmea compatível no cabo; segundo terminal/contraparte conforme construção do teclado |
| Cabo IDC 20 vias | 1 conjunto | Comprimento e orientação do pino 1 a definir; conferir pinagem e integridade de sinal |
| Barras macho 2,54 mm | já contadas na placa: 2x3, 3x5, 3x6 | J1/J2/J3/J4/J6/J7/J8/J60; adicionar contrapartes fêmea, terminais/crimp, jumpers e cabos conforme uso |
| J301 VGA DE-15 fêmea | já contado na placa: 1 | Adaptador/breakout compatível para protoboard, retorno local curto |
| Cabo VGA macho-macho | 1 se necessário | Até 1,5m; conferir receptor/conversor real e pinagem; monitor não assume compra/posse nesta lista |
| Soquetes PLCC32 | 5 | Se já inclusos em adaptador reutilizável, não comprar em duplicidade |
| Adaptadores PLCC32 para protoboard | 5 | Conferir mapeamento, isolamento e temporização; uso da Flash não implica compatibilidade DIP32 |
| Módulo U58/X56 e interface polarizada 2x6 | 1 conjunto | U58/X56/R3/R5/J8/C56/C58/C62 já contabilizados; R5 pode ser axial no módulo se geometria permitir |
| Adaptadores SMD | conforme peças mantidas | SOIC16, oscilador e TVS no módulo/interface; SOT23 apenas se TO92 não qualificado; não contar módulos e adaptadores duplicados |
| Fonte Goldentec GT200R | 1 | Candidata, não comprada ou qualificada |
| Adaptador/chicote ATX 20+4 | 1 conjunto | +5V principal, GND, PWR_OK, PS_ON#; dimensionamento e pinagem, proteção de ramais a definir; sem cortar cabo |
| Comando de reset e liga/desliga | a definir | Conferir interfaces existentes, não acrescentar função sem revisão |
| Protoboards, jumpers, fios, distribuição de alimentação | a dimensionar | Layout dos 63 CIs, corrente/retorno, passivos e espaço de acesso; sem inferir adequação a clock nominal |
| Programador de Flash e adaptador PLCC32 | 1 conjunto reutilizável | Compatibilidade exata SST39SF020A, verificação de leitura/programação; não confundir com adaptadores de montagem |
| Instrumentos/fixture | a verificar separadamente | Multímetro, osciloscópio adequado, analisador lógico se útil, carga artificial, três terminações 75R e demais itens dos gates de bancada |

As reservas acima são propostas, não compras autorizadas. Estoque, preços e dimensões ainda não verificados. Teclado: job #324 keyboard/matrix 150848646293 passou; o log registra 14 scans de topologia, inclusive 64 teclas pressionadas, 896 colunas amostradas. Para pull-up 6,8k, a triagem de margem do diodo informa limite Vf 0,370V com Ron 1 ohm; não é garantia universal de diodo físico nem permissão para trocar o MOSFET sem checar o gate. Diodos da matriz são externos à placa e não são os cinco TVS do VGA. Reutilizar testes já aprovados ao qualificar equivalentes PTH.

Próxima alteração técnica: gerar variante PTH separada, inicialmente resistores não críticos e capacitores com MPN candidato comprovado; comparar exclusivamente delta de footprint/valor e conectividade, manter resistores e capacitores críticos no módulo, testar ERC/BOM/PDN e regressão aplicável. Investigar MOSFET e diodo em seguida com os modelos de teclado existentes. Não executar CI redundante enquanto #324 estiver em andamento. Não liberar compra ou fabricação sem revisão.

## Primeira variante PTH efetivamente gerada — 2026-12-12

Variante separada raster63-pth-passives; não substituir raster63-esd-vga aprovado. Base #324 (SHA d431d4a723e89ed1ee9173b3a770bc179f42f018). Alteração de 91 footprints, sem trocar valores, símbolos, pinos ou ligações. A lista anterior continua a referência de produção até qualificação. 

| Grupo | SMD anterior | SMD na nova variante | PTH na nova variante |
|---|---:|---:|---:|
| 100nF | 67 | 3 (C56/C58/C62) | 64 radiais |
| 4,7uF | 8 | 8 | 0 |
| 22uF | 1 | 1 | 0 |
| Resistores | 28 | 1 (R3) | 41 axiais (14 originais + 27 migrados) |
| Total | 104 | 13 | 105 |

Redução de 87,5% dos passivos SMD instalados; permanecem 63 CIs e 212 referências. As 27 conversões de resistores são 10k x1, 47k x2, 330R x8, 100k x8, 6,8k x8. Manter 22R R3 SMD, 1% e 1/4W para os novos axiais. Candidato de catálogo para os 64 radiais: [Murata RDER71H104K0S1H03A](https://www.digikey.com/en/products/detail/murata-electronics/RDER71H104K0S1H03A/4771300), X7R 100nF 50V ±10%, passo 2,5mm; footprint Capacitor_THT:C_Rect_L4.0mm_W2.5mm_P2.50mm (confirmar dimensões e terminais da peça real). Resistores Yageo MFR-25 1% 0,25W, ex. [330R](https://br.mouser.com/en/ProductDetail/YAGEO/MFR-25FRF52-330R?qs=sGAEpiMZZMsPqMdJzcrNwiweiCzxKzWL%2FZehnnQ66X4%3D), footprint axial já empregado no VGA, P7.62mm. Referências de catálogo consultadas nesta rodada, não disponibilidade nacional nem aprovação física. 

Local: Python 3.13.5, artefato real 16646355021 (ZIP SHA256 b0a60e89302da34f5ccb44e8ed2ed7706bc98f51d5bd59baad338adac953c5d4, XML SHA256 ef6f825b7ec0b14d6a4d97b0bdaa1ecaf72d21aade35d5285ad919f737bcef48). Gerador alterou 91 footprints e reversão das alterações recuperou todo o texto original dos esquemáticos; cinco negativos rejeitados e comparação de XML sintético passou. Não havia kicad-cli local, portanto exportação real, ERC e BOM pendentes na CI. Não confundir conectividade igual com equivalência elétrica: terminais e montagem alteram ESL/ESR, manter terminais curtos e PDN/clock físico pendentes. O teste existente de PDN continua na variante base, não é qualificação PTH. Não trocar C61/C67 ou C63 até verificar capacitor radial concreto, capacitância efetiva/ESR e U57; investigar TO92 do teclado e diodos axiais em seguida. R5 migrou para axial; geometria no módulo precisa ser confirmada. Não promover fabricação nem compra.

## Segunda variante PTH — capacitores de reserva local (2026-12-12)

#326 confirmou a variante de 91 alterações: ERC zero, BOM e comparação XML reais, cinco negativos, regressão 18/18 e 959 evidências. A nova variante separada raster63-pth-bulk deriva dela, sem alterar a base ESD nem o primeiro candidato PTH. Nove footprints C1206 para radial P5.00mm, mantendo os valores e pinos originais. Os oito 4,7uF (C107/C224/C60/C61/C64/C65/C66/C67) e C63 22uF, mesma contagem e trilhos. Total previsto: 73 capacitores radiais + 3 SMD, 41 resistores axiais + 1 SMD. De 104 passivos SMD para 4 (96,15% de redução); 63 CIs, 212 refs. Restam C56/C58/C62/R3 no clock. R5 axial precisa caber no módulo.

| Quantidade | Candidato de catálogo | Características |
|---|---|---|
| 8 | Murata RCER71H475K3K1H03B | 4,7uF, 50V, X7R, ±10%, corpo 5,5×4mm, passo 5mm |
| 1 | Murata RDEC71E226K3K1H03B | 22uF, 25V, X7S, ±10%, corpo 5,5×4mm, passo 5mm |

Fontes: [Murata RCE referência](https://search.murata.co.jp/Ceramy/image/img/A01X/G101/ENG/RCE_X7R_X7S_25V-100V_E.pdf), [4,7uF ficha comercial](https://www.tme.eu/en/details/rcer71h475k3k1h03b/mlcc-tht-capacitors/murata/), [22uF ficha Murata via Farnell](https://www.farnell.com/datasheets/2722839.pdf), [22uF ficha comercial](https://www.tme.eu/en/details/rdec71e226k3k1h03b/mlcc-tht-capacitors/murata/). TDK FK22X7R1E226MR000 (22uF, 25V, X7R, ±20%, P5mm, corpo máx. 7,5×4mm) alternativa de catálogo, não selecionada. Footprint exploratório comum Capacitor_THT:C_Rect_L7.5mm_W6.5mm_P5.00mm; existência na biblioteca conferida pela CI, folga de corpo/terminais e DRC ainda pendentes. Não confundir X7S (±22% térmico) com X7R (±15%). Não selecionar eletrolítico apenas pelo valor. Curvas DC bias, ESR/ESL, envelhecimento, estoque nacional e preços ainda não confirmados.

[Microchip MCP1825S DS20002056C, §4.3–4.4](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP1825-Family-Data-Sheet-DS20002056.pdf): mínimo efetivo local de 1uF na saída, recomenda máximo 22uF e capacitor de entrada próximo, 1–4,7uF típico. Para C61 4,7uF, tolerância -10%, temperatura X7R -15%, fator remanescente de bias/envelhecimento deve ser >= 1/(4,7×0,9×0,85)=0,278125; 50% daria 1,79775uF, 20% daria 0,7191uF. Apenas orçamento de capacitância, não garantia de peça ou estabilidade dinâmica. Não contar C67 distante como substituto de C61. C63 continua reserva local, não hold-up externo. Testes de PDN anteriores são modelos da base, não validação da montagem PTH.

Artefato #326 também confirma painel separado: 64 switches MX2A-L1NW (54 1u, 3 1,25u, 2 1,5u, 2 2,25u, 1 2u, 1 1,75u, 1 6,25u), 64 BAT54 SOT23 e 1 IDC macho 61202021621 no painel, além do IDC da placa principal. São 129 referências no painel (não incluídas nas 212 da placa), portanto 2 conectores IDC macho no total e duas contrapartes fêmeas para cabo 20 vias, verificar orientação. Switches usam mesmo MPN e footprints conforme layout; keycaps, estabilizadores, suporte e cabo separados. Próximo foco: diodos axiais de baixa Vf e MOSFETs TO92; sem presumir equivalência com 1N4148/2N7000/BS170. Nenhum item adquirido.

Nova implementação ce13df78be3a98211f8b9487ac89cd4614970099, run #327 49050385351 pendente; seis negativos, ERC/BOM/compare real exigidos na CI. Não autoriza compra/fabricação.

## 2026-12-13 — candidato axial do teclado

BAT85S-TR/TAP (Vishay, DO-35) é candidato para os 64 diodos + 6 reservas, não liberado para compra. Datasheet https://www.vishay.com/docs/85513/bat85s.pdf: a 25 °C, Vf máximo 320 mV a 1 mA, capacitância máxima 10 pF a 1 V e fuga máxima 2 µA a 25 V. Triagem DC do contrato 6,8 kΩ/30 Ω/Ron 1 Ω: 0,350292 V em oito teclas, limite 0,4 V. Confirmar temperatura, fuga, polaridade e montagem, gerar variante axial separada e comparar netlist. AO3400A permanece: 2N7000 onsemi (TO-92) só garante Ron 5,3 Ω a 4,5 V/75 mA/25 °C; teto ideal de gate com 330 Ω/100 kΩ e alimentação mínima 4,5 V é 4,485199 V. Não assumir equivalência nem trocar pinagem. Teste técnico 1a7d8aa, #328 em execução. Sem compra ou fabricação autorizada.

## 2026-12-13 — variante axial separada do painel

#328 aprovou triagem parcial do teclado. Candidato BAT85S (64 + 6 reservas) implementado no gerador separado --axial, DO-35 P7.62mm K1/A2; versão BAT54 preservada. Commit 042c32e, #329 aguardando ERC/XML/BOM reais. Não alterar 63 CIs, não trocar AO3400A por 2N7000 sem garantia de gate, não liberar compra.

## 2026-12-13 — MOSFET TO92 candidato

TN0702N3-G (Microchip) candidato 8 + 2 reservas, não aprovado. #329 confirmou 64 BAT85S axiais, zero ERC. Teste a284b83 avalia TN0702 com Ron 2,5/5 ohm, gate 3/2V, a 25 °C; modelos DC/RC condicionais e matriz acoplada pendente. AO3400A preservado. Mouser BR lista USD1,52/unidade e 1363 em estoque na página consultada, não estoque nacional nem custo entregue. Sem compra.

## 2026-12-13 — variante isolada TN0702

#330 triagem acoplada 12/12, margem mínima +23.017mV baixa/+183.880mV alta, condições hipotéticas. Candidato TN0702N3-G, 8+2 reservas, S1/G2/D3, TO-92_Inline; variante de bancada separada no commit 6fff5ad130fbb98b5809d75e302dbb2b7f5a1acf, não integrada na placa principal. AO3400A permanece na BOM do candidato de 63 CIs. Qualificação física, fuga, VOL/temperatura, transições e compras pendentes.

## 2026-12-13 — candidato integrado TO92

#331 confirmou a interface isolada. Nova variante raster63-pth-to92 do commit 5158889fd78486cc4acc2d339718b464246a9afb inclui 8 TN0702N3-G, mantendo as 100 migrações passivas e 63 CIs. BOM final e netlist reais pendentes de CI; AO3400A mantido como referência/alternativa. Painel axial já validado em separado #329. Sem compra ou fabricação.

## 2026-12-13 — inventário confirmado #333 tentativa 2

Candidato integrado raster63-pth-to92 e painel axial separados: 212 + 129 referências. Placa: 55 DIP, cinco Flash PLCC com soquete, dois TO nativos e um SOIC (63 CIs); 73 capacitores radiais, 41 resistores axiais, oito TN0702N3-G. Restam 11 SMD (seis no grupo clock: U58/X56/R3/C56/C58/C62; cinco TVS D301–305 junto ao VGA). Painel: 64 switches MX2A-L1NW, 64 BAT85S, J1, todos PTH. 172/176 migrações nos três grupos, não percentual de todos os componentes. Adaptadores: cinco PLCC32 para protoboard (soquetes incluídos ou separados, não duplicar), um módulo compacto clock com interface polarizada conforme #319, suporte local TVS com retorno curto, não cinco fios longos. R5/J8 já contados na placa e previstos no módulo, sem duplicação. Novo manifesto de 198 pinos de dispositivos gerado das netlists reais e auditado localmente, não mapeamento de pinos de cabeçalho de adaptadores. Sem promoção física/compras; U59 provisório.

## 2026-12-13 — ensaio dos quatro passivos restantes do clock

Nova variante exploratória raster63-clock-pth, sem promoção: C56/C58/C62 100nF Murata RDER71H104K0S1H03A, R3 22R Yageo MFR-25FRF52-22R; 76 capacitores radiais e 42 resistores axiais se confirmada. Candidato conserva 63 CIs e 212 refs, sete SMD (U58, X56, cinco TVS). Footprint próprio para os três capacitores, envelope de corpo 5x2,5mm/passo nominal 2,5mm, encaixe real e revisão da geometria dos outros 64 radiais ainda pendentes. SP723APP e LCE6.5A comparados e não selecionados por injeção nos trilhos/contagem e capacitância/bloqueio inverso, respectivamente. Nenhuma compra, aprovação física ou alteração na variante de referência.

## 2026-12-13 — #336: últimos quatro passivos PTH validados em netlist

Candidato raster63-clock-pth tem 76 capacitores radiais (67 de 100nF, oito de 4,7uF, um de 22uF), 42 resistores axiais, oito TN0702, 63 CIs e 212 refs. Apenas U58, X56 e cinco TVS D301–305 permanecem SMD; painel axial separado sem SMD. Novo raster63-radial-fit uniformiza os 67 footprints de 100nF ao envelope de 5x2,5mm do Murata já selecionado; 64 alterações exclusivamente geométricas aguardam CI. Nenhuma compra/qualificação física, confirmar encaixe dos terminais, DRC e PDN.
