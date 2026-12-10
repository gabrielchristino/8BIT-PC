# ISA-1 — estado automático da CI

Gerado por GitHub Actions. Não editar manualmente; decisões em HANDOFF/ENGINEERING_LOG.

- Branch: rev10/development
- Execução: [#281](https://github.com/gabrielchristino/8BIT-PC/actions/runs/48618806753) / tentativa 1
- SHA validado: \`4d448e3687e4cf5bc5879ffba4a51e62db9069d3\`
- Resultado da validação: **FAILURE**
- Escopo: completo
- Evidências: 854
- Evidências obrigatórias ausentes: ['inventory/raster67-factored-vga', 'inventory/raster67-otp-audit', 'inventory/raster63-digital-reset-chain-audit', 'inventory/raster67-mux157-audit', 'inventory/raster67-hct-audit']
- Último sucesso: #280 / tentativa 1 / a830730a4a5b
- Última regressão completa aprovada: #280 / tentativa 1 / a830730a4a5b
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

SHA: \`a830730a4a5ba73dfbebfbaf0a8c1c31c38b7a6d\` / execução #280 / tentativa 1.
Pode pertencer a revisão anterior; não implica promoção do candidato.

| Projeto | CIs | Tipos |
|---|---:|---:|
| candidate_67 | 67 | 26 |
| candidate_70 | 70 | 25 |
| reference_72 | 72 | 23 |

Este arquivo descreve a consolidação dos testes, não a conclusão do próprio job de publicação.
Conferir HEAD, checks e tentativa na API. Execução cancelada antes da publicação pode deixar este arquivo desatualizado.
As evidências detalhadas continuam nos artefatos e logs da execução.
