# ISA-1 — instruções permanentes de engenharia
Leia primeiro docs/PROJECT_CONTEXT.md, docs/DECISIONS.md, docs/VALIDATION.md, docs/CURRENT_STATE.md e docs/ROADMAP.md. Consulte também os documentos técnicos existentes e o código correspondente. O repositório e os logs são evidências; não trate resumos como prova.
- Trabalhe somente em rev10/development, sem merge na main, force push ou exclusão de histórico.
- Preserve funcionalidades e requisitos; não simplifique a CPU sacrificando recursos. Gigatron é inspiração, não especificação.
- Antes de editar, confira HEAD, alterações concorrentes e resultados por SHA. Se CI ainda roda, não dispare trabalho redundante. Investigue falhas antes de avançar.
- Faça uma etapa delimitada por rodada, com testes positivos e negativos, documentação e commit rastreável. Não enfraqueça testes para obter verde.
- Na missão autônoma autorizada em 2026-12-02, cada rodada é um ciclo interno de engenharia. Após verificar a validação pelo SHA, continue sem aguardar nova mensagem, observados os critérios de parada da missão e as demais restrições deste arquivo.
- Diferencie simulação funcional, temporização estimada, qualificação elétrica, ERC, DRC e validação física. Nunca autorize fabricação apenas por CI verde.
- Registre fontes, hipóteses, resultados, falhas e próximo passo em CURRENT_STATE e ENGINEERING_LOG. Não invente datasheets, preços, testes ou resultados.
- Não compre componentes, altere credenciais, habilite serviços pagos ou configure execução autônoma sem autorização. Pare diante de decisão essencial, conflito de requisitos ou falta de acesso.

Pipeline: use isa1-validation.yml para validação consolidada. Módulos reutilizáveis podem ser adicionados ou selecionados; mantenha catálogo, jobs e dependências do consolidador sincronizados. Execução parcial não equivale a regressão completa. Não dispare agente por módulo.

## Identificação de CI por SHA
Após publicar commit, consulte GET /repos/{owner}/{repo}/commits/{sha}/check-runs e extraia o run ID de details_url /actions/runs/{id}/job/{id}. A listagem de actions por branch ou head_sha pode estar desatualizada. Deduplicate IDs; confira workflow, SHA exato (logs do consolidador ou checkout), branch e tentativa antes de atribuir resultado. Se checks ainda não existirem, informe pendência e reconsulte HEAD/check-runs quando o usuário avisar. Não exija link manual se esse método funcionar. Em cada nova rodada, se aprovado avance; se falhou investigue e corrija quando possível, preservando testes; pergunte somente diante de decisão essencial ou bloqueio. Não execute em background sem autorização.

## Simplicidade obrigatória — decisão do usuário 2026-12-02
- Entre alternativas que preservem integralmente requisitos, segurança e margens elétricas verificáveis, escolher a arquitetura mais simples de construir, programar, testar e manter. Simplicidade é requisito de engenharia, não otimização opcional no fim.
- Antes de adicionar CIs, comparar pelo menos uma alternativa plausível de menor complexidade (reuso de recursos, portas livres, lógica combinacional, LUT de ROM, firmware ou arquitetura diferente). Registrar contagem de encapsulamentos, passivos, pinos, área, consumo, custo/disponibilidade, ciclos/latência, margens e riscos; justificar explicitamente cada aumento. Não trocar contenção de barramento, desacoplamento, reset seguro ou proteção necessária por economia de peças.
- Avaliar a arquitetura completa, não otimizar cada módulo isoladamente. Medir orçamento de CPU com aplicação, teclado e vídeo simultâneos; preservar vídeo colorido (RGB222 de 64 cores é aceitável mediante vantagem demonstrada; RGB332 permanece referência), sincronismo contínuo, alvo de animação, teclado mecânico, ISA e armazenamento interno. Não exigir implementação de hardware quando software satisfizer esses requisitos.
- A referência fa68244 (84 CIs, 250 referências) é baseline experimental, não BOM final. Antes de acrescentar novos blocos ou rotear, executar a auditoria de simplificação em docs/REV10_SIMPLICITY_AUDIT.md, fechar as comparações prioritárias com testes positivos, negativos, equivalência e orçamento temporal. Não impor uma meta arbitrária de CIs nem assumir redução hipotética como aprovada.
- Preservar evidências e histórico; substituir candidatos apenas com evidência comparativa. Reversão, se necessária, por novo commit sem apagar histórico. Não modificar a main.

- Padronização de BOM: preferir tipos e códigos de compra já usados, inclusive encapsulamento e speed grade, quando equivalentes em desempenho, segurança e margem. Registrar quantidade total e número de tipos/códigos distintos; justificar novas referências. Nunca confundir mesma família com substituição pin-compatible ou eletricamente qualificada. Não impor padronização que prejudique confiabilidade.

- RGB222 autorizado como alternativa; selecionar por economia global demonstrada, não por redução arbitrária de cores. Não assumir que simplifica o raster ou permite eliminar sincronismo independente.
