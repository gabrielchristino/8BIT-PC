# ISA-1 — estado automático da CI

Gerado por GitHub Actions. Não editar manualmente; decisões em HANDOFF/ENGINEERING_LOG.

- Branch: rev10/development
- Execução: [#351](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49350214285) / tentativa 1
- SHA validado: \`fd5896466e0ccd7bc80ab42ffba2bb0a9cff3aea\`
- Resultado da validação: **FAILURE**
- Escopo: completo
- Evidências: 802
- Evidências obrigatórias ausentes: ['inventory/raster67-factored-vga', 'inventory/raster67-otp-audit', 'inventory/raster63-digital-vga-audit', 'inventory/raster63-digital-out-audit', 'inventory/raster63-digital-out-vga-audit', 'inventory/raster63-digital-register-bank-audit', 'inventory/raster63-digital-mux-bank-audit', 'inventory/raster63-digital-decode-bank-audit', 'inventory/raster63-digital-alu-bank-audit', 'inventory/raster63-digital-pc-rom-audit', 'inventory/raster63-digital-cpu-program-audit', 'inventory/raster63-digital-sram-path-audit', 'inventory/raster63-digital-sram-control-audit', 'inventory/raster63-digital-cpu-sram-audit', 'inventory/raster63-digital-phase-clock-audit', 'inventory/raster63-digital-clocked-cpu-audit', 'inventory/raster63-digital-reset-chain-audit', 'inventory/raster63-digital-reset-cpu-audit', 'inventory/raster63-digital-cpu-vga-audit', 'inventory/raster63-digital-raster-audit', 'inventory/raster63-digital-keyboard-audit', 'inventory/raster63-digital-keyboard-matrix-audit', 'inventory/raster63-digital-ksel-audit', 'inventory/raster63-digital-system-audit', 'inventory/raster63-digital-interactive-audit', 'inventory/raster63-digital-system-frame-audit', 'inventory/raster63-digital-system-rom-audit', 'inventory/raster63-digital-system-keyboard-rom-audit', 'inventory/raster63-sync-firmware-audit', 'inventory/raster63-digital-system-sync-audit', 'inventory/raster63-rgb222-firmware-audit', 'inventory/raster63-digital-rgb222-audit', 'inventory/raster63-reliability-audit', 'inventory/raster63-u58-dip-audit', 'inventory/raster63-cdc-adapter-audit', 'inventory/raster63-reset-load-audit', 'inventory/raster63-sram-shutdown-audit', 'inventory/raster63-power-hold-audit', 'inventory/raster63-warning-budget-audit', 'inventory/raster63-warning-strict-audit', 'inventory/raster63-supervisor-envelope-audit', 'inventory/raster63-dc-source-budget-audit', 'inventory/raster63-pdn-audit', 'inventory/raster63-vga-termination-audit', 'inventory/raster63-vga-reflection-audit', 'inventory/raster63-vga-rlc-audit', 'inventory/raster63-vga-driver-audit', 'inventory/raster63-vga-sync-series-audit', 'inventory/raster63-pth-bulk-audit', 'inventory/raster63-pth-to92-audit', 'inventory/raster63-adapter-manifest-audit', 'inventory/raster63-adapter-continuity-audit', 'inventory/raster63-clock-pth-audit', 'inventory/raster63-radial-fit-audit', 'inventory/raster63-u103-hct-audit', 'inventory/raster63-hc-gate-audit', 'inventory/raster63-hc-bulk-audit', 'inventory/raster63-hc-4mhz-audit', 'inventory/raster63-hc-4mhz-u213-audit', 'inventory/raster63-hc-4mhz-u16-audit', 'inventory/raster63-hc-4mhz-u33-audit', 'inventory/raster63-hc-4mhz-bulk-audit', 'inventory/raster63-hc-4mhz-selective-audit', 'inventory/raster63-room-timing-audit', 'inventory/raster63-hc-4mhz-pth-bulk-audit', 'inventory/raster63-hc-4mhz-firmware-audit', 'inventory/raster63-digital-4mhz-audit', 'inventory/raster67-mux157-audit', 'inventory/raster67-hct-audit']
- Último sucesso: #350 / tentativa 1 / b183c4b6dd21
- Última regressão completa aprovada: #350 / tentativa 1 / b183c4b6dd21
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

SHA: \`b183c4b6dd211eb7c772e986060ece1ae173c1b6\` / execução #350 / tentativa 1.
Pode pertencer a revisão anterior; não implica promoção do candidato.

| Projeto | CIs | Tipos |
|---|---:|---:|
| candidate_67 | 67 | 26 |
| candidate_70 | 70 | 25 |
| reference_72 | 72 | 23 |

Este arquivo descreve a consolidação dos testes, não a conclusão do próprio job de publicação.
Conferir HEAD, checks e tentativa na API. Execução cancelada antes da publicação pode deixar este arquivo desatualizado.
As evidências detalhadas continuam nos artefatos e logs da execução.
