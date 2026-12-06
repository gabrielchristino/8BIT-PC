# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#196 SHA 3fe142553be8e4335298c58a46d4b581632629d2: última regressão completa confirmada. #197 SHA 95d364556b921ece3be13261604bfe679fd3f106 run 47714568503: inventory 146287819995 (DIP51, U102 HCT273, ERC/XML/BOM/negativos) e vídeo aprovados; SRAM pendente na consulta.
SHA técnico ddae55cd43317df8d5c6a85f26439dbccb457321, #198 run 47716277573 pendente: auditoria entrada/reset U102, quatro negativos; intervalos condicionais desde pino estável COL0..6 63ns, COL7/MAR_H7 82ns, VSYNC 42ns. Não inclui lançamento MAR tCQ; slew/hold/reset/metastabilidade ainda abertos.
## Próxima ação
Conferir #197/#198 pelo SHA e log raster67-hct-audit. Fechar fase de lançamento U34 e U7, hold e slew; depois mapear 14 ACT74 e 9 ACT161 por domínio e testar HC/HCT nos caminhos não críticos sem reduzir clock/recursos. Flash VGA55ns preservada; alternativa OTP não promovida. Consolidar fornecedores e reservas; estoque HCT273E nacional aberto.
## Limites
67 referência funcional, 51 DIP em candidato de conectividade, teto72, 62 exploratório; sem signoff elétrico/mecânico/físico. Fabricação BLOCKED.
