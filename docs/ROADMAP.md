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
8. PCB única prioritariamente DIP/PTH, reutilizando os CIs qualificados do protótipo, roteamento, extração de carga/skew, DRC e paridade esquemática; revisão final antes de encomendar.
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

## Limite de 72 CIs — decisão do usuário 2026-12-05
Não aumentar a quantidade de CIs do candidato ativo acima de 72 sem autorização explícita do usuário. Esta restrição posterior prevalece sobre a antiga ausência de teto. Preferir substituir um CI por outro, reutilizar portas/recursos e adaptar soluções de computadores existentes com referência e licença verificadas. Preservar funcionalidades, margens e segurança; se o limite impedir solução segura, manter fabricação bloqueada e apresentar o conflito, não esconder componentes, reduzir recursos ou afrouxar testes. Não exigir 72 exatos se houver redução comprovada. Contagem pela convenção U da netlist: 72 encapsulamentos, oscilador X e MOSFETs Q discriminados separadamente; não contornar o teto renomeando referências. Executar tools/rev10_ic_budget.py sobre a netlist real do candidato ativo e de cada novo candidato que possa substituí-lo; referências históricas de comparação não são candidatas à promoção. Nenhum aumento autorizado nesta rodada. Supervisor U59 provisório: procurar substituição 1:1, sem introduzir outro CI ou novo sequenciador; ACT175/LMK reservados, não aprovados.

## Retomada da redução — decisão do usuário 2026-12-05
O teto vigente de 72 CIs permanece; o usuário autoriza retomar a redução rumo a 62 CIs como objetivo de investigação, não requisito obrigatório ou BOM aprovada. Buscar reduções verificáveis de encapsulamentos sem sacrificar qualidade, confiabilidade, segurança, recursos, desempenho, sincronismo VGA contínuo, teclado, proteção de SRAM e requisitos da ISA. Não reverter economias aprovadas, não aumentar CIs sem autorização, não afrouxar testes. Comparar soluções comprovadas de computadores de referência antes de criar lógica auxiliar; aproveitar componentes existentes. Validar separadamente cada economia, depois sua coexistência, com equivalência funcional, margem temporal/elétrica, reset, integração, ERC e netlist/BOM; manter bloqueada fabricação até os gates físicos. Não repetir candidato anteriormente rejeitado sem evidência nova que enfrente a causa da rejeição.

## Montagem prioritária — 2026-12-06
Diretriz vigente confirmada pelo usuário em 2026-12-06: construir e testar primeiro em protoboard, depois migrar à PCB principal única reutilizando os mesmos componentes físicos; priorizar DIP/PTH em ambas. Substitui a orientação anterior de PCB final SOIC/SMD. Investigar equivalentes DIP por MPN, pinagem, alimentação, PVT, setup/hold, atrasos, fanout e disponibilidade; SMD apenas se não existir solução DIP qualificada, usando adaptador reutilizável mediante avaliação e decisão explícita. Não sacrificar funcionalidades, segurança, clock nominal, nem aumentar a contagem; reduzir clock apenas para bring-up, não como aprovação do VGA. Não comprar nem fabricar antes de aprovação. Preservar candidato67 anterior como referência; consultar docs/REV10_DIP_MIGRATION.md.
