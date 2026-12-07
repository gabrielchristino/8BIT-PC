# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#207 SHA 632c50e2fb939e2ab6f985cebc5f00ab8b31524b run 47907099966: regressão completa, 770 evidências, cinco negativos HC161 aprovados; CI_STATUS 52c31a6. Manter ACT161, priorizar DIP/PTH.
SHA técnico 8b5abed9b3fec58e76fb4882a05676200b3cd79d #208 run 47913400825 in_progress: variante 57 DIP + U59 MCP100-475DI/TO (58 PTH), D bondout preservado, footprint local 2.54mm/pad1.8/furo1.1, cinco negativos, ERC/XML/BOM/tar/gate/fixture. Folga nominal 0.265mm, anel 0.285mm antes de desregistro; conformação de terminais e startup/DRC abertos. Não promover mux nem U59 eletricamente.
## Próxima ação
Conferir CI pelo SHA e raster67-pth-audit; investigar U51 LVC244A DIP (startup/Ioff/bus-hold) e U44 ACT151 DIP seguro (onsemi obsoleto), demais PTH. Manter referências 51/53/57 DIP separadas, 58 PTH exploratório; clock, RGB332, Flash55ns, segurança, reservas e fornecedores.
## Limites
67 referência funcional, teto72, 62 exploratório; fabricação BLOCKED.
