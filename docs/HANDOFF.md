# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#195 SHA d8a706f4a98b25d24c32b8c8acdb0927ecc3d744 run 47705889657 inventory 146260291312: regressão completa e candidato DIP51 aprovados (conectividade). 67 CIs, 16 SMD restantes auditados em REV10_DIP_MIGRATION.md.
SHA técnico 3fe142553be8e4335298c58a46d4b581632629d2: ensaio OTP 64KiB comprimida via AC151/NAND ou duas EPROMs paralelas/NAND/AND; JS 262144 palavras por opção sem diferenças, margens condicionais +4.5/+11ns. Run 196 47711306783 completed/success (consulta API; conferir evidências detalhadas).
## Próxima ação
Conferir run por SHA, novas imagens OTP e negativos, CI completo. Priorizar split OTP se couber no orçamento e demonstrar reuso efetivo de gates NAND/AND por XML, slew/carga/thresholds/hold/startup. Comparar custo com Flash/adaptador, sem promover automaticamente. ACT153/157 TI timing histórico negativo, requalificar; pesquisar alternativas de regulador, clock, buffer, DAC e proteção conforme matriz. Não comprometer RGB332/ISA/proteção/clock; disponibilidade nacional real ainda aberta.
## Limites
67 referência funcional, teto72, 62 exploratório, DIP/PTH prioritário. Sem signoff elétrico/mecânico/físico. Fabricação BLOCKED.

## Diretriz de compras
Consolidar fornecedores nacionais e custo entregue, 1–2 reservas por MPN aprovado (ver AGENTS e REV10_DIP_MIGRATION). HC574 DIP localizado em catálogo Proesi/Eletrodex, estoque suficiente não confirmado. Próxima revisão HC/HCT deve priorizar qualificação por caminho, não promoção comercial automática. Sem compra.
