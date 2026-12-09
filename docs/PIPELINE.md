# Pipeline modular ISA-1

O orquestrador `isa1-validation.yml` tem onze módulos. A execução manual aceita `all`, `keyboard-suite`, `timing-suite` ou IDs separados por vírgula. Os IDs são `inventory`, `digital`, `asymmetric`, `combined`, `diagnose`, `reset-timing`, `skew`, `refined`, `keyboard`, `keyboard-core` e `video`. Os workflows de módulo podem ser executados individualmente para diagnóstico.

## Seleção automática

O seletor usa o diff completo `before..after`, incluindo os dois caminhos de um arquivo movido. Push que muda exclusivamente documentação em `docs/`, `AGENTS.md` ou `README.md` fica fora do gatilho.

- Mudanças isoladas de teclado selecionam `keyboard` e `keyboard-core`. O mapa mecânico também seleciona `inventory`.
- Mudanças nos projetos KiCad Rev10 rastreados pelo seletor e seus geradores selecionam `inventory`.
- Mudanças isoladas em `simulation/video/` selecionam `video`.
- Mudanças na simulação compartilhada selecionam os sete módulos temporais, `keyboard-core` e `video`.
- Alterações em um workflow de módulo selecionam esse módulo. Caminho desconhecido, ROM, seletor modificado ou base ausente selecionam todos.

Para adicionar um módulo, disponibilize `workflow_call`, inclua seu ID no catálogo, no job que usa o workflow e nas dependências da consolidação. Inclua testes de seleção e verifique os resultados pelo SHA.

## Evidência e limites

O relatório `validation.json` registra SHA, execução, tentativa, módulos selecionados e resultados. `full_regression` indica que todos os módulos foram selecionados. Cada módulo selecionado precisa passar e os demais precisam estar omitidos. Para `keyboard`, `keyboard-core` e `video` o relatório também exige arquivos no artefato do próprio módulo.

A execução parcial [46762450777](https://github.com/gabrielchristino/8BIT-PC/actions/runs/46762450777) confirmou a rota automática de teclado no SHA `1b0854b`. A regressão [46977478422](https://github.com/gabrielchristino/8BIT-PC/actions/runs/46977478422) confirmou os dez módulos anteriores no SHA `e83fbd2`.

A concorrência do workflow serializa execuções por branch. Os perfis exploratórios internos exigem leitura dos logs. A regressão consolidada e os testes locais mantêm bloqueada a fabricação até a qualificação e revisão dos blocos e da placa.

## Status automático (rev10/development)
Após consolidate, publish-status tenta publicar docs/CI_STATUS.json e docs/CI_STATUS.md com SHA, run/tentativa, resultados reais, escopo, contagem de evidências e último inventário XML auditado (com SHA próprio). Não edite manualmente. Mantém último sucesso e última regressão completa aprovados; não transforma execução parcial em completa. GITHUB_TOKEN contents:write apenas no publisher; pushes normais, sem force, restritos aos dois caminhos. Cada commit entre SHA validado e HEAD deve ser exclusivamente documental e não merge; resultado antigo ou repetido não sobrescreve status recente. Se HEAD técnico avançou, publication skip; conflito de push reavalia HEAD até três tentativas. Exclusão de docs no gatilho evita ciclo. Status descreve validação/consolidação, não o resultado do próprio publisher; cancelamento integral ou falha de permissão pode impedir publicação. API/check-runs continuam autoridade. Sem relatório válido, não registrar sucesso. O JSON completo validation.json continua no artefato. Nenhuma liberação de fabricação automática. HANDOFF contém decisões e próxima ação; não repetir tabelas automáticas.

## Pré-validação local

- **Simulação local primeiro (decisão do usuário, 2026-12-09):** sempre que viável, rode no ambiente disponível Python/NumPy/SciPy, ngspice, Icarus ou KiCad antes do commit. Use os arquivos do SHA remoto como origem, registre versões, comandos, hipóteses, controles positivos/negativos e resultados reproduzíveis conforme [docs/LOCAL_SIMULATION.md](docs/LOCAL_SIMULATION.md). Explore vários candidatos localmente e publique só alterações úteis; não invente execução ou ferramenta ausente. A CI continua confirmação oficial e os gates físicos permanecem obrigatórios.
- VGA: cabo curto de até 1,5 m como condição de uso planejada; 5 m apenas exploratório. Não relaxar proteção, requisitos elétricos ou qualidade sem evidência e decisão registrada.
Veja [LOCAL_SIMULATION.md](LOCAL_SIMULATION.md). A documentação e exemplos exploratórios não são testes obrigatórios da CI.
