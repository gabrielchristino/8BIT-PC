# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#183 SHA 53de71c2081647dd3456a9cf0f0ae8bc0db269a8, run 47668545299, inventory 146142106959: regressão completa, 67 CIs, 53 redes, replay, 54 cantos reset e cinco negativos aprovados.
## Próxima ação
Validar dc_interfaces: seis margens estáticas, cinco negativos, modelos/alimentação/enable e caminhos sync no XML. Verificar log; reserva exploratória200mV não atingida por ACT273->HCT14 e ACT00->U306 nas linhas de carga pesada. Avaliar corrente real, edge-rate HCT14/U306 (condições diferentes), startup Flash100us, hold U202 e OUT. Verificar footprint/disponibilidade Flash. Não adicionar CI sem necessidade comprovada.
## Limites
67 preservado, referência70, 62 exploratório. Nenhum signoff elétrico/físico: U59/ATX, PVT, min-delay, POR, layout/DRC, ensaio. Fabricação BLOCKED.
