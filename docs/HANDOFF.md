# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#177 SHA c247e9de46cf2da7897a2758a2e1aa15d2e3702f confirma 67 CIs e ERC zero. #178 SHA 90faa6b2e6aadf295e30a0cb19120550773a5ecf, run 47638706270, falso verde: log inventory 146047969064 mostra replay abortado por RGB_SEL0 local; tee mascarou falha.
## Próxima ação
Validar commit de correção do replay/pipefail/consolidador. Ler log integral do replay e exigir dois quadros, restart, 262144 transições, 3072 RGB/mux, oito negativos e conclusão, não apenas status. Conferir candidate_67 no CI_STATUS. Corrigir outras falhas reais antes de avançar ao timing/níveis/cargas.
## Limites
67 materializado; referência 70 preservada; 62 exploratório. Flash SST39SF020A PLCC32, disponibilidade, programação e níveis U306/HCT14 abertos. Fabricação BLOCKED: qualificação elétrica, U59/ATX, layout/DRC e ensaio físico.
