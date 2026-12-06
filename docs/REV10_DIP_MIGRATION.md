# Migração DIP — candidato ISA-1 67 CIs

2026-12-06. Diretriz vigente confirmada pelo usuário em 2026-12-06: construir e testar primeiro em protoboard, depois migrar à PCB principal única reutilizando os mesmos componentes físicos; priorizar DIP/PTH em ambas. Substitui a orientação anterior de PCB final SOIC/SMD. Investigar equivalentes DIP por MPN, pinagem, alimentação, PVT, setup/hold, atrasos, fanout e disponibilidade; SMD apenas se não existir solução DIP qualificada, usando adaptador reutilizável mediante avaliação e decisão explícita. Não sacrificar funcionalidades, segurança, clock nominal, nem aumentar a contagem; reduzir clock apenas para bring-up, não como aprovação do VGA. Não comprar nem fabricar antes de aprovação. Preservar candidato67 anterior como referência; consultar docs/REV10_DIP_MIGRATION.md.

## Inventário de partida
Fonte: log inventory 146232320121, run #192, SHA 2057e71f33106eb01772ee58f72b0fd2eb637c5a. 26 MPNs, 67 encapsulamentos U: 61 SMD, 5 DIP, 1 TO-92. #193 propõe trocar U59 por SOT-23 (62 SMD), mas não é direção de construção aprovada. X/Q/C/R/J/T são separados; auditar também os demais componentes antes da lista de compras. Não afirmar disponibilidade nem equivalência sem datasheet e fornecedor.

| MPN de referência | Qtde | Encapsulamento | Grupo |
|---|---:|---|---|
| AP2112K-3.3TRG1 | 1 | SMD | regulador |
| CD74ACT138M96 | 2 | SMD | lógica |
| CD74ACT151M96 | 1 | SMD | lógica |
| CD74ACT161M96 | 9 | SMD | lógica |
| CD74ACT273M96 | 4 | SMD | lógica |
| CDC328AD | 1 | SMD | clock |
| CY7C199CN-15PXC | 1 | DIP-28 | já DIP |
| LP5907MFX-3.3/NOPB | 1 | SMD | regulador |
| MC74ACT153DR2G | 4 | SMD | lógica |
| MC74ACT157DR2G | 2 | SMD | lógica |
| MCP100-475DI/TO | 1 | TO-92 | referência #192; #193 SOT-23 não promovido |
| SN74ACT00D | 1 | SMD | lógica |
| SN74ACT00DR | 1 | SMD | lógica |
| SN74ACT08D | 3 | SMD | lógica |
| SN74ACT08DR | 2 | SMD | lógica |
| SN74ACT11D | 1 | SMD | lógica |
| SN74ACT244DWR | 1 | SMD | lógica |
| SN74ACT574DWR | 6 | SMD | lógica |
| SN74ACT74D | 13 | SMD | lógica |
| SN74ACT74DR | 1 | SMD | lógica |
| SN74HCT14DR | 2 | SMD | lógica |
| SN74LVTH244ADW | 1 | SMD | lógica |
| SST39SF010A-70-4C-PHE | 4 | DIP-32 | já DIP |
| SST39SF020A-55-4I-NHE | 1 | PLCC-32 SMD | Flash VGA |
| TMUX1134PWR | 2 | SMD | mux analógico |
| TPD7S019-15DBQR | 1 | SMD | proteção VGA |

## Critérios e ordem
1. Priorizar 14 flip-flops ACT74 e 9 contadores ACT161 (23 unidades); depois demais lógicas (54 unidades totais). Confirmar MPN DIP, datasheet/pinout, alimentação, cargas, mínimos/máximos de timing e PVT; nenhuma troca automática de família.
2. Reavaliar U59 TO-92 de pinagem corrigida (#190), conector da protoboard e footprint PTH apropriado para PCB com DFM; preservar testes SOT-23/TO-92 e margens. Flash VGA, reguladores, distribuidor de clock, mux analógicos e proteção VGA exigem alternativas ou exceção reutilizável aprovada.
3. Gerar candidato DIP separado com BOM por MPN, ERC, delta de XML, testes de funcionalidade/timing e orçamento de clock/parasitismo. Protoboard modular com desacoplamento local e clock inicialmente reduzido apenas para bring-up; validar frequência nominal e VGA no ambiente adequado. Sem garantir 31.25MHz em protoboard.
4. PCB final com soquetes DIP se adequados e reutilização física de componentes, sem presumir equivalência de parasitas. Rever dimensões, roteamento e DRC; nenhum pedido de compra/fabricação autorizado.

Estado: inventário conferido, nenhuma substituição DIP nova qualificada. Nenhuma aprovação elétrica ou de fabricação.

## 2026-12-06 — Lista de alternativas e primeiro candidato de montagem
Pesquisa em páginas de produto TI: SN74ACT74N (https://www.ti.com/product/SN74ACT74/part-details/SN74ACT74N), CD74ACT161E (https://www.ti.com/product/CD74ACT161/part-details/CD74ACT161E), CD74ACT273E (https://www.ti.com/product/CD74ACT273/part-details/CD74ACT273E), SN74ACT244N (https://www.ti.com/product/SN74ACT244/part-details/SN74ACT244N), SN74ACT574N (https://www.ti.com/product/SN74ACT574), SN74ACT11N (https://www.ti.com/product/SN74ACT11), SN74ACT00N (https://www.ti.com/product/SN74ACT00/part-details/SN74ACT00N), SN74ACT08N (https://www.ti.com/product/SN74ACT08/part-details/SN74ACT08N), SN74HCT14N (https://www.ti.com/product/SN74HCT14/part-details/SN74HCT14N), CD74ACT138E listado DigiKey Brasil https://www.digikey.com.br/pt/products/detail/texas-instruments/CD74ACT138E/555832. Existência de encapsulamento não significa estoque; TI mostra ACT74N/ACT161E/ACT273E sem estoque direto. Sem compras.

| Alternativa para ensaio | Quantidade | Situação |
|---|---:|---|
| SN74ACT74N | 14 | candidato PDIP14 |
| CD74ACT161E | 9 | candidato PDIP16 |
| CD74ACT273E | 4 | candidato PDIP20 |
| CD74ACT138E | 2 | candidato PDIP16 |
| SN74ACT00N | 2 | candidato PDIP14 |
| SN74ACT08N | 5 | candidato PDIP14 |
| SN74ACT11N | 1 | candidato PDIP14 |
| SN74ACT244N | 1 | candidato PDIP20 |
| SN74ACT574N | 6 | candidato PDIP20 |
| SN74HCT14N | 2 | candidato PDIP14 |
| SST39SF010A-70-4C-PHE | 4 | DIP original; disponibilidade aberta |
| CY7C199CN-15PXC | 1 | DIP original; disponibilidade aberta |
| CD74ACT151E | 1 | histórico, sourcing/pinout aberto; manter SMD |
| CD74ACT153E | 4 | TI, alternativa onsemi; timing aberto |
| CD74ACT157E | 2 | TI, alternativa onsemi; timing aberto |
| MCP100-475DI/TO | 1 | TO-92 pinagem corrigida, DFM aberto; manter SOT-23 de referência |
| SST39SF020A-70-4C-PHE | 1 | 70ns DIP obsoleto, contra 55ns PLCC industrial; não substituir |
| CDC328AD | 1 | sem DIP qualificado |
| SN74LVTH244ADW | 1 | sem DIP qualificado |
| AP2112K-3.3TRG1 | 1 | sem PTH qualificado |
| LP5907MFX-3.3/NOPB | 1 | sem PTH qualificado |
| TMUX1134PWR | 2 | sem DIP qualificado |
| TPD7S019-15DBQR | 1 | sem DIP qualificado |

46 substituições de mesmo fabricante/função, 51/67 DIP previstos, 16 SMD mantidos. CD74ACT153E/157E páginas TI https://www.ti.com/product/CD74ACT153 e https://www.ti.com/product/CD74ACT157; comparar timing com onsemi antes de promover. Flash DIP 70ns obsoleta conforme https://www.digikey.com/en/products/detail/microchip-technology/SST39SF020A-70-4C-PHE/2297831, 55ns não localizada DIP; manter. CDC328A SOIC/SSOP https://www.ti.com/product/CDC328A; TPD7S019 https://www.ti.com/product/TPD7S019; TMUX1134 https://www.ti.com/product/TMUX1134. Não assumir ausência absoluta de equivalentes. Gerador de ensaio altera propriedades de instâncias no KiCad já gerado, conserva lib_id/pinos originais de referência; auditor exige delta de valor/footprint exato e net/pinfunction/pintype idênticos. ERC/netlist/BOM e 3 negativos em CI, artefatos separados. Não é qualificação do novo MPN, nem comprova pinagem de datasheet individual, timing, disponibilidade ou parasitas. Nenhuma troca de família. Passivos e oscilador ainda a revisar. Não usar como lista de compra.

## 2026-12-06 — LUT VGA, NAND e risco de fornecimento
Consulta de mercado: MX29F040PI-55/PC-55, PDIP32, 512 KiB, 55ns, PM0538 Rev2.3 (2004), p2 pinout PDIP visualmente conferido e p34/35 tabela textual https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8602/MX29F040-Datasheet.PDF. A18 p1 deve ir a GND, demais pinos coincidem com U212; não promover sem confirmação de estoque autêntico, DC/PVT, leitura e programação. MX29F040C posterior removeu 55ns; não confundir sufixos. AM29F040B-55 não listado PDIP nas combinações válidas; AT27C020-55PU OTP obsoleto. SST39SF020A-55-4I-NHE ativo, 172 em estoque na página EUA DigiKey consultada, US$2.47 unitário sem tributos/frete https://www.digikey.com/en/products/detail/microchip-technology/SST39SF020A-55-4I-NHE/2480486. Adaptador PLCC32-DIP32 listado R$35 https://ipsylontecnologia.lojavirtualnuvem.com.br/adaptadores/; candidato de exceção reutilizável, mapear continuidade de todos os pinos e verificar carga/altura/contato, não aprovado.
Teste local Python exaustivo das expressões da ROM de tools/rev10_raster10_candidate.py (262144 endereços). Suporte booleano independente por bit D0..D7: 7,4,15,4,8,8,9,13. D2=not(H>=198 and V>=524) depende de 15 entradas; circuito combinacional de fan-in 2 necessita pelo menos 14 portas em seu cone, logo três 74ACT00 (12 NAND) não bastam para substituição direta sem sinais externos auxiliares. Mínimo inferior 4 encapsulamentos só para esse cone, não estimativa de circuito completo. Rede construtiva não otimizada de NAND2 compartilhadas (comparadores recursivos, inversores deduplicados, poda de nós mortos) passou todos os endereços: 110 portas/28 encapsulamentos, profundidade máxima14; não selecionar nem interpretar como ótimo. Alternativas de lógica de múltiplas entradas ou reuso de sinais existentes continuam exploratórias. Critério: custo total montado, disponibilidade, PVT e no máximo 55ns de acesso da memória; não trocar por 70ns.
Fornecimento: não há confirmação dos 67 CIs com estoque físico nacional. DigiKey Brasil CD74ACT273E 802, SN74ACT74N 429, CD74ACT138E 1300, SN74ACT574N 63 na consulta, Mouser internacional CD74ACT161E 392; confirmar entrega/estoque no checkout, não são estoques brasileiros. Referências https://www.digikey.com.br/pt/products/detail/texas-instruments/CD74ACT273E/375617 ; https://www.digikey.com.br/pt/products/detail/texas-instruments/SN74ACT74N/375740 ; https://www.digikey.com.br/pt/products/detail/texas-instruments/CD74ACT138E/555832 ; https://www.digikey.com.br/en/products/detail/rochester-electronics-llc/SN74ACT574N/13511207 ; https://www.mouser.com/en/c/semiconductors/counter-ics/?counter+type=Binary&operating+supply+voltage=4.5+V+to+5.5+V&package+%2F+case=PDIP-16 . SST39SF010A-70-4C-PHE (4 unidades) e CY7C199CN-15PXC (1) obsoletos: https://www.digikey.jp/en/products/detail/microchip-technology/SST39SF010A-70-4C-PHE/2297826 ; https://www.digikey.com/en/products/detail/infineon-technologies/CY7C199CN-15PXC/1206029 . Loja nacional lista CY7C199-20PC, não equivalente a 15ns sem qualificação: https://www.goldnewseletronica.com.br/componentes-eletronicos/circuito-integrado/circuito-integrado-dip-28-pinos-cy7c199-20pc-cypress-semiconductor-cy7c19920pc . ACT00 em anúncios nacionais/marketplace exige conferir família e autenticidade. Outros MPNs não auditados integralmente. Próximo gate: matriz de fornecimento completa, priorizando alternativas ativas e quantidade necessária, estoque nacional vs importação, custo entregue e autenticidade. Nenhuma alteração de circuito, compra ou nova CI nesta consulta. Fabricação BLOCKED.

## 2026-12-06 — Alternativas VGA e fornecimento nacional
#195 em execução na consulta (run 47705889657, SHA d8a706f4a98b25d24c32b8c8acdb0927ecc3d744). Pesquisa de circuitos externos: https://hackaday.io/project/175434-worlds-simplest-ttl-vga-circuit (George Foot; ROM de imagem/sync, 590 com registro e clear, não equivalente direto); https://github.com/mengstr/TTL640x480 (3 contadores e 6 CIs lógicos, além de diodos/resistor; não inclui controlador completo, contagem e timing diferentes); https://kholland4.github.io/pages/vga.html (decodificação de fronteiras e FF para retenção de intervalos). Sem incorporação de código/circuito externo ou promoção de MPN.
Lojas brasileiras consultadas 2026-12-06, valores anunciados sem frete, estoque/quantidade/marca ainda a confirmar: 74HC161 DIP R$1,52 https://www.proesi.com.br/74hc161-circuito-integrado-dip-16 ; 74HC393 R$1,32 https://www.gsveletronica.com.br/circuito-integrado-74hc393 ; 74HC4040 PTH R$1,26 https://www.eletrodex.net/semicondutores/ci-s-logica/74hc ; 74HC30 R$1,00 https://www.autocorerobotica.com.br/74hc30-ci-porta-logica-nand ; 74HC85 DIP R$5,22 https://www.proesi.com.br/mm74hc85-circuito-integrado-dip-16 ; 74HC163 R$2,20 https://www.smartkits.com.br/componentes/circuitos-integrados ; 74HC00 DIP R$1,90 https://www.a2robotics.com.br/circuito-integrado-74hc00-7400 ; 74HC10 R$5,00 https://www.smartprojectsbrasil.com.br/circuito-integrado-74hc10-porta-nand ; SN74HC688N DIP20 R$8,46 no boleto (produto relacionado StarTeck). Não substituir ACT por HC automaticamente. HC393/4040 ripple, não substituem diretamente contadores síncronos; estudar janela de captura e reset antes de redução. SN74HC590AN PDIP16 ativo TI https://www.ti.com/product/SN74HC590A/part-details/SN74HC590AN e listado DigiKey Brasil https://www.digikey.com.br/pt/products/detail/texas-instruments/SN74HC590AN/277245 ; não localizado estoque nacional DIP. Ausência de estoque não demonstrada.
AT27C512R-45PU Microchip 64KiB x8, PDIP28, 45ns, 4,5..5,5V, OTP. StarTeck Guarulhos-SP anuncia em estoque R$42,75 boleto/R$45 cartão https://www.starteck.com.br/circuito-integrado-at27c512r-45u ; página DigiKey lista ativo https://www.digikey.com.br/pt/products/detail/microchip-technology/AT27C512R-45PU/1118862 . Reconfirmar estoque e autenticidade. Não há confirmação de estoque nacional de toda BOM.
### Compressão exata do endereço da LUT (ensaio local Python)
Na ROM de tools/rev10_raster10_candidate.py, os quatro bits V0..V3 só influenciam as funções via três predicados: carry baixo C=(V&15)==15, limiar T=(V&12)==12, sync S=(V&14)==10. C implica T; S implica não-T. Codificar T=V2&V3 e B=V3&V1&(~V2|V0). Recuperar C=T&B, S=(~T)&B. Endereço novo: H[7:0], V[9:4], T, B (16 bits). Implementação de quatro portas: T_N=NAND(V2,V3); N0=NAND(V0,V0); O=NAND(V2,N0); B_N=NAND3(V3,V1,O). Usar polaridades invertidas nos dois bits de endereço e remapear a imagem, sem inversores adicionais. Três NAND2 e uma NAND3, maior caminho três níveis. CD74ACT10E PDIP14 listado https://www.digikey.com.br/pt/products/detail/texas-instruments/CD74ACT10E/1691938 ; ACT00/ACT10 sourcing nacional não confirmado. Quantidade hipotética 67..69 total dependendo de reuso real, não BOM/netlist. Teste exaustivo Python comparou 262144 palavras aos predicados originais, 65536 endereços ocupados, zero colisões de dados, zero divergências; 4 classes em V: (0,0)640, (0,1)128, (1,0)192, (1,1)64. Não depende de restringir estados ao raster normal. Reprodutibilidade:
```python
lut={}
for v in range(1024):
    a,b,c,d=(v>>i&1 for i in range(4))
    t=c&d
    benc=d&b&((1-c)|a)
    for h in range(256):
        w=(int(h>=198) | (int(h%16==15)<<1) |
           (int(not(h>=198 and v>=524))<<2) |
           (int(v%16==15)<<3) | (int(v%256==255)<<4) |
           (int(163<=h<187)<<5) | (int(490<=v<492)<<6) |
           (int(h<159 and v<480)<<7))
        k=h|((v>>4)<<8)|(t<<14)|(benc<<15)
        assert k not in lut or lut[k]==w
        lut[k]=w
assert len(lut)==65536
```
Orçamento de referência 96ns de PH4 a PH2, tCQ15ns, setup2ns, reserva1ns, skew10ns, rota2ns (tools/rev10_raster67_electrical_screen.py): margem 11ns com Flash55ns; com EPROM45ns e sem encoder, 21ns; os três níveis do encoder e carga adicional precisam caber nesse saldo. Não basta 45ns da EPROM isolada; avaliar worst-case PVT, rotas, pinagem/power-up/OE e reprogramação de OTP; não promover sem teste real, não reduzir clock nominal para aprovar. Preservar 55ns original, opção PLCC com adaptador reutilizável, e MX29F040 DIP55ns se estoque confirmado. Nenhuma alteração no hardware, nova CI ou compra; apenas pesquisa e teste funcional local. Fabricação BLOCKED.

## 2026-12-06 — Auditoria dos 16 SMD restantes e alternativas OTP em paralelo
Referência #195 aprovada SHA d8a706f4a98b25d24c32b8c8acdb0927ecc3d744 run 47705889657, inventory 146260291312. 51 DIP é conectividade/embalagem, não qualificação elétrica. 16 SMD remanescentes pesquisados por função:
| Atual | Qtd | Alternativa | Fonte e bloqueio |
|---|---:|---|---|
| MC74ACT153DR2G |4|CD74ACT153E PDIP16|https://www.digikey.com.br/en/products/detail/texas-instruments/CD74ACT153E/375670 (528 internacionais anunciados). NÃO trocar automaticamente: tools/rev10_six_mux_candidate.py registra combinação TI anterior margem -2.1ns vs onsemi +6.0ns; requalificar cada arco.|
| MC74ACT157DR2G |2|CD74ACT157E PDIP16|https://www.digikey.com/en/products/detail/texas-instruments/CD74ACT157E/375664 (358 anunciados internacionais); mesmo bloqueio de timing do conjunto.|
| CD74ACT151M96 |1|CD74AC151E PDIP16|https://www.ti.com/product/CD74AC151/part-details/CD74AC151E e https://www.digikey.com/en/products/detail/texas-instruments/CD74AC151E/1691760 (166 marketplace internacionais); AC CMOS exige conferir VOH de fontes, sobretudo Flash com VOH 2.4V, não substituição direta ACT. HC151 em estoque nacional https://www.proesi.com.br/74hc151-circuito-integrado-dip-16 mas lento/CMOS.|
| MCP100T-475I/TT |1|MCP100-475DI/TO|https://www.digikey.com.br/pt/products/detail/microchip-technology/MCP100-475DI-TO/275213 (594 internacionais e US$0.42 anunciados). D bondout p1 reset/p2 VDD/p3 VSS; lead forming/footprint DFM pendentes.|
| SN74LVTH244ADW |1|SN74LVC244AN PDIP20|https://www.ti.com/product/SN74LVC244A/part-details/SN74LVC244AN e https://www.digikey.com.br/en/products/detail/texas-instruments/SN74LVC244AN/377479 (marketplace 362). Conferir bus-hold, Ioff, tri-state em startup, carga, níveis e atraso; LVTH atual possui bus-hold e power-up 3-state.|
| CDC328AD |1|SN74ACT244N|https://www.ti.com/product/CDC328A e https://www.ti.com/product/SN74ACT244/part-details/SN74ACT244N; clock fanout exige comparação de skew e polaridade, carga e atrasos min/max; não equivalente direto.|
| AP2112K-3.3TRG1 |1|LM1117T-3.3 TO220|https://www.pontodaeletronica.com/componentes-eletronicos/circuitos-integrados/circuito-integrado-lm1117t-3-3v-to-220 ; anúncio nacional, verificar dropout em 4.75V, ESR, carga, térmica, estabilidade, enable, startup e backfeed.|
| LP5907MFX-3.3/NOPB |1|LM1117T-3.3 TO220|mesma fonte, mas alimentação analógica DAC: ruído e transientes, tolerância e saída protegida; não consolidar rails automaticamente.|
| TMUX1134PWR |2|HC4053 DIP16 ou HC4066 DIP14|https://www.multcomercial.com.br/circuito-integrado-m74hc4053b1-dip16-cod-loja-1731-st.html e https://www.saravati.com.br/circuito-integrado-74hc4066-bilateral-switches-dip-14.html nacionais; 4053 3 SPDT vs 4 independentes atuais; 4066 SPST não comuta para zero. Ron típico TMUX 2 ohm https://www.ti.com/product/TMUX1134, HC4053 significativamente maior, altera DAC; não aprovar sem todos 256 níveis, monotonicidade, settling, blanking e corrente. Pode exigir mais CIs; considerar DAC resistivo direto com buffers e proteção, sem prometer equivalência.|
| TPD7S019-15DBQR |1|proteção discreta|https://www.ti.com/product/TPD7S019 integra ESD, adaptação de nível e impedância; não foi encontrada alternativa DIP 1:1, diodos TVS PTH comuns não são automaticamente baixo C. Preservar proteção, avaliar capacitância/IEC, clamp, backfeed, DDC, sync.|
| SST39SF020A-55-4I-NHE |1|AT27C512R-45PU PDIP28|https://www.starteck.com.br/circuito-integrado-at27c512r-45u anuncia R$42.75 boleto, R$45 cartão e estoque (reconfirmar com loja); Mouser Brasil anuncia 2762 internacionais. MX29F040PI-55 e AT27C020-55PU sem estoque nacional confiável; AT27C010-45PU obsoleto; 70ns não atende referência.|
Nenhum estoque nacional confirmado para todos os 16; anúncio, marketplace e estoque internacional não equivalem a estoque físico brasileiro. Sem compra. Não promover nenhuma troca.
### Alternativas de VGA
Microchip DS20006752A pp3,6-9 https://www.mouser.com/datasheet/3/282/1/AT27C512R-512-Kbit-OTP-ROM-Data-Sheet-DS20006752.pdf: PDIP28 p28 VCC/p14 GND, p20 CE/p22 OE-VPP, tACC45ns a CL30pF e transições entrada <5ns, medição 1.5V, VOH2.4V @ -400uA, VOL0.4V @2.1mA. OTP, programador externo; observar VCC antes/simultâneo a OE/VPP. Não assumir 45ns fora das condições.
A) Compressor paralelo: CD74AC151E Y5, A11=V1 B10=V2 C9=V3, G7=GND, D5 p14=+5V, D7 p12=V0, demais entradas GND; saída B drives A15, NAND(V2,V3) drives A14; H0..7 A0..7, V4..9 A8..13. Tabela 65536 bytes. 68..69 CIs hipotéticos (mux + NAND, sem prova de spare); CD74AC151 SCHS333B p6 16.5ns max select->Y 5V +/-0.5V, -40..85C, 50pF, https://www.ti.com/lit/ds/symlink/cd74ac151.pdf. AC exige nível CMOS, avaliar ACT161 e carga. ACT00 SCAS523F p6 max9.5ns (não 8ns da manchete). Soma condicional 61.5ns -> +4.5ns margem referência, -6.5ns com skew21ns/rota2ns. Não conserva margem original.
B) Duas AT27C512R-45PU em paralelo, uma H (256 palavras) e outra V (1024), endereços não usados aterrados, imagens 65536 bytes espelhadas. Saídas H0=end, H1=carry, H2=hsync, H3=visible; V0=end,V1=carry4,V2=carry8,V3=vsync,V4=visible. D0,D1,D3,D4,D5,D6 diretas; D2=NAND(H0,V0), D7=AND(H3,V4). ACT00 9.5ns e ACT08 10ns (SCAS535E p5 https://www.ti.com/lit/ds/symlink/sn74act08.pdf), soma 55ns nominal condicional; +11ns margem (skew10/rota2), -3ns (skew21/rota5). 68..70 CIs estimados, sem prova de reuso; R$85.50 só EPROMs preço anunciado, mais lógica/frete. Mantém registro U213 e recursos; não qualificado por diferenças de limiar/fixture, slew, carga, rotas e hold/startup; não aceitar margem como física.
Novo teste tools/rev10_vga_otp_screen.py gera três imagens binárias, verifica cada alternativa contra a ROM real e negativos de seletor e corrupção, varredura de timing condicional e marcador de consolidação. Comparação independente JS realizada nesta rodada: 262144 palavras cada, 65536 endereços compactos, zero colisões/diferenças. Execução Python integrada pendente. Hardware ativo e referência195 preservados. Sem compra ou fabricação.
