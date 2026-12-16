# Levantamento de compra — ISA-1 64 CIs

## 2026-12-16 — Revisão de quantidades da lista nacional

Recebida lista revisada pelo usuário, Texto colado(3).txt. Comparação automática com CSV no HEAD 27df43f8702b9caac0331b8010bf9fb056255d41: novamente 21/21 MPNs/quantidades declaradas; 91 unidades planejadas. Kits HCT153/157/161 foram removidos (novos leads Philips/Mult, Comecx e Mamute, não confirmados); restam kits 10 HCT138 e 10 HCT273 (3+6 cotados): +11 unidades = 102 hipotéticas, redução de 14 vs lista anterior de 116, 38 sobras contra 27 desejadas. Priorizar avulsos ACDC HCT138 e Fornell HCT273 já registrados, confirmar saldo/MPN; link de kit HCT273 ainda contém HC273, não contar como cobertura. Vários links novos são buscas Google, não páginas de estoque. Flash70/ISSI20/ACT245/LM1117/BS170 continuam não qualificados; não alterar BOM ou retirar gates. Pacotes de 10 resistores por valor: 110 peças, porém 330R tem 10 instalados e 12 com reservas; preservar 1% no DAC. Lista reduz fio AWG22 a 30m, insuficiente frente ao planejamento ~80m sinal, ~20m alimentação local, ~25m painel; 16 PB requerem 2 suportes compactos PTH, além das reservas opcionais. Cabo flat proposto para caixa de som não demonstrado compatível com IDC 20 vias; conferir conectores/passo/comprimento. Nenhum preço/estoque/compra verificado nesta rodada. Sem alteração técnica ou CI.

## 2026-12-16 — Conferência da lista nacional enviada pelo usuário

Recebida lista consolidada de compras (Texto colado(2).txt). Comparação automática das 21 linhas de MPN/quantidade declarados com REV10_BOM_64_SELECTED.csv no HEAD b9aee0d57d33e22331ea4bffc26de719db4402c8: 21/21 quantidades iguais, 64 instalados + 27 reservas = 91. Correspondência de cabeçalhos, não dos itens efetivamente anunciados; não abrir carrinhos nem declarar saldo, preço, condição, autenticidade ou expedição verificados. #377, netlist, BOM instalada e gates preservados.

| Item da lista recebida | Correção / condição antes de confirmar a cesta |
|---|---|
| 6 HCT273; link kit 10 | URL contém 74hc273n, divergente de HCT273. Confirmar ou substituir o anúncio por HCT DIP20; não tratar HC como HCT. Lead Fornell HCT273 já registrado abaixo. |
| 2 ABTH245 → ACT245E | Não equivalente direta: manter U51 ABTH até conferir retenção, alimentação parcial, DC, tempos e proteção/turnaround; ACT245 não é qualificação pelo atraso nominal. |
| 2 AS7C256C-15PCN → ISSI -20N ou CY7C199-15PC | ISSI -20N acrescenta 5ns A/CE; não confundir com -15N já triada. Priorizar proposta ISSI -15N, CY7C199-15PC alternativa a qualificar com datasheet e lote. |
| 6 Flash 020A-55 → anúncio 39SF020A, texto menciona 70ns | Solicitar foto e sufixo 55/70, estoque nacional; não creditar duas fases genericamente a todos os caminhos. 70ns acrescenta 15ns; variante e avaliação temporal necessárias, preservar 020A-55; alternativa 040-70 exige também A18 definido. |
| MCP100-475DI/TO anunciado | Lead do MPN exato, confirmar marcação, estoque, pinagem e origem. |
| MCP1825S → LD1117V33 | Não drop-in só por adaptar pinos: requer verificação de pinagem, ESR/capacitância, dropout e sequência/alimentação. |
| TN0702N3-G → BS170 | Não equivalente automática: datasheet/pinagem, Rds(on) na tensão de gate efetiva, níveis e matriz 8×8. |
| HC161 prefixo SN, HCT138/157/161 e MM74HCT08/74, GD74HCT153 | Candidatos de mesma função/família; não declarar temporização idêntica sem datasheet/lote. HCT74/161/244 e muxes têm caminhos temporais críticos. Verificar DIP, fabricante, saldo e autenticidade; confirmar HC08 anúncio DIP14 (divergência de descrição previamente notada). |
| 750R e 1k5 de 5%; kit resistores; capacitores | Manter DAC 1% conforme BOM; confirmar 9 valores e quantidade efetiva do kit. 100nF radial X7R, não assumir disco genérico; 4,7/22uF cerâmicos X7R/X7S, eletrolíticos não são substituição direta (ESR, PDN e estabilidade do LDO). |
| X56 Crystek 20MHz DIP14 | Confirmar oscilador ativo 5V, 4 terminais adequados, pinagem, duty, níveis, carga; cristal passivo não serve. |
| Protoboard/materiais | 20 placas cobrem proposta 16+2 compactos+reservas ou 18+2 se compactos em PB, condicionado ao fit real. Completar base, 2 suportes MCLK/MVGA, distribuição com proteção dimensionada, ~80m sinal, ~20m alimentação local, ~25m painel, ~5m por cor distribuição, 4 barras fêmea de 40 (vs 2 na lista), breakout IDC, terminações RGB 75Ω para ensaio, fonte limitada/carga. Confirmar 5 adaptadores com soquete/breakout e acesso lateral; programador separado. |
| Teclado, instrumentos e vídeo | 70 switches e 70 BAT85 cobrem 64+reservas; confirmar geometria das keycaps/estabilizadores (layout próprio), polaridade do painel e cabo IDC. Analisador 24MS/s não qualifica clock 20MHz, bordas/skew; confirmar limites de entrada 5V, osciloscópio apropriado, VGA curto ativo→HDMI. ATX intacta, PWR_OK não é alimentação. |

Kits explicitamente indicados (10 HCT138, 8 HCT153, 5 HCT157, 14 HCT161, 10 HCT273 se corrigido) somariam 25 reservas além das 91 unidades planejadas = 116 peças U hipotéticas (119 se SRAM comprada em kit 5 em vez de 2). Não contabilizar kit HC273 como cobertura HCT273; valores sem checkout. Priorizar confirmação exata Flash55 e leads nacionais, U51 e ISSI15; não reabrir arquitetura nem promover substitutas sem qualificação. Nenhuma compra, teste elétrico novo ou CI; checkpoint documental apenas.

## 2026-12-16 — SRAM ISSI: triagem diferencial aplicada à candidata 64
Ver [REV10_SRAM_ISSI_SCREEN.md](REV10_SRAM_ISSI_SCREEN.md): XML real #377 28 pinos U40/controle/DQ e seis negativos, 20 combinações lógicas e 9 cenários proxy. Leitura máxima A/CE/OE igual, setup de escrita +1ns, CE Hi-Z +1ns, CE Low-Z e hold mínimos −1ns, WE Low-Z mínimo −4ns quando OE permite. Não aprovada eletricamente; alternativa condicional para consulta de estoque/procedência, sem alteração do MPN instalado, preço, quantidade, nem novo levantamento. 2 unidades (1 U40 +1 reserva), confirmar fornecedor e lote; manter ABTH245. Sem compra ou liberação. Próximo gargalo: Flash nacional.
Atualizado em 2026-12-15, base #377. Estoques e preços anunciados na consulta web, sem checkout ou compra. Quantidade instalada + reservas sugeridas conforme BOM. Não substituir MPN por sufixo/encapsulamento/família sem evidência.

| Ref | MPN | Qtd instalada + reserva | Tipo de oferta | Preço anunciado | Fonte | Decisão |
|---|---|---:|---|---|---|---|
| U51 | SN74ABTH245N Texas DIP20 | 1+1 | Importação, 780 anunciadas | US$2,11/un | [DigiKey Brasil](https://www.digikey.com.br/pt/products/detail/texas-instruments/SN74ABTH245N/375856) | Manter candidata; estoque nacional não confirmado; comparar entrega consolidada |
| U51 alternativa | SN74HCT245N Texas DIP20 | 1+1 se qualificada | Nacional, 25 anunciadas | R$4,86 Pix; R$5,40 nominal | [Mult Comercial](https://www.multcomercial.com.br/circuito-integrado-sn74hct245n-dip-20-cod-loja-1489-texas.html) | Não aprovada como substituta direta: sem bus-hold/Ioff equivalentes e atraso maior |

U51 recebe SRAM em DQ e entrega MEM_DATA aos HCT153. ABTH245 garante retenção integrada e proteção de alimentação parcial sob condições específicas (TI SCBS663D); HCT245 requer tratamento dos estados de barramento inativo e análise de alimentação e temporização (TI SCLS020H). Vínculos de pinos verificados em XML #377; ver HANDOFF. Não iniciar compra nem alterar esquemáticos por esta triagem. 


## 2026-12-15 — Consolidação nacional em poucas lojas, acima de preço unitário

Usuário reforçou a prioridade de concentrar compras, mesmo pagando um pouco a mais. Recuperadas as cotações de 13–14/12: Brazilcomp e Tricomp intermediários para orçamento único, FindComp, Proesi, Mult, Achei, Eletrodex, Equitronic, Gold News, HIT, Baú, Soldafria, Saravati, Display Max, Mercado Livre/Fornell e Shopee (somente vendedor/expedição nacional). Cenário antigo Proesi 48/53 posições era **potencial** e pressupunha modelos HC no lugar de HCT; não é cobertura da candidata atual. Não aceitar importação direta nem contar catálogo com sourcing internacional como estoque local; cotação com estoque físico brasileiro e nota fiscal, prazo, preços por MPN, quantidade, frete único.

| Fornecedor | Canal | Critério |
|---|---|---|
| [Brazilcomp](https://brazilcomp.com.br/contato/) | WhatsApp (11) 4330-1203; adm3@brazilcomp.com.br | Primeira RFQ completa; estoque local e importação sob demanda separados, confirma resposta até 48h pelo site; só estoque local |
| [Tricomp](https://www.tricomp.com.br/componentes-eletronicos.html) | WhatsApp (11) 99712-7176; vendas@tricomp.com.br | RFQ completa concorrente, afirma estoque SP; catálogo não comprova os 21 MPNs |
| [FindComp](https://www.findcomp.com.br/pagina/sobre.html) | vendas@findcomp.com.br | Catálogo anuncia pronta entrega, NF, pedido mínimo R$65, frete grátis a partir R$650; [MM74HCT74N](https://www.findcomp.com.br/circuito-integrado-mm74hct74n-dip-14-pth-74hct74) R$0,65 anunciado, saldo a confirmar, fabricante alternativo |
| [Eletrodex](https://www.eletrodex.net/semicondutores/ci-s-logica/74hct) | vendas1@eletrodex.net | Forte candidato cesta comum: 5 modelos, 26 peças com reserva em saldo anunciado suficiente, 20 das 64 posições; fabricante a confirmar |
| Proesi, Achei, Mult Comercial | páginas de compra | Cesta varejista comum; comparar com Eletrodex e orçamento único, não pulverizar por centavos |
| Ralcomp | vendas@ralcomp.com.br | Estoque SP, atacado mínimo R$400; catálogo não demonstrou HC/HCT DIP; prioridade inferior |

### Comparação de cobertura por loja — 2026-12-15

Recontagem da BOM CSV: 64 CIs (91 com reservas), 77 capacitores, 39 resistores, 10 conectores, 9 transistores e 1 oscilador = 200 posições físicas, excluindo 6 pads TP e materiais externos. A cobertura abaixo é de **família/encapsulamento anunciado** com saldo suficiente para toda a quantidade daquele modelo, não liberação técnica/compra, nem medição de estoque em tempo real. Não somar sobreposições.

| Loja | Modelos de CI com saldo anunciado suficiente | Posições de 64 | Peças de 91 com reserva | Observações |
|---|---:|---:|---:|---|
| Achei | 5 | 23 | 29 | HC00 4, HC08 4, HC244 2 (TI), HCT74 16 e HCT08 3 (MPNs MM74 alternativos). [HC08](https://www.acheicomponentes.com.br/circuitos-integrados/dip-pth/circuito-integrado-sn74hc08n-dip14-marca-texas) título DIP14 mas descrição DIP16, confirmar foto/MPN antes de incluir; excluindo esta inconsistência, 4 modelos/20 posições/25 peças. Preços estimados 4*2,50+4*6+2*5,40+16*1+3*4=R$74,80. |
| Eletrodex | 5 | 20 | 26 | 36 peças/27 posições/8 modelos contando HC00, HC08, HC11 do catálogo sem saldo explícito; fabricante a confirmar. |
| Eletro Áquila | 6 | 12 | 18 | HC00 (27), HC08 (69), HC244 (8), [HCT00](https://www.eletroaquila.com.br/circuito-integrado-ttl-74hct00-ttl-34) (3), HCT157 (4), HCT161 (5). HCT74 (5/16), HCT08 (1/3) e HC161 (3/9) têm saldo parcial e não foram contados. |
| Proesi | 3 | 11 | 15 | HC161 (50), HC08 (171), HC244 (18); HC00 DIP anunciado em produto relacionado sem saldo (4 adicionais se confirmado). HCT14/244 disponíveis em SMD, não DIP. |

Proesi continua prioritária para compra geral: [100nF multicamada 50V](https://www.proesi.com.br/nossos-fornecedores?p=4) anunciado R$0,58, 68 necessários (saldo, X7R e passo a confirmar); resistores axiais 1% [100k](https://www.proesi.com.br/resistor-precisao-1-1-4w-100k), [10k](https://www.proesi.com.br/resistor-precisao-1-1-4w-10k), [1k](https://www.proesi.com.br/resistor-precis-o-1-1-4w-1k), [330R](https://www.proesi.com.br/resistor-precis-o-1-1-4w-330r), [47k](https://www.proesi.com.br/resistor-precisao-1-1-4w-47k), [680R](https://www.proesi.com.br/resistor-de-precisao-1-1-4w-680-ohms) e 22R listados, 750R encontrado apenas 5% (não contar como 1%); 4,7/22uF cerâmicos PTH não confirmados. [VGA fêmea PCI 90°](https://www.proesi.com.br/conector-db15-vga-femea-solda-pci-90-graus) R$5,46/28; [2N3904](https://www.proesi.com.br/2n3904-transistor-plastico) R$0,22/542; [protoboards](https://www.proesi.com.br/protoboard), [soquetes](https://www.proesi.com.br/soquete), barras e conectores. Não confundir contatos, tolerância, dielétrico, corrente, passo ou alternativa 2N7000 com aprovação dos componentes da BOM. Não há ranking validado das 200 posições por loja até confirmar passivos/conectores e orçamento comercial. Maior cobertura demonstrada de CIs nesta consulta: Achei provisional 29, Eletrodex 26 (36 potencial). Proesi primeira para materiais comuns; RFQ consolidada continua necessária. Nenhuma alteração elétrica, contagem ou compra.

### Cesta parcial Eletrodex — quantidades da BOM, preços e estoques anunciados
| Modelo PTH | Qtd c/ reserva | Saldo | Preço unitário R$ |
|---|---:|---:|---:|
| [74HCT74](https://www.eletrodex.net/semicondutores/ci-s-logica/74hct/74hct74-dual-d-type-flip-flop) | 16 | 34 | 2,87 |
| [74HCT08](https://www.eletrodex.net/semicondutores/ci-s-logica/74hct/74hct08-quadruplo-and-port) | 3 | 11 | 3,33 |
| [74HCT14N](https://www.eletrodex.net/semicondutores/ci-s-logica/74hct/74hct14n-pth-hexa-inversor-schmitt-trigger) | 3 | 44 | 2,57 |
| [74HCT244](https://www.eletrodex.net/semicondutores/ci-s-logica/74hct/74hct244-pth-octal-buffer) | 2 | 22 | 6,92 |
| [74HC244N](https://www.eletrodex.net/semicondutores/ci-s-logica/74hc/74hc244-octal-buffer) | 2 | 125 | 6,66 |
Subtotal ilustrativo R$90,78 antes de frete, consultas com datas de coleta distintas. Eletrodex avisa que fabricante/prefixo pode variar. Mais [HC00/HC08/HC11 PTH](https://www.eletrodex.net/semicondutores/ci-s-logica/74hc) listados sem saldo comprovado nesta rodada; cobertura de catálogo 8 modelos, 27 posições e 36 peças com reservas. Proesi reconsultada: HC161/08/244 PTH constam, HCT não comprovado, HC153/HC273 não equivalem automaticamente HCT153/HCT273. Achei HCT157N DIP listado em catálogo, saldo não confirmado; kit 5 HCT14 TI esgotado. [Equitronic HO13C20000NT20 20MHz 5V](https://loja.equitronic.com.br/componentes-eletronicos/cristal-ressonador) recuperado por código, R$10,64–10,99 anunciado, saldo/part exato e footprint a confirmar.

### Nova oferta HCT153 nacional
[Santa Efigênia Componentes / Magalu, 20x 74HCT153 Goldstar](https://www.magazineluiza.com.br/20x-circuito-integrado-74hct153-goldstar/p/djk1cd602a/cj/mael/?seller_id=santaefigeniacomponentes) R$98,42 na página individual (R$93,50 Pix em índice anterior; não garantir desconto); vendedor SP CNPJ 46.684.537/0001-19 declara pronta entrega, reputação 1,0. [Mercado Livre Goldstar](https://lista.mercadolivre.com.br/goldstar) também indexa kit 4 GD74HCT153 DIP16 e avulso R$12,80, sem abrir anúncio individual. [Harris cross-reference 1997, p.88 PDF](https://bitsavers.trailing-edge.com/components/harris/_dataBooks/1997_Harris_Cross-Reference_Guide.pdf#page=88) associa GD74HCT153 ao CD74HCT153E; GD74HCT153D é SOIC. Evidência histórica de correspondência funcional, **não** comprova timing do lote nem autenticidade; solicitar fotos, fabricante/sufixo DIP, datasheet original e cotação de 7–8 unidades. Mesma Santa Efigênia da ISSI SRAM: potencial consolidação de duas peças difíceis, mas nota baixa exige confirmar procedência e saldo. Não trocar HCT153 por HC153 nem promover Goldstar automaticamente.

### Pedido consolidado pronto para consulta
Solicitar a Brazilcomp e Tricomp os 21 MPNs exatos abaixo; considerar alternativas no orçamento em coluna separada, só estoque físico no Brasil, preço em reais e expedição interna; informar prazo, nota fiscal, fabricante, condição nova, encapsulamento, lote, mínimo e frete total. **Não enviado** (apenas pesquisa pública). Quantidades 64 instaladas + 27 reservas = 91, verificadas no CSV. 
- 2 × AS7C256C-15PCN
- 9 × CD74HC161E
- 3 × CD74HCT138E
- 7 × CD74HCT153E
- 3 × CD74HCT157E
- 3 × CD74HCT161E
- 6 × CD74HCT273E
- 2 × MCP100-475DI/TO
- 2 × MCP1825S-3302E/AB
- 2 × SN74ABTH245N
- 4 × SN74HC00N
- 4 × SN74HC08N
- 2 × SN74HC11N
- 2 × SN74HC244N
- 8 × SN74HC574N
- 2 × SN74HCT00N
- 3 × SN74HCT08N
- 3 × SN74HCT14N
- 2 × SN74HCT244N
- 16 × SN74HCT74N
- 6 × SST39SF020A-55-4I-NHE

Cotação incluir X56 HO13C20000NT20 2, TN0702N3-G 10, 2N3904 3, passivos, diodos, conectores, soquetes PLCC32 e DIP, conforme outras seções e BOM atual. Meta operacional: 1 fornecedor principal + 1 complementar nacional; se não viável, 2–3 lojas, sem sacrificar confiabilidade. Nenhum pedido realizado, nenhum preço final ou estoque completo confirmado. Próximo técnico permanece SRAM ISSI, Flash040-70 e U51, adicionar Goldstar HCT153 somente se houver documentação e qualificação. Nenhuma modificação elétrica ou CI.

## 2026-12-15 — Compra exclusivamente nacional (requisito explícito)
Usuário: “Dá uma olhada de novo na proesi / Mercado livre / E outras nacionais, não quero importar nada”. Não planejar importação direta nem usar estoque internacional como solução. Revenda brasileira de componentes originalmente importados por ela é aceitável somente com disponibilidade e despacho doméstico comprováveis, preço em reais, sem compra internacional pelo usuário. As tabelas antigas de importação abaixo são histórico, não cesta de compra. Quantidade suficiente, fabricante/sufixo, procedência (novo, nota fiscal), frete nacional e qualificação elétrica são gates distintos. Proesi e Mercado Livre nacionais prioritários, outras lojas brasileiras aceitas. Preservar 64 CIs e #377 de referência; nenhuma compra ou mudança de esquemático autorizada nesta rodada.

### Nova busca e opções nacionais

| Necessidade | Oferta nacional (R$) | Saldo / observação | Estado |
|---|---|---|---|
| U40 SRAM AS7C256C-15PCN (2) | [Santa Efigênia Componentes / Magalu IS61C256AH-15N](https://www.magazineluiza.com.br/1x-circuito-integrado-is61c256ah-15n-is61c256-issi/p/bj3660ea1c/cj/mael/?seller_id=santaefigeniacomponentes) R$21,95/un; [ML IS61C256 sem sufixo](https://www.mercadolivre.com.br/ci-is61c256/up/MLBU1771374212) R$20,57 não assegura -15N | Oferta Magalu em 15/12: vendedor em São Paulo, CNPJ 46.684.537/0001-19, declara pronta entrega e entrega Magalu; saldo de 2 não explícito, reputação 1,0, confirmar autenticidade e quantidade antes de compra. | Candidata alternativa, triagem de pinos/tempo abaixo; não liberada |
| U51 ABTH245 (2) | [Mult SN74HCT245N](https://www.multcomercial.com.br/circuito-integrado-sn74hct245n-dip-20-cod-loja-1489-texas.html) R$4,86 Pix, [Proesi HC245 DIP](https://www.proesi.com.br/74hc245-circuito-integrado-dip-20) R$2,04 | Mult saldo 25 em consulta anterior; Proesi 40; nenhuma oferta nacional exata ABTH comprovada; não considerar HC/HCT substituição direta. | HCT245 candidato para retiming/proteção/keeper; HC245 com limiar diferente não prioritário |
| 4 Flash (6 com reservas) | [Display Max SST39SF040-70-4C-NH PLCC kit 5](https://www.displaymax.com.br/sst39sf040-70-4c-nh-ci-plcc-kit-c-05-pcs.html) R$56/kit; [Evatron AM29F010 PLCC](https://evatron.com.br/produto/am29f010-plcc/) R$16/un | Display Max preço anunciado; quantidade de kits não confirmada (2 kits se comprar 6, R$112). Evatron São Paulo, 288 anunciadas/enviadas domesticamente, mas velocidade/sufixo não anunciados e 128KiB não cabe raster 256KiB. | Priorizar 040-70 e consultar 55ns. Não trocar sem ampliar pinagem no pino 1 e resolver margens. |
| CD74HCT153E (7) | [Equitronic SN74HC153 DIP16](https://loja.equitronic.com.br/componentes-eletronicos/circuito-integrado/smd/circuito-integrado-sn74hc153-dip-16) R$0,85, disponibilidade imediata, saldo a confirmar. [Proesi HC153](https://www.proesi.com.br/queima-estoque) R$7,57 em índice, página atual não confirma item. Mult HC153 esgotado. | Nenhum HCT153 DIP nacional confirmado, HC153 não é HCT: ABTH/SRAM saídas TTL não garantem VIH HC. | Alternativa HC153 apenas após avaliação de todos os drivers e níveis; não substituir por nome parecido. |
| SN74HC574N (8) | [Fornell/Mercado Livre](https://www.mercadolivre.com.br/loja/fornell?category_id=MLB38249&client=recoview-selleritems&item_id=MLB1911016044&official_store_id=285942&recos_listing=true) kit anunciado 10 SN74HC574N DIP20 por R$64,99, +25 vendidos, frete grátis anunciado | Catálogo do vendedor, não página de anúncio individual; abrir/confirmar origem do envio, saldo e fabricante antes de classificar como compra pronta. | Lead concreto nacional provável, envio ainda a verificar |
| CD74HCT273E (6) | [Fornell/ML SN74HCT273N DIP20 Nexperia](https://www.mercadolivre.com.br/circuito-integrado-sn74hct273n-dip-20/p/MLB2091166594) R$19,79; [Achei HCT273D NXP SO20](https://www.acheicomponentes.com.br/circuitos-integrados/smd/soic-20/circuito-integrado-74hct273d-smd-so-20) R$3,00, 1412 anunciadas; [Proesi HC273 DIP](https://www.proesi.com.br/74hc273-circuito-integrado-dip-20) R$8,79, 16 | Fornell saldo/origem não verificados, NXP diferente de TI. SMD/adaptador e HC não são opção DIP automaticamente. | Cotar Nexperia DIP primeiro; SMD adaptado fallback se necessário |
| SN74HC11N (2) | [A2 Robotics 74HC11](https://www.a2robotics.com.br/circuito-integrado-74hc11) R$2,38 Pix | Disponível, saldo/fabricante e DIP14 a confirmar; loja CNPJ e telefone DDD11. | Oferta nacional família, não exato garantido |
| MCP100-475DI/TO (2) | [Robomakers MCP101-475](https://robomakers.com.br/componentes/circuito-integrado/mcp101-475-p) R$2,44 Pix | 100 anunciadas mas máximo de compra 0 no texto; confirmar. MCP101 é reset ativo ALTO, MCP100 ativo BAIXO, não equivalente direto. | Avaliar inversão de polaridade, pinagem, trip e proteção com uma porta livre se houver, sem pressupor dispensabilidade. |
| MCP1825S-3302E/AB (2) | [Achei LM1117T-3.3 TI TO220](https://www.acheicomponentes.com.br/circuitos-integrados/transistor-regulador-de-tensao-lm1117t-3-3-to-220-800ma) R$14,20, 25; [Proesi módulo AMS1117 3.3V](https://www.proesi.com.br/regulador-de-tens-o-ams1117-3-3v) R$4,31 Pix, 175 | LM1117 é TO220 e 3,3V, requer análise de pinagem, dropout, carga, estabilidade/ESR e sequência de alimentação; SOT223 MCP1825S-3302E/DB Achei ESGOTADO (página diz não disponível). | Alternativa nacional, não drop-in |
| TN0702N3-G (8 + 2 extras) | [Proesi 2N7000 TO92](https://www.proesi.com.br/2n7000-transistor) R$0,95, 321 anunciadas | Não confirmar equivalência de pinagem, Rds_on em VGS da saída HCT, limiar, capacitância, baixo nível de linha; testar matriz 8x8. | Alternativa a qualificar |
| X56 HO-13C 20MHz 5V (1+1) | [Ecotron Crystek DIP14 20MHz](https://www.ecotroncomponentes.com.br/componentes-eletronicos/cristais/cristal-20mhz-dip14-20-000mhz-20x13x5mm-dip-14-20-000mhz-crystek) R$9,90 | 6 anunciadas, envio nacional explícito, SKU 24006; confirmar MPN, se oscilador ativo alimentado em 5V, níveis, duty, carga. Não comprar cristal passivo. | Lead nacional a confirmar |

Outros HC/HCT, passivos e materiais com ofertas nacionais do levantamento anterior mantidos (HC161 Proesi R$1,52/50; componentes HC00/08/244 Achei, HCT74/08 fabricantes alternativos etc.). Não contar anúncio do Marketplace como confirmação de despacho nacional quando a página individual não abre. Nenhuma cesta nacional 100% pronta, sem consulta de checkout; não fechar orçamento artificial. Quanto a reservas, reduzir apenas se usuário desejar.

### Triagem técnica concreta SRAM

Datasheets [ISSI SR020-10 (24/05/1999)](https://datasheet.octopart.com/IS61C256AH-15N-ISSI-datasheet-180103306.pdf) e [Alliance Rev1.0 (06/2024)](https://www.alliancememory.com/wp-content/uploads/AllianceMemory_AS7C256C-15PCN_Datasheet_Rev1.0_June2024.pdf). Ambas 32KiB x8 (32K palavras de 8 bits), DIP28 estreito, faixa de uso comum 5V 0–70°C; ISSI -15N 4,5–5,5V. Comparação local JS dos 28 pinos (normalizou índice IO1..8 contra IO0..7 e VSS/GND) 28/28 iguais, controle negativo troca A10 e OE# rejeitado. Não é teste de placa. ISSI VOH mín 2,4V a -4mA, VIH mín 2,2V, VOL máx 0,4V a 8mA; não alimentar entrada HC com um VOH garantido TTL sem tradução. 

| Parâmetro (ns; condição de datasheet) | Alliance 15 | ISSI 15 | Delta |
|---|---:|---:|---:|
| A→dados válido máximo | 15 | 15 | 0 |
| CE→dados máximo | 15 | 15 | 0 |
| OE→dados máximo | 7 | 7 | 0 |
| CE→Hi-Z máximo | 7 | 8 | +1 |
| CE→Low-Z mínimo | 4 | 3 | -1 |
| OE→Hi-Z máximo | 7 | 7 | 0 |
| Hold de saída mínimo | 3 | 2 | -1 |
| WE→Low-Z mínimo | 4 | 0 | -4 |
| WE→Hi-Z máximo | 8 | 7 | -1 |
| Setup de dados à escrita mínimo | 8 | 9 | +1 |
| Pulso WE mínimo (OE baixo) | 10 | 10 | 0 |

Diferenças pequenas porém reais para turnaround/hold; não aprovar sem aplicar aos contratos atuais e conferir carga/corrente ISSI máx 145mA em fMAX/sem carga, reset e PDN. A oferta nacional é alternativa comprovável por anúncio, não estoque autenticado ou compra realizada. 

### Triagem técnica concreta Flash

[Microchip DS20005022C p.4](https://ww1.microchip.com/downloads/en/DeviceDoc/20005022C.pdf): 31/32 funções de pinos PLCC iguais entre 020A e 040; pino 1 da 020A NC, da 040 A18, requer nível definido adicional (p.ex. GND para metade inferior, a qualificar). tools/rev10_raster67_flash_contract.py confirma U212.1 NC, tools/rev10_hc_flash55.py confirma imagem raster 262144 bytes e duas de diagnóstico 131072 bytes; AM29F010 128KiB não sustenta raster 256KiB. 70ns adiciona 15ns no caminho de leitura; não creditar automaticamente margens. O candidato 64 mantém 4 Flash, 020A-55 permanece referência até candidato 040-70 testado (incluindo mapeamento/pinos e temporização, programação/readback); não reabrir arquitetura ULA/VGA. Se 55ns nacional não houver, concentrar qualificação na 040-70 anunciada, não procurar importação.

Próxima rodada: aplicar o envelope ISSI ao teste de turnaround/hold da SRAM e avaliar Flash040-70 em variante preservando 64; em paralelo qualificar alternativas nacionais U51/HCT153 e supervisor/LDO/FET com circuitos reais somente após confirmação comercial. Rejeitar alteração que perca proteção, funcionalidade ou margem. Sem nova CI por triagem documental.

## 2026-12-15 — Triagem ampliada de todos os 21 MPNs U

Os valores são anúncios, não cotações entregues. Quantidade inclui reservas do CSV. As alternativas nacionais da mesma família/função DIP não são qualificadas automaticamente: cruzar datasheet (pinagem, Vih/Vil, Ioh/Iol, atrasos máximos e mínimos, carga, PVT), fabricante e lote antes da seleção. Não integrar ofertas esgotadas. Distribuidor com site brasileiro não equivale a estoque físico brasileiro. Estoques pesquisados podem mudar.

| MPN selecionado | Qtd | Oferta nacional (R$) | Referência importação (USD/un; saldo anunciado) |
|---|---:|---|---|
| CD74HC161E | 9 | [Proesi 74HC161 DIP R$1,52; 50, fabricante/MPN a conferir](https://www.proesi.com.br/74hc161-circuito-integrado-dip-16) | [1,18; 361](https://www.digikey.com.br/pt/products/detail/texas-instruments/CD74HC161E/1506697) |
| CD74HCT138E | 3 | [ACDC SN74HCT138 DIP R$9,00, quantidade/MPN a conferir](https://acdceletronica.com.br/loja/4177-circuito-integrado-sn74hct138-dip.html) | [1,12; 127 Marketplace](https://www.digikey.com.br/en/products/detail/texas-instruments/CD74HCT138E/13433099) |
| CD74HCT153E | 7 | Não localizada oferta DIP nacional suficiente | [1,22; 796](https://www.digikey.com.br/pt/products/detail/texas-instruments/CD74HCT153E/38316) |
| CD74HCT157E | 3 | [Eletro Áquila 74HCT157 DIP R$6,20; 4, fabricante/MPN a conferir](https://www.eletroaquila.com.br/circuito-integrado-ttl-74hct157-ttl-36) | [1,08; saldo a reconfirmar](https://www.digikey.com.br/en/products/detail/texas-instruments/CD74HCT157E/38324) |
| CD74HCT161E | 3 | [Eletro Áquila 74HCT161 DIP R$6,20; 5, fabricante/MPN a conferir](https://www.eletroaquila.com.br/circuito-integrado-ttl-74hct161-ttl-35) | [1,34; 443, Marketplace](https://www.digikey.com.br/pt/products/detail/texas-instruments/CD74HCT161E/38338) |
| CD74HCT273E | 6 | [Fornell ML SN74HCT273N Nexperia R$19,79 anunciado; saldo e preço exatos a conferir; alternativa, não mesmo MPN](https://www.mercadolivre.com.br/circuito-integrado-sn74hct273n-dip-20/p/MLB2091166594) | [1,16; saldo a reconfirmar](https://www.digikey.com.br/en/products/detail/texas-instruments/CD74HCT273E/38480) |
| SN74HC00N | 4 | [Achei TI R$2,50; 947, suficiente](https://www.acheicomponentes.com.br/circuito-integrado-sn74hc00n-dip-14) | [0,78; saldo a reconfirmar](https://www.digikey.com.br/en/products/detail/texas-instruments/SN74HC00N/13528074) |
| SN74HC08N | 4 | [Achei TI R$6,00; 34, suficiente; RS anuncia R$0,76 Pix, saldo/fabricante a conferir](https://www.acheicomponentes.com.br/circuitos-integrados/dip-pth/circuito-integrado-sn74hc08n-dip14-marca-texas) | [0,79; 6384 Mouser](https://br.mouser.com/pt/ProductDetail/Texas-Instruments/SN74HC08N?qs=UGVLDq%2F29uh3etwCLMoeTA%3D%3D) |
| SN74HC11N | 2 | Não localizada oferta nacional do MPN | [0,84; 2402](https://www.digikey.com.br/pt/products/detail/texas-instruments/SN74HC11N/376871) |
| SN74HC244N | 2 | [Achei TI R$5,40; 5, suficiente](https://www.acheicomponentes.com.br/circuito-integrado-74hc244n-dip20-ci) | [0,98; 5981](https://www.digikey.com.br/pt/products/detail/texas-instruments/SN74HC244N/277228) |
| SN74HC574N | 8 | [Soldafria esgotado; Fornell lista kit no ML, confirmar anúncio/estoque exato](https://www.soldafria.com.br/componentes-eletronicos/circuito-integrado/circuito-integrado-74hc/circuito-integrado-74hc574) | [0,91; 3846, Marketplace Rochester](https://www.digikey.com.br/pt/products/detail/rochester-electronics-llc/SN74HC574N/13499961) |
| SN74HCT00N | 2 | [Orielec TI R$5,22, disponibilidade imediata sem quantidade explícita](https://www.lojaorielec.com.br/semicondutores/circuito-integrado/ttl/circuito-integrado-ttl-sn74hct00dr-ti) | [1,02; saldo a reconfirmar](https://www.digikey.com.br/en/products/detail/texas-instruments/SN74HCT00N/277249) |
| SN74HCT08N | 3 | [Achei TI R$2,00, só 1; MM74HCT08N onsemi R$4,00, 8; Mult National R$2,70 Pix, saldo a confirmar](https://www.acheicomponentes.com.br/ci-sn74hct08n-dip-14) | [Catálogo, preço/saldo não confirmado](https://www.digikey.com.br/en/products/detail/texas-instruments/SN74HCT08N/277252) |
| SN74HCT14N | 3 | [Mult Renesas R$4,73 Pix, fabricante diferente; confirmar saldo](https://www.multcomercial.com.br/circuito-integrado-sn74hct14n-dip-14-cod-loja-1421-renesas.html) | [0,93; 7548](https://www.digikey.com.br/en/products/detail/texas-instruments/SN74HCT14N/376852) |
| SN74HCT244N | 2 | [Eletrodex 74HCT244 PTH R$6,92; 22, fabricante/MPN a confirmar](https://www.eletrodex.net/semicondutores/ci-s-logica/74hct/74hct244-pth-octal-buffer) | [1,52; 1463 Mouser](https://br.mouser.com/en/ProductDetail/Texas-Instruments/SN74HCT244N?qs=8Pd2FuFSoMGUw59xcGzjaw%3D%3D) |
| SN74HCT74N | 16 | [Achei MM74HCT74N onsemi R$1,00; 389; Mult SN74HCT74N NXP R$3,24 Pix, 334 em consulta anterior (confirmar quantidade). Alternativas, não TI exato](https://www.acheicomponentes.com.br/circuitos-integrados/circuito-integrado-mm74hct74n-dip-14-pth-74hct74) | [0,92 (faixa 10: 0,661); 2573 Marketplace](https://www.digikey.com.br/en/products/detail/texas-instruments/SN74HCT74N/277271) |
| AS7C256C-15PCN | 2 | Não confirmada nacional | [15,40; 205 Mouser](https://br.mouser.com/en/c/semiconductors/integrated-circuits-ics/memory-ics/sram/?supply+voltage+-+max=5.5+V&supply+voltage+-+min=2.7+V) |
| SST39SF020A-55-4I-NHE | 6 | Não confirmada nacional; kit SST39SF040-70-4C-NH 5 x R$56 (Display Max), NÃO trocar automaticamente | [2,64; 181 Mouser, consulta direta](https://br.mouser.com/en/c/semiconductors/memory-ics/nor-flash/?data+bus+width=8+bit&interface+type=Parallel&maximum+operating+temperature=%2B+85+C&memory+size=2+Mbit&supply+voltage+-+min=4.5+V) |
| MCP100-475DI/TO | 2 | Não confirmada nacional | [0,42; 1735](https://www.digikey.com.br/pt/products/detail/microchip-technology/MCP100-475DI-TO/275213) |
| MCP1825S-3302E/AB | 2 | Não confirmada nacional; /DB não tem mesmo encapsulamento | [1,12; 780](https://www.digikey.com.br/pt/products/detail/microchip-technology/MCP1825S-3302E-AB/1636102) |
| SN74ABTH245N | 2 | Sem estoque nacional confirmado; ver análise U51 acima | US$2,11; 780 anunciadas, Marketplace |

Exatos TI com estoque anunciado suficiente em Achei: 4 HC00, 4 HC08, 2 HC244 = 10 unidades, R$44,80 antes de frete. [RS HC08](https://www.rscomponentes.com/circuito-integrado-sn74hc08n-dip-14p) R$0,76 Pix, saldo e marca a confirmar. [Achei MM74HCT08N](https://www.acheicomponentes.com.br/circuitos-integrados/circuito-integrado-mm74hct08n-dip-14-pth-74hct08) e [Mult HCT74 NXP](https://www.multcomercial.com.br/circuito-integrado-sn74hct74n-dip-14-cod-loja-1488-nxp.html) alternativas. Não usar preço total como custo de compra de 91 CIs. 

[Display Max Flash](https://www.displaymax.com.br/sst39sf040-70-4c-nh-ci-plcc-kit-c-05-pcs.html), kit cinco PLCC70 R$56; não confundir com SST39SF020A-55-4I-NHE. tools/rev10_hc_flash55.py confirma variante antiga SST39SF020A-70-4C-PHE DIP e nova SST39SF020A-55-4I-NHE PLCC, não aprovação do 040-70 nacional na candidata 64. [Baú 62256](https://www.baudaeletronica.com.br/produto/circuito-integrado-62256.html) R$91,80 Pix e [A625308AM](https://www.baudaeletronica.com.br/produto/circuito-integrado-a625308am-equivalente-62256.html) R$6,21 Pix não têm 15ns do MPN aprovado demonstrado. Não selecionar.

## Demais componentes / materiais de bancada

| Item | Instalada | Sugestão de compra | Oferta/condição |
|---|---:|---:|---|
| X56 HO-13C 20MHz 5V | 1 | 2 se qualificado | [HIB](https://www.hib.com.br/pt/produtos/2-osciladores-h%EF%BF%BDbridos), fabricante nacional, solicitar SKU, níveis, duty, carga e preço. [Ecotron Crystek DIP14 20MHz](https://www.ecotroncomponentes.com.br/componentes-eletronicos/cristais/cristal-20mhz-dip14-20-000mhz-20x13x5mm-dip-14-20-000mhz-crystek), sem SKU/tensão comprovados. [Abracon ACH-20.000MHZ-EK](https://www.digikey.com.br/pt/products/detail/abracon-llc/ACH-20-000MHZ-EK/675368) candidato de catálogo, qualificar. Cristal passivo de dois terminais não serve como substituição. |
| TN0702N3-G | 8 | 10 | [DigiKey](https://www.digikey.com.br/en/products/detail/microchip-technology/TN0702N3-G/4902376) US$1,52/un, saldo a confirmar, nacional não confirmado; não substituir por 2N7000 sem pinagem/drive/tempo. |
| 2N3904 | 1 | 3 | [Proesi](https://www.proesi.com.br/2n3904-transistor-plastico) R$0,24, 542 anunciados, TO92, confirmar pinagem. |
| 100nF | 68 | 78–100 | [Uninter](https://www.lojauninter.com/produto/capacitor-cer-100nf-50v-10-radial-x7r-104/) 80 anunciados R$0,29, passo a confirmar; [Supercomp](https://www.supercomp.com.br/capacitores/100-pecas-capacitor-ceramico-multicamadas-100nf-100k-50v-10-x7r-passo-5-08mm-104) kit 100 R$42,75 à vista, X7R 50V ±10% passo 5,08 (protoboard; footprint 2,5mm exige verificação). Candidato Murata RDER71H104K0S1H03A. |
| 4,7uF | 8 | 10 | [Achei](https://www.acheicomponentes.com.br/capacitores/capacitor-ceramico-multicamadas-4-7uf-50v-20-passo-5mm-475) R$1,00, 3603 anunciados, ±20% versus candidato Murata RCER71H475K3K1H03B X7R ±10%; verificar dielétrico/capacitância efetiva/estabilidade, especialmente C61. |
| 22uF | 1 | 2 | [Murata RDEC71E226K3K1H03B](https://br.mouser.com/en/ProductDetail/Murata-Electronics/RDEC71E226K3K1H03B?qs=hNud%2FORuBR14FqM27%252BNYHw%3D%3D) X7S 25V ±10%, 5mm; saldo/preço nacional não confirmados. Não equivaler eletrolítico automaticamente. |
| Resistores axiais 1/4W 1% | 39 | 61 (2 extras por valor) | [Soldafria](https://www.soldafria.com.br/resistor/resistor-de-precisao-1?page=2) catálogo, [Casa do Resistor 1k5](https://www.casadoresistor.com.br/resistor-filme-metalico-metal-film-mf25-1-4w-1-1k5) R$0,15; conferir cada valor, sobretudo 750R DAC, não arredondar. |
| Conector VGA fêmea DE15 | 1 | 1 | [Achei](https://www.acheicomponentes.com.br/conector/conector-db15-femea-solda-placa-90o-graus-vga-db-15) 90° candidato, conferir pinos/encaixe e estoque; [Eletroinfocia](https://www.eletroinfocia.com.br/conector-db15-vga-femea-c-pinos-solda-fio) R$2,03 Pix solda em fio para bancada, não footprint idêntico. |
| IDC 2x10 | 1 placa + 1 painel | 2 machos, 2 fêmeas/cabo 20 vias | Würth 61202021621 ou compatível confirmado; preço e saldo a confirmar. |
| Headers 2,54mm | 8 | 39 pinos no total (2x3+3x5+3x6); barra 40 ou mais para sobra | [Proesi](https://www.proesi.com.br/barra-de-pinos-macho-2x40x20-passo-2-54mm-180) 2x40 R$6,26; adquirir 1x40 para cortes em vez de supor separação de barra dupla; oferta exata a confirmar. |
| 6 TP | 6 pads | zero CI | Não comprar como peça separada. |
| Soquetes/adaptadores Flash | 4 | 4 instalados + 1 reutilizável de programação (preferir mais 1 reserva se orçamento) | [Metaltex](https://metaltex.com.br/products/plcc-soquetes-soquete-plcc) catálogo PTH; [ML adaptador de gravação](https://www.mercadolivre.com.br/adaptador-plcc32-dip32-para-programadoras-eeprom-bios-ecu/p/MLB2093620358) R$40,50 anunciado; não necessariamente apropriado para placa/protoboard. Confirmar pinagem e orientação; não comprar soquete SMD por engano. |
| Teclado matriz 8x8 | 64 switches, 64 diodos e IDC | 66 switches, 70 diodos (proposta) | REV10_BOM_PTH.md painel axial BAT85S e Cherry MX2A-L1NW; [Achei BAT85 Philips](https://www.acheicomponentes.com.br/diodo/diodo-schottky-bat85-do-34-30v-200ma-philips) R$0,50, 841, NÃO exato BAT85S; conferir Vf, fuga e pinagem. Switches compatíveis MX e keycaps de tamanhos especiais/estabilizadores a cotar. |
| Outros | — | — | Soquetes DIP opcionais (58 posições), protoboards dimensionadas por bloco; jumpers, fios, fonte, chicote, conversor VGA para HDMI, programador compatível e ferramentas. Não contabilizados nos 206 refs da placa. |

Valores dos resistores na candidata 64: 100k 8, 10k 1, 1k5 3, 1k 1, 2k2 1, 22R 1, 330R 10, 47k 2, 6k8 8, 680R 1, 750R 3. Reservas propostas, não compromissos de compra.

**Próxima ação:** cotar em lote exato os MPNs sem confirmação em Achei/Proesi/Mult, confirmar variante Flash70 nacional apenas se os testes e tempos permitirem, confirmar clock e MOSFET, fechar valor CIF/tributos/frete e as peças de teclado/bancada. Ofertas de preço não constituem liberação física. Nenhuma compra, alteração elétrica ou CI nova.
