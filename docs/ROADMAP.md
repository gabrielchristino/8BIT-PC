# Roteiro de engenharia
1. Consolidar baseline e regressões CI; manter histórico Rev9.
2. Fechar teclado: datasheets, elétrica, sincronização, firmware nativo, testes dinâmicos, esquema e BOM.
   - A ROM VGA candidata exercitou captura, histórico, filtro e publicação de tecla única em RTL. O esquema CPU Rev10 integrou os oito canais e KSEL. Qualificar cabo, ESD e carga dos clocks, e portar tradução para software nativo.
3. Reconciliar ISA e recursos desejados (pilha, flags, endereçamento), memória interna gravável e save seguro; manter identidade própria.
4. Fechar vídeo VGA RGB332 com sync independente, orçamento de ciclos e alvo de animação; verificar monitor/conversor.
   - O raster de 199 ciclos passou em simulação funcional, triagem temporal e ERC da hierarquia principal. DAC e conector estão no esquema. Integrar a referência de quadro ao software. Fechar a resposta distribuída, a carga dos clocks e a compatibilidade com monitor.
5. Qualificar clock, alimentação, reset, barramentos, SRAM/Flash, fanout, desacoplamento, pinagem e disponibilidade real.
6. Esquemático integrado DIP para protótipo; ERC e revisão de conectividade, plano de montagem e medições.
7. Validação física em etapas, osciloscópio/analisador lógico quando disponível; não substituir por simulação.
8. PCB única SOIC, roteamento, extração de carga/skew, DRC e paridade esquemática; revisão final antes de encomendar.
Automação futura opcional: primeiro preservar contexto e critérios de parada; nenhuma execução autônoma ou API paga autorizada por este documento.

**Gate prioritário antes de novos blocos ou roteamento:** executar comparação de simplicidade em REV10_SIMPLICITY_AUDIT.md; começar pelo raster, depois barramento, teclado e DAC. Preservar baseline e funcionalidades.

## Prioridade atual — decisão 2026-12-04
70 CIs é referência, não teto; encerrar redução agressiva. Fechar alimentação/POR/SRAM, clock, integração elétrica e BOM, depois layout/DRC e revisão para protótipo. Software pode avançar em paralelo. Preservar todas as funcionalidades e critérios de segurança; não confundir CI com liberação de fabricação.
