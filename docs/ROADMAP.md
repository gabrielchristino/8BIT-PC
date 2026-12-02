# Roteiro de engenharia
1. Consolidar baseline e regressões CI; manter histórico Rev9.
2. Fechar teclado: datasheets, elétrica, sincronização, firmware nativo, testes dinâmicos, esquema e BOM.
   - Captura e histórico das oito linhas exercitados em RTL funcional. Mapa QWERTY de 64 teclas auditado. O filtro de tecla única passou isolado em RTL. Integrar inicialização de tabelas, filtro e sinal de publicação à ROM VGA, e verificar a entrega ao software.
3. Reconciliar ISA e recursos desejados (pilha, flags, endereçamento), memória interna gravável e save seguro; manter identidade própria.
4. Fechar vídeo VGA RGB332 com sync independente, orçamento de ciclos e alvo de animação; verificar monitor/conversor.
5. Qualificar clock, alimentação, reset, barramentos, SRAM/Flash, fanout, desacoplamento, pinagem e disponibilidade real.
6. Esquemático integrado DIP para protótipo; ERC e revisão de conectividade, plano de montagem e medições.
7. Validação física em etapas, osciloscópio/analisador lógico quando disponível; não substituir por simulação.
8. PCB única SOIC, roteamento, extração de carga/skew, DRC e paridade esquemática; revisão final antes de encomendar.
Automação futura opcional: primeiro preservar contexto e critérios de parada; nenhuma execução autônoma ou API paga autorizada por este documento.
