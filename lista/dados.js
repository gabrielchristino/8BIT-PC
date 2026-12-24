// Lista de compras do PC 74xx mini (com o LCD de RAM). Preços conferidos em 23/12/2026; os chips, todos na Mult, em 24/12/2026 (os marcados com est: estimativa).
// Mult e Proesi: preço no PIX. Todos os chips e o Nano na Mult, para juntar o frete.
// est: true = estimativa (loja não conferida).
self.LISTA = {
  lojas: {
    mult: { nome: 'Mult Comercial', site: 'https://www.multcomercial.com.br/' },
    proesi: { nome: 'Proesi', site: 'https://proesi.com.br/', obs: 'pedido mínimo de R$ 50' },
    ml: { nome: 'Mercado Livre', site: 'https://www.mercadolivre.com.br/10x-protoboard-breadboard-de-830-pontos-furos-arduino-pic/p/MLB2089910974', obs: 'confira o frete' },
    outros: { nome: 'Shopee ou loja de materiais', site: '' },
  },
  itens: [
    // ---- Chips (Mult) ----
    ['mult', 'chips', 'X28C256P-15 (EEPROM 32 KB)', 6, 8.10, '2 de programa (sistema e novos), 2 de microcódigo e 2 da ALU'],
    ['mult', 'chips', '74HCT574 (registrador 3-state)', 1, 3.15, 'registrador de retorno L'],
    ['mult', 'chips', '74LS156 (decodificador coletor aberto)', 1, 1.98, 'linhas do teclado'],
    ['mult', 'chips', '74HC14 (6 inversores Schmitt)', 1, 3.60, 'oscilador, botões, reset e inversores'],
    ['mult', 'chips', '74HCT138 (decodificador 3→8)', 1, 4.05, 'pulsos: E dos dois LCDs, gravação da EEPROM, retorno e teclado; tem de ser HCT (a EEPROM comanda e ele não tem pull-up)'],
    ['mult', 'chips', '74HCT377 (registrador de 8 bits)', 4, 1.62, 'IR, banco, A e flags; HCT (a EEPROM comanda)'],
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
    ['mult', 'montagem', 'Kit 40 jumpers macho-fêmea 20 cm', 1, 11.07, 'LCDs: 16 por tela, da barra de pinos à protoboard (o resto dos fios é o cabo de rede)', true],
    ['mult', 'montagem', 'Barra de pinos macho 1×40', 2, 1.62, 'soldar nos dois LCDs'],
    ['mult', 'definitiva', 'Placa padrão ilhada 20×30 cm', 1, 67.50, 'para soldar o PC numa placa só, depois que ele funcionar nas protoboards'],
    ['mult', 'definitiva', 'Soquete estampado MAC14 (14 pinos)', 2, 0.81, '74HC14 e 74HCT74'],
    ['mult', 'definitiva', 'Soquete estampado MAC16 (16 pinos)', 5, 1.08, '74HCT138, 3× 74HC161 e 74LS156'],
    ['mult', 'definitiva', 'Soquete estampado MAC20 (20 pinos)', 7, 0.77, '4× 74HCT377, 74HCT574, 74HC541 e 74HC299'],
    ['mult', 'definitiva', 'Soquete torneado CPT28 (28 pinos, largo)', 6, 6.21, 'as 6 EEPROMs: o torneado aguenta tirar e pôr para regravar; não pegue o slim, que é estreito'],
    // ---- Passivos (Mult) ----
    ['mult', 'passivos', 'Capacitor cerâmico 100 nF', 30, 0.23, 'um ao lado de cada chip, mais o passo e o gravador'],
    ['mult', 'passivos', 'Capacitor eletrolítico 100 µF 16 V', 7, 0.25, 'um por protoboard'],
    ['mult', 'passivos', 'Capacitor eletrolítico 470 µF 16 V', 1, 0.40, 'entrada da fonte'],
    ['mult', 'passivos', 'Capacitor eletrolítico 10 µF', 2, 0.25, 'reset'],
    ['mult', 'passivos', 'Capacitor poliéster 10 nF', 2, 0.40, 'oscilador do relógio'],
    ['mult', 'passivos', 'Rede resistiva 9 pinos 10 kΩ', 3, 0.85, 'pull-ups do barramento (RN1) e das linhas do microcódigo que vão a chips HC (RN2), e 1 de reserva'],
    ['mult', 'passivos', 'Resistor 1/4 W (10 kΩ ×4, 100 kΩ ×2, 3,3 kΩ ×2, 47 Ω ×2)', 10, 0.05, 'relógio, botões, reset e luz dos LCDs'],
    ['mult', 'passivos', 'Trimpot vertical mini 10 kΩ', 2, 2.00, 'contraste dos LCDs'],
    ['mult', 'passivos', 'Trimpot vertical com botão 100 kΩ', 1, 3.60, 'velocidade do relógio'],
    ['mult', 'passivos', 'Chave táctil 6×6 mm', 4, 0.27, 'passo e reset (e 2 de reserva)'],
    ['mult', 'passivos', 'Chave deslizante', 2, 1.35, 'liga/desliga e relógio automático/passo'],
    ['mult', 'passivos', 'LED 5 mm vermelho e resistor de 1 kΩ', 2, 0.30, 'sonda de teste: mostra o nível lógico de um pino na bancada (hardware/REVISAO.md)', true],
    ['mult', 'passivos', 'Diodo Schottky BAT43', 40, 0.25, 'um por tecla (38 e 2 de reserva): evita curto no barramento e teclas fantasmas', true],
    // ---- Proesi ----
    ['proesi', 'telas', 'LCD 20×4 2004A azul', 1, 65.82, 'a tela'],
    ['proesi', 'telas', 'LCD 20×4 2004A verde', 1, 63.39, 'a RAM: 80 bytes na tela e 64 nas figuras (CGRAM)'],
    ['proesi', 'gravador', 'Soquete ZIF 28 pinos', 1, 18.51, 'gravador das EEPROMs'],
    // ---- Mercado Livre ----
    ['ml', 'montagem', 'Kit 10 protoboards 830 pontos', 1, 95.00, '5 do computador e 1 do gravador; sobram 4 (um kit de 6 também serve)'],
    // ---- Outros ----
    ['outros', 'montagem', 'Cabo de rede CAT5e rígido (sólido), 5 m', 2, 15.00, 'cada um dá 40 m de fio em 8 cores: um para as protoboards e o gravador, outro para a placa definitiva (uns 27 m); não use patch cord, que é flexível', true],
    ['outros', 'teclado', 'Switches mecânicos padrão MX, 3 pinos (Shopee)', 40, 1.20, '38 teclas + 2 de reserva; soldados na placa definitiva (os de 5 pinos também servem: corte os 2 pinos de plástico)', true],
    ['outros', 'teclado', 'Teclas (keycaps) MX, perfil baixo ou em branco (Shopee)', 40, 0.90, 'uma por switch; dá para escrever as letras ou imprimir em 3D', true],
    ['outros', 'teclado', 'Brocas de 4 mm e 1,5 mm', 1, 12.00, 'para os furos do centro e do pino do diodo de cada switch', true],
  ],
};
