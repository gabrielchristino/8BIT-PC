# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#202 SHA 3a889e61705d24fb1306076e957237507d116378 run 47809054293: regressão completa, U202 quatro negativos aprovados, CI_STATUS e39484a. Manter U202 ACT (HCT PH0 -10ns, PH4 exploratória +22ns mas coincidência com contagem).
SHA técnico 69dc878999cd7c0d51d80151bcd527071f89aa98 #203 run 47875746109 in_progress: triagem U101 KSEL, ROM+8 redes de gates, quatro negativos; HCT setup +7/-11ns skew3/21, 330R 16.835mA proxy vs 4mA DC; 1500R 3.704mA e .63nF passa proxy, 3nF não. Sem promoção.
## Próxima ação
Conferir CI pelo SHA e raster67-hct-audit/U101. Priorizar estudo dos contadores PC/VGA (ROM/cascata) e equivalentes DIP dos muxes, explorar MOSFET PTH de menor carga e resistor maior para HCT U101 apenas se timing e RC fecharem. U102/U202 não promovidos. Preservar clock, RGB332, Flash55ns, segurança e reservas; consolidar fornecedores.
## Limites
67 referência funcional, 51 DIP candidato de conectividade, teto72, 62 exploratório; fabricação BLOCKED.
