// Lista de compras do PC 74xx mini (com o LCD de RAM). Preços conferidos nas sacolas da Mult e da Proesi em 24/12/2026.
// Mult e Proesi: preço no PIX. Todos os chips e o Nano na Mult, para juntar o frete.
// est: true = estimativa (loja não conferida).
self.LISTA = {
  lojas: {
    mult: { nome: 'Mult Comercial', site: 'https://www.multcomercial.com.br/' },
    proesi: { nome: 'Proesi', site: 'https://proesi.com.br/', obs: 'pedido mínimo de R$ 50' },
    ml: { nome: 'Mercado Livre (segunda compra: tela gráfica)', site: 'https://www.mercadolivre.com.br/', obs: 'a Mult não tem o ST7920 (só o Winstar com KS0108, e indisponível)' },
    outros: { nome: 'Shopee ou loja de materiais', site: '' },
  },
  itens: [
    // ---- Chips (Mult) ----
    ['mult', 'chips', 'X28C256P-15 (EEPROM 32 KB)', 6, 8.10, '2 de programa (sistema e novos), 2 de microcódigo e 2 da ALU'],
    ['mult', 'chips', '74HCT574 (registrador 3-state)', 1, 3.15, 'registrador de retorno L'],
    ['mult', 'chips', '74LS156 (decodificador coletor aberto)', 1, 1.98, 'linhas do teclado'],
    ['mult', 'chips', '74HC14 (6 inversores Schmitt)', 1, 3.60, 'oscilador, botões, reset e inversores'],
    ['mult', 'chips', '74HCT138 (decodificador 3→8)', 1, 4.05, 'pulsos: E dos dois LCDs, gravação da EEPROM, retorno e teclado; tem de ser HCT (a EEPROM comanda e ele não tem pull-up)'],
    ['mult', 'chips', '74HCT74 (2 flip-flops D)', 1, 3.24, 'fases do relógio'],
    ['mult', 'chips', '74HC161 (contador de 4 bits)', 3, 1.08, 'passo e contador de programa (2); HC ou HCT servem (pull-up na RN2)'],
    ['mult', 'chips', '74HC541 (8 buffers 3-state)', 1, 3.24, 'A no barramento; HC ou HCT servem (pull-up na RN2)'],
    ['mult', 'chips', '74HC299 (registrador universal 3-state)', 1, 2.88, 'registrador B: guarda o byte lido do LCD de RAM; HC ou HCT servem (pull-up na RN2)'],
    ['mult', 'chips', '74HC595 (registrador de deslocamento)', 2, 2.52, 'gravador das EEPROMs'],
    // ---- Reserva (Mult): 1 EEPROM e 1 de cada chip lógico ----
    ['mult', 'reserva', 'X28C256P-15', 1, 8.10, 'reserva'],
    ['mult', 'reserva', '74HCT377', 1, 1.62, 'reserva'],
    ['mult', 'reserva', '74HC161', 1, 1.08, 'reserva'],
    ['mult', 'reserva', '74HCT138', 1, 4.05, 'reserva'],
    ['mult', 'reserva', '74HCT74', 1, 3.24, 'reserva'],
    ['mult', 'reserva', '74HC541', 1, 3.24, 'reserva'],
    ['mult', 'reserva', '74HC299', 1, 2.88, 'reserva'],
    ['mult', 'reserva', '74HCT574', 1, 3.15, 'reserva'],
    ['mult', 'reserva', '74HC14', 1, 3.60, 'reserva'],
    ['mult', 'reserva', '74LS156', 1, 1.98, 'reserva'],
    // ---- Montagem (Mult) ----
    ['mult', 'gravador', 'Arduino Nano V3 com cabo USB', 1, 82.80, 'gravador das EEPROMs (programa em gravador/)'],
    ['mult', 'montagem', 'Fonte 5 V 2 A com plugue P4', 1, 21.33, 'o PC consome cerca de 0,4 A (as duas luzes dos LCDs são a maior parte)'],
    ['mult', 'montagem', 'Adaptador P4 fêmea para borne', 1, 3.06, 'liga a fonte no barramento de alimentação'],
    ['mult', 'montagem', 'Protoboard 830 pontos MB-102', 2, 15.84, 'uma para o gravador das EEPROMs; a outra para testar cada parte antes de soldar (o PC vai direto para a placa definitiva)'],
    ['mult', 'montagem', 'Kit 40 jumpers fêmea-fêmea 20 cm', 1, 8.64, 'LCDs: 16 por tela, da barra de pinos do LCD à da placa (a tela fica por cima, em apoios impressos em 3D); sobram para os testes'],
    ['mult', 'montagem', 'Barra de pinos macho 1×40', 2, 1.62, '16 em cada LCD e 16 na placa para cada LCD'],
    ['mult', 'definitiva', 'Placa padrão ilhada 20×30 cm', 1, 67.50, 'o PC inteiro, com o teclado, soldado numa placa só'],
    ['mult', 'definitiva', 'Soquete estampado MAC14 (14 pinos)', 2, 0.81, '74HC14 e 74HCT74'],
    ['mult', 'definitiva', 'Soquete estampado MAC16 (16 pinos)', 5, 1.08, '74HCT138, 3× 74HC161 e 74LS156'],
    ['mult', 'definitiva', 'Soquete estampado MAC20 (20 pinos)', 7, 0.77, '4× 74HCT377, 74HCT574, 74HC541 e 74HC299'],
    ['mult', 'definitiva', 'Soquete torneado CPT28 (28 pinos, largo)', 7, 6.21, 'as 6 EEPROMs e mais 1 fixo na protoboard do gravador, para receber a EEPROM sem entortar as pernas; o torneado aguenta tirar e pôr para regravar; não pegue o slim, que é estreito'],
    // ---- Passivos (Mult) ----
    ['mult', 'passivos', 'Capacitor cerâmico 100 nF', 30, 0.23, 'um ao lado de cada chip, mais o passo e o gravador'],
    ['mult', 'passivos', 'Capacitor eletrolítico 100 µF 16 V', 7, 0.25, 'um por bloco do circuito, espalhados pela placa, e um no gravador'],
    ['mult', 'passivos', 'Capacitor eletrolítico 470 µF 16 V', 1, 0.72, 'entrada da fonte'],
    ['mult', 'passivos', 'Capacitor eletrolítico 10 µF 25 V', 2, 0.27, 'reset'],
    ['mult', 'passivos', 'Capacitor poliéster 10 nF 63 V', 2, 0.41, 'oscilador do relógio'],
    ['mult', 'passivos', 'Rede resistiva 9 pinos 10 kΩ', 3, 2.25, 'pull-ups do barramento (RN1) e das linhas do microcódigo que vão a chips HC (RN2), e 1 de reserva'],
    ['mult', 'passivos', 'Resistor 1/4 W (10 kΩ ×4, 100 kΩ ×2, 3,3 kΩ ×2, 47 Ω ×2)', 10, 0.05, 'relógio, botões, reset e luz dos LCDs; os 2 de 10 kΩ que sobravam viram R8 e R9 da tela gráfica'],
    ['mult', 'passivos', 'Trimpot vertical mini 10 kΩ', 1, 3.24, 'contraste de um LCD (a Mult só tinha 1)'],
    ['mult', 'passivos', 'Trimpot 3296W 10 kΩ (25 voltas)', 1, 2.34, 'contraste do outro LCD; pinos em linha, cabe na furação'],
    ['mult', 'passivos', 'Trimpot vertical mini 100 kΩ', 1, 1.80, 'velocidade do relógio (não havia o de 100 kΩ com botão; gira com chave de fenda ou um botão impresso em 3D)'],
    ['mult', 'passivos', 'Chave táctil 6×6 mm', 4, 0.27, 'passo e reset (e 2 de reserva)'],
    ['mult', 'passivos', 'Chave deslizante', 2, 1.35, 'liga/desliga e relógio automático/passo'],
    ['mult', 'passivos', 'Kit 32 LEDs difusos 5 mm (4 cores)', 1, 10.80, 'sondas de teste: 8 LEDs na protoboard de teste mostram um byte inteiro (o barramento, o PC, uma saída)'],
    ['mult', 'passivos', 'Resistor 1 kΩ 1/4 W', 11, 0.05, 'um por LED de teste e um no buzzer (R7)'],
    ['mult', 'passivos', 'Transdutor disco de piezo 20 mm com fios soldados (03-170)', 1, 1.44, 'o buzzer: colado na placa com fita dupla face; a instrução BIP faz um clique, e num laço vira um tom'],
    ['mult', 'passivos', 'Diodo Schottky BAT43', 40, 0.90, 'um por tecla (38 e 2 de reserva): evita curto no barramento e teclas fantasmas'],
    ['mult', 'teclado', 'Chave táctil 12×12×8,5 mm, 4 terminais (KFC-A06)', 40, 0.81, '38 teclas + 2 de reserva; cai direto na furação da placa definitiva. Capas: opcionais, impressas em 3D (a Mult não vende)'],
    // ---- Proesi ----
    ['proesi', 'telas', 'LCD 20×4 2004A azul', 1, 65.82, 'a tela'],
    ['proesi', 'telas', 'LCD 20×4 2004A verde', 1, 63.39, 'a RAM: 80 bytes na tela e 64 nas figuras (CGRAM)'],
    ['proesi', 'chips', '74HCT377 (registrador de 8 bits)', 4, 1.41, 'IR, banco, A e flags; HCT (a EEPROM comanda). A Mult só tinha 1 (a reserva)'],
    // ---- Mercado Livre: tela gráfica (segunda compra, 27/12/2026) ----
    ['ml', 'grafica', 'Display LCD gráfico 128×64 com ST7920 (12864B, 20 pinos, azul)', 1, 50.99, 'a tela gráfica opcional; no anúncio tem de estar escrito ST7920 ou ter o pino 15 marcado PSB. O HG1286416-B não serve (é KS0108)'],
    ['ml', 'grafica', 'Transistor NPN BC547 (ou BC548, 2N3904, BC337)', 2, 0.50, 'Q1: inverte o pulso Y7 do 74HCT138 para o E da tela (e 1 de reserva); costuma vir em pacote de 10', true],
    ['ml', 'grafica', 'Kit 40 jumpers fêmea-fêmea 20 cm', 1, 12.00, 'os 20 fios da barra J_LCD3 até a tela, que fica em cima da placa entre as duas LCDs (dos 40 da primeira compra, as duas LCDs usam 32)', true],
    ['ml', 'grafica', 'Barra de pinos macho 1×40', 1, 3.00, '20 na placa (J_LCD3) e 20 na tela, se ela vier sem; sobram 16 da primeira compra', true],
    // ---- Outros ----
    // Fio rígido: cabo de rede CAT5e sólido (uns 5 m = 40 m de fio em 8 cores; a placa usa uns 27 m), que você já tem.
  ],
};
