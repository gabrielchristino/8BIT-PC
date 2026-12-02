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
