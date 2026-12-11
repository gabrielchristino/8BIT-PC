# ISA-1 — protocolo operacional
Repositório gabrielchristino/8BIT-PC; trabalhar exclusivamente em rev10/development.
As regras e decisões anteriores permanecem vigentes, salvo o protocolo de leitura substituído abaixo. Texto integral anterior: [AGENTS.md no checkpoint 5f17ad81](https://github.com/gabrielchristino/8BIT-PC/blob/5f17ad81eeaf9fb0843ddd1d6c527268ca3e8b38/AGENTS.md).

## Retomada (decisão do usuário)
- Confirme HEAD remoto; leia AGENTS.md e docs/HANDOFF.md. Consulte CI_STATUS.json e checks do SHA técnico. Se HEAD não mudou e os dados já foram verificados na sessão, reutilize-os.
- Consulte DECISIONS, PROJECT_CONTEXT, ROADMAP e históricos apenas nas seções pertinentes à alteração. Amplie diante de lacunas ou conflitos. Não releia documentos extensos por rotina.
- Continue/retome autoriza implementar, testar, publicar e acompanhar sem pedir autorização por rodada.
- Faça uma alteração técnica pequena e verificável por ciclo: ler fontes pertinentes, implementar, testar, publicar, validar, registrar. Não encerre por ter apenas planejado.
- Distinga HEAD documental, SHA técnico e SHA aprovado. Identifique runs pelos check-runs do SHA e details_url; confira branch, tentativa e checkout. Não dispare CI redundante nem faça polling agressivo.

## Engenharia
- **Simulação local primeiro (decisão do usuário, 2026-12-09):** sempre que viável, rode no ambiente disponível Python/NumPy/SciPy, ngspice, Icarus ou KiCad antes do commit. Use os arquivos do SHA remoto como origem, registre versões, comandos, hipóteses, controles positivos/negativos e resultados reproduzíveis conforme [docs/LOCAL_SIMULATION.md](docs/LOCAL_SIMULATION.md). Explore vários candidatos localmente e publique só alterações úteis; não invente execução ou ferramenta ausente. A CI continua confirmação oficial e os gates físicos permanecem obrigatórios.
- VGA: cabo curto de até 1,5 m como condição de uso planejada; 5 m apenas exploratório. Não relaxar proteção, requisitos elétricos ou qualidade sem evidência e decisão registrada.
- Montagem vigente: protoboard primeiro, PCB definitiva única reutilizando os mesmos CIs. Preferência atual do usuário (2026-12-11): manter o candidato de 63 CIs, com DIP/PTH onde já previsto, cinco Flash em soquetes PLCC e autorização explícita de adaptadores reutilizáveis para U58/X56 e Flash na protoboard. Encerrar substituições exclusivamente por encapsulamento; qualificar os adaptadores e o clock nominal, podendo estudar módulo compacto de clock se necessário. Não sacrificar margens ou promover fabricação por esta autorização. Preservar referência de 67 CIs; variante de 68 (+1) autorizada para investigação se resolver U303/U304 em DIP sem perda de qualidade, segurança ou desempenho. Ver docs/REV10_DIP_MIGRATION.md; não promover candidato SMD automaticamente.
- Preserve ISA, recursos, desempenho, RGB332 contínuo, teclado 8x8, armazenamento, reset, proteção SRAM/ATX e margens. RGB222 somente com vantagem demonstrada e requisitos preservados.
- Teto 72 CIs pela netlist real (tools/rev10_ic_budget.py); 67 candidato separado, 62 exploratório. Preserve referência 70. Não esconda componentes nem enfraqueça testes.
- Priorize HC/HCT em DIP na lógica sempre que tecnicamente viável; demais CIs DIP/PTH sempre que possível. ACT e SMD apenas quando não houver alternativa qualificada que preserve os requisitos.
- Sempre que um CI tiver oferta nacional escassa, MPN restrito/obsoleto ou poucas alternativas, comparar primeiro projetos de computadores TTL reais (Gigatron, Ben Eater e outros): verificar se a função existe, como é implementada e se pode ser simplificada, reutilizada ou eliminada sem perder requisitos, segurança ou qualidade. Registrar fontes, diferenças de condições e testes; preferir soluções comuns e comprovadas a substituições raras 1:1. Não copiar sem conferir licença/compatibilidade nem eliminar proteções por analogia.
- Priorize simplicidade, série 74, reuso de portas e soluções comprovadas (verifique fontes/licença/compatibilidade); compare alternativas antes de acrescentar CIs. Supervisor U59 provisório, substituição 1:1; ACT175/LMK não aprovados.
- Valide equivalência, positivos/negativos, integração, temporização, ERC, BOM e netlist. Diferencie simulação, qualificação elétrica, DRC e ensaio físico. Fabricação bloqueada até gates físicos.
- Use isa1-validation.yml; mantenha catálogo, jobs, consolidador e evidências sincronizados. Parcial não equivale a regressão completa. CI_STATUS.json/md são exclusivos do publisher automático.

- Compras: priorizar HC/HCT DIP/PTH qualificados e fornecedores nacionais confiáveis. Consolidar o menor número viável de lojas, comparando custo total entregue (peças, fretes, mínimos, tributos) e estoque suficiente por MPN. Substituições por disponibilidade só após equivalência funcional, elétrica e temporal; não reduzir segurança/recursos/desempenho. Na BOM de compras separar quantidade instalada de reserva: 1–2 extras de cada MPN aprovado, preferir 2 em lógica barata/difícil de repor, 1 em peças caras; kits podem gerar sobras adicionais se vantajosos. Não confundir reservas com contagem de CIs na netlist. Não autoriza compras.

## Encerramento
- Registre decisões, hipóteses, falhas e resultados em CURRENT_STATE e ENGINEERING_LOG; HANDOFF curto com SHA/run, estado, próxima ação concreta e bloqueios. Não duplique contagens automáticas. Commits exclusivamente documentais não exigem CI.
- Pare somente por objetivo alcançado, decisão essencial, conflito, impedimento real ou limite de sessão/CI. Informe erro concreto ou limite e checkpoint; não invente resultados.
- Sem main, force push, exclusão de histórico, gastos, compras, fabricação, credenciais ou agentes externos. Backup pre-doc-reorg permanece intacto.
