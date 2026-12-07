# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#206 SHA 430289244cc28f76b199925a16e1f1d88be22783 run 47890761773: regressão completa, 770 evidências, 53 DIP e cinco negativos aprovados; CI_STATUS 06835c4. Timing ainda aberto.
SHA técnico 632c50e2fb939e2ab6f985cebc5f00ab8b31524b #207 run 47907099966 queued: triagem nove HC/HCT161 (PC/VGA), cinco negativos, ROM/carry/clocks. VGA PH2 skew3 rota5 HC -16ns HCT -19ns; PH3 melhora ROM mas feedback -13.8ns. PC cascade HC +33 HCT 0ns, ROM HC -23.5 HCT -26.5ns. Sem troca promovida.
## Próxima ação
Conferir CI pelo SHA e raster67-hct-audit/HC161. Investigar fabricante alternativo com timing garantido e simplificação VGA sem perda; não insistir em HC/HCT161 se margem insuficiente, avançar outros DIP/PTH com folga. ACT157 hold/carga/chegada per-source abertos. Preservar clock, RGB332, Flash55ns, segurança, reservas e consolidar fornecedores.
## Limites
67 referência funcional, 51/53/57 DIP candidatos separados, teto72, 62 exploratório; fabricação BLOCKED.
