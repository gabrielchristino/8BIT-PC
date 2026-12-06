# ISA-1 — próxima rodada
2026-12-06 | rev10/development
SHA técnico c247e9de46cf2da7897a2758a2e1aa15d2e3702f; run 47589238816 (#177), tentativa 1, regressão completa aprovada. Inventory job 145891524775 confirma 67 CIs, ERC zero, BOM, nove negativos. Referência 70 preservada.
## Próxima ação
Validar commit com tools/rev10_raster67_replay.py. Replay independente do XML/ROM: dois quadros, restart POR, todos endereços de 18 bits, RGB/KSEL input mux e negativos. Conferir log e corrigir falhas reais antes de qualificar timing, níveis e cargas da variante. 67 materializado, ainda não qualificado fisicamente; 62 só depois.
## Limites
Flash SST39SF020A-55-4I-NHE/PLCC32 candidata: verificar pinout/footprint, disponibilidade, programação e níveis U306/HCT14. Replay ideal, não substitui simulação temporizada ou ensaio físico. Fabricação bloqueada por qualificação elétrica, U59/ATX, layout/DRC e ensaio físico.
