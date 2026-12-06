# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#189 SHA 63d8f6906516b24f6d68bcc42ccfba178fed30f7, run 47688555132, inventory 146205644218: regressão completa, detector U59 confirmou p2/p3 invertidos.
SHA técnico f7a39e200f8e548c840f8e4ae54bb7957105984e: gerador e auditorias corrigidos exclusivamente no candidato67; CI pendente, revisão estática.
## Próxima ação
Conferir inventory por SHA: ERC/netlist 67, delta U59.2 VDD/+5V e U59.3 VSS/GND, RESET# p1, footprint TO-92, quatro novos negativos, manifesto sem divergência. Depois qualificar orientação/footprint U59, trip/rail, brownout e CE/OE; hold/OUT/edge-rate. Referências históricas 70/72 mantêm pinout provisório; não montar.
## Limites
67 mantido, 62 exploratório; sem signoff elétrico/mecânico, U59/ATX, PVT, Flash física, layout/DRC e ensaio físico abertos. Fabricação BLOCKED.
