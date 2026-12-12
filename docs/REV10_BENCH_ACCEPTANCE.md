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
