# Roteiro de engenharia
1. Consolidar baseline e regressões CI; manter histórico Rev9.
2. Fechar teclado: datasheets, elétrica, sincronização, firmware nativo, testes dinâmicos, esquema e BOM.
   - A ROM VGA candidata exercitou captura, histórico, filtro e publicação de tecla única em RTL. Os esquemas do painel passivo e da interface ativa passaram em auditoria. Integrar a decodificação KSEL e os clocks na CPU, qualificar cabo e proteção ESD, e portar a tradução para software nativo.
3. Reconciliar ISA e recursos desejados (pilha, flags, endereçamento), memória interna gravável e save seguro; manter identidade própria.
4. Fechar vídeo VGA RGB332 com sync independente, orçamento de ciclos e alvo de animação; verificar monitor/conversor.
5. Qualificar clock, alimentação, reset, barramentos, SRAM/Flash, fanout, desacoplamento, pinagem e disponibilidade real.
6. Esquemático integrado DIP para protótipo; ERC e revisão de conectividade, plano de montagem e medições.
7. Validação física em etapas, osciloscópio/analisador lógico quando disponível; não substituir por simulação.
8. PCB única SOIC, roteamento, extração de carga/skew, DRC e paridade esquemática; revisão final antes de encomendar.
Automação futura opcional: primeiro preservar contexto e critérios de parada; nenhuma execução autônoma ou API paga autorizada por este documento.
