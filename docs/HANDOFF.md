# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#184 SHA 857b0b31dc556729941a363f212077da8ac0f6f2, run 47671149674, inventory 146150369999: regressão completa, 67 CIs, seis DC e cinco negativos aprovados.
## Próxima ação
Validar light_load_screen: três caminhos, quatro mutações e três cenários de probe. Margens condicionais de carga leve; U306 corrente SYNC não especificada, 50ohm rejeitado. Não promover margens sem condições reais. Depois verificar startup/footprint Flash (100us), OUT e edge-rate, U202 hold/POR; avançar para 62 somente após gates de 67.
## Limites
67 preservado, 70 referência, 62 exploratório. U306 níveis/corrente, PVT, min-delay, POR, U59/ATX, layout/DRC e ensaio físico abertos. Fabricação BLOCKED.
