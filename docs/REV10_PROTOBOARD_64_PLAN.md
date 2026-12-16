# ISA-1 — plano de protoboards para raster64-discrete-nand (#377)

2026-12-16. **Planejamento por netlist, não liberação elétrica, mecânica, de compra, fabricação ou energização.** Substitui o dimensionamento de [REV10_PROTOBOARD_PLAN.md](REV10_PROTOBOARD_PLAN.md) somente para a candidata selecionada. O plano #338 continua histórico. A configuração de circuito permanece intacta.

## Base e teste local

SHA técnico `7ace1b3c8f9f985b3305400b3c20eaaabff888cd`, [#377](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49685639898), 18/18 jobs, 1058 evidências, zero ausentes. Artefato inventory 16948667488 efetivamente baixado nesta rodada: ZIP SHA256 `0fe84628f9ac510b68121f6003b771758dd2a3568691615dde4fc53978f4e6fc`; XML `raster64-discrete-nand-netlist.xml` SHA256 `198f53bc1d46a9a7c58263b2a8da7a02bb9d49f66d5a959096756885a9b77f1d`, BOM KiCad SHA256 `248da8f951cac43d75a92be1acdae84dd2c7906b56e90f19ee819982a964bb62`. Comparação independente Python do CSV selecionado com XML: 206/206 refs, valores e footprints iguais, 21 modelos U, 64 instalados, 27 reservas, 91 para cotação. Painel axial do mesmo artefato: XML SHA256 `5746454c3ff38e357c944d4f511a807258912e35572408322c69a7d77cef8b4a`, BOM `9e38726badff77630c878d3903b5929e8ca9a82c7f0c7a0f0a32648acd28ade2`, 129 refs (64 SW, 64 D, 1 J).

## 1. Distribuição dos 64 CIs

Proposta: **16 protoboards de 830 pontos, mais dois suportes compactos PTH (MCLK/MVGA)** e duas protoboards de reserva opcionais para a compra depois de validar encaixe. Se fizer MCLK/MVGA nas próprias protoboards em vez de suportes compactos, reservar até duas placas adicionais provisórias: 18 ativas + 2 reservas; confirmar que não piora clock/retorno VGA. A contagem não é garantia de ocupação. Não comprar um lote a partir da antiga estimativa informal de 10–12.

Modelo de referência: 63 posições longitudinais; DIP = metade da contagem de pinos + 2 posições de respiro; PLCC32 adaptado = 20 posições hipotéticas (medir adaptador real); oscilador DIP14 = 9 posições proxy. A coluna slots não inclui TO, passivos, conectores, espaço lateral ou roteamento. Os grupos são recuperados do #338, com componentes/referências e envelopes recalculados exclusivamente do XML #377.

| Bloco | Função | U | Refs totais | Slots de 63 | Redes externas incidentes (sinal) |
|---|---|---:|---:|---:|---:|
| PB01 | Fonte/POR/ATX | 5 | 21 | 27 | 15 |
| PB02 | Fases e distribuição | 5 | 12 | 49 | 29 |
| PB03 | Captura/decode | 6 | 13 | 55 | 26 |
| PB04 | PC e lógica de programa | 5 | 10 | 49 | 39 |
| PB05 | Flash opcode/imediato | 2 | 4 | 40 | 32 |
| PB06 | ADD em Flash + NAND discreto | 3 | 6 | 38 | 32 |
| PB07 | MUX A | 4 | 8 | 40 | 39 |
| PB08 | MUX B/OPB/ACC | 4 | 8 | 44 | 44 |
| PB09 | OUT/MAR e janelas | 5 | 12 | 54 | 49 |
| PB10 | SRAM/latch/DQ | 3 | 10 | 40 | 37 |
| PB11 | Autorização/escrita SRAM | 5 | 10 | 46 | 23 |
| PB12 | Contadores raster | 5 | 10 | 50 | 28 |
| PB13 | POR/ROM/flags raster | 4 | 12 | 50 | 37 |
| PB14 | KSEL/MOSFETs de linha | 1 | 28 | 12 | 18 |
| PB15 | Captura teclado/Schmitt | 4 | 16 | 42 | 28 |
| PB16 | Drivers VGA | 2 | 6 | 18 | 18 |
| MCLK | Oscilador/driver de clock PTH | 1 | 8 | 21 (suporte) | 4 |
| MVGA | DAC e conector local | 0 | 12 | suporte | 8 |
| **Total** | | **64** | **206** | | |

O arquivo [mapa por componente](proto64/blocks.csv) contém a atribuição exata das 206 referências. São 63 U nas PB, um U58 em MCLK, mais X56 (não conta como U). U57/U59 são TO, e quatro Flash PLCC32 estão em PB05/PB06/PB13. PB06 passa de duas Flash para uma Flash U20 e duas HC00 U21/U29, C29 adicional. Sua estimativa de ocupação muda de 40 para 38 posições, insuficiente por si só para eliminar uma placa. Zero SMD de soldagem direta no inventário selecionado, mas os PLCC exigem adaptador/soquete.

PB03 e PB09 estão perto do limite longitudinal; PB14 tem poucos U, mas 8 MOSFETs, 16 resistores e IDC, não pode ser contado como placa vazia. PB01 tem dois TO e capacitores maiores. PB16/MVGA devem estar próximos e com retorno curto. Não fundir blocos pelo número de CIs; não colocar fio em cada terminal sem verificar as redes, tiras comuns e NC.

## 2. Conexões reais e estimativas

[Manifesto terminal por terminal](proto64/terminals.csv), conservando net, bloco, ref, pino, função e tipo de pino exportados. Inclui alimentação e redes com um terminal sinalizadas para revisão/sem jumper; não é instrução de rota, ligação em cadeia, nem autorização de energizar. Para cada rede com n terminais e b blocos: n−1 ligações mínimas, n−b internas, b−1 externas.

| Medida | #338 histórico | #377 selecionada |
|---|---:|---:|
| Referências mainboard | 212 | 206 |
| Terminais mainboard | 1432 | 1418 |
| Redes mainboard | 378 | 380 |
| Redes de sinal com >=2 nós | 312 | 312 |
| Redes de sinal entre blocos | 222 | 222 |
| Ligações mínimas internas de sinal | 310 | 304 |
| Ligações mínimas externas de sinal | 284 | 284 |
| Ligações mínimas totais de sinal | 594 | 588 |
| Ligações internas mínimas de alimentação | 426 | 417 |
| Redes de terminal único | 63 | 65 |

Alimentação: +5V 207 nós/17 blocos, GND 243/18, +3V3 3/1; U57 e C61/C67 mantidos em PB01 (a rede 3V3 não alimenta MCLK na variante atual). Não levar a antiga interface de 3V3 ao clock. Painel axial separado: 81 redes, 276 nós, 195 ligações mínimas, um cabo IDC 20 vias. Não duplicar os 64 switches/64 diodos ou conectores.

Estimativa de compra (médias, não comprimento admissível): (304×0,05m + 284×0,15m)×1,25 = 72,25m de fio de sinal; 417×0,03m×1,25 = 15,6375m de alimentação local. Com folga arredondada e retornos, manter ~80m sinal e ~20m alimentação local; fio do painel ~25m, distribuição externa ~5m por cor. Comprimentos finais dependem de fit, rota, retorno e tipo de contato; evitar cabos longos em clock, /WE e DQ. Jumper curto crítico não é definido por média.

## 3. Ajustes de montagem que substituem o histórico

- MCLK: X56 HO-13C ativo 20MHz/5V experimental + U58 HCT244, não CDC328AD nem XO de 31,25MHz. Preservar R3, R5, J8, C56/C58/C62 e os três ramos CLK_31M25 (nome histórico; frequência da fonte atual 20MHz), CLK_CAPTURE, CLK_SRAM; pinagem efetiva pelo manifesto. Não ligar 3V3 à fonte do oscilador. Confirmar pinagem, duty, carga e skew. Qualificar a fonte e clock antes de integração.
- MVGA: resistores R301–R306 = 750R/1500R, R313/R314 330R, J301, TP302–TP304. Não reaproveitar rede 110/392/768R ou os cinco TVS de #338; esta variante não contém TVS externos. Cabo curto <=1,5m, conectar/desconectar desenergizado, cuidados ESD; não implica imunidade nem aprovação física. Manter variantes protegidas no histórico.
- PB05/PB06/PB13: quatro adaptadores PLCC32→interface de bancada acessível, mais um sobressalente proposto. Confirmar orientação, duas fileiras, largura, contatos, continuidade e parasitas; soquete separado apenas se não estiver incluído. Programador e adaptador de gravação separados. Readback obrigatório.
- Manter ATX comercial intacta, distribuição +5V/GND externa qualificada e proteção de corrente dimensionada; PWR_OK é sinal, não alimentação. Supervisor U59 e segurança de SRAM continuam gates. Não reutilizar orientação de 31,25MHz ou de 3V3 do plano antigo.
- Painel passivo QWERTY com 64 switches/BAT85S e IDC, suporte separado; geometria do CSV de layout, não oito linhas físicas de oito teclas. Breakout isolado do IDC para PB14; não forçar conectores largos em tiras comuns.
- Grade inicial 4×4, protoboards de referência 165×55mm: 660×220mm sem intervalo, base modular ~700–750×300–350mm (exclui teclado, fonte, suportes e instrumentos). Testar encaixe e acesso antes de colar placas. Posicionar MCLK/PB02/PB03/PB11/PB01 juntos, PB04/PB05, PB06/PB07/PB08, PB09/PB10/PB11, PB12/PB13, PB16/MVGA/PB09, PB14/PB15. A ordem física segue integridade elétrica, não grade visual.

## 4. Reproduzir e próximos gates

Baixar rev10-inventory de #377, extrair XML acima e executar, a partir da raiz:

```sh
python3 docs/examples/rev10_proto64_manifest.py raster64-discrete-nand-netlist.xml out
```

O script exige SHA256 exato, 206 refs/64 U, 1418 terminais/380 redes, mapeamento único e envelopes condicionais; três negativos (duplicada, omitida, inexistente) rejeitados. Executado localmente com py_compile e XML real. CSVs publicados como evidência documental, não substituem a netlist. Não houve nova CI nem alteração de esquema/ROM/RTL.

Próxima etapa de construção: selecionar modelos nacionais de protoboard e adaptador, conferir dimensões/contatos (incluindo largura e tomadas laterais), desenhar uma ocupação real por bloco, validar a fiação e a distribuição de energia; fechar substituições comerciais e gates de setup/hold OP5, clock, SRAM/reset, PDN, teclado e VGA. O teste progressivo continua conforme [gates de bancada](REV10_BENCH_ACCEPTANCE.md), atualizando frequência/MPN ao candidato selecionado. Não liberar compra indiscriminada/fabricação/energização integrada por aprovação da auditoria.
