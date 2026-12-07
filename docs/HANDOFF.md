# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#210 SHA 3b071637527b041732707cab71be0c3acab2d883 run 47922599760: regressão integral 18/18, 774 evidências, 59 PTH, WRITE153 256 opcodes e sete negativos aprovados; CI_STATUS 93d3969. Margem WRITE_REQ aberta.
SHA técnico 84169af6866dc9e984a342dfadbefa3287f47c49 #211 run 47928617139 queued: variante 60 PTH U57 MCP1825S-3302E/AB TO220, 3.1724..3.4276V e dropout headroom .9724V condicionais, 12 cenários térmicos e 4 de capacitância, quatro negativos; U305 LP5907 e rails separados mantidos. Carga real, startup/reverse current e DFM abertos; sem promoção.
## Próxima ação
Conferir CI pelo SHA e raster67-regulator-audit. Avaliar U305 PTH com precisão/ruído/PSRR e DAC, sem comprometer qualidade; considerar adaptadores reutilizáveis para exceções. Preservar 51/53/57 DIP, 58/59 PTH e nova 60 PTH separados, clock, RGB332, Flash55ns, segurança e reservas/fornecedores.
## Limites
67 referência funcional, teto72, 62 exploratório; fabricação BLOCKED.
