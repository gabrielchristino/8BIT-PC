# ISA-1 — checkpoint de retomada
Atualizado: 2026-12-05 | Branch: rev10/development
Leia AGENTS.md primeiro. Índice operacional, não evidência primária. Confira HEAD/diff/logs.

## CI confirmada
- Último SHA técnico aprovado: f6eff3c28fe50d2418407699a3bd9062b40366ba, [#167 47561969745](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47561969745), tentativa1, sucesso parcial video. Plan/video/consolidate success, outros dez módulos omitidos. Logs 145805146418/145811179829; 198 evidências, nenhuma ausente, artefato15950519081 não baixado, fabricação BLOCKED.
- #167 raster10: 8 positivos x209150=1673200 posições, 16 resets, 256 cores. Negativos skew21/55, skew10/70 detectados por decode setup; carry detectado i16. 55ns/skew10/rota2: setup11ns, feedback24.4ns, hold51ns. Não qualifica hardware.
- #168 SHA 8aa0c8653065998d1951bce95cef76631f5fc1a6, [47564304219](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47564304219), tentativa1, failure video/consolidate, plan success, dez módulos omitidos; 200 evidências, nenhuma ausente; logs 145812548239/145816653117, artefato15951702142 não baixado. Falha no gate de cobertura do primeiro perfil PH0; estímulo repetido em 16 boots de 400 posições cobre apenas216/256 cores visíveis, cálculo independente. Novo estímulo deslocado por 17*resets cobre256 por união, sem alteração de critérios. Commit corretivo nesta rodada, CI pendente.

- Último SHA técnico aprovado: 5fd4d502395b4763263077065ae891e86f228238, [#169 47566052036](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47566052036), tentativa1, plan/video/consolidate success, dez módulos omitidos, 233 evidências, nenhuma ausente. Logs145817977908/145823342000, artefato15952219732 não baixado. 32 positivos,512 resets,204800 posições,256 cores; dois negativos PH1 detectados. Fabricação BLOCKED.
- SHA técnico atual: ad9e19a3bdede4a260bf00570090c758f72f73d8; [#170 47568133603](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47568133603), tentativa1, status observado in_progress, conclusão pendente, 14/16 jobs listados aprovados; pendentes: digital / sram, video / raster. Inventory aprovado: oito canais, seis negativos (log145824566505); cargas proxy <=50pF. Sem esquema novo, resultado consolidado ainda não analisado.

## Estado
- Referência 72 CIs flags72-atx; candidato 70 seis mux (2 ACT157 +4 ACT153) validado parcialmente, não promovido para fabricação. #159 ERC/BOM/65536 bits; #162 CPU, #163 teclado/VGA, #164 flags/PH0 (4126560 posições), #165 ATX/STORE (5120 avisos,11232 escritas). Preservar evidências e candidatos.
- Raster 13 -> 10 (67 potencial): 5 ACT161+ACT273+ACT04+ACT74+ACT244+SST39SF020A 55ns; PH4 count/PH2 sample. Teto72, meta62 exploratória, não perder recursos.
- #166 erro de sintaxe de testbench corrigido #167. Não repetir investigação antiga sem evidência nova.

## Próxima ação
1. Conferir nova CI pelo SHA exato: tools/rev10_raster10_clock_plan.py sobre XML flags70-atx-sixmux. Oito canais, cargas proxy <=50pF, seis negativos; não confundir overlay com netlist 67.
2. Preservar U221C/D (KEY_TERM_N/KEY_MUX7). Alternativa 67 a testar: retirar U208/U209/U222, manter U221A como inversor Q0->H_LOAD_N e B Q6->VSYNC_N; U105F 13->12 Q5->HSYNC_N (verificar livre e timing HCT14), inverter bit2 da Flash (XOR 0x04) para V_LOAD_N direto. Q0 segue enable vertical ativo alto. Q=0 reset mantém sync alto/blank e V_LOAD_N baixo, preload zero; primeira sample antes de contar. Equações calculadas 262144 estados e mux8, não RTL. Avaliar carga/atraso/rotas, alternativas 68 caso necessário, restaurar U47B/U48/U49, manter CPU/SRAM, depois integração OUT/VSYNC/teclado e ERC/BOM. Não presumir 67 aprovado.
3. Atualizar HANDOFF por substituição após cada etapa; distinguir SHA técnico e HEAD documental.

## Bloqueios
- Sem qualificação elétrica, skew<=10ns não demonstrado, reset e carga reais, supervisor U59/ATX, integração e layout/DRC. Fabricação BLOCKED. Sem Icarus/KiCad local nas sessões anteriores.
- Preservar ISA, teclado 8x8, RGB332 contínuo, armazenamento e proteção SRAM/ATX. Nenhum aumento sem autorização; RGB222 apenas com ganho global demonstrado. Sem automação externa configurada.
