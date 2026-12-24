// Lista de compras do PC 74xx mini (com o LCD de RAM). Preços conferidos em 23/12/2026 e o 74HCT299 em 24/12/2026 (os marcados com est: estimativa).
// Mult e Proesi: preço no PIX. Eletrodex: preço do anúncio. Cada chip na loja mais barata das três.
// est: true = estimativa (loja não conferida).
self.LISTA = {
  lojas: {
    mult: { nome: 'Mult Comercial', site: 'https://www.multcomercial.com.br/' },
    proesi: { nome: 'Proesi', site: 'https://proesi.com.br/', obs: 'pedido mínimo de R$ 50' },
    eletrodex: { nome: 'Eletrodex', site: 'https://www.eletrodex.net/' },
    tigger: { nome: 'Tiggercomp', site: 'https://tiggercomp.com.br/novaloja2/74hct299', obs: 'só o 74HCT299, que a Mult não tem' },
    ml: { nome: 'Mercado Livre', site: 'https://www.mercadolivre.com.br/10x-protoboard-breadboard-de-830-pontos-furos-arduino-pic/p/MLB2089910974', obs: 'confira o frete' },
    outros: { nome: 'Shopee ou loja de materiais', site: '' },
  },
  itens: [
    // ---- Chips (Mult) ----
    ['mult', 'chips', 'X28C256P-15 (EEPROM 32 KB)', 6, 8.10, '2 de programa (sistema e novos), 2 de microcódigo e 2 da ALU'],
    ['mult', 'chips', '74HCT574 (registrador 3-state)', 1, 3.15, 'registrador de retorno L'],
    ['mult', 'chips', '74LS156 (decodificador coletor aberto)', 1, 1.98, 'linhas do teclado'],
    ['mult', 'chips', '74HC14 (6 inversores Schmitt)', 1, 1.20, 'oscilador, botões, reset e inversores', true],
    ['mult', 'chips', '74HCT138 (decodificador 3→8)', 1, 1.50, 'pulsos: E dos dois LCDs, gravação da EEPROM, retorno e teclado; tem de ser HCT (a EEPROM comanda)', true],
    ['mult', 'chips', '74HCT541 (8 buffers 3-state)', 1, 2.50, 'A no barramento; tem de ser HCT (a EEPROM comanda)', true],
    // ---- Montagem (Mult) ----
    ['mult', 'montagem', 'Fonte 5 V 2 A com plugue P4', 1, 21.33, 'o PC consome cerca de 0,4 A (as duas luzes dos LCDs são a maior parte)'],
    ['mult', 'montagem', 'Adaptador P4 fêmea para borne', 1, 3.06, 'liga a fonte no barramento de alimentação'],
    ['mult', 'montagem', 'Kit 40 jumpers macho-macho 20 cm', 1, 11.07, 'teclado e gravador'],
    ['mult', 'montagem', 'Kit 40 jumpers macho-fêmea 20 cm', 1, 11.07, 'LCDs: 16 por tela, da barra de pinos à protoboard', true],
    ['mult', 'montagem', 'Barra de pinos macho 1×40', 2, 1.62, 'soldar nos LCDs e no teclado'],
    ['mult', 'montagem', 'Placa padrão ilhada 10×10 cm', 2, 10.80, 'base do teclado (2 lado a lado)'],
    // ---- Passivos (Mult) ----
    ['mult', 'passivos', 'Capacitor cerâmico 100 nF', 30, 0.23, 'um ao lado de cada chip, mais o passo e o gravador'],
    ['mult', 'passivos', 'Capacitor eletrolítico 100 µF 16 V', 7, 0.25, 'um por protoboard'],
    ['mult', 'passivos', 'Capacitor eletrolítico 470 µF 16 V', 1, 0.40, 'entrada da fonte'],
    ['mult', 'passivos', 'Capacitor eletrolítico 10 µF', 2, 0.25, 'reset'],
    ['mult', 'passivos', 'Capacitor poliéster 10 nF', 2, 0.40, 'oscilador do relógio'],
    ['mult', 'passivos', 'Rede resistiva 9 pinos 10 kΩ', 2, 0.85, 'pull-ups do barramento'],
    ['mult', 'passivos', 'Resistor 1/4 W (10 kΩ ×4, 100 kΩ ×2, 3,3 kΩ ×2, 47 Ω ×2)', 10, 0.05, 'relógio, botões, reset e luz dos LCDs'],
    ['mult', 'passivos', 'Trimpot vertical mini 10 kΩ', 2, 2.00, 'contraste dos LCDs'],
    ['mult', 'passivos', 'Trimpot vertical com botão 100 kΩ', 1, 3.60, 'velocidade do relógio'],
    ['mult', 'passivos', 'Chave táctil 6×6 mm', 4, 0.27, 'passo e reset (e 2 de reserva)'],
    ['mult', 'passivos', 'Chave deslizante', 2, 1.35, 'liga/desliga e relógio automático/passo'],
    ['mult', 'passivos', 'LED 5 mm vermelho e resistor de 1 kΩ', 2, 0.30, 'sonda de teste: mostra o nível lógico de um pino na bancada (hardware/REVISAO.md)', true],
    ['mult', 'passivos', 'Diodo Schottky BAT43', 40, 0.25, 'um por tecla (38 e 2 de reserva): evita curto no barramento e teclas fantasmas', true],
    // ---- Proesi ----
    ['proesi', 'chips', '74HCT377 (registrador de 8 bits)', 4, 1.41, 'IR, banco, A e flags'],
    ['proesi', 'chips', '74HCT74 (2 flip-flops D)', 1, 2.49, 'fases do relógio'],
    ['proesi', 'chips', '74HCT161 (contador de 4 bits)', 3, 2.20, 'passo e contador de programa (2); tem de ser HCT (a EEPROM comanda)', true],
    ['proesi', 'chips', '74HC595 (registrador de deslocamento)', 2, 1.39, 'gravador das EEPROMs'],
    ['proesi', 'telas', 'LCD 20×4 2004A azul', 1, 65.82, 'a tela'],
    ['proesi', 'telas', 'LCD 20×4 2004A verde', 1, 63.39, 'a RAM: 80 bytes na tela e 64 nas figuras (CGRAM)'],
    ['proesi', 'gravador', 'Soquete ZIF 28 pinos', 1, 18.51, 'gravador das EEPROMs'],
    // ---- Eletrodex ----
    ['eletrodex', 'gravador', 'Arduino Nano', 1, 52.74, 'gravador das EEPROMs (programa em gravador/); confira se vem cabo USB'],
    ['eletrodex', 'montagem', 'Kit 140 jumpers rígidos em U', 1, 28.43, 'ligações curtas entre pinos vizinhos'],
    // ---- Tiggercomp ----
    ['tigger', 'chips', '74HCT299 (registrador universal 3-state)', 1, 2.48, 'registrador B: guarda o byte lido do LCD de RAM; HCT (a EEPROM comanda). Confira o T no chip'],
    // ---- Mercado Livre ----
    ['ml', 'montagem', 'Kit 10 protoboards 830 pontos', 1, 95.00, '5 do computador e 1 do gravador; sobram 4 (um kit de 6 também serve)'],
    // ---- Outros ----
    ['outros', 'montagem', 'Cabo de rede CAT5e rígido (sólido), 5 m', 1, 15.00, '40 m de fio em 8 cores; não use patch cord, que é flexível', true],
    ['outros', 'teclado', 'Switches (Shopee)', 40, 1.00, '38 teclas + 2 de reserva', true],
  ],
  reserva: [
    ['X28C256P-15 (Mult)', 1, 8.10], ['74HCT377 (Proesi)', 1, 1.41], ['74HCT161 (Proesi)', 1, 2.20],
  ],
};
