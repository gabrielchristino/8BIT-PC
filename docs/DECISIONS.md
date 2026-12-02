# Registro de decisões
Status: aprovado pelo usuário / candidato / histórico.
- Aprovado: VGA em lugar de composto/RCA; RGB332 como alvo. TFT SPI e composto foram alternativas, não arquitetura atual.
- Aprovado: quatro membranas 4x4, sem diodos individuais; QWERTY e módulo especial; modificadores sequenciais. PS/2 descartado por custo/disponibilidade, mas ainda presente na referência Rev9.
- Aprovado: protótipo DIP, PCB final única SMD SOIC; sem sanduíche de placas.
- Aprovado: sem cartucho na revisão atual; Flash interna reprogramável para programa e save. TommyPROM32 é candidato externo, não validado.
- Aprovado: priorizar disponibilidade Brasil (lojas nacionais/Mercado Livre, AliExpress, Shopee, Banggood); maior memória somente se vantajosa, sem complexidade gratuita. Ver PROCUREMENT_BR.md.
- Candidato: manter SRAM rápida 15 ns; alternativa 55 ns não é substituição direta. Ver REV10_MEMORY.md.
- Candidato: HC4051 + HC4067, pull-up inicial 10k, uso do MAR e IN. 49 CIs núcleo; 51 estimados antes de descontar PS/2 ou acrescentar condicionamento. Não alterar BOM oficial sem qualificação.
- Histórico: Rev8 Johnson de 3 FF gera seis fases, não cinco; Rev9 anel de cinco fases resolve período lógico. Rev9 PCB não roteada e não liberada.
- Candidato: clock ajustável no protótipo (4/5/6,25 MHz CPU); VGA precisa ser reavaliado em cada frequência.

Candidate mechanical 8x8 keyboard: isolated functional model only. One-hot KSEL candidate opcode 0x20 replaces OPB immediate alias (0x00 preserved); audit ROMs before ISA change. Ideal directional diode model, all 256 masks including invalid multi-row OR, reset and two-stage sample latency, independent five-frame debounce and exhaustive bitmap packing 0–4 keys. CI pending. No actual RTL, analog timing, metastability, VGA or manufacturing qualification. Membrane baseline preserved. Next: ROM audit, exclusive hardware decode and actual RTL integration; verify gate drive and diode corners.
