# Rev10 — auditoria de simplicidade arquitetural (2026-12-02)

## Referência e evidência
SHA fa68244e6bf96699fc60db43d2bb7bb083175199, execução [46987955452](https://github.com/gabrielchristino/8BIT-PC/actions/runs/46987955452): 17 jobs aprovados, consolidação confirma SHA, fabricação BLOCKED. Contagem por referências únicas dos oito esquemas, não por unidades lógicas: U=84, C=98, R=43, Q=8, J=9, TP=7, X=1 (250). Painel separado: 64 chaves, 64 diodos, um conector. Rev9: 49 CIs (VALIDATION.md). CPU+teclado Rev10: 55 CIs; raster +23, saída +6. O aumento de 35 encapsulamentos não é defeito demonstrado, mas exige comparação antes de consolidar arquitetura.

| Bloco | CIs | Decisão de auditoria |
|---|---:|---|
| Controle/raiz | 10 | Revisar alocação de fases, decodificadores e seções livres após definir ISA; preservar reset e exclusão de destinos. |
| Programa/PC | 8 | Preservar PC16; revisar com arquitetura de execução e programação interna, não adicionar bancos gratuitos. |
| ULA/barramento/registros | 15 | 2 LUT Flash + 8 ACT151 + 5 registros. Comparar mux de ALU 2 ACT157 + seleção de quatro fontes 4 ACT153 (6 vs 8 encapsulamentos, economia bruta 2); caminho ALU ganha estágio e carga; verificar fabricante, disponibilidade e timing. Não substituir por barramento tri-state sem prova de não contenção. |
| SRAM | 12 | Controle de escrita postergada protege hold, OE/WE e reset; manter referência até alternativa passar regressões de contenção, skew e setup/hold. |
| Clock/alimentação | 4 | Não remover supervisor, buffer ou desacoplamento sem comprovação. |
| Teclado ativo | 6 | 3 ACT273, 2 HCT14, 1 ACT74, mais 8 MOSFETs. Comparar seleção binária com ACT138 e driver apropriado versus one-hot atual; considerar leitura serial/multiplexada somente com orçamento de firmware e sem perda de teclas. Manter diodos, proteção e política de eventos até prova de equivalência. |
| Raster | 23 | Prioridade máxima; 5 contadores, 5 FF duplos, 7 NAND4 duplos, 2 inversores, 1 buffer, 3 outros gates. |
| DAC/saída | 6 | Manter amplitude, impedância, ESD e blanking. Comparar referência regulada com buffer de nível adequado e rede passiva ou DAC alternativo; ACT244 direto em 4,5–5,5 V já falhou, não repetir como solução aprovada. |
 
## Comparações concretas para o raster
A) baseline de 199×525 a 6,25 MHz (31,407 kHz, 59,823 Hz), 23 CIs, margem condicional HSYNC 6,2 ns. Não alterar a referência.
B) estudar 200×525 com relógio de 6,3 MHz (XO 31,5 MHz se disponível): 31,5 kHz, 60 Hz; fase 31,746 ns em vez de 32 ns. A janela ativa 160 e sync 164..187 permitem outras expressões de decodificação, mas não provam menor contagem; comparar síntese em portas com restrição de estados alcançáveis e teste de recuperação de estados. Revalidar toda CPU e teclado se relógio mudar. Não selecionar XO sem verificar disponibilidade e tolerância.
C) tabela de scan em ROM horizontal/vertical: 5 contadores + 2 ROM + 5 FF duplos + 1 buffer + pelo menos 1 gate para combinar visibilidade (estimativa bruta 14 CIs, não BOM). Usar as tabelas para gerar cargas/enables/sync/blank, auditar 104475 posições e reset. A ROM 55/70 ns mais contador, skew e setup pode não caber em PH3; explorar captura antecipada/PH4 apenas se hold e próxima contagem fecharem. Avaliar área/pinos e corrente de ROM, não apenas contagem. Fonte: https://www.microchip.com/en-us/product/SST39SF010A .
D) sincronismo por software ou híbrido: comparar uso real de CPU, comportamento de RUN e recuperação do quadro, disponibilidade dos 8 bits OUT e aplicação de animação. Não aceitar retorno a 6 bits de cor, perda de sync durante reset ou ROM de barras como prova de aplicação.

## Próximos gates
1. Executar comparação de raster B/C/D contra A, contando encapsulamentos reais, e escolher só após equivalência funcional, temporização de pior caso, carga/reset e custo. Preservar testes existentes.
2. Avaliar mux de barramento de seis encapsulamentos: equivalência de todos os seletores e dados, opcode proibido, STORE/JCC/KSEL, timing de ROM/ALU e regressão SRAM. Componentes candidatos: https://www.ti.com/product/CD74ACT153 e https://www.ti.com/product/CD74ACT157 . 
3. Revisar teclado e DAC em seguida; o firmware de teclado usa 22,54% no ensaio legado de barras, não prova orçamento da aplicação no raster novo. Considerar custo de 548 bytes de SRAM, boot e latência. Não sacrificar filtros ou proteção sem demonstrar alternativa.
4. Reconciliar ISA, pilha/flags, armazenamento interno gravável e execução durante programação antes do fechamento do orçamento total. Fixar arquitetura e BOM comparativa antes de roteamento. 
5. Nenhuma reversão ou mudança elétrica nesta rodada. Auditoria preliminar por inspeção do código e esquemas, não simulação nova nem qualificação física. Não autorizar fabricação.
