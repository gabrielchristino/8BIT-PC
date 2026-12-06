# ISA-1 — próxima rodada
2026-12-05 | rev10/development
SHA técnico aprovado 6865c2aadb6ea11d8d5571ec87f4104edc417240; run 47587132794 (#176), vídeo aprovado; regressão completa #173, referência 70.
## Próxima ação
Validar o commit com tools/rev10_raster10_candidate.py: gera candidato separado 67, Flash18 PLCC32 de 55ns, ERC, XML, BOM, ROM de 256KiB, auditoria e nove negativos. Conferir run e corrigir falhas comprovadas; só considerar 67 materializado se XML/ERC/audit passarem. Depois replay da ROM pela netlist exportada e qualificação de timing/níveis e cargas. Não promover 62 antes de 67.
## Limites
U208/U209/U222 retirados apenas no candidato; U221C/D preservados. Flash SST39SF020A-55-4I-NHE (DS20005022C pp4,23-25) e footprint PLCC candidatos; disponibilidade, carga, programação e níveis U306/HCT14 abertos. Observadores +44/+58ns não são aperturas analógicas. Fabricação bloqueada: qualificação elétrica, U59/ATX, layout/DRC e ensaio físico.
