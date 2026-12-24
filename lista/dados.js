// Lista de compras do PC 74xx. Preços conferidos em 23/12/2026.
// Mult e Proesi: preço no PIX. Eletrodex: preço do anúncio. Cada chip na loja mais barata das três.
// est: true = estimativa (loja não conferida).
self.LISTA = {
  lojas: {
    mult: { nome: 'Mult Comercial', site: 'https://www.multcomercial.com.br/' },
    proesi: { nome: 'Proesi', site: 'https://proesi.com.br/', obs: 'pedido mínimo de R$ 50' },
    eletrodex: { nome: 'Eletrodex', site: 'https://www.eletrodex.net/' },
    ml: { nome: 'Mercado Livre', site: 'https://www.mercadolivre.com.br/10x-protoboard-breadboard-de-830-pontos-furos-arduino-pic/p/MLB2089910974', obs: 'confira o frete' },
    outros: { nome: 'Shopee ou loja de materiais', site: '' },
  },
  itens: [
    // ---- Chips (Mult) ----
    ['mult', 'chips', 'X28C256P-15 (EEPROM 32 KB)', 6, 8.10, 'sistema, programas, 3 de microcódigo e teclado'],
    ['mult', 'chips', '74HC132 (4 NAND Schmitt)', 8, 1.44, '6 na ALU, relógio e teclado'],
    ['mult', 'chips', '74HC386 (4 XOR)', 6, 2.88, 'ALU'],
    ['mult', 'chips', '74HC253 (2 seletores 4→1)', 4, 1.44, 'saída da ALU no barramento'],
    ['mult', 'chips', '74HC393 (2 contadores de 4 bits)', 2, 2.03, 'fases e passo; varredura do teclado'],
    ['mult', 'chips', '74HCT05 (6 inversores coletor aberto)', 2, 1.62, 'detector de zero'],
    ['mult', 'chips', '74HCT574 (registrador 3-state)', 1, 3.15, 'registrador de retorno L'],
    ['mult', 'chips', '74LS251 (seletor 8→1)', 1, 3.06, 'teclado'],
    ['mult', 'chips', '74LS279 (4 travas SR)', 1, 2.07, 'botões sem repique'],
    ['mult', 'chips', '74LS156 (decodificador coletor aberto)', 1, 1.98, 'linhas do teclado'],
    // ---- Montagem (Mult) ----
    ['mult', 'montagem', 'Fonte 5 V 2 A com plugue P4', 1, 21.33, 'o PC consome cerca de 0,6 A'],
    ['mult', 'montagem', 'Adaptador P4 fêmea para borne', 1, 3.06, 'liga a fonte no barramento de alimentação'],
    ['mult', 'montagem', 'Kit 40 jumpers macho-macho 20 cm', 1, 11.07, 'teclado e gravador'],
    ['mult', 'montagem', 'Kit 40 jumpers macho-fêmea 20 cm', 1, 11.07, 'LCDs: 16 por tela, da barra de pinos à protoboard', true],
    ['mult', 'montagem', 'Barra de pinos macho 1×40', 2, 1.62, 'soldar nos LCDs e no teclado'],
    ['mult', 'montagem', 'Placa padrão ilhada 10×10 cm', 2, 10.80, 'base do teclado (2 lado a lado)'],
    // ---- Passivos (Mult) ----
    ['mult', 'passivos', 'Capacitor cerâmico 100 nF', 50, 0.23, 'um ao lado de cada chip e LCD'],
    ['mult', 'passivos', 'Capacitor eletrolítico 100 µF 16 V', 12, 0.25, 'um por protoboard'],
    ['mult', 'passivos', 'Capacitor eletrolítico 470 µF 16 V', 1, 0.40, 'entrada da fonte'],
    ['mult', 'passivos', 'Capacitor eletrolítico 10 µF', 2, 0.25, 'relógio lento e reset'],
    ['mult', 'passivos', 'Capacitor poliéster 10 nF', 2, 0.40, 'relógio rápido'],
    ['mult', 'passivos', 'Rede resistiva 9 pinos 1 kΩ', 6, 0.85, 'LEDs (8 por rede)'],
    ['mult', 'passivos', 'Rede resistiva 9 pinos 10 kΩ', 2, 0.85, 'pull-ups do barramento e do teclado'],
    ['mult', 'passivos', 'Resistor 1/4 W (10 kΩ ×10, 1 kΩ ×10, 100 kΩ ×2)', 22, 0.05, 'botões, Shift/Fn, relógio'],
    ['mult', 'passivos', 'Trimpot vertical mini 10 kΩ', 2, 2.00, 'contraste dos LCDs'],
    ['mult', 'passivos', 'Trimpot vertical com botão 100 kΩ', 1, 3.60, 'velocidade do relógio'],
    ['mult', 'passivos', 'LED 3 mm difuso', 50, 0.20, 'barramento, A, B, PC, IR, flags e passo'],
    ['mult', 'passivos', 'Chave táctil 6×6 mm', 6, 0.27, 'pulso, reset, rodar/pausar'],
    ['mult', 'passivos', 'Chave deslizante', 2, 1.35, 'liga/desliga e relógio manual/automático'],
    // ---- Proesi ----
    ['proesi', 'chips', '74HCT377 (registrador de 8 bits)', 6, 1.41, 'A, B, IR, flags e 2 de banco; HCT no lugar do HC, funciona igual'],
    ['proesi', 'chips', '74HCT74 (2 flip-flops D)', 2, 2.49, 'fases do relógio e tecla pronta'],
    ['proesi', 'chips', '74HC161 (contador de 4 bits)', 3, 1.67, 'contador de programa e contador de passos; HC no lugar do LS'],
    ['proesi', 'chips', '74LS241 (buffer 3-state)', 1, 0.90, 'A no barramento'],
    ['proesi', 'chips', '74HC595 (registrador de deslocamento)', 2, 1.39, 'gravador TommyPROM'],
    ['proesi', 'telas', 'LCD 20×4 2004A azul', 1, 65.82, 'tela principal'],
    ['proesi', 'telas', 'LCD 20×4 2004A verde', 1, 63.39, 'tela de RAM'],
    ['proesi', 'gravador', 'Soquete ZIF 28 pinos', 1, 18.51, 'gravador das EEPROMs'],
    // ---- Eletrodex ----
    ['eletrodex', 'chips', 'SN74LS139AN (2 decodificadores 2→4)', 1, 0.87, '4 fases do relógio'],
    ['eletrodex', 'gravador', 'Arduino Nano', 1, 52.74, 'gravador das EEPROMs (programa em gravador/); confira se vem cabo USB'],
    ['eletrodex', 'montagem', 'Kit 140 jumpers rígidos em U', 1, 28.43, 'ligações curtas entre pinos vizinhos'],
    // ---- Mercado Livre ----
    ['ml', 'montagem', 'Kit 10 protoboards 830 pontos', 1, 95.00, '8 com chips, 1 de barramento e LEDs, 1 do gravador'],
    // ---- Outros ----
    ['outros', 'montagem', 'Cabo de rede CAT5e rígido (sólido), 10 m', 1, 25.00, '80 m de fio em 8 cores; não use patch cord, que é flexível', true],
    ['outros', 'teclado', 'Switches (Shopee)', 40, 1.00, '38 teclas + 2 de reserva', true],
  ],
  reserva: [
    ['X28C256P-15 (Mult)', 1, 8.10], ['74HC386 (Mult)', 1, 2.88], ['74HCT377 (Proesi)', 1, 1.41], ['74HC132 (Mult)', 1, 1.44], ['74HC253 (Mult)', 1, 1.44],
  ],
};
