# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#199 SHA 0433c6b753ede22ce5dfad14172cb081bb2e161d run 47720273644: falha inventory/consolidate por hipótese U213.11 PH3 incorreta; outros módulos passaram. #198 última regressão completa aprovada.
SHA técnico 600d6df4e684566d36a3596719a497c79d8f271c #200 run 47784704502 in_progress: corrige PH2->U201.8/12->SAMPLE_CLK->U213.11, dois negativos adicionais, varredura de cinco fases. VSYNC +64.2/+46.2ns, MAR -43/-61ns, reset +61/+43ns (skew3/21); nenhuma fase única fecha orçamento condicional completo. Não promover U102 HCT.
## Próxima ação
Conferir CI pelo SHA e log raster67-hct-audit, inventário HC_SCREEN 14 ACT74/9 ACT161. Priorizar primeiro HC/HCT não crítico; investigar mux/semântica sequencial, não trocar fase às cegas. Hold/slew/metastabilidade e PVT abertos. Flash VGA55ns e RGB332 preservados; consolidar fornecedores e reservas.
## Limites
67 referência funcional, 51 DIP candidato de conectividade, teto72, 62 exploratório; sem signoff elétrico/mecânico/físico. Fabricação BLOCKED.
