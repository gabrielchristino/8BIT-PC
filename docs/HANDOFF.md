# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#177 confirma 67 CIs/ERC zero. #179 SHA 25f0432d8fd3c782f6786ce44b8c585fe54c1c15, run 47641863189, inventory 146057892577: positivos do replay 67 passaram (209350 posições, 262144 transições, 3072 RGB/mux). Cinco negativos passaram; sexto detectou POR antes da expectativa. Pipefail funcionou.
## Próxima ação
Validar correção do diagnóstico POR e dois negativos adicionais de blanking em operação, mantendo oito negativos anteriores. Conferir dez negativos e conclusão no log; verificar candidate_67 em CI_STATUS. Depois qualificação temporal/elétrica de U212/ACT273 e caminhos de clock, reset e saídas; só depois investigar 62.
## Limites
67 materializado, referência 70 preservada; Flash SST39SF020A PLCC32 candidata, disponibilidade/footprint/programação e níveis U306/HCT14 pendentes. Replay ideal não qualifica eletricamente. Fabricação BLOCKED: U59/ATX, timing, layout/DRC e ensaio físico.
