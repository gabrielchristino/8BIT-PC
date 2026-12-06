# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#192 SHA 2057e71f33106eb01772ee58f72b0fd2eb637c5a, run 47697035968: regressão completa. #193 SHA a4a35c1c7a0dd123c574740602dcbd0c3a35d7e3, run 47699857201: SOT-23 U59 em validação, referência não promovida automaticamente.
## Próxima ação
Diretriz do usuário: protoboard primeiro, PCB final DIP/PTH com reaproveitamento de CIs; SMD somente exceção explícita. Consultar docs/REV10_DIP_MIGRATION.md e conferir #193 por SHA, depois qualificar equivalentes DIP começando pelos grupos 74ACT74/161, U59 TO-92 e demais modelos. Não substituir ACT por HC sem provas. Integrar variantes em candidato separado, manter pinagem/clock/recursos e testes. Depois fechar rail/trip/PWR_OK/brownout/CE-OE, hold/recovery/OUT/edge-rate, teclado/firmware, plano de protoboard e PCB/DRC.
## Limites
67 referência funcional, 62 exploratório; sem signoff elétrico/mecânico/físico. Fabricação BLOCKED.

## Ensaio DIP preparado durante #193
Próximo SHA acrescenta candidato separado raster67-dip: 46 substituições de embalagem de mesma família/fabricante, 51 DIP previstos, 16 SMD conservados. CI deve conferir ERC/XML/BOM, 3 negativos e marcador no consolidador. Lista completa e fontes em REV10_DIP_MIGRATION.md. Validar #193 e novo run por SHA. Não promover antes de qualificar MPNs, timing/estoque, demais 16 CIs e passivos.

## Fornecimento e VGA (8117575)
MX29F040PI/PC-55 DIP confirmada em datasheet, estoque confiável não confirmado. Não trocar U212 até validar. Teste local de 262144 endereços mostra D2 depende de 15 entradas, mínimo 14 NAND2; três ACT00 insuficientes sem sinais auxiliares. SST39SF010A DIP e CY7C199CN-15PXC obsoletas. Antes de congelar BOM DIP, auditar todos os MPNs por estoque nacional/importado, quantidade, autenticidade e custo entregue. Considerar PLCC em adaptador reutilizável somente como exceção aprovada. Resultados e fontes em REV10_DIP_MIGRATION.md. Sem alterações elétricas nesta rodada; conferir #193/#194 por SHA antes de prosseguir.
