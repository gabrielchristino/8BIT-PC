# ISA-1 — próxima rodada
2026-12-06 | rev10/development
#191 SHA d70375936e6f7ea9ce9e70390c06758b01f39689, run 47694279360, inventory 146223643432: regressão completa, triagem TO-92 e negativos aprovados; furo nominal não garante encaixe.
SHA técnico 2057e71f33106eb01772ee58f72b0fd2eb637c5a: oito perfis DFM, cálculo independente conferido em JS, CI pendente; passo 1.27mm sem intervalo nominal no perfil ilustrativo, 2.54mm possível com conformação qualificada.
## Próxima ação
Conferir inventory por SHA. Resolver U59 footprint 1:1 (comparar conformação, encapsulamento alternativo e DFM), sem acrescentar CI. Depois agrupar qualificação rail/trip/PWR_OK/brownout/CE-OE, hold/recovery/OUT/edge-rate, teclado e requisitos firmware; consolidar esquema/BOM e restrições de layout antes de PCB/DRC. Planejar ensaios físicos Flash/programador, fonte e protótipo.
## Limites
67 mantido, referência70/72 histórica, 62 exploratório. Sem signoff elétrico/mecânico ou físico. Fabricação BLOCKED.
