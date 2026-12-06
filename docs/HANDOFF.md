# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#180 SHA 7af3f04dd4b264e2752912af089fc4aa6f9abde3, run 47644899806, inventory 146067528878: regressão completa; XML 67 CIs, ERC0, replay positivo e dez negativos aprovados, 67 no CI_STATUS. Referência70 preservada.
## Próxima ação
Validar novo tools/rev10_raster67_electrical_screen.py no XML real. Conferir 53 redes, seis negativos, cargas proxy e margens condicionais. Depois fechar orçamento de U212/ACT273 e reset, níveis HCT14/U306, OUT alinhado e disponibilidade/footprint da Flash; não promover 62 antes de qualificar 67.
## Limites
55ns/10ns skew/2ns rota dá 11ns setup condicional, 21ns skew dá zero; não é signoff. Cargas proxy não são capacitâncias medidas. Fabricação BLOCKED: U59/ATX, temporização, níveis, layout/DRC e ensaio físico.
