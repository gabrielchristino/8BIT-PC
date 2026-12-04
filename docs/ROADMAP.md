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

## Alimentação — arquitetura única vigente (2026-12-04)
1. Especificar e qualificar a fonte chaveada comercial de 5 V, cabo/conector e faixa no ponto de carga; usar fonte de bancada disponível para ensaios.
2. Fechar proteção DC, supervisor, isolamento/reserva se necessária, partida/desligamento e segurança SRAM/Flash. Manter requisitos de clock e reguladores 3.3 V locais.
3. Integrar no KiCad, ERC, netlist/BOM, revisão elétrica e plano de ensaios; seguir para PCB após demais gates. Não desenvolver buck principal: TPS543320 e suas simulações ficam como histórico, não requisito da arquitetura vigente. Não liberar fabricação por CI verde.

### Próxima etapa da alimentação ATX/SFX
Fechar interface PWR_OK/PS_ON#, supervisor local, lógica de inibição/reset e plano de teste da fonte com 5V carregado e 12V/3.3V sem carga. Medir localmente janela PWR_OK até emergência e limites de tensão, ripple, startup/desligamento/reconexão. Só então dispensar reserva/isolamento dedicados. Não assumir que T6 ATX equivale a janela até nosso limiar. Integrar KiCad com ERC/netlist e preservar demais gates.
