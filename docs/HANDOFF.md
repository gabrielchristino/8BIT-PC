# ISA-1 — próxima rodada
2026-12-05 | rev10/development
SHA técnico 8e93ef7e274821221020bdb375aaba50ad9963d9; run 47580152479 (#175), vídeo aprovado conforme CI_STATUS. Regressão completa #173; referência 70 auditada. 67 ainda projetado.
## Próxima alteração
Integrar VSYNC/KSEL nativo ao raster10 registrado com blanking dividido, em fixture separada.
Fontes: simulation/video/test_raster10_split_cpu.py, tb_vga_sync_boot.v, gen_vga_sync_boot.py --pre-receiver e test_sixmux_coexist.py. Preservar testes anteriores.
Aceite: ambos resíduos de polling, latência independente, marcador, retorno teclado 8 bits, KSEL one-hot, guarda SRAM integral, ausência WE, raster contínuo durante reset CPU; perfis temporais e negativos. Não deslocar observadores para esconder falhas.
Publicar teste e integrar CI; depois materializar netlist 67 separada, ERC/BOM e regressão completa. 62 somente após aprovação 67.
## Limites
U208/U209/U222 removíveis apenas após evidência; U221C/D preservados. Auditar Flash18, U306/HCT14, cargas e reset PH0. RGB_SEL +44ns e HS/VS +58ns não são aperturas analógicas.
Fabricação bloqueada: qualificação elétrica, supervisor U59/ATX, layout/DRC e ensaio físico.
Protocolo de leitura simplificado por autorização do usuário; histórico anterior preservado em 5f17ad81. Nenhuma alteração de hardware nesta rodada. Conferir checks/logs reais antes de editar código.
