# Rev10 — critérios de bancada: VGA, alimentação e sequência de liberação

Estado: **planejado, não executado em hardware**. Candidato exploratório 63 CIs, variante `raster63-esd-vga`. Referência protegida de 64 CIs preservada. Não autoriza compra, fabricação, conexão de monitor ou teste de falha destrutivo.

## Evidência de partida

- SHA técnico `cac9dd5ab9ff0b4728f9e018346915e74193c775`, [run #316](https://github.com/gabrielchristino/8BIT-PC/actions/runs/48977240997), tentativa 1, job inventory 150641505714.
- CI_STATUS confirma regressão completa e relatório verificado. Log confirma zero violações ERC da variante ESD, geração XML/BOM, quatro negativos sintéticos e auditoria exata: cinco ramos TVS e duas mudanças de sincronismo; 63 CIs. Artefatos: raster63-esd-vga-{erc.rpt,netlist.xml,bom.csv,audit.txt,kicad.tar.gz}.
- Não substituir o projeto de referência pelo candidato sem promoção explícita e gates físicos. As simulações #309–316 já fundamentam a escolha de bancada; não repetir varreduras sem uma dúvida que altere a decisão.

## Configuração congelada para ensaio exploratório

| Referências | Valor/MPN | Observação |
|---|---|---|
| R301/R303/R305 | 768 ohm | 1%, axial DIN0207 P7.62 |
| R302/R304/R306 | 392 ohm | 1%, axial DIN0207 P7.62 |
| R309–R311 | 110 ohm | shunt por canal, 1%, axial DIN0207 P7.62 |
| R313/R314 | 330 ohm | 1%, axial DIN0207 P7.62 |
| D301–D305 | TPD1E05U06DYAR | SOD523; IO pin 1, GND pin 2; retorno curto junto a J301 |
| U301/U302 | SN74ACT08N | sem alteração |
| J301 | VGA | RGB 1/2/3, HSYNC 13, VSYNC 14; 4/9/11/12/15 isolados |

MPNs dos resistores e derating ainda abertos; 0,25 W nominal é ponto de partida, não aprovação. Diodos SMD não são CIs adicionais. Não usar fios longos de protoboard como retorno de TVS. Cabo planejado até 1,5 m, começar pelo menor disponível; 5 m permanece exploratório.

## Ordem dos ensaios e critérios

| Etapa | Ensaio / registro | Critério ou condição de parada |
|---|---|---|
| 0 — sem energizar | Conferir orientação, continuidade, retorno, ausência de curto entre trilhos; J301 isolado dos demais aparelhos | Divergência de netlist ou curto: parar |
| 1 — fonte isolada | Fonte comercial 5 V e cabo/conector candidatos, carga artificial apropriada; registrar modelo, corrente nominal, tolerância, ripple, resistência total ida/volta, temperatura, degraus de carga, partida/desligamento | Respeitar classificação da fonte/carga; não abrir fonte de rede nem fazer curto intencional |
| 2 — supervisor/PDN | Com carga representativa, medir extremos do +5 V em J1 e nos CIs críticos, 3V3 local, POR, RUN_N, clock, seleção/escrita SRAM e tensão durante queda; sem monitor | Janela de triagem 4,75–5,25 V não basta: todos os limites reais, guardas e sequência de memória precisam ser satisfeitos; U59 provisório não aprovado. Flash: respeitar 100 us power-up-to-read e requisitos de CE/OE. Não prosseguir se houver escrita fora da janela válida |
| 3 — RGB com carga artificial | Três terminações 75 ohm para GND nos pinos 1/2/3, cabo curto; medir preto, quatro níveis por canal, branco e 64 códigos; observar transições, blanking e overshoot | Critérios DC existentes: branco 0,665–0,770 V, passos adjacentes >0,1 V, impedância de fonte 67,5–82,5 ohm. Registrar preto, ruído e transientes; verificar critérios dinâmicos do receptor e limites dos drivers. Triagem anterior só passou na faixa de rail 4,9–5,1 V; não extrapolar. Sem aceitar resultado se instrumento insuficiente |
| 4 — sincronismo com carga artificial | Medir HSYNC/VSYNC nos pinos 13/14; frequência, largura, polaridade, blanking, níveis, bordas e cruzamentos contra raster/ROM do SHA aprovado. Carga de sync alta impedância, não 75 ohm por analogia com RGB | 1–10 kohm/30–100 pF, 2,1/0,7 V e 100 ns usados anteriormente são hipóteses de triagem, não especificação do monitor. Verificar limites reais do receptor. Sem teste de curto |
| 5 — receptor e alimentação reversa | Com receptor/conversor separado do ISA-1, identificar modelo, limites de entrada, comportamento ligado/desligado e tensão/corrente que pode fornecer em cada sinal (inclusive estados transitórios); usar método não invasivo e limitado conforme fabricante | Não ligar ISA-1 ao receptor para descobrir por tentativa. DDC/+5 V isolados não resolvem injeção pelas saídas ACT08. TVS ao GND não isola DC. Exigir evidência de ausência de backfeed em ambos os sentidos e estados ou solução de isolamento qualificada; caso contrário permanecer bloqueado |
| 6 — integração | Somente após fechar gates anteriores e autorização de ensaio: verificar imagem, 64 cores, sync contínuo, boot, teclado e integridade SRAM durante uso normal | Falha, instabilidade ou perda de margem: parar, registrar e corrigir. Não fazer ESD/curto intencional no computador ou monitor |

Osciloscópio com largura de banda, sondas e aterramento adequados às bordas reais é necessário para avaliar overshoot, clock e alimentação transitória. Multímetro e analisador lógico são úteis em bring-up de baixa velocidade, não substituem validação temporal/analógica nominal. Verificar tolerância 5 V dos instrumentos. Não alegar ensaio IEC de sistema a partir do rating do componente TVS.

## Alimentação: próximo gate técnico

Reutilizar os resultados aprovados de `tools/rev10_dc_source_budget.py`, `tools/rev10_supervisor_envelope.py` e a análise PDN, sem nova varredura arbitrária.
- U59 atual MCP100-475DI/TO: envelope otimista anterior não oferece garantia dinâmica acima de 4,75 V. MIC2790 histórico não é substituição 1:1 e tem conflito de liberação no rail inferior. Nenhum é aprovado para o candidato.
- Para a fonte de exemplo 5,10 V +/-1%, ripple +/-25 mV, 3 A, 25 miliohm de caminho total: 4,949–5,176 V; falha o limiar de warning estrito 4,951077 V. Com 15 miliohm, o modelo passa essa triagem (não qualifica fonte nem supervisor). Não elevar a tensão sem revisar o limite de 5,25 V, a faixa RGB e os limites de todos os dispositivos.
- Próxima alteração: fechar contrato da fonte e U59 com candidato concreto e especificações de tolerância, limiares, atraso de queda, atraso de liberação, pinagem e proteção de escrita. Considerar proteção/early-warning externo à placa se qualificado, preservar contagem e referência protegida. Se não existir substituição 1:1 segura, registrar conflito em vez de aprovar por aproximação.
- Depois qualificar clock nominal/adaptador CDC328, distribuição/PDN e montagem; somente então consolidar BOM de compra e construção.

## Registro mínimo

Para cada etapa salvar SHA e artefato, montagem e MPNs, fonte/cabo/carga, instrumentos/configuração, condições de teste, valores mínimo/máximo, captura de waveform quando pertinente, resultado PASS/FAIL/INCONCLUSIVO e ação. Não transformar INCONCLUSIVO em PASS. Manter o bloqueio de fabricação até evidência e revisão dos gates.

## Consolidação após a regressão #323 — preparação da montagem

A execução #323 (49016685675, tentativa 1, SHA técnico 5389dff282782a6e9ebdfaeb4e786153e44ef1be) confirmou regressão completa, ERC zero da variante ESD e BOM de 212 referências/63 CIs, quatro negativos; ver [BOM preliminar](REV10_BOM_DRAFT.md). Isso autoriza preparar documentação, não compra ou fabricação.

### Materiais e interfaces fora da BOM instalada

| Item | Quantidade de trabalho | Condição pendente |
|---|---:|---|
| Soquete PLCC32 THT | 5 | Pinagem, orientação e encaixe dos cinco Flash |
| Adaptador PLCC32 para protoboard | 5 | Continuidade pino a pino, isolação, carga e temporização |
| Módulo compacto de clock | 1 | U58/X56, R3/R5, J8 e C58/C62/C56 transferidos, não duplicados; layout físico não aprovado |
| Interface 2x6 polarizada do módulo | 1 par | Seis retornos adjacentes; orientação e pinagem propostas conforme #319 |
| Teclado 8x8, físico QWERTY | 1 | Montagem e interface J101 conforme netlist; não inferir pinagem mecânica |
| Terminação VGA 75 ohm | 3 | Carga artificial RGB, tolerância e potência verificadas; não usar para sync |
| Fonte/cabo/carga artificial | A definir | Identificar fonte real e limites; sem compra ou ajuste de tensão por tentativa |
| Protoboards, interligações, adaptadores de passivos/MOSFETs | A definir | Geometria, retorno, corrente, pinagem e parasitas ainda abertos |

Os seis TP da BOM são pads, não seis componentes de compra. A reserva externa de energia e supervisor ajustável continuam propostas, fora da lista instalada.

### Gate da fonte real — antes de conectar ao ISA-1

Registrar fabricante/modelo e foto da etiqueta, corrente nominal de +5 V, documentação de PWR_OK e condições de carga mínima/regulação cruzada, cabo e conector. Usar apenas saída de baixa tensão de fonte comercial íntegra, com carga artificial adequada; não abrir a fonte ou intervir na rede. Não aplicar PWR_OK ao circuito sem conferir níveis, referência comum, pinagem de J60 e condição de alimentação parcial. Não curto-circuitar a fonte.

A hipótese de #322 usa 5,01475..5,08525 V no ponto de carga, 3 A, reserva efetiva 376 uF e resistência incremental total de descarga 10 miliohm: 4,220 us até o limiar histórico mais guarda (4,951077 V). A 20 miliohm restam 0,460 us. Não assumir que um capacitor nominal de 470 uF garante capacitância, ESR ou isolamento. Confirmar inrush, estabilidade, descarga, temperatura, condução reversa e comportamento sob perda de alimentação; não adicionar reserva antes de revisar a arquitetura. O limiar histórico não é o limiar real do U59.

Para a etapa integrada, os verificadores existentes de captura de warning/emergência e escrita SRAM (simulation/video/test_atx_capture_contract.py) são triagens separadas. Exigir a janela de 3,32 us e drain de até 1,32 us nas condições do contrato original, além de prova independente de corte local acima do limite do clock e integridade da SRAM. Medir readback e sincronizar capturas; não interpretar dados abaixo do limite de tensão como válidos. TPS389001 e MCP100 não estão aprovados como proteção local. Se não houver especificação/medição suficiente da fonte, registrar INCONCLUSIVO e manter o bloqueio.

### Clock e montagem

Usar a interface proposta #319: pinos ímpares 1 +5V, 3 +3V3, 5 CLK_EXT, 7 CLK_31M25, 9 CLK_CAPTURE, 11 CLK_SRAM; pares 2/4/6/8/10/12 GND. U57 permanece na placa principal. Selecionar J8 apenas desenergizado, sem drivers concorrentes. Antes de energizar, verificar continuidade e ausência de curto, retorno local e desacoplamento. Em bancada qualificada, iniciar com clock controlado para diagnóstico, depois verificar nominal 31,25 MHz; frequência baixa não qualifica nominal. O verificador de #320 pode gerar e analisar registros:
`python tools/rev10_cdc_adapter_screen.py reports/raster63-tuned-vga-netlist.xml --bench-template clock-measurements.json`
ou `--bench-check clock-measurements.json`. Os limites do registro não substituem inspeção de formas de onda, slew, overshoot, demais caminhos temporais e adequação dos instrumentos.

Próxima decisão: escolher fonte real com documentação suficiente e arquitetura de proteção independente, antes de fechar BOM de compra e energização integrada. Não repetir varreduras puramente exploratórias de clock ou VGA.

## Fonte candidata selecionada — Goldentec GT200R (2026-12-12)

Decisão do usuário: adotar a Goldentec GT200R 200 W ATX como candidata de referência, orçamento até R$100 para a fonte, manter cabos intactos. Não equivale a compra ou qualificação. Ficha comercial consultada em 2026-12-12: https://www.sobraltec.com.br/23823 e https://www.sobraltec.com.br/17940 (sem cabo, R$79,04 Pix anunciado na página do modelo com cabo; frete/estoque a reconfirmar). Anuncia ATX12V 2.3, 20+4 pinos, Power Good 100–500 ms, espera 16 ms, OPP/OCP/curto/sobrecarga. São declarações comerciais, não relatório de conformidade; 100–500 ms é atraso de partida, 16 ms não estabelece aviso antes do limiar local. Há descrição de seletor manual bivolt: confirmar etiqueta, posição correta e instruções antes de energizar. Corrente específica +5V, carga mínima/regulação cruzada, ripple e lead de PWR_OK não confirmados. Não inferir capacidade de 5 V pela potência total.

Interface de baixa tensão proposta: adaptador compatível com o chicote 20+4, preservando a fonte intacta; +5V principal (não +5VSB) e GND a J1.1/J1.2, PWR_OK e GND a J60.1/J60.2, PS_ON# controlado pelo adaptador, não pela lógica atual. Conferir pinagem ATX e do adaptador por continuidade, tensão e documentação; não confiar somente em cores; manter demais saídas isoladas. Nenhuma alteração de netlist. Sem abrir fonte, cortar chicote ou intervir na rede. Referência de níveis PWR_OK: https://edc.intel.com/content/www/br/pt/design/ipla/software-development-platforms/client/platforms/alder-lake-desktop/atx-version-3-0-multi-rail-desktop-platform-power-supply-design-guide/2.0/2.01/pwr-ok-required/ (referência de interface, não prova de conformidade deste ATX 2.3).

Qualificação em carga artificial adequada, somente após obter corrente nominal +5V e condições de carga dos demais trilhos. Dimensionamento 0–3A conforme condições permitidas da fonte; 3A equivale a 15W em 5V, não consumo medido. Registrar partida, operação com cargas relevantes, perda de alimentação e desligamento por PS_ON# separadamente. Medir PWR_OK e +5V no ponto de carga, tensão incluindo ripple/transientes, com instrumentos adequados. 2,4V mínimo alto e 0,4V máximo baixo são referências de interface PWR_OK; verificar carga real J60 (47k e entrada HCT), transições e ausência de backfeed. Janela original do ISA-1: >=3,32us de aviso até limiar histórico de emergência, drain <=1,32us; evidência de corte local independente e integridade de SRAM ainda obrigatória. Manter faixa RGB previamente estudada 4,9–5,1V; a reserva hipotética #322 pressupõe faixa mais estreita 5,01475..5,08525V no ponto de carga, não especificação GT200R. Caso não haja margem, revisar fonte/interface/proteção, sem relaxar o contrato. Não selecionar capacitor de reserva externo nem U59 novo antes de qualificação. Próximo passo físico: confirmar etiqueta e características da unidade adquirida, ensaiar fonte separada. Em paralelo, preparar escolhas de passivos/adaptadores; sem compra de componentes ou fabricação autorizada pelo agente.

## 2026-12-13 — gate físico específico TN0702/BAT85S

Variante PTH exploratória: testar em bancada isolada antes de integrar CPU. Confirmar S1/G2/D3 e diodo K1/A2. Fonte 4,5–5,5 V dentro da faixa de ensaio, cabo e temperatura representativos; medir gate alto/baixo sob carga, corrente de fuga com todas as linhas desativadas, queda com oito teclas por linha, transição sem sobreposição (480ns intervalo, 400ns orçamento desligamento +80ns reserva), amostra após 8us. Verificar todos os estados, 64 teclas pressionadas, padrão alternado, liberação, reset. Colunas selecionadas <=0,4V, liberadas >=2,3V. Modelo RC ilustrativo R=7140Ω C=1,125nF, 4,5V, início 0V, corrente agregada constante: 119,447uA teto calculado, 100uA passa e 200uA falha; não é especificação universal nem substitui captura real. Registrar oscilogramas e temperatura; se equipamento insuficiente, INCONCLUSIVO, não PASS. Se falhar, manter AO3400A com adaptador. Não liberar fabricação.

## 2026-12-13 — roteiro de continuidade dos adaptadores (sem energizar)

A CI gera raster63-adapter-continuity.csv diretamente da netlist integrada, 187 linhas de verificação com campos observed/evidence vazios. Ensaiar suportes vazios, isolados, sem fonte, sem Flash, sem TVS e sem outros componentes ativos montados. Identificar referência, modelo/revisão, desenho e orientação física de cada suporte antes de medir. P01..P32 são rótulos lógicos propostos, não posições DIP32 de um adaptador comercial: documentar correspondência física antes de usar. Cinco suportes PLCC: 32 contatos por suporte, verificar também ausência de curtos entre todos os contatos distintos no suporte vazio; no circuito final preservar NC do pino 1. Clock: H.1–12 segue proposta existente (+5V/GND, +3V3/GND, CLK_EXT/GND, CLK_31M25/GND, CLK_CAPTURE/GND, CLK_SRAM/GND); medir continuidade até pads indicados e demais pads de cada rede, ausência de curto entre redes distintas, conferir polarização e posição J8. VGA: cinco pares IO/retorno até J301; pinos 4/9/11/12/15 devem permanecer isolados; verificar demais conexões/ausência de curtos conforme netlist. As linhas do CSV não substituem inspeção de todos os pads nem ensaio elétrico; resultados inconclusivos bloqueiam avanço. Não usar multímetro em circuito energizado para teste de continuidade. Após montagem e revisão, cumprir gates existentes de clock/PDN, temporização Flash, VGA e supervisor. Não há aprovação física.
