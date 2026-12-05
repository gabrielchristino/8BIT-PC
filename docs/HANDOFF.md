# ISA-1 — checkpoint de retomada
Atualizado: 2026-12-05 | Branch: rev10/development
Leia AGENTS.md; consulte CI_STATUS.json/MD quando publicados, confira HEAD e checks por SHA. Não duplique resultados objetivos; consulte logs para interpretação.

## Estado e próxima ação
- Última regressão completa confirmada #170 (ad9e19a3bdede4a260bf00570090c758f72f73d8); #171 bfb63fb259e4edd76ee0af41e50071fd4fa47b84 aprovou reuso raster isolado.
- #172 47572946229 / 5c18681875f5643eec96a0634de2229382e82d87: inventory aprovado, consolidação pendente ao preparar automação. Conferir resultado real. Quatro overlays e oito negativos; U105F livre, Q0 entrada NAND fixa VCC 48pF e Q7 dividido em dois ramos via U48D/U49C (36/42/42pF proxies).
- Nova etapa infraestrutura: CI_STATUS automático. Verificar testes de status e publicação efetiva no HEAD documental; confirmar SHA/run/tentativa e contagem XML, permissão e ausência de execução recursiva. Se falhar, corrigir infraestrutura, preservando testes. Nenhum hardware alterado.
- Depois: testar split blanking/NAND entrada fixa com timing e CPU OUT/VSYNC/KSEL, níveis HCT14/U306, Flash 18 bits/pinagem/grade, carga/skew. Só então gerar 67 separado com ERC/BOM/netlist. Preservar U221C/D e SRAM; alternativa segura se split inviável.
- Referência 72; candidato 70 com regressão; 67 apenas projeção; 62 exploratório. Teto72, RGB332 contínuo, teclado8x8, ISA, armazenamento e proteção SRAM/ATX preservados.

## Bloqueios
Fabricação BLOCKED: qualificação elétrica, skew/carga/reset real, supervisor U59/ATX, integração, layout/DRC. Sem validação física. ISA-1 Virtual reservado para integração. Sem API paga ou agente externo.
