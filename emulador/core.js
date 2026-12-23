// Núcleo do emulador do PC de portas lógicas.
// Emula o hardware no nível do microcódigo: cada pulso de relógio executa um
// passo, com os mesmos sinais de controle que as EEPROMs vão gerar.
(function (root) {
  'use strict';

  // ---------------------------------------------------------------------
  // Sinais de controle: 24 bits = 3 EEPROMs de microcódigo (D0-D7 de cada)
  // ---------------------------------------------------------------------
  const SIGNALS = [
    // EEPROM 0
    ['HLT', 'Para o relógio'],
    ['RO', 'EEPROM de programa → barramento'],
    ['AO', 'Registrador A → barramento'],
    ['EO', 'Saída da ALU → barramento'],
    ['KO', 'Tecla → barramento (e apaga "tecla pronta")'],
    ['LO', 'Registrador de retorno L → barramento'],
    ['AI', 'Barramento → registrador A'],
    ['BI', 'Barramento → registrador B'],
    // EEPROM 1
    ['II', 'Barramento → registrador de instrução'],
    ['J', 'Barramento → contador de programa (salto)'],
    ['CE', 'Contador de programa + 1'],
    ['BKI', 'Barramento → banco pendente'],
    ['FI', 'Grava as flags C e Z'],
    ['LI', 'Contador de programa → registrador L'],
    ['SU', 'ALU subtrai (inverte B)'],
    ['CC', 'Carry de entrada vem da flag C'],
    // EEPROM 2
    ['OP0', 'Operação da ALU, bit 0'],
    ['OP1', 'Operação da ALU, bit 1'],
    ['E1', 'Pulso de enable do LCD principal'],
    ['E2', 'Pulso de enable do LCD de RAM'],
    ['RS', 'LCD: 0 = comando, 1 = dado'],
    ['RW', 'LCD: 0 = escreve, 1 = lê'],
    ['SR', 'Fim da instrução (zera o passo)'],
    ['WR', 'Grava o barramento na EEPROM de programa (pulso /WE)'],
  ];
  const S = {};
  SIGNALS.forEach(([n], i) => { S[n] = 1 << i; });

  function sig(list) {
    return list.split(/\s+/).filter(Boolean).reduce((acc, n) => {
      if (!(n in S)) throw new Error('Sinal desconhecido: ' + n);
      return acc | S[n];
    }, 0);
  }

  // ---------------------------------------------------------------------
  // Conjunto de instruções
  // args: n = número imediato, m = endereço de memória (comando do LCD de RAM),
  //       a = endereço no banco, b = número do banco
  // ---------------------------------------------------------------------
  const FETCH = 'RO II CE';
  const VECTOR = 3; // bytes reservados no começo de cada banco para o vetor de partida
  const L2CMD = 'RO E2 CE';
  const ISA = [];
  function I(m, args, steps, desc) {
    ISA.push({ op: ISA.length, m, args, steps, desc });
  }

  I('NOP', [], ['SR'], 'Não faz nada');
  I('HLT', [], ['HLT'], 'Para o computador');
  I('LDI', ['n'], ['RO AI CE SR'], 'A ← n');
  I('LDB', ['n'], ['RO BI CE SR'], 'B ← n');
  I('LDA', ['m'], [L2CMD, 'E2 RS RW AI SR'], 'A ← memória[m]');
  I('STA', ['m'], [L2CMD, 'AO E2 RS SR'], 'memória[m] ← A');
  const aluMem = (m, extra, desc) => I(m, ['m'], [L2CMD, 'E2 RS RW BI', 'EO AI FI ' + extra + ' SR'], desc);
  aluMem('ADD', '', 'A ← A + memória[m]');
  aluMem('ADC', 'CC', 'A ← A + memória[m] + C');
  aluMem('SUB', 'SU', 'A ← A − memória[m]');
  aluMem('SBC', 'SU CC', 'A ← A − memória[m] − (1 − C)');
  aluMem('XOR', 'OP0', 'A ← A xor memória[m]');
  aluMem('NAND', 'OP1', 'A ← not (A and memória[m])');
  I('CMP', ['m'], [L2CMD, 'E2 RS RW BI', 'EO SU FI SR'], 'Compara A com memória[m] (só flags)');
  const aluImm = (m, extra, desc) => I(m, ['n'], ['RO BI CE', 'EO AI FI ' + extra + ' SR'], desc);
  aluImm('ADI', '', 'A ← A + n');
  aluImm('ACI', 'CC', 'A ← A + n + C');
  aluImm('SUI', 'SU', 'A ← A − n');
  aluImm('SCI', 'SU CC', 'A ← A − n − (1 − C)');
  aluImm('XRI', 'OP0', 'A ← A xor n');
  aluImm('NDI', 'OP1', 'A ← not (A and n)');
  I('CPI', ['n'], ['RO BI CE', 'EO SU FI SR'], 'Compara A com n (só flags)');
  const aluB = (m, extra, desc) => I(m, [], ['EO AI FI ' + extra + ' SR'], desc);
  aluB('ADB', '', 'A ← A + B');
  aluB('SBB', 'SU', 'A ← A − B');
  aluB('XRB', 'OP0', 'A ← A xor B');
  aluB('NDB', 'OP1', 'A ← not (A and B)');
  I('CPB', [], ['EO SU FI SR'], 'Compara A com B (só flags)');
  I('TAB', [], ['AO BI SR'], 'B ← A');
  I('TBA', [], ['EO AI OP0 OP1 SR'], 'A ← B (pela ALU)');
  I('ASL', [], ['AO BI', 'EO AI FI SR'], 'A ← A × 2 (C = bit que saiu); B ← A antigo');
  I('ROL', [], ['AO BI', 'EO AI FI CC SR'], 'A ← A × 2 + C; B ← A antigo');
  I('NOT', [], ['AO BI', 'EO AI FI OP1 SR'], 'A ← not A; B ← A antigo');
  // LCD de RAM (LCD 2): o contador de endereço do próprio LCD é o ponteiro
  I('PTR', [], ['AO E2 SR'], 'Ponteiro da RAM ← A (A é um comando: 0x80|endereço ou 0x40|endereço)');
  I('LDN', [], ['E2 RS RW AI SR'], 'A ← memória[ponteiro]; ponteiro avança');
  I('STN', [], ['AO E2 RS SR'], 'memória[ponteiro] ← A; ponteiro avança');
  I('STNI', ['n'], ['RO E2 RS CE SR'], 'memória[ponteiro] ← n; ponteiro avança');
  I('CMD2', ['n'], [L2CMD + ' SR'], 'Envia o comando n ao LCD de RAM');
  I('STAT2', [], ['E2 RW AI SR'], 'A ← ocupado (bit 7) e ponteiro do LCD de RAM');
  // LCD principal (LCD 1)
  I('CMD1', ['n'], ['RO E1 CE SR'], 'Envia o comando n ao LCD principal');
  I('OUTC', [], ['AO E1 SR'], 'Envia A como comando ao LCD principal');
  I('OUT', [], ['AO E1 RS SR'], 'Escreve o caractere A no LCD principal');
  I('PRT', ['n'], ['RO E1 RS CE SR'], 'Escreve o caractere n no LCD principal');
  I('IN1', [], ['E1 RS RW AI SR'], 'A ← caractere sob o cursor do LCD principal; cursor avança');
  I('STAT1', [], ['E1 RW AI SR'], 'A ← ocupado (bit 7) e posição do cursor do LCD principal');
  // Teclado
  I('IN', [], ['KO AI SR'], 'A ← tecla; apaga "tecla pronta"');
  // Saltos
  I('JMP', ['a'], ['RO J SR'], 'Salta para a (no mesmo banco)');
  const jc = (m, cond, desc) => I(m, ['a'], (f) => (cond(f) ? ['RO J SR'] : ['CE SR']), desc);
  jc('JC', (f) => f.C, 'Salta se C = 1 (depois de CPI: A ≥ n)');
  jc('JNC', (f) => !f.C, 'Salta se C = 0 (depois de CPI: A < n)');
  jc('JZ', (f) => f.Z, 'Salta se Z = 1 (resultado zero / iguais)');
  jc('JNZ', (f) => !f.Z, 'Salta se Z = 0');
  jc('JK', (f) => f.K, 'Salta se há tecla pronta');
  jc('JNK', (f) => !f.K, 'Salta se não há tecla pronta');
  I('LJMP', ['b', 'a'], ['RO BKI CE', 'RO J SR'], 'Salta para outro banco');
  I('CALL', ['a'], ['RO BI CE', 'LI', 'EO J OP0 OP1 SR'], 'Chama sub-rotina (1 nível; usa B)');
  I('RET', [], ['LO J SR'], 'Volta da sub-rotina');
  // Programas gravados pelo próprio PC. Três células seguidas da RAM, a partir
  // do ponteiro do LCD de RAM: banco de destino, byte de destino, banco de volta.
  // O PC só carrega na fase 3, quando o LCD já soltou o barramento, então o
  // byte de destino passa pelo B antes do salto.
  // Depois de gravar, a EEPROM fica uns 10 ms sem poder ser lida: quem grava
  // num chip espera rodando no outro (veja a IDE em programas.asm).
  I('GRV', [], ['E2 RS RW BKI', 'LI', 'E2 RS RW BI', 'EO OP0 OP1 J', 'AO WR', 'E2 RS RW BKI', 'LO J SR'],
    'EEPROM[RAM[p]:RAM[p+1]] ← A; continua logo depois, no banco RAM[p+2] (usa B)');
  I('LER', [], ['E2 RS RW BKI', 'LI', 'E2 RS RW BI', 'EO OP0 OP1 J', 'RO AI', 'E2 RS RW BKI', 'LO J SR'],
    'A ← EEPROM[RAM[p]:RAM[p+1]]; continua logo depois, no banco RAM[p+2] (usa B)');
  I('JBA', [], ['EO OP0 OP1 BKI', 'AO J SR'], 'Salta para o banco B, endereço A');
  I('SVL', ['m'], [L2CMD, 'LO E2 RS SR'], 'memória[m] ← L (para aninhar chamadas)');
  I('RETM', ['m'], [L2CMD, 'E2 RS RW BI', 'EO OP0 OP1 J SR'], 'Volta para o endereço guardado em memória[m] (usa B)');

  const BY_NAME = {};
  ISA.forEach((ins) => { BY_NAME[ins.m] = ins; });

  // ---------------------------------------------------------------------
  // Geração do microcódigo (o mesmo conteúdo das 3 EEPROMs)
  // Endereço: A0-A2 passo, A3 C, A4 Z, A5 K, A6-A13 opcode
  // ---------------------------------------------------------------------
  function microAddr(op, step, C, Z, K) {
    return (op << 6) | (K << 5) | (Z << 4) | (C << 3) | step;
  }
  function buildMicrocode() {
    const words = new Uint32Array(1 << 14);
    for (let op = 0; op < 256; op++) {
      const ins = ISA[op];
      for (let f = 0; f < 8; f++) {
        const C = f & 1, Z = (f >> 1) & 1, K = (f >> 2) & 1;
        let steps = ins ? (typeof ins.steps === 'function' ? ins.steps({ C, Z, K }) : ins.steps) : ['HLT'];
        const all = [FETCH].concat(steps);
        if (all.length > 8) throw new Error(ins.m + ': mais de 8 passos');
        for (let st = 0; st < 8; st++) {
          words[microAddr(op, st, C, Z, K)] = st < all.length ? sig(all[st]) : sig('HLT');
        }
      }
    }
    const roms = [0, 1, 2].map(() => new Uint8Array(32768).fill(0));
    const phys = new Uint32Array(1 << 14);
    for (let a = 0; a < words.length; a++) {
      const w = words[a];
      if ((w & S.LI) && (w & (S.E1 | S.E2))) throw new Error('LI não pode ir junto com E1 ou E2 (usam as mesmas linhas)');
      if ((w & S.WR) && (w & (S.RO | S.J | S.CE | S.E1 | S.E2))) throw new Error('WR precisa do endereço parado e do barramento dirigido por outro');
      const p = phys[a] = physicalWord(w, (a >> 3) & 1);
      roms[0][a] = p & 255;
      roms[1][a] = (p >> 8) & 255;
      roms[2][a] = (p >> 16) & 255;
    }
    return { words, phys, roms };
  }

  // ---------------------------------------------------------------------
  // O que as EEPROMs entregam de fato aos pinos (nomes das redes do esquema).
  // Sinais ativos em nível baixo vão gravados invertidos; alguns bits são
  // calculados aqui para economizar portas:
  //  - CNT  = não HLT: habilita o contador de passos (HLT congela o passo)
  //  - CIN  = carry de entrada da ALU: CC ? flag C : SU (C é a linha A3)
  //  - E1X/E2X: com o pulso de fase 1 formam E1 e E2; os dois juntos = LI
  //  - AO2  = cópia de AO para a metade do 74LS241 que habilita em nível alto
  //  - WR   = com a fase QA forma o /WE das EEPROMs de programa
  // ---------------------------------------------------------------------
  const HW_BITS = [
    ['CNT', (w) => !(w & S.HLT)], ['RO_N', (w) => !(w & S.RO)], ['AO_N', (w) => !(w & S.AO)],
    ['EO_N', (w) => !(w & S.EO)], ['KO_N', (w) => !(w & S.KO)], ['LO_N', (w) => !(w & S.LO)],
    ['AI_N', (w) => !(w & S.AI)], ['BI_N', (w) => !(w & S.BI)],
    ['II_N', (w) => !(w & S.II)], ['J_N', (w) => !(w & S.J)], ['CE', (w) => w & S.CE],
    ['BKI_N', (w) => !(w & S.BKI)], ['FI_N', (w) => !(w & S.FI)], ['WR', (w) => w & S.WR],
    ['SU', (w) => w & S.SU], ['CIN', (w, C) => (w & S.CC ? C : w & S.SU)],
    ['OP0', (w) => w & S.OP0], ['OP1', (w) => w & S.OP1],
    ['E1X', (w) => w & (S.E1 | S.LI)], ['E2X', (w) => w & (S.E2 | S.LI)],
    ['RS', (w) => w & S.RS], ['RW', (w) => w & S.RW], ['SR_N', (w) => !(w & S.SR)], ['AO2', (w) => w & S.AO],
  ];
  function physicalWord(w, C) {
    let p = 0;
    HW_BITS.forEach(([, f], i) => { if (f(w, C)) p |= 1 << i; });
    return p >>> 0;
  }

  // ---------------------------------------------------------------------
  // Fonte 5x7 (ROM A00 do HD44780), colunas com bit 0 em cima
  // ---------------------------------------------------------------------
  const FONT = {
    0x20: [0, 0, 0, 0, 0], 0x21: [0, 0, 0x5F, 0, 0], 0x22: [0, 7, 0, 7, 0], 0x23: [0x14, 0x7F, 0x14, 0x7F, 0x14],
    0x24: [0x24, 0x2A, 0x7F, 0x2A, 0x12], 0x25: [0x23, 0x13, 0x08, 0x64, 0x62], 0x26: [0x36, 0x49, 0x55, 0x22, 0x50],
    0x27: [0, 5, 3, 0, 0], 0x28: [0, 0x1C, 0x22, 0x41, 0], 0x29: [0, 0x41, 0x22, 0x1C, 0], 0x2A: [0x14, 0x08, 0x3E, 0x08, 0x14],
    0x2B: [0x08, 0x08, 0x3E, 0x08, 0x08], 0x2C: [0, 0x50, 0x30, 0, 0], 0x2D: [0x08, 0x08, 0x08, 0x08, 0x08],
    0x2E: [0, 0x60, 0x60, 0, 0], 0x2F: [0x20, 0x10, 0x08, 0x04, 0x02],
    0x30: [0x3E, 0x51, 0x49, 0x45, 0x3E], 0x31: [0, 0x42, 0x7F, 0x40, 0], 0x32: [0x42, 0x61, 0x51, 0x49, 0x46],
    0x33: [0x21, 0x41, 0x45, 0x4B, 0x31], 0x34: [0x18, 0x14, 0x12, 0x7F, 0x10], 0x35: [0x27, 0x45, 0x45, 0x45, 0x39],
    0x36: [0x3C, 0x4A, 0x49, 0x49, 0x30], 0x37: [0x01, 0x71, 0x09, 0x05, 0x03], 0x38: [0x36, 0x49, 0x49, 0x49, 0x36],
    0x39: [0x06, 0x49, 0x49, 0x29, 0x1E], 0x3A: [0, 0x36, 0x36, 0, 0], 0x3B: [0, 0x56, 0x36, 0, 0],
    0x3C: [0x08, 0x14, 0x22, 0x41, 0], 0x3D: [0x14, 0x14, 0x14, 0x14, 0x14], 0x3E: [0, 0x41, 0x22, 0x14, 0x08],
    0x3F: [0x02, 0x01, 0x51, 0x09, 0x06], 0x40: [0x32, 0x49, 0x79, 0x41, 0x3E],
    0x41: [0x7E, 0x11, 0x11, 0x11, 0x7E], 0x42: [0x7F, 0x49, 0x49, 0x49, 0x36], 0x43: [0x3E, 0x41, 0x41, 0x41, 0x22],
    0x44: [0x7F, 0x41, 0x41, 0x22, 0x1C], 0x45: [0x7F, 0x49, 0x49, 0x49, 0x41], 0x46: [0x7F, 0x09, 0x09, 0x01, 0x01],
    0x47: [0x3E, 0x41, 0x41, 0x51, 0x32], 0x48: [0x7F, 0x08, 0x08, 0x08, 0x7F], 0x49: [0, 0x41, 0x7F, 0x41, 0],
    0x4A: [0x20, 0x40, 0x41, 0x3F, 0x01], 0x4B: [0x7F, 0x08, 0x14, 0x22, 0x41], 0x4C: [0x7F, 0x40, 0x40, 0x40, 0x40],
    0x4D: [0x7F, 0x02, 0x04, 0x02, 0x7F], 0x4E: [0x7F, 0x04, 0x08, 0x10, 0x7F], 0x4F: [0x3E, 0x41, 0x41, 0x41, 0x3E],
    0x50: [0x7F, 0x09, 0x09, 0x09, 0x06], 0x51: [0x3E, 0x41, 0x51, 0x21, 0x5E], 0x52: [0x7F, 0x09, 0x19, 0x29, 0x46],
    0x53: [0x46, 0x49, 0x49, 0x49, 0x31], 0x54: [0x01, 0x01, 0x7F, 0x01, 0x01], 0x55: [0x3F, 0x40, 0x40, 0x40, 0x3F],
    0x56: [0x1F, 0x20, 0x40, 0x20, 0x1F], 0x57: [0x7F, 0x20, 0x18, 0x20, 0x7F], 0x58: [0x63, 0x14, 0x08, 0x14, 0x63],
    0x59: [0x07, 0x08, 0x70, 0x08, 0x07], 0x5A: [0x61, 0x51, 0x49, 0x45, 0x43], 0x5B: [0, 0x7F, 0x41, 0x41, 0],
    0x5C: [0x15, 0x16, 0x7C, 0x16, 0x15], 0x5D: [0, 0x41, 0x41, 0x7F, 0], 0x5E: [0x04, 0x02, 0x01, 0x02, 0x04],
    0x5F: [0x40, 0x40, 0x40, 0x40, 0x40], 0x60: [0, 0x01, 0x02, 0x04, 0],
    0x61: [0x20, 0x54, 0x54, 0x54, 0x78], 0x62: [0x7F, 0x48, 0x44, 0x44, 0x38], 0x63: [0x38, 0x44, 0x44, 0x44, 0x20],
    0x64: [0x38, 0x44, 0x44, 0x48, 0x7F], 0x65: [0x38, 0x54, 0x54, 0x54, 0x18], 0x66: [0x08, 0x7E, 0x09, 0x01, 0x02],
    0x67: [0x0C, 0x52, 0x52, 0x52, 0x3E], 0x68: [0x7F, 0x08, 0x04, 0x04, 0x78], 0x69: [0, 0x44, 0x7D, 0x40, 0],
    0x6A: [0x20, 0x40, 0x44, 0x3D, 0], 0x6B: [0x7F, 0x10, 0x28, 0x44, 0], 0x6C: [0, 0x41, 0x7F, 0x40, 0],
    0x6D: [0x7C, 0x04, 0x18, 0x04, 0x78], 0x6E: [0x7C, 0x08, 0x04, 0x04, 0x78], 0x6F: [0x38, 0x44, 0x44, 0x44, 0x38],
    0x70: [0x7C, 0x14, 0x14, 0x14, 0x08], 0x71: [0x08, 0x14, 0x14, 0x18, 0x7C], 0x72: [0x7C, 0x08, 0x04, 0x04, 0x08],
    0x73: [0x48, 0x54, 0x54, 0x54, 0x20], 0x74: [0x04, 0x3F, 0x44, 0x40, 0x20], 0x75: [0x3C, 0x40, 0x40, 0x20, 0x7C],
    0x76: [0x1C, 0x20, 0x40, 0x20, 0x1C], 0x77: [0x3C, 0x40, 0x30, 0x40, 0x3C], 0x78: [0x44, 0x28, 0x10, 0x28, 0x44],
    0x79: [0x0C, 0x50, 0x50, 0x50, 0x3C], 0x7A: [0x44, 0x64, 0x54, 0x4C, 0x44], 0x7B: [0, 0x08, 0x36, 0x41, 0],
    0x7C: [0, 0, 0x7F, 0, 0], 0x7D: [0, 0x41, 0x36, 0x08, 0], 0x7E: [0x08, 0x08, 0x2A, 0x1C, 0x08],
    0x7F: [0x08, 0x1C, 0x2A, 0x08, 0x08],
  };
  // Devolve 8 linhas de 5 bits (bit 4 = coluna da esquerda)
  const glyphCache = {};
  function romGlyph(code) {
    if (glyphCache[code]) return glyphCache[code];
    const rows = new Array(8).fill(0);
    let cols = FONT[code];
    if (!cols) {
      if (code === 0xFF) cols = [0x7F, 0x7F, 0x7F, 0x7F, 0x7F];
      else if (code < 0x20 || code === 0xA0 || (code >= 0x80 && code < 0xA0)) cols = [0, 0, 0, 0, 0];
      else {
        // Katakana e símbolos da ROM A00: aproximados por um padrão fixo
        let h = code * 2654435761 >>> 0;
        cols = [];
        for (let i = 0; i < 5; i++) { h = (h ^ (h << 13)) >>> 0; h = (h ^ (h >>> 17)) >>> 0; h = (h ^ (h << 5)) >>> 0; cols.push(h & 0x7F); }
      }
    }
    for (let c = 0; c < 5; c++) for (let r = 0; r < 7; r++) if (cols[c] & (1 << r)) rows[r] |= 1 << (4 - c);
    glyphCache[code] = rows;
    return rows;
  }

  // ---------------------------------------------------------------------
  // HD44780 (modo 8 bits). Tempos do datasheet com relógio interno de 270 kHz.
  // ---------------------------------------------------------------------
  const T_WRITE = 10e-3;   // gravação de um byte na X28C256 (máximo do datasheet)
  const T_CMD = 37e-6, T_DATA = 43e-6, T_CLEAR = 1.52e-3, T_POWER = 15e-3;
  const ROW_ADDR = [0x00, 0x40, 0x14, 0x54];

  class HD44780 {
    constructor(name, warn) {
      this.name = name;
      this.warn = warn;
      this.reset();
    }
    reset() {
      this.ddram = new Uint8Array(128).fill(0x20);
      this.cgram = new Uint8Array(64);
      for (let i = 0; i < 64; i++) this.cgram[i] = (Math.random() * 256) | 0; // CGRAM começa com lixo
      this.ac = 0; this.cg = false; this.id = 1; this.sh = 0;
      this.disp = 0; this.cur = 0; this.blink = 0; this.lines2 = 0; this.dl8 = 1; this.shift = 0;
      this.dr = 0x20; this.drStale = true;
      this.busyUntil = T_POWER; // espera de energização
      this.accesses = 0;
    }
    validDD(a) {
      return this.lines2 ? (a <= 0x27 || (a >= 0x40 && a <= 0x67)) : a <= 0x4F;
    }
    memGet() { return this.cg ? this.cgram[this.ac & 63] : this.ddram[this.ac & 127]; }
    memSet(v) { if (this.cg) this.cgram[this.ac & 63] = v; else this.ddram[this.ac & 127] = v; }
    step(dir) {
      if (this.cg) { this.ac = (this.ac + dir) & 63; return; }
      let a = this.ac + dir;
      if (this.lines2) {
        if (a === 0x28) a = 0x40; else if (a === 0x68) a = 0x00;
        else if (a === 0x3F) a = 0x27; else if (a === -1) a = 0x67;
      } else {
        if (a === 0x50) a = 0; else if (a === -1) a = 0x4F;
      }
      this.ac = a & 127;
    }
    checkBusy(t, what, turbo) {
      if (!turbo && t < this.busyUntil) {
        const us = ((this.busyUntil - t) * 1e6).toFixed(0);
        this.warn(this.name + ': ' + what + ' com o LCD ocupado (faltavam ' + us + ' µs) — o comando seria perdido');
        return false;
      }
      return true;
    }
    write(rs, v, t, turbo) {
      this.accesses++;
      if (!this.checkBusy(t, rs ? 'escrita de dado' : 'comando 0x' + hex(v), turbo)) return;
      if (rs) {
        this.memSet(v);
        this.step(this.id ? 1 : -1);
        if (this.sh && !this.cg) this.shift += this.id ? 1 : -1;
        this.drStale = true;
        this.busyUntil = t + T_DATA;
        return;
      }
      let dur = T_CMD;
      if (v & 0x80) {
        this.cg = false; this.ac = v & 0x7F;
        if (!this.validDD(this.ac)) this.warn(this.name + ': endereço 0x' + hex(this.ac) + ' não existe na DDRAM neste modo');
        this.dr = this.memGet(); this.drStale = false;
      } else if (v & 0x40) {
        this.cg = true; this.ac = v & 0x3F; this.dr = this.memGet(); this.drStale = false;
      } else if (v & 0x20) {
        this.dl8 = (v >> 4) & 1; this.lines2 = (v >> 3) & 1;
        if (!this.dl8) this.warn(this.name + ': função em modo 4 bits, mas o barramento é de 8 bits');
      } else if (v & 0x10) {
        const right = (v >> 2) & 1;
        if (v & 0x08) this.shift += right ? -1 : 1;
        else { this.step(right ? 1 : -1); this.dr = this.memGet(); this.drStale = false; }
      } else if (v & 0x08) {
        this.disp = (v >> 2) & 1; this.cur = (v >> 1) & 1; this.blink = v & 1;
      } else if (v & 0x04) {
        this.id = (v >> 1) & 1; this.sh = v & 1;
      } else if (v & 0x02) {
        this.ac = 0; this.cg = false; this.shift = 0; dur = T_CLEAR;
      } else if (v & 0x01) {
        for (let a = 0; a < 128; a++) this.ddram[a] = 0x20;
        this.ac = 0; this.cg = false; this.id = 1; this.shift = 0; dur = T_CLEAR;
      }
      this.busyUntil = t + dur;
    }
    read(rs, t, turbo) {
      this.accesses++;
      if (!rs) return ((!turbo && t < this.busyUntil) ? 0x80 : 0) | (this.ac & 0x7F);
      if (!this.checkBusy(t, 'leitura de dado', turbo)) return 0xFF;
      if (this.drStale) this.warn(this.name + ': leitura logo depois de uma escrita sem definir o endereço — o HD44780 devolve um dado antigo');
      const v = this.dr;
      this.step(this.id ? 1 : -1);
      this.dr = this.memGet(); this.drStale = false;
      this.busyUntil = t + T_DATA;
      return v;
    }
    // Endereço da DDRAM mostrado em (linha, coluna) num 20x4
    cellAddr(row, col) {
      const base = ROW_ADDR[row];
      const line = base & 0x40;
      let off = (base & 0x3F) + col + this.shift;
      off = ((off % 40) + 40) % 40;
      return line | off;
    }
    glyph(code) {
      if (code < 16) {
        const b = (code & 7) * 8, rows = [];
        for (let r = 0; r < 8; r++) rows.push(this.cgram[b + r] & 31);
        return rows;
      }
      return romGlyph(code);
    }
  }

  // ---------------------------------------------------------------------
  // Teclado: tabela da EEPROM de tradução
  // Endereço: A0-A2 coluna elétrica, A3-A5 linha elétrica, A6 Shift, A7 Fn.
  // Shift e Fn ligam o pino ao GND (resistor de pull-up): 0 = apertada.
  // ---------------------------------------------------------------------
  const K = { BS: 0x08, ENTER: 0x0D, ESC: 0x1B, LEFT: 0x1C, RIGHT: 0x1D, UP: 0x1E, DOWN: 0x1F, CLEAR: 0x0C };
  const F = (n) => 0x80 + n; // F1..F10 = 0x81..0x8A
  // [rótulo, normal, shift, fn, fn+shift] por posição física (linha, coluna)
  const KEYS = [
    'qwertyuiop'.split('').map((c, i) => [c.toUpperCase(), c, c.toUpperCase(), '1234567890'.charCodeAt(i), F(i + 1)]),
    'asdfghjkl'.split('').map((c, i) => [c.toUpperCase(), c, c.toUpperCase(), '+-*/=()%^'.charCodeAt(i), '+-*/=()%^'.charCodeAt(i)])
      .concat([['⌫', K.BS, K.BS, K.CLEAR, K.CLEAR]]),
    'zxcvbnm'.split('').map((c, i) => [c.toUpperCase(), c, c.toUpperCase(), '<>[]!?"'.charCodeAt(i), '<>[]!?"'.charCodeAt(i)])
      .concat([[',', 0x2C, 0x3B, 0x27, 0x27], ['.', 0x2E, 0x3A, 0x40, 0x40], ['⏎', K.ENTER, K.ENTER, K.ENTER, K.ENTER]]),
    [null, null, ['Esc', K.ESC, K.ESC, K.ESC, K.ESC], ['Espaço', 0x20, 0x20, 0x20, 0x20], null, null,
      ['←', K.LEFT, K.LEFT, K.LEFT, K.LEFT], ['↑', K.UP, K.UP, K.UP, K.UP], ['↓', K.DOWN, K.DOWN, K.DOWN, K.DOWN], ['→', K.RIGHT, K.RIGHT, K.RIGHT, K.RIGHT]],
  ];
  function keyCode(v) { return typeof v === 'string' ? v.charCodeAt(0) : v; }
  function buildKeyboardRom() {
    const rom = new Uint8Array(32768).fill(0);
    for (let pr = 0; pr < 4; pr++) for (let pc = 0; pc < 10; pc++) {
      const k = KEYS[pr][pc];
      if (!k) continue;
      const er = pr * 2 + (pc >= 5 ? 1 : 0), ec = pc % 5;
      for (let layer = 0; layer < 4; layer++) {
        const shift = layer & 1, fn = layer >> 1;
        const v = [k[1], k[2], k[3], k[4]][shift + fn * 2];
        rom[ec | (er << 3) | ((1 - shift) << 6) | ((1 - fn) << 7)] = keyCode(v);
      }
    }
    return rom;
  }

  // ---------------------------------------------------------------------
  // CPU
  // ---------------------------------------------------------------------
  class Machine {
    constructor() {
      this.mc = buildMicrocode();
      this.rom = new Uint8Array(65536); // chip do sistema (bancos 0-127) + chip novo (128-255)
      this.romBusy = [0, 0];
      this.warnings = [];
      this.onWarn = null;
      const w = (m) => this.warn(m);
      this.lcd1 = new HD44780('LCD principal', w);
      this.lcd2 = new HD44780('LCD de RAM', w);
      this.freq = 10000;
      this.turbo = false;
      this.randomPowerOn = true;
      this.reset();
    }
    warn(msg) {
      const last = this.warnings[this.warnings.length - 1];
      if (last && last.msg === msg) { last.count++; last.cycle = this.cycles; return; }
      const item = { msg, cycle: this.cycles, pc: this.instrPC, count: 1 };
      this.warnings.push(item);
      if (this.warnings.length > 200) this.warnings.shift();
      if (this.onWarn) this.onWarn(item);
    }
    load(rom) { this.rom.set(rom); }
    // Ao ligar, só o passo, o PC e as fases são zerados pelo circuito de reset;
    // o resto começa com lixo (randomPowerOn = false zera tudo, para depurar).
    reset() {
      const r = (n) => (this.randomPowerOn ? (Math.random() * n) | 0 : 0);
      this.A = r(256); this.B = r(256); this.IR = r(256); this.PC = 0; this.L = r(256);
      this.bankNext = r(256); this.bank = r(256);
      this.romBusy = [0, 0]; this.C = r(2); this.Z = r(2);
      this.step = 0; this.halted = false; this.bus = 0; this.ctrl = 0; this.drivers = '';
      this.cycles = 0; this.instructions = 0; this.time = 0; this.instrPC = 0;
      this.keyReady = r(2); this.keyCode = r(256);
      this.warnings.length = 0;
      this.lcd1.reset(); this.lcd2.reset();
    }
    pressKey(code) {
      if (this.keyReady) this.warn('Tecla 0x' + hex(code) + ' perdida: a anterior ainda não foi lida');
      this.keyCode = code & 255; this.keyReady = 1;
    }
    alu() {
      const Bp = this.ctrl & S.SU ? (~this.B) & 255 : this.B;
      const cin = this.ctrl & S.CC ? this.C : (this.ctrl & S.SU ? 1 : 0);
      const sum = this.A + Bp + cin;
      const op = ((this.ctrl & S.OP0) ? 1 : 0) | ((this.ctrl & S.OP1) ? 2 : 0);
      const res = [sum & 255, this.A ^ Bp, (~(this.A & Bp)) & 255, Bp][op];
      return { res, carry: (sum >> 8) & 1 };
    }
    clock() {
      if (this.halted) return false;
      const addr = microAddr(this.IR, this.step, this.C, this.Z, this.keyReady);
      const c = this.ctrl = this.mc.words[addr];
      if (this.step === 0) { this.instrPC = (this.bank << 8) | this.PC; }
      const t = this.time;
      if ((c & S.E1) && (c & S.E2)) this.warn('E1 e E2 ao mesmo tempo');
      const rs = (c & S.RS) ? 1 : 0, rw = (c & S.RW) ? 1 : 0;

      // Quem dirige o barramento
      const drivers = [];
      let bus = null;
      const alu = this.alu();
      if (c & S.RO) {
        drivers.push('ROM');
        const chip = this.bank >> 7;
        bus = this.rom[(this.bank << 8) | this.PC];
        if (t < this.romBusy[chip]) {
          // Durante a gravação a X28C256 devolve o bit 7 invertido (DATA polling).
          // LER faz isso de propósito para saber quando terminou; buscar
          // instrução ali é erro.
          if (!ISA[this.IR] || ISA[this.IR].m !== 'LER') this.warn('Leitura da EEPROM ' + (chip ? 'nova' : 'do sistema') + ' enquanto ela grava: o dado vem errado');
          bus ^= 0x80;
        }
      }
      if (c & S.AO) { drivers.push('A'); bus = this.A; }
      if (c & S.EO) { drivers.push('ALU'); bus = alu.res; }
      if (c & S.KO) { drivers.push('Teclado'); bus = this.keyCode; }
      if (c & S.LO) { drivers.push('L'); bus = this.L; }
      if ((c & S.E1) && rw) { drivers.push('LCD1'); bus = this.lcd1.read(rs, t, this.turbo); }
      if ((c & S.E2) && rw) { drivers.push('LCD2'); bus = this.lcd2.read(rs, t, this.turbo); }
      if (drivers.length > 1) this.warn('Conflito no barramento: ' + drivers.join(' e ') + ' ao mesmo tempo');
      const loads = (c & (S.AI | S.BI | S.II | S.J | S.BKI)) || (((c & S.E1) || (c & S.E2)) && !rw);
      if (bus === null) { bus = 0xFF; if (loads) this.warn('Leitura do barramento sem ninguém dirigindo (pull-ups dão 0xFF)'); }
      this.bus = bus; this.drivers = drivers.join(',');

      // Escritas nos LCDs (o LCD trava o dado na descida de E)
      if ((c & S.E1) && !rw) this.lcd1.write(rs, bus, t, this.turbo);
      if ((c & S.E2) && !rw) this.lcd2.write(rs, bus, t, this.turbo);

      // Gravação na EEPROM: o endereço é o do PC e do banco neste passo
      if (c & S.WR) {
        const chip = this.bank >> 7;
        if (chip === 0) this.warn('Gravação no banco ' + this.bank + ': a EEPROM do sistema não grava (/WE ligado no +5 V)');
        else {
          if (t < this.romBusy[chip]) this.warn('Gravação na EEPROM nova antes de terminar a anterior');
          if ((this.PC & 255) < VECTOR) this.warn('Gravação no vetor de partida do banco ' + this.bank);
          this.rom[(this.bank << 8) | this.PC] = bus;
          this.romBusy[chip] = t + T_WRITE;
        }
      }

      // Borda do relógio: todos os registradores carregam juntos
      const oldPC = this.PC;
      if (c & S.AI) this.A = bus;
      if (c & S.BI) this.B = bus;
      if (c & S.II) this.IR = bus;
      if (c & S.BKI) this.bankNext = bus;
      if ((c & S.J) && (c & (S.E1 | S.E2)) && rw) {
        this.warn('Salto com dado do LCD: o PC carrega na fase 3, quando o LCD já soltou o barramento');
        bus = 0xFF;
      }
      if (c & S.J) { this.PC = bus; this.bank = this.bankNext; }
      else if (c & S.CE) this.PC = (this.PC + 1) & 255;
      if (c & S.LI) this.L = oldPC;
      if (c & S.FI) {
        // Z vem do detector de zero ligado à saída dos 74HC253, que só existe com EO
        if (!(c & S.EO)) this.warn('FI sem EO: a saída da ALU está desligada e o Z sairia errado');
        this.C = alu.carry; this.Z = alu.res === 0 ? 1 : 0;
      }
      if (c & S.KO) this.keyReady = 0;
      if (c & S.HLT) this.halted = true;
      if (c & S.SR) { this.step = 0; this.instructions++; }
      else {
        this.step++;
        if (this.step > 7) { this.warn('Instrução passou de 8 passos sem SR'); this.step = 0; }
      }
      this.cycles++;
      this.time += 1 / this.freq;
      return true;
    }
    run(n) { for (let i = 0; i < n && !this.halted; i++) this.clock(); }
    runInstruction() { let guard = 16; do { this.clock(); } while (this.step !== 0 && !this.halted && --guard); }
  }

  // ---------------------------------------------------------------------
  // Montador
  // ---------------------------------------------------------------------
  function lfsr(seed, n) { let x = seed & 255; for (let i = 0; i < n; i++) { x = (x << 1); if (x & 256) x ^= 0x11D; x &= 255; } return x; }
  const FUNCS = {
    r: (n) => { if (n < 0 || n > 79) throw new Error('r(' + n + ') fora de 0..79'); return 0x80 | (ROW_ADDR[(n / 20) | 0] + (n % 20)); },
    pos: (row, col) => { if (row < 0 || row > 3 || col < 0 || col > 19) throw new Error('pos fora da tela'); return 0x80 | (ROW_ADDR[row] + col); },
    cg: (n) => { if (n < 0 || n > 63) throw new Error('cg(' + n + ') fora de 0..63'); return 0x40 | n; },
    lfsr,
  };

  function assemble(src) {
    const errors = [];
    const lines = src.split(/\r?\n/);
    const symbols = { NOPS: ISA.length, VECTOR };
    ISA.forEach((ins) => { symbols['OP_' + ins.m] = ins.op; });
    const items = []; // {line, addr, kind, ...}
    let addr = 0, bank = 0, auto = 0;
    const listing = [];

    function stripComment(s) {
      let out = '', q = null;
      for (let i = 0; i < s.length; i++) {
        const ch = s[i];
        if (q) { out += ch; if (ch === '\\') { out += s[++i] || ''; } else if (ch === q) q = null; continue; }
        if (ch === '"' || ch === "'") { q = ch; out += ch; continue; }
        if (ch === ';') break;
        out += ch;
      }
      return out.trim();
    }
    function splitArgs(s) {
      const out = []; let cur = '', depth = 0, q = null;
      for (let i = 0; i < s.length; i++) {
        const ch = s[i];
        if (q) { cur += ch; if (ch === '\\') cur += s[++i] || ''; else if (ch === q) q = null; continue; }
        if (ch === '"' || ch === "'") { q = ch; cur += ch; continue; }
        if (ch === '(') depth++;
        if (ch === ')') depth--;
        if (ch === ',' && depth === 0) { out.push(cur.trim()); cur = ''; continue; }
        cur += ch;
      }
      if (cur.trim()) out.push(cur.trim());
      return out;
    }
    function parseString(s, ln) {
      const m = /^"((?:[^"\\]|\\.)*)"$/.exec(s);
      if (!m) { errors.push({ line: ln, msg: 'Texto esperado entre aspas' }); return []; }
      return m[1].replace(/\\(.)/g, (_, c) => ({ n: '\n', t: '\t', '0': '\0' }[c] || c)).split('').map((c) => c.charCodeAt(0));
    }

    // Expande pseudo-instruções em instruções reais
    function expand(mn, args, ln, label) {
      const out = [];
      const L = () => '__auto' + (auto++);
      switch (mn) {
        case 'PRINT': parseString(args[0] || '', ln).forEach((c) => out.push(['PRT', [String(c)]])); break;
        // Chamada a outro banco (um nível): a volta fica em FRB/FRA
        case 'FCALL': { const l = L(); out.push(['LDI', ['bank(' + l + ')']], ['STA', ['FRB']], ['LDI', [l + ' & 255']], ['STA', ['FRA']], ['LJMP', [args[0]]], ['__LABEL', [l]]); break; }
        case 'FRET': out.push(['LDA', ['FRB']], ['TAB', []], ['LDA', ['FRA']], ['JBA', []]); break;
        // A ← EEPROM[ROM_TB:ROM_TA]
        case 'LE': { const l = L(); out.push(['LDI', ['bank(' + l + ')']], ['STA', ['ROM_TR']], ['LDI', ['ROM_TB']], ['PTR', []], ['LER', []], ['__LABEL', [l]]); break; }
        // EEPROM[ROM_TB:ROM_TA] ← A e espera a gravação terminar (lendo até o byte voltar igual)
        case 'GRAVA': {
          const l = L(), l2 = L();
          out.push(['STA', ['ROM_V']], ['LDI', ['bank(' + l + ')']], ['STA', ['ROM_TR']], ['LDA', ['ROM_V']], ['TAB', []],
            ['LDI', ['ROM_TB']], ['PTR', []], ['TBA', []], ['GRV', []], ['__LABEL', [l]],
            ['LDI', ['ROM_TB']], ['PTR', []], ['LER', []], ['__LABEL', [l2]], ['CMP', ['ROM_V']], ['JNZ', [l]]);
          break;
        }
        case 'DELAY': { const l = L(); out.push(['LDI', [args[0] || '10']], ['__LABEL', [l]], ['SUI', ['1']], ['JNZ', [l]]); break; }
        case 'CLS1': { const l = L(); out.push(['CMD1', ['1']], ['LDI', ['12']], ['__LABEL', [l]], ['SUI', ['1']], ['JNZ', [l]]); break; }
        case 'CLS2': { const l = L(); out.push(['CMD2', ['1']], ['LDI', ['12']], ['__LABEL', [l]], ['SUI', ['1']], ['JNZ', [l]]); break; }
        default: out.push([mn, args]);
      }
      return out;
    }

    // Passo 1: endereços
    lines.forEach((raw, idx) => {
      const ln = idx + 1;
      let s = stripComment(raw);
      if (!s) return;
      let m;
      while ((m = /^([A-Za-z_][\w.]*)\s*:\s*/.exec(s))) {
        if (symbols[m[1]] !== undefined && !/^(OP_|NOPS$|VECTOR$)/.test(m[1])) errors.push({ line: ln, msg: 'Rótulo repetido: ' + m[1] });
        symbols[m[1]] = addr;
        s = s.slice(m[0].length);
      }
      if (!s) return;
      if ((m = /^([A-Za-z_]\w*)\s*(?:=|\.equ\b|equ\b)\s*(.+)$/i.exec(s))) { items.push({ ln, kind: 'equ', name: m[1], expr: m[2] }); return; }
      const sp = s.search(/\s/);
      const mn = (sp < 0 ? s : s.slice(0, sp)).toUpperCase();
      const rest = sp < 0 ? '' : s.slice(sp + 1).trim();
      if (mn === '.BANK') { items.push({ ln, kind: 'bank', expr: rest }); bank = evalNow(rest, ln); addr = bank * 256 + VECTOR; return; }
      if (mn === '.ORG') { const o = evalNow(rest, ln); if (o < VECTOR) errors.push({ line: ln, msg: 'Os bytes 0 a ' + (VECTOR - 1) + ' de cada banco são do vetor de partida' }); addr = bank * 256 + o; return; }
      if (mn === '.ASCII') { const b = parseString(rest, ln); items.push({ ln, kind: 'byte', addr, args: b.map(String) }); addr += b.length; return; }
      // Tabelas da IDE geradas do próprio conjunto de instruções
      if (mn === '.NOMES') {
        const [a, b] = splitArgs(rest).map((x) => evalNow(x, ln));
        const bytes = [];
        for (let op = a; op < b; op++) (ISA[op].m + '     ').slice(0, 5).split('').forEach((c) => bytes.push(String(c.charCodeAt(0))));
        items.push({ ln, kind: 'byte', addr, args: bytes }); addr += bytes.length; return;
      }
      if (mn === '.TIPOS') {
        const T = (ins) => (ins.args.length === 2 ? 4 : ins.args.length === 0 ? 0 : { n: 1, m: 2, a: 3 }[ins.args[0]]);
        const bytes = ISA.map((ins) => String(T(ins)));
        items.push({ ln, kind: 'byte', addr, args: bytes }); addr += bytes.length; return;
      }
      if (mn === '.BYTE') { const args = splitArgs(rest); items.push({ ln, kind: 'byte', addr, args }); addr += args.length; return; }
      if (mn === '.EQU') { const a = splitArgs(rest); items.push({ ln, kind: 'equ', name: a[0], expr: a[1] }); return; }
      const args = splitArgs(rest);
      expand(mn, args, ln).forEach(([m2, a2]) => {
        if (m2 === '__LABEL') { symbols[a2[0]] = addr; return; }
        const ins = BY_NAME[m2];
        if (!ins) { errors.push({ line: ln, msg: 'Instrução desconhecida: ' + m2 }); return; }
        let a3 = a2;
        if (m2 === 'LJMP' && a2.length === 1) a3 = ['bank(' + a2[0] + ')', a2[0]];
        if (a3.length !== ins.args.length) { errors.push({ line: ln, msg: m2 + ' espera ' + ins.args.length + ' operando(s)' }); return; }
        items.push({ ln, kind: 'ins', addr, ins, args: a3, bank: (addr >> 8) });
        addr += 1 + ins.args.length;
      });
    });
    // .equ resolvidos depois dos rótulos
    function evalNow(expr, ln) {
      try { return evaluate(expr, symbols); } catch (e) { errors.push({ line: ln, msg: e.message }); return 0; }
    }
    items.filter((it) => it.kind === 'equ').forEach((it) => { symbols[it.name] = evalNow(it.expr, it.ln); });

    // Passo 2: bytes
    const rom = new Uint8Array(65536);
    rom.fill(0xFF, 32768);   // EEPROM nova: byte livre = 0xFF (como vem de fábrica e como a IDE apaga)
    const used = new Uint8Array(65536);
    const bankEnd = {};
    const overflow = {};
    function put(a, v, ln) {
      if (a >= 65536) { errors.push({ line: ln, msg: 'Passou do fim da EEPROM' }); return; }
      if (used[a] && !overflow[a >> 8]) errors.push({ line: ln, msg: 'Endereço 0x' + a.toString(16) + ' usado duas vezes' });
      rom[a] = v & 255; used[a] = 1;
    }
    items.forEach((it) => {
      if (it.kind === 'byte') { it.args.forEach((x, i) => put(it.addr + i, evalNow(x, it.ln), it.ln)); return; }
      if (it.kind !== 'ins') return;
      const startBank = it.addr >> 8, endBank = (it.addr + it.ins.args.length) >> 8;
      if (startBank !== endBank && !overflow[startBank]) { overflow[startBank] = overflow[endBank] = 1; errors.push({ line: it.ln, msg: 'O banco ' + startBank + ' passou de 256 bytes nesta linha' }); }
      bankEnd[startBank] = Math.max(bankEnd[startBank] || 0, (it.addr & 255) + 1 + it.ins.args.length);
      put(it.addr, it.ins.op, it.ln);
      const bytes = [];
      it.ins.args.forEach((kind, i) => {
        let v = evalNow(it.args[i], it.ln);
        if (kind === 'a') {
          if (/^[A-Za-z_]\w*$/.test(it.args[i]) && symbols[it.args[i]] !== undefined && (v >> 8) !== startBank && it.ins.m !== 'LJMP' && it.kind !== 'org') {
            errors.push({ line: it.ln, msg: it.args[i] + ' está no banco ' + (v >> 8) + '; use LJMP para mudar de banco' });
          }
          v &= 255;
        }
        if (v < -128 || v > 255) errors.push({ line: it.ln, msg: 'Valor fora de 8 bits: ' + it.args[i] + ' = ' + v });
        bytes.push(v & 255);
        put(it.addr + 1 + i, v, it.ln);
      });
      listing.push({ addr: it.addr, line: it.ln, text: it.ins.m + (it.args.length ? ' ' + it.args.join(', ') : ''), bytes: [it.ins.op].concat(bytes) });
    });
    // Vetor de partida: o banco não tem reset, então os 3 primeiros bytes de
    // todos os 256 bancos (dos dois chips) saltam para "partida".
    const start = symbols.partida !== undefined ? symbols.partida : VECTOR;
    for (let b = 0; b < 256; b++) {
      rom[b * 256] = BY_NAME.LJMP.op; rom[b * 256 + 1] = start >> 8; rom[b * 256 + 2] = start & 255;
    }
    return { rom, errors, symbols, listing, bankEnd };
  }

  function evaluate(expr, symbols) {
    const toks = [];
    const re = /\s*(0x[0-9a-f]+|\$[0-9a-f]+|0b[01]+|\d+|'(?:[^'\\]|\\.)'|[A-Za-z_]\w*|<<|>>|[-+*/%&|^~(),])/giy;
    let m, pos = 0;
    const s = expr.trim();
    re.lastIndex = 0;
    while (pos < s.length) {
      re.lastIndex = pos;
      m = re.exec(s);
      if (!m) throw new Error('Expressão inválida: ' + expr);
      toks.push(m[1]); pos = re.lastIndex;
    }
    let i = 0;
    const peek = () => toks[i], next = () => toks[i++];
    function primary() {
      const t = next();
      if (t === undefined) throw new Error('Expressão incompleta: ' + expr);
      if (t === '(') { const v = binary(0); if (next() !== ')') throw new Error('Falta ")" em ' + expr); return v; }
      if (t === '-') return -primary();
      if (t === '~') return ~primary() & 255;
      if (/^0x/i.test(t)) return parseInt(t.slice(2), 16);
      if (t[0] === '$') return parseInt(t.slice(1), 16);
      if (/^0b/i.test(t)) return parseInt(t.slice(2), 2);
      if (/^\d/.test(t)) return parseInt(t, 10);
      if (t[0] === "'") { const c = t.slice(1, -1); return (c[0] === '\\' ? ({ n: 10, t: 9, '0': 0 }[c[1]] ?? c.charCodeAt(1)) : c.charCodeAt(0)); }
      if (peek() === '(') {
        next();
        const args = [];
        if (peek() !== ')') { do { args.push(binary(0)); } while (peek() === ',' && next()); }
        if (next() !== ')') throw new Error('Falta ")" em ' + expr);
        if (t === 'bank') return args[0] >> 8;
        if (!FUNCS[t]) throw new Error('Função desconhecida: ' + t);
        return FUNCS[t](...args);
      }
      if (symbols[t] === undefined) throw new Error('Símbolo não definido: ' + t);
      return symbols[t];
    }
    const PREC = { '|': 1, '^': 2, '&': 3, '<<': 4, '>>': 4, '+': 5, '-': 5, '*': 6, '/': 6, '%': 6 };
    function binary(minP) {
      let l = primary();
      while (PREC[peek()] !== undefined && PREC[peek()] > minP) {
        const op = next(), r = binary(PREC[op]);
        l = { '|': l | r, '^': l ^ r, '&': l & r, '<<': l << r, '>>': l >> r, '+': l + r, '-': l - r, '*': l * r, '/': Math.trunc(l / r), '%': l % r }[op];
      }
      return l;
    }
    // bank(rotulo) precisa do endereço do rótulo, não do valor do argumento
    const v = binary(0);
    if (i < toks.length) throw new Error('Sobrou texto na expressão: ' + expr);
    return v;
  }

  function hex(v, n) { return (v >>> 0).toString(16).toUpperCase().padStart(n || 2, '0'); }

  const api = { SIGNALS, S, HW_BITS, T_WRITE, physicalWord, VECTOR, ISA, BY_NAME, buildMicrocode, microAddr, HD44780, ROW_ADDR, Machine, assemble, evaluate, romGlyph, KEYS, K, buildKeyboardRom, lfsr, hex, FETCH, sig };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PC = api;
})(typeof self !== 'undefined' ? self : this);
