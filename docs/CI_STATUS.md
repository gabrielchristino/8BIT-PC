# ISA-1 — estado automático da CI

Gerado por GitHub Actions. Não editar manualmente; decisões em HANDOFF/ENGINEERING_LOG.

- Branch: rev10/development
- Execução: [#218](https://github.com/gabrielchristino/8BIT-PC/actions/runs/48045072230) / tentativa 1
- SHA validado: \`dc02a7f29f8012b3ea97148816538dd239c2ae50\`
- Resultado da validação: **FAILURE**
- Escopo: completo
- Evidências: 776
- Evidências obrigatórias ausentes: ['inventory/raster67-factored-vga', 'inventory/raster67-otp-audit', 'inventory/raster67-clock244-audit', 'inventory/raster67-mux157-audit', 'inventory/raster67-hct-audit']
- Último sucesso: #216 / tentativa 1 / ac3c756388bb
- Última regressão completa aprovada: #216 / tentativa 1 / ac3c756388bb
- Fabricação: **BLOCKED**

| Módulo | Resultado |
|---|---|
| plan | success |
| inventory | failure |
| digital | success |
| asymmetric | success |
| combined | success |
| diagnose | success |
| reset-timing | success |
| skew | success |
| refined | success |
| keyboard | success |
| keyboard-core | success |
| video | success |
| consolidate | failure |

## Última contagem de CIs observada em XML exportado

SHA: \`ac3c756388bbf2ba803ea297bc200d2c78fe3de6\` / execução #216 / tentativa 1.
Pode pertencer a revisão anterior; não implica promoção do candidato.

| Projeto | CIs | Tipos |
|---|---:|---:|
| candidate_67 | 67 | 26 |
| candidate_70 | 70 | 25 |
| reference_72 | 72 | 23 |

Este arquivo descreve a consolidação dos testes, não a conclusão do próprio job de publicação.
Conferir HEAD, checks e tentativa na API. Execução cancelada antes da publicação pode deixar este arquivo desatualizado.
As evidências detalhadas continuam nos artefatos e logs da execução.
