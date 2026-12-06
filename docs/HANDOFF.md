# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#193/#194 falharam inventory U59 SMD pin 1 position, demais 10 módulos passaram. Runs 47699857201/47702064447, jobs 146241255225/146250288404. #194 não executou DIP. #192 última regressão completa.
SHA técnico d8a706f4a98b25d24c32b8c8acdb0927ecc3d744: perfis SOT-23 legado/moderno explícitos, novo negativo e log de pads; rede VGA factorizada 29 portas/14 CIs hipotéticos, cinco níveis, equivalência 262144 endereços em JS, CI pendente.
## Próxima ação
Conferir novo run por SHA, inventory, perfil SOT-23, ERC/netlist/BOM DIP51 e negativos, estudo VGA e marcador. Se aprovado, buscar reuso de carry/decodificação e alternativas comparadores com contagem/timing verificáveis; 80 CIs hipotéticos não selecionados. Manter Flash 55ns; investigar fornecimento e alternativas DIP dos demais componentes conforme REV10_DIP_MIGRATION.md. Priorizar protoboard e PCB DIP/PTH, sem alterações de família não qualificadas.
## Limites
67 referência funcional, 62 exploratório, teto72. Sem signoff elétrico/mecânico/físico. Fabricação BLOCKED.

Alternativa adicional d8a2f95: EPROM DIP28 AT27C512R-45PU nacional anunciada R$42,75, compressão exata 18->16 bits (4 NAND, 262144 palavras iguais, Python local). Antes de qualquer promoção, qualificar encoder <=21ns no orçamento condicional, pinout/OTP/startup e reuso efetivo. Ver REV10_DIP_MIGRATION.md. Sem nova CI ou hardware.
