# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#200 SHA 600d6df4e684566d36a3596719a497c79d8f271c run 47784704502: falha inventory/consolidate por tipo de saída U201 incorreto na auditoria; demais módulos passaram. #198 última regressão completa aprovada.
SHA técnico ad63b0008a2a0c6af0afca0e3477c8024954d34f #201 run 47792706270 in_progress: corrige saída tri_state do ACT244, exige OEs aterrados e driver exclusivo, cinco negativos adicionais. Python local 96 combinações sintéticas + FF convencional aprovados; XML real pendente. Sem mudança de circuito.
## Próxima ação
Conferir CI pelo SHA e raster67-hct-audit, inventário HC_SCREEN 14 ACT74/9 ACT161. Priorizar HC/HCT não crítico. Não promover U102: MAR -43/-61ns, VSYNC +64.2/+46.2ns, reset +61/+43ns, nenhuma fase única fecha orçamento condicional. Investigar mux/semântica, hold/slew/metastabilidade/PVT; preservar clock, Flash VGA55ns, RGB332, segurança e reservas.
## Limites
67 referência funcional, 51 DIP candidato de conectividade, teto72, 62 exploratório; fabricação BLOCKED.
