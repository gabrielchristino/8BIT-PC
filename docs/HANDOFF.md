# ISA-1 — checkpoint de retomada
Atualizado: 2026-12-05 | Branch: rev10/development
Leia AGENTS.md primeiro. Este arquivo é um índice curto substituível, não evidência primária. Confirme o HEAD e o diff antes de agir.

## Revisão e CI verificadas
- SHA técnico observado: `f6eff3c28fe50d2418407699a3bd9062b40366ba` (correção exclusiva do prefixo inválido no testbench raster10, diff remoto conferido).
- Execução atual: [#167 — 47561969745](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47561969745), tentativa 1, SHA e branch confirmados, **IN_PROGRESS**; resultado ainda não validado nesta sessão.
- Execução técnica anterior: [#166 — 47559563622](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47559563622), tentativa 1, SHA e branch confirmados; **FAILURE**.
- Plan aprovado; video e consolidate falharam; inventory, digital, asymmetric, combined, diagnose, reset-timing, skew, refined, keyboard e keyboard-core omitidos.
- Logs: [video 145797529153](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47559563622/job/145797529153), [consolidate 145803173305](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47559563622/job/145803173305). 187 evidências, nenhuma obrigatória ausente, fabricação BLOCKED. Artefatos identificados 15950083295 (video), 15950043678 (summary); não baixados.
- Última execução técnica aprovada: [#165 — 47557525977](https://github.com/gabrielchristino/8BIT-PC/actions/runs/47557525977), SHA `044abb13e005bb8ded47d213ba6bf9bbbd0177b3`, validação parcial video. Não atribuir resultado ao HEAD documental. O checkpoint exclusivamente documental não dispara CI.

## Estado de engenharia
- Referência 72 CIs flags72-atx; candidato 70 (dois ACT157 + quatro ACT153) ainda não promovido para fabricação. Meta exploratória 62; teto 72. Sem redução de requisitos nem novos CIs sem autorização.
- #159 netlist/ERC/BOM candidato 70 e 65536 comparações de bits; #162 CPU com atrasos por arco (16 casos), #163 teclado/VGA compacto (17 positivos/2 negativos), #164 raster flags/PH0 INIT (12 positivos/1 negativo; 4126560 posições), #165 ATX/STORE (16 positivos/1 negativo; 5120 avisos, 11232 escritas, 21536 capturas). Evidências detalhadas nos registros históricos; modelos parciais não provam circuito integrado ou qualificação elétrica.
- #166: arquitetura experimental raster 13 -> 10 (total potencial 67), 5 ACT161 + ACT273 + ACT04 + ACT74 + ACT244 + Flash SST39SF020A 55ns/256KiB. Count PH4, sample PH2. Orçamento condicional 55ns/skew10/rota2: setup11ns, feedback24.4ns, hold51ns; 55/21 setup0, 70/10 setup-4. A hipótese de skew não foi demonstrada em hardware.
- Causa confirmada da falha #166: Icarus reportou `simulation/video/tb_raster10_timed.v:1: syntax error`. Conteúdo remoto da primeira linha tem prefixo literal indevido `function raw() { [native code] }` antes da diretiva timescale. A simulação nova não iniciou; não é falha elétrica demonstrada. Nenhum dos oito perfis novos foi executado.

## Próxima ação executável
1. Correção pontual publicada no SHA técnico indicado acima; diff remoto confirma alteração exclusiva da primeira linha do Verilog e documentação. Consultar o resultado da execução atual por SHA, sem repetir CI nem presumir aprovação. A falha #166 corresponde ao SHA f910ca6 anterior.
2. Publicar commit rastreável e consultar check-runs pelo SHA exato. Verificar os oito positivos de 209150 posições cada (1673200 total), 256 cores e resets; três negativos específicos (skew21, Flash70, carry). Corrigir eventuais falhas adicionais com evidência, não presumir sucesso.
3. Se aprovar, verificar alinhamento de OUT/VSYNC, reset e margens com distribuição existente. Hipótese ainda não testada: reaproveitar U201 ACT244, transferir captura para PH2 e reaproveitar U47B para liberar reset em PH0; comparar carga/rotas e recuperação, sem acrescentar CI. Atenção: modelo atual de reset e atraso é simplificado; não promover 67 até equivalência, timing, netlist/ERC/BOM e coexistência.

## Restrições e bloqueios
- Manter CPU/ISA, teclado mecânico 8x8, VGA RGB332 contínuo, armazenamento e proteção SRAM/ATX. RGB222 só mediante vantagem global demonstrada.
- Fabricação BLOCKED: margens elétricas, supervisor U59/ATX e medição física, clock/skew/carga, integração e layout/DRC ainda abertos. KiCad/Icarus não disponíveis localmente na sessão anterior; CI usada para executar testes.
- Atualizar este arquivo por substituição ao fim de cada rodada; histórico permanece em CURRENT_STATE, ENGINEERING_LOG, demais documentos e commits. Sem automação externa configurada.
