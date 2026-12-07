# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#203 SHA 69dc878999cd7c0d51d80151bcd527071f89aa98 run 47875746109: regressão completa, U101 quatro negativos aprovados; CI_STATUS 544a583. Manter U101 ACT, HCT setup negativo conservador.
SHA técnico 68c4d9f5ba8c2a4e449ad3c8f08305315f9a0311 #204 run 47883182832 falhou no plan; fixture corrigida no SHA 2473e7f929e4d763e3162ca578a255555f52931e #205 run 47883490361 in_progress: variante separada 57 DIP (U22/23 TI ACT157E, U24..27 TI ACT153E), ERC/XML/BOM/tar, 96 pinos, três negativos, evidência obrigatória raster67-muxdip-audit. Margem mínima histórica onsemi +6ns, TI157-only +3.3ns, TI153-only +0.6ns, ambos TI -2.1ns; HC/HCT ambos -44.5/-51.5ns. Sem promoção elétrica.
## Próxima ação
Conferir nova CI pelo SHA e log raster67-muxdip-audit. Priorizar 157-only para fechar timing real/carga/hold; investigar 9 contadores PC/VGA (ROM/cascata). Manter 51 DIP baseline de conectividade, 57 DIP exploratório separado. U101/U102/U202 não promovidos. Preservar clock, RGB332, Flash55ns, segurança, reservas e consolidar fornecedores.
## Limites
67 referência funcional, teto72, 62 exploratório; fabricação BLOCKED.
