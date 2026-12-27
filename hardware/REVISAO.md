# Revisão para montagem do PC 74xx mini

Revisão feita em 24/12/2026, antes da montagem. O objetivo é que o
circuito montado funcione de primeira, desde que cada fio esteja no furo certo.

## O que é conferido automaticamente

A cada push, a CI (`.github/workflows/pc74xx.yml`) roda:

| Etapa | O que garante |
|---|---|
| `emulador/testes.js` | O conjunto de instruções, o microcódigo e os programas (partida, menu, IDE, gravação, Calculadora, Notas, Desenho, Teste da RAM), com os tempos do LCD do datasheet, de 1 a 20 mil passos/s |
| Gerador de microcódigo (`core.js`) | Em cada uma das 16.384 palavras: um pulso por passo; um só no barramento (EEPROM, A, L, B, LCDs e teclado); RS2/RW2 só com E2; nada de salto com dado do LCD; e as duas regras de tempo abaixo |
| KiCad (esquema) | O esquema é exatamente o circuito de `projeto.py` (o netlist exportado é comparado peça por peça e pino por pino) |
| `hardware/verificar.py` | Alimentação de todo chip; nenhuma entrada solta; nenhuma rede com duas saídas; pull-ups do barramento e do coletor aberto; **níveis lógicos** (saída TTL só em entrada HCT ou com pull-up); pinos das EEPROMs de microcódigo iguais aos bits do emulador; desacoplamento por bloco; **frequência máxima do oscilador no pior caso**. Nove defeitos plantados de propósito têm de ser achados (controles negativos) |
| `simulacao/testes.js` | Simula o netlist do esquema, porta por porta, com um modelo de cada chip, e compara com o emulador: partida, menu, Calculadora, Teste da RAM e o conteúdo da RAM, com o estado inicial aleatório dos registradores que não têm reset. O mesmo simulador roda no modo "Fios e pinos" da página do emulador |
| `hardware/montagem.py` | O guia do gravador na protoboard liga exatamente as redes do esquema dele; cada perna num furo que existe, uma por furo |
| `hardware/definitiva.py` | A placa definitiva de 20 × 30 cm (chips, teclado, diodos e buzzer) liga exatamente as redes do esquema, e cada etapa de montagem já fica ligada sem as seguintes: trilhos, peças e cada fio refeitos e comparados com o netlist |

As pinagens de `pecas.py` foram conferidas uma a uma com os datasheets
(X28C256, 74HC14, 74HCT74, 74HCT138, 74HC161, 74HCT377, 74HCT574, 74HC541,
74HC299, 74LS156 e o módulo LCD 2004). A simulação usa essas mesmas pinagens,
então essa conferência manual é o que garante o encaixe certo.

## O que esta revisão mudou

1. **Nível alto garantido onde a EEPROM comanda.** A X28C256 só garante 2,4 V
   no nível alto, e uma entrada HC pede 3,5 V. Funcionaria quase sempre, mas sem
   garantia. O 138, os 377 e o 574 são HCT (aceitam 2,0 V e a Mult tem em DIP).
   O 161, o 541 e o 299 em HCT não se acham em DIP nas lojas da lista, então
   ficam HC e as 6 linhas que chegam neles (SR_N, CE, J_N, AO_N, BI e BO_N)
   ganharam pull-ups de 10 kΩ, na rede RN2, no bloco do controle. Com o
   pull-up, HC ou HCT servem nesses três. O barramento já tinha os pull-ups da
   RN1. O verificador acusa saída TTL em entrada HC sem pull-up.
2. **Nenhum registrador do microcódigo muda no fim de um pulso.** O pulso do
   74HCT138 (E, E2, /WE, L, teclado) termina na mesma borda em que A, flags, IR,
   banco e B gravam. Se as flags mudassem nessa borda, o endereço das EEPROMs de
   microcódigo mudaria com o pulso ainda ativo por uns 20–60 ns, e a saída delas
   poderia dar um glitch. O glitch poderia trocar RS/RW do LCD de RAM ou disparar
   outro pulso, até o /WE da EEPROM. Agora quem lê do LCD ou do teclado grava em
   B, e B passa para A no passo seguinte. Afeta ADD…OR m, LDA, CPN, LDN, KEY,
   STAT1, STAT2 e IN1, que ganham um passo cada. O gerador de microcódigo recusa
   pulso com AI ou II no mesmo passo, e pulso com RO e BK.
3. **Oscilador com R1 de 3,3 kΩ** (era 2,2 kΩ). Com a histerese mínima do 74HC14,
   o potenciômetro no mínimo chegaria a 23 mil passos/s, e o LCD só acompanha
   20 mil. Agora são no máximo 8,4 mil típicos e 15,5 mil no pior caso.
4. **Guia de montagem:** uma perna por furo, e cada etapa da placa já fica
   ligada sem as seguintes.

## O que só a bancada mostra

- **Solda fria e mau contato** são a causa número um de defeito. Confira cada
  solda com lupa, empurre cada chip até o fim no soquete e use fio rígido (o
  cabo de rede da lista).
- **Atraso mínimo dos chips:** os datasheets não garantem tempos mínimos. As
  regras acima tiram as corridas conhecidas, e o resto do projeto troca sinais
  com 12 µs de folga ou mais.
- **Módulo LCD:** contraste (trimpot) e luz de fundo. Alguns módulos já têm
  resistor para a luz; se ela ficar fraca, o R5/R6 de 47 Ω pode virar um jumper.
- **Fonte:** 5 V de 2 A. Meça 4,75 a 5,25 V nos trilhos de todas as fileiras
  com tudo ligado.

## Roteiro de bancada

Você precisa de um multímetro e de uma sonda: um LED em série com um resistor
de 1 kΩ, com a outra ponta no GND. O LED acende em nível alto. Monte na ordem
das etapas da aba "Placa 20×30" do guia de montagem e só passe adiante quando
a etapa funcionar: os fios de cada etapa deixam as peças já soldadas ligadas
entre si (`hardware/definitiva.py` confere isso), e os chips das etapas
seguintes ficam fora dos soquetes.

0. **EEPROMs.** Grave as 6 com `gravador/gravar.py` (ele grava e confere) e
   etiquete cada uma: U6/U7 microcódigo, U12 sistema, U13 programas, U17/U18 ALU.
1. **Alimentação, sem chips.** Solde os trilhos, os capacitores e a fonte. Meça
   5 V entre + e − em todas as fileiras. Com a fonte
   desligada, não pode haver continuidade entre + e −.
2. **Relógio, só U1 e U2.** Chave em "passo". Aperte reset: QA e QB
   (U2 pinos 5 e 9) ficam baixos. Cada aperto do botão de passo avança
   QA QB em 00 → 10 → 11 → 01 → 00. Em "auto", com o potenciômetro no máximo
   (mais lento), a sonda em QA pisca rápido ou fica meio acesa, o que é normal.
3. **Controle (microcódigo, banco, L).** Encaixe U3 a U9, a RN1 e a RN2. Sem as EEPROMs
   de programa, o barramento fica em 0xFF pelos pull-ups: toda instrução lida é
   0xFF, que só passa adiante (busca e fim: 2 passos). Em "passo", o contador
   de passo (U4 pinos 14 e 13) vai a 1 e volta a 0 a cada 8 apertos.
4. **Programa (PC, EEPROMs de programa e LCD principal).** Em "passo", com reset,
   o PC (U10/U11 pinos 14 a 11) começa em 0. No emulador, use "Reiniciar" e
   "Pulso": cada Pulso do emulador corresponde a 4 apertos do botão. A
   sonda nos pinos do PC deve mostrar os mesmos valores do emulador (os 3
   primeiros bytes de todo banco são um LJMP para a partida, que sai do banco
   que estiver no registrador ao ligar).
5. **RAM, registradores e ALU (LCD de RAM, B, saída de A, ALU, A, flags).** Com tudo
   encaixado e a chave em "passo", ajuste os dois contrastes até ver os
   quadradinhos em linhas alternadas. Passe para "auto" e aperte reset: deve
   aparecer o menu na tela e, no LCD de RAM, os 8 caracteres das variáveis do
   sistema no fim da linha 4.
6. **Teclado e som.** Solde as chaves, os diodos, as barras, o R7 e os fios do
   disco piezo. Ao apertar reset, o buzzer dá um bipe curto, e cada tecla nova
   dá um clique. No menu, as setas movem a seleção. Rode o
   Teste da RAM e a Calculadora.

Se uma etapa falhar, compare com o emulador em "Pulso", pino por pino, no ponto
onde os dois se separam, e confira os fios daquele chip na lista do guia de
montagem (busca na aba "Placa 20×30").
