# ISA-1 — próxima rodada
2026-12-05 | rev10/development
Base técnica aprovada 8e93ef7e274821221020bdb375aaba50ad9963d9 (#175); regressão completa #173; referência 70 auditada.
## Próxima ação
Conferir run do commit que introduz simulation/video/test_raster10_native_sync.py. Fixture separada, seis perfis e três negativos programados; CI ainda não executada nesta rodada. Corrigir somente falhas comprovadas antes de materializar netlist 67 separada, ERC/BOM e regressão completa. 62 somente após aprovação 67.
## Limites
U208/U209/U222 removíveis apenas após evidência; U221C/D preservados. Auditar Flash18, U306/HCT14, cargas e reset PH0. RGB_SEL +44ns e HS/VS +58ns não são aperturas analógicas. OUT inicial indefinido até primeira escrita. Fabricação bloqueada: qualificação elétrica, supervisor U59/ATX, layout/DRC e ensaio físico.
