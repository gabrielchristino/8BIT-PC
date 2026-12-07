# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#198 SHA ddae55cd43317df8d5c6a85f26439dbccb457321 run 47716277573: regressão completa, 766 evidências, inventory 146296535061 quatro negativos input/reset aprovados. CI_STATUS publicado 69db6bb.
SHA técnico 0433c6b753ede22ce5dfad14172cb081bb2e161d #199 run 47720273644 in_progress: auditoria de lançamento U7A/MAR, U7B/PH3_AUX, VSYNC, quatro negativos, inventário 14 ACT74 + 9 ACT161. Margens condicionais MAR -43/-61ns, VSYNC +32.2/+14.2ns, reset +61/+43ns (skew3/21). Não promover U102 HCT.
## Próxima ação
Conferir log raster67-hct-audit pelo SHA, HC_SCREEN FF/COUNTER por pinos. Investigar captura alternativa PH2/PH3 ou arco mux simplificado preservando semântica, sem reduzir clock nem adicionar CIs. Qualificar hold/slew/metastabilidade, selecionar primeiro HC/HCT de caminhos não críticos, preservar VGA Flash55ns e proteção. Consolidar fornecedores e reservas.
## Limites
67 referência funcional, 51 DIP candidato de conectividade, teto72, 62 exploratório; sem signoff elétrico/mecânico/físico. Fabricação BLOCKED.
