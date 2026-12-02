# Registro de decisões
Status: aprovado pelo usuário / candidato / histórico.
- Candidato de firmware: janela de quatro observações espaçadas em 10.800 ciclos, com confirmação após 32.400 ciclos observados. Reavaliar a cadência se o agendamento das oito linhas ou os ensaios de bounce indicarem outra solução.
- A ROM candidata mantém uma fase de 18 blocos em SRAM, independente do quadro VGA, e amostra uma linha por bloco nas oito primeiras fases. O despacho balanceado por tabela mantém 600 ciclos por bloco. A alocação da ROM e da SRAM vale para o ensaio de VGA com barras.
- A variante de ensaio `--events` publica o bitmap de tecla única após a redução da linha 7. O boot inicializa as tabelas e limpa o bloqueio. A qualificação deve ser lida uma vez por janela junto do bitmap, após a entrada na fase 9.
- Candidato para a placa principal: receptor com dois estágios, o primeiro em PH1 e o segundo em FRAME_CLK. A separação entre bordas aumenta a margem estimada de hold. Manter a variante no mesmo flanco como regressão funcional e auditar a liberação de reset para os dois clocks.
- Candidato de controle: usar os dois bits superiores disponíveis na Flash de opcode para decodificar KSEL com um caminho ACT138/ACT74. O opcode lógico mantém seis bits. O empacotador torna 0x20 em 0x60 e audita o byte imediato para aceitar somente zero ou máscara one-hot.
- Aprovado: VGA em lugar de composto/RCA; RGB332 como alvo. TFT SPI e composto foram alternativas, não arquitetura atual.
- Candidato: raster VGA separado de RUN_N com 199 ciclos por linha, 525 linhas, registros de saída em PH3 e OUT dedicado a RGB332. Manter o raster de 200 ciclos da ROM como referência de regressão de CPU/teclado.
- Aprovado: substituir as quatro membranas por 64 teclas mecânicas, manter QWERTY físico escalonado, matriz elétrica 8×8 e modificadores sequenciais. A posição das teclas segue o mapa Rev10 de cinco fileiras. O PS/2 permanece na referência Rev9.
- Aprovado: protótipo DIP, PCB final única SMD SOIC; sem sanduíche de placas.
- Aprovado: sem cartucho na revisão atual; Flash interna reprogramável para programa e save. TommyPROM32 é candidato externo, não validado.
- Aprovado: priorizar disponibilidade Brasil (lojas nacionais/Mercado Livre, AliExpress, Shopee, Banggood); maior memória somente se vantajosa, sem complexidade gratuita. Ver PROCUREMENT_BR.md.
- Candidato: manter SRAM rápida 15 ns; alternativa 55 ns não é substituição direta. Ver REV10_MEMORY.md.
- Candidato: HC4051 + HC4067, pull-up inicial 10k, uso do MAR e IN. 49 CIs núcleo; 51 estimados antes de descontar PS/2 ou acrescentar condicionamento. Não alterar BOM oficial sem qualificação.
- Histórico: Rev8 Johnson de 3 FF gera seis fases, não cinco; Rev9 anel de cinco fases resolve período lógico. Rev9 PCB não roteada e não liberada.
- Candidato: clock ajustável no protótipo (4/5/6,25 MHz CPU); VGA precisa ser reavaliado em cada frequência.

Candidate mechanical 8x8 keyboard: isolated functional model only. One-hot KSEL candidate opcode 0x20 replaces OPB immediate alias (0x00 preserved); audit ROMs before ISA change. Ideal directional diode model, all 256 masks including invalid multi-row OR, reset and two-stage sample latency, independent five-frame debounce and exhaustive bitmap packing 0–4 keys. CI pending. No actual RTL, analog timing, metastability, VGA or manufacturing qualification. Membrane baseline preserved. Next: ROM audit, exclusive hardware decode and actual RTL integration; verify gate drive and diode corners.


2026-12-02: User approved replacing membrane 4x16 with 64 mechanical keys, electrical 8x8 matrix and conventional staggered physical QWERTY layout (not an 8x8 physical grid). Exact key mapping and diode/electrical qualification pending. Preserve legacy regression only. Run 46925692130 (9b2753c) failed at bitmap cycle 1199 row 0; prior scan/control/dynamic tests passed. Source inspection identifies MAR_H retained from VGA routine page, so candidate scratch writes target wrong SRAM page. Candidate patch clears MAR_H in an idle slot before scan; original return sequence preserved. Test adds write address checks, counts and all 32768-byte guard. CI pending; no fabrication approval.

- Candidato de DAC RGB332: oito chaves TMUX1134, seleção de cor por ACT08, referência local de 3,3 V e rede ponderada com terminação na fonte. O DAC direto com ACT244 depende da alimentação lógica e falhou na triagem de amplitude de 4,5–5,5 V. A acomodação no cabo distribuído continua aberta.

- Candidato de temporização VGA: PH3 captura sincronismos, apagamento, cargas e enables. PH1 sincroniza a liberação de POR local. Usar ACT244 para dividir os clocks e o reset em ramos locais. PH2 violou a janela no modelo atrasado.

- Candidato de saída VGA em modo fixo com TPD7S019-15DBQR e DE-15 ASSMANN A-HDF 15 A-KG/T. DDC e pino 9 abertos. A escada ajustada usa 133 Ω nos canais R/G e 143 Ω em B e atende ao critério DC de branco da VSIS no modelo.

- Aprovado pelo usuário em 2026-12-02: simplicidade arquitetural obrigatória entre soluções igualmente confiáveis e completas. Baseline 84 CIs é candidato, não BOM final; comparação de alternativas antes de expansão. Ver REV10_SIMPLICITY_AUDIT.md e AGENTS.md.

- Preferência do usuário: reduzir variedade de CIs e reutilizar modelos existentes quando eletricamente viável; comparar códigos de compra completos, não apenas famílias.

## 2026-12-02 — comprimento de cabo VGA de referência
Usuário definiu cabo de 1,5 m como requisito de uso, não 5 m. Modelo de linha distribuída de 75 Ω escalado linearmente de 5 m para 1,5 m: R=0,15 Ω, L=562,5 nH, C≈100 pF, atraso nominal 7,5 ns; 64 seções e receptor de 30 pF. Novo teste exige erro máximo de 7 mV nas três transições existentes, janela 128..159 ns, sem relaxar amplitude ou precisão. Mantidos integralmente controles negativos de 5 m e 2 nF; 5 m exploratório, não requisito de uso. CI ainda pendente; não inferir aprovação pelo comprimento. Modelo de um canal, não valida cabo real, conversor, ESD ou todos os cantos. Run anterior 46994853661 SHA fa0562288c74717dea96ca7c591e3302107983cb: vídeo e consolidação aprovados; quatro testes candidato 10 CIs, 262144 transições, 208950 ciclos, margens condicionais 9/22,4/52 ns; dez módulos omitidos. Fabricação bloqueada.
