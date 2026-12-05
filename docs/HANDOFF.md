# ISA-1 — checkpoint de retomada
Atualizado: 2026-12-05 | Branch: rev10/development
Leia AGENTS.md e CI_STATUS.json/MD; confira HEAD/checks por SHA. Status automático é fonte para contagens e resultados, não decisões.

## Estado e próxima ação
- #172 auditoria real de gate ownership/fanout aprovada; Q0 entrada NAND fixa VCC 48pF, Q7 36/42/42pF com U48D/U49C. #173 publicação automática confirmada em 287c371, sem alteração de hardware.
- Nova etapa: test_raster10_split_cpu.py, execução pendente. Testar split blanking com CPU OUT real, NAND entrada fixa, atrasos ACT08/11 assimétricos, seis perfis/1292100 posições/102 resets/2 negativos previstos. RGB_SEL observado +44ns, HS/VS +58ns; não é janela analógica do monitor. Confirmar resultado e causas específicas pelo SHA.
- Se aprovado, integrar CPU VSYNC/KSEL e verificar captura nativa sem deslocar arbitrariamente oracle, níveis HCT14/U306, Flash18 bits/pinagem/grade, carga/skew; gerar 67 separado com ERC/BOM/netlist depois. Preservar U221C/D e SRAM. Se split inviável, comparar alternativa segura.
- Referência 72, candidato 70 validado em regressão; 67 apenas projeção, 62 exploratório. Teto72. Preservar série74, RGB332 contínuo, teclado8x8, ISA, armazenamento e proteção SRAM/ATX.

## Bloqueios
Fabricação BLOCKED: qualificação elétrica, skew/carga/reset real, supervisor U59/ATX, integração, layout/DRC. Sem validação física. ISA-1 Virtual reservado para integração. Sem API paga ou agente externo.
