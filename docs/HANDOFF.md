# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#188 SHA 140a6078378c27817e97eb4783d71596d076f5cc, run 47685920104, inventory 146197372543: regressão completa, triagem dimensional e três negativos aprovados.
SHA técnico 63d8f6906516b24f6d68bcc42ccfba178fed30f7: auditor U59 pinout/startup adicionado, CI pendente.
## Próxima ação
Conferir inventory e manifesto: incompatibilidade física D bondout U59 p2/p3 (DS11187F pp1,2,8); não montar. Corrigir mapeamento 1:1 no gerador/símbolo/footprint e auditorias dependentes, preservando POR/ATX e referências anteriores. Validar trip e rail local, CE/OE na rampa, hold/OUT/edge-rate. Margem de primeira utilização Flash condicional 149.9ms, não prova startup/brownout.
## Limites
67 mantido, referência70, 62 exploratório. U59 incompatível, PVT, montagem/readback Flash, layout/DRC e ensaio físico abertos. Fabricação BLOCKED.
