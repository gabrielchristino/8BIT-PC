// Núcleo do emulador do PC 74xx mini.
// Emula o hardware no nível do microcódigo: cada pulso de relógio executa um
// passo, com os mesmos sinais de controle que as EEPROMs vão gerar.
//
// O que mudou em relação ao PC de 45 CIs:
//  - a ALU são duas EEPROMs (metade baixa e metade alta), que somam A com o
//    barramento e devolvem o resultado direto ao registrador A, com as flags;
//  - a operação da ALU e os pinos RS e RW do LCD vêm direto dos 4 bits baixos
//    do registrador de instrução, por isso os opcodes ficam em linhas de 16;
//  - a RAM é o segundo LCD (80 bytes da DDRAM + 64 da CGRAM); o ponteiro é o
//    contador de endereço dele, e um endereço de RAM é o próprio comando que o
//    posiciona (0x80 | DDRAM ou 0x40 | CGRAM);
//  - o registrador B (74HCT574) guarda um byte lido do LCD de RAM para saltos
//    e ponteiros, porque o LCD solta o barramento antes de o PC carregar;
//  - o teclado é lido por software: A escolhe a linha, as colunas vêm no
//    barramento; o banco é carregado direto do barramento.
(function (root) {
  'use strict';

  // ---------------------------------------------------------------------
  // Sinais de controle (nomes lógicos). As 2 EEPROMs de microcódigo
  // entregam 16 bits; os pulsos E, E2, WR, LI, KO e BZ saem codificados em 3 bits
  // (P0-P2) e um 74HCT138 os separa na fase S1.
  // ---------------------------------------------------------------------
  const SIGNALS = [
    ['RO', 'EEPROM de programa → barramento'],
    ['AO', 'Registrador A → barramento'],
    ['LO', 'Registrador de retorno L → barramento'],
    ['BO', 'Registrador B → barramento'],
    ['AI', 'ALU → registrador A e flags'],
    ['II', 'Barramento → registrador de instrução'],
    ['J', 'Barramento → contador de programa (salto)'],
    ['BK', 'Barramento → banco'],
    ['BI', 'Barramento → registrador B (no fim de S1)'],
    ['CE', 'Contador de programa + 1'],
    ['SR', 'Fim da instrução (zera o passo)'],
    ['E', 'Pulso de enable do LCD da tela (RS = IR0, RW = IR1)'],
    ['E2', 'Pulso de enable do LCD de RAM (RS = RS2, RW = RW2)'],
    ['WR', 'Pulso de gravação na EEPROM de programa'],
    ['LI', 'Contador de programa → registrador L'],
    ['KO', 'Pulso do teclado: linha escolhida pelos 3 bits baixos de A → colunas no barramento'],
    ['RS2', 'RS do LCD de RAM (0 = comando/ponteiro, 1 = dado)'],
    ['RW2', 'RW do LCD de RAM (1 = leitura)'],
    ['BZ', 'Pulso do buzzer (um clique)'],
    ['E3', 'Pulso de enable da tela gráfica ST7920 (RS = IR0, RW = IR1), saída Y7 do 74HCT138'],
  ];
  const S = {};
  SIGNALS.forEach(([n], i) => { S[n] = 1 << i; });
  const PULSES = ['E', 'E2', 'WR', 'LI', 'KO', 'BZ', 'E3'];   // códigos 1 a 7 no 74HCT138

  function sig(list) {
    return list.split(/\s+/).filter(Boolean).reduce((acc, n) => {
      if (!(n in S)) throw new Error('Sinal desconhecido: ' + n);
      return acc | S[n];
    }, 0);
  }

  // ---------------------------------------------------------------------
  // ALU em duas EEPROMs. A operação é o nibble baixo do opcode.
  // ---------------------------------------------------------------------
  const ALU_OPS = ['ADD', 'ADC', 'SUB', 'SBC', 'XOR', 'AND', 'CMP', 'ASL', 'ROL', 'OR', 'SHR', 'ROR', 'NOT', 'DECB', 'PASS', 'PASS'];
  const UNARY = new Set(['ASL', 'ROL', 'SHR', 'ROR', 'NOT']);   // ignoram o barramento
  // Resultado de 8 bits: y, carry e zero. Operações que não mexem numa flag a preservam.
  function aluFunc(op, a, b, c, z) {
    const n = ALU_OPS[op];
    const res = (y, cc, zz) => ({ y: y & 255, c: cc ? 1 : 0, z: zz === undefined ? ((y & 255) === 0 ? 1 : 0) : zz });
    switch (n) {
      case 'ADD': return res(a + b, (a + b) > 255);
      case 'ADC': return res(a + b + c, (a + b + c) > 255);
      case 'SUB': return res(a + (~b & 255) + 1, (a + (~b & 255) + 1) > 255);
      case 'SBC': return res(a + (~b & 255) + c, (a + (~b & 255) + c) > 255);
      case 'XOR': return res(a ^ b, c);
      case 'AND': return res(a & b, c);
      case 'OR': return res(a | b, c);
      case 'CMP': { const s = a + (~b & 255) + 1; return res(a, s > 255, (s & 255) === 0 ? 1 : 0); }
      case 'ASL': return res(a << 1, a & 128);
      case 'ROL': return res((a << 1) | c, a & 128);
      case 'SHR': return res(a >> 1, a & 1);
      case 'ROR': return res((a >> 1) | (c << 7), a & 1);
      case 'NOT': return res(~a, c);
      case 'DECB': return res(b - 1, c, z);
      default: return res(b, c, z);                    // PASS: carrega sem mexer nas flags
    }
  }
  // EEPROM baixa: A0-A3 = A[3:0], A4-A7 = barramento[3:0], A8 = C, A9-A12 = op,
  //               A13 = A[4], A14 = Z.  Saídas: D0-D3 = Y[3:0], D4 = CL, D5 = ZL, D6 = XL.
  // EEPROM alta:  A0-A3 = A[7:4], A4-A7 = barramento[7:4], A8 = CL, A9-A12 = op,
  //               A13 = ZL, A14 = XL.  Saídas: D0-D3 = Y[7:4], D4 = C, D5 = Z.
  // CL leva o carry (ou o bit que entra pela esquerda nos deslocamentos à direita),
  // ZL diz se a metade baixa deu zero (ou leva o Z antigo), XL leva o bit 0 de A
  // (o carry novo dos deslocamentos à direita).
  function lowOut(op, al, bl, c, a4, z) {
    const n = ALU_OPS[op];
    let y, cl, zl, xl = 0;
    if (n === 'ADD' || n === 'ADC' || n === 'SUB' || n === 'SBC' || n === 'CMP') {
      const bb = (n === 'SUB' || n === 'SBC' || n === 'CMP') ? (~bl & 15) : bl;
      const cin = (n === 'ADD') ? 0 : (n === 'SUB' || n === 'CMP') ? 1 : c;
      const s = al + bb + cin;
      y = n === 'CMP' ? al : s & 15; cl = s >> 4; zl = (s & 15) === 0 ? 1 : 0;
    } else if (n === 'ASL' || n === 'ROL') {
      y = ((al << 1) | (n === 'ROL' ? c : 0)) & 15; cl = (al >> 3) & 1; zl = y === 0 ? 1 : 0;
    } else if (n === 'SHR' || n === 'ROR') {
      y = (al >> 1) | (a4 << 3); cl = n === 'ROR' ? c : 0; xl = al & 1; zl = y === 0 ? 1 : 0;
    } else if (n === 'DECB') {
      const s = bl + 15; y = s & 15; cl = s >> 4; zl = z; xl = c;   // emprestado = não CL
    } else if (n === 'PASS') {
      y = bl; cl = c; zl = z;
    } else {
      y = n === 'XOR' ? al ^ bl : n === 'AND' ? al & bl : n === 'OR' ? al | bl : (~al & 15);
      cl = c; zl = y === 0 ? 1 : 0;
    }
    return (y & 15) | (cl << 4) | (zl << 5) | (xl << 6);
  }
  function highOut(op, ah, bh, cl, zl, xl) {
    const n = ALU_OPS[op];
    let y, c, z;
    if (n === 'ADD' || n === 'ADC' || n === 'SUB' || n === 'SBC' || n === 'CMP') {
      const bb = (n === 'SUB' || n === 'SBC' || n === 'CMP') ? (~bh & 15) : bh;
      const s = ah + bb + cl;
      y = n === 'CMP' ? ah : s & 15; c = s >> 4; z = (zl && (s & 15) === 0) ? 1 : 0;
    } else if (n === 'ASL' || n === 'ROL') {
      y = ((ah << 1) | cl) & 15; c = (ah >> 3) & 1; z = (zl && y === 0) ? 1 : 0;
    } else if (n === 'SHR' || n === 'ROR') {
      y = (ah >> 1) | (cl << 3); c = xl; z = (zl && y === 0) ? 1 : 0;
    } else if (n === 'DECB') {
      const s = bh + 15 + cl; y = s & 15; c = xl; z = zl;
    } else if (n === 'PASS') {
      y = bh; c = cl; z = zl;
    } else {
      y = n === 'XOR' ? ah ^ bh : n === 'AND' ? ah & bh : n === 'OR' ? ah | bh : (~ah & 15);
      c = cl; z = (zl && y === 0) ? 1 : 0;
    }
    return (y & 15) | (c << 4) | (z << 5);
  }
  function buildAlu() {
    const lo = new Uint8Array(32768), hi = new Uint8Array(32768);
    for (let a = 0; a < 32768; a++) {
      const op = (a >> 9) & 15;
      lo[a] = lowOut(op, a & 15, (a >> 4) & 15, (a >> 8) & 1, (a >> 13) & 1, (a >> 14) & 1);
      hi[a] = highOut(op, a & 15, (a >> 4) & 15, (a >> 8) & 1, (a >> 13) & 1, (a >> 14) & 1);
    }
    return { lo, hi };
  }
  function aluRoms(roms, op, a, b, c, z) {
    const l = roms.lo[(a & 15) | ((b & 15) << 4) | (c << 8) | (op << 9) | (((a >> 4) & 1) << 13) | (z << 14)];
    const h = roms.hi[(a >> 4) | ((b >> 4) << 4) | (((l >> 4) & 1) << 8) | (op << 9) | (((l >> 5) & 1) << 13) | (((l >> 6) & 1) << 14)];
    return { y: (l & 15) | ((h & 15) << 4), c: (h >> 4) & 1, z: (h >> 5) & 1 };
  }

  // ---------------------------------------------------------------------
  // Conjunto de instruções. O opcode é a posição na tabela (0x00-0x3F).
  // O nibble baixo é a operação da ALU para quem carrega A (AI), e RS/RW
  // do LCD (bits 0 e 1) para quem dá o pulso E.
  // args: n = número, m = endereço da RAM, a = endereço no banco, b = banco
  // ---------------------------------------------------------------------
  const FETCH = 'RO II CE';
  const VECTOR = 3; // bytes reservados no começo de cada banco para o vetor de partida
  // LCD de RAM: comando (posiciona o ponteiro), gravação e leitura de dado
  const C2 = 'E2', DW = 'E2 RS2', DR = 'E2 RS2 RW2';
  const NOPS = 0x40;
  const ISA = new Array(NOPS);
  const BY_NAME = {};
  function I(op, m, args, steps, desc) {
    if (ISA[op]) throw new Error('opcode repetido: ' + op.toString(16));
    ISA[op] = { op, m, args, steps, desc };
    BY_NAME[m] = ISA[op];
  }
  const ALUDESC = { ADD: 'A + x', ADC: 'A + x + C', SUB: 'A − x', SBC: 'A − x − (1 − C)', XOR: 'A xor x', AND: 'A and x', OR: 'A or x' };
  const aluRow = (base, names, args, steps, x) => names.forEach((n, i) => {
    if (!n) return;
    const op = base + ALU_OPS.indexOf(n === 'CMP' ? 'CMP' : n);
    I(op, x[i], args, steps, n === 'CMP' ? 'Compara A com ' + args.join('') + ' (só flags)' : 'A ← ' + ALUDESC[n].replace('x', args[0] === 'n' ? 'n' : 'RAM[m]'));
  });
  // Linha 0: imediatos
  aluRow(0x00, ['ADD', 'ADC', 'SUB', 'SBC', 'XOR', 'AND', 'CMP', null, null, 'OR'], ['n'], ['RO AI CE SR'],
    ['ADI', 'ACI', 'SUI', 'SCI', 'XRI', 'ANI', 'CPI', null, null, 'ORI']);
  I(0x07, 'JMP', ['a'], ['RO J SR'], 'Salta para a (no mesmo banco)');
  const jc = (op, m, cond, desc) => I(op, m, ['a'], (f) => (cond(f) ? ['RO J SR'] : ['CE SR']), desc);
  jc(0x08, 'JC', (f) => f.C, 'Salta se C = 1 (depois de CPI: A ≥ n)');
  jc(0x0A, 'JNC', (f) => !f.C, 'Salta se C = 0 (depois de CPI: A < n)');
  jc(0x0B, 'JZ', (f) => f.Z, 'Salta se Z = 1 (resultado zero / iguais)');
  jc(0x0C, 'JNZ', (f) => !f.Z, 'Salta se Z = 0');
  I(0x0D, 'PTRI', ['n'], ['RO ' + C2 + ' CE SR'], 'Ponteiro da RAM ← n (também serve de comando ao LCD de RAM)');
  I(0x0E, 'LDI', ['n'], ['RO AI CE SR'], 'A ← n');
  I(0x0F, 'STAT2', [], [C2 + ' RW2 BI', 'BO AI SR'], 'A ← ocupado (bit 7) e posição do ponteiro do LCD de RAM');
  // Linha 1: RAM (m é o comando que posiciona o ponteiro: r(n) ou cg(n))
  aluRow(0x10, ['ADD', 'ADC', 'SUB', 'SBC', 'XOR', 'AND', 'CMP', null, null, 'OR'], ['m'], ['RO ' + C2 + ' CE', DR + ' BI', 'BO AI SR'],
    ['ADD', 'ADC', 'SUB', 'SBC', 'XOR', 'AND', 'CMP', null, null, 'OR']);
  I(0x17, 'STA', ['m'], ['RO ' + C2 + ' CE', 'AO ' + DW + ' SR'], 'RAM[m] ← A');
  I(0x18, 'SVL', ['m'], ['RO ' + C2 + ' CE', 'LO ' + DW + ' SR'], 'RAM[m] ← L (para aninhar chamadas)');
  I(0x1A, 'PTRM', ['m'], ['RO ' + C2 + ' CE', DR + ' BI', 'BO ' + C2 + ' SR'], 'Ponteiro da RAM ← RAM[m] (usa B; A fica)');
  I(0x1B, 'RETM', ['m'], ['RO ' + C2, DR + ' BI', 'BO J SR'], 'Volta para o endereço guardado em RAM[m] (usa B)');
  I(0x1C, 'JBM', ['m'], ['RO ' + C2, DR + ' BK', DR + ' BI', 'BO J SR'], 'Salta para o banco RAM[m], endereço RAM[m+1] (usa B)');
  I(0x1D, 'STNI', ['n'], ['RO ' + DW + ' CE SR'], 'RAM[ponteiro] ← n; ponteiro avança');
  I(0x1E, 'LDA', ['m'], ['RO ' + C2 + ' CE', DR + ' BI', 'BO AI SR'], 'A ← RAM[m]');
  // Programas gravados pelo próprio PC: três células seguidas da RAM, a
  // partir do ponteiro: banco, byte e banco de volta. Continua logo depois.
  // Depois de gravar, a EEPROM fica uns 10 ms sem poder ser lida: quem grava
  // num chip espera rodando no outro (veja a IDE em programas.asm).
  I(0x1F, 'LER', [], ['LI', DR + ' BK', DR + ' BI', 'BO J', 'RO AI', DR + ' BK', 'LO J SR'],
    'A ← EEPROM[RAM[p]:RAM[p+1]]; volta para o banco RAM[p+2] (usa B)');
  // Linha 2: sem operando
  I(0x20, 'NOP', [], ['SR'], 'Não faz nada');
  I(0x21, 'RET', [], ['LO J SR'], 'Volta da sub-rotina');
  I(0x22, 'PTR', [], ['AO ' + C2 + ' SR'], 'Ponteiro da RAM ← A (A é um comando: 0x80|endereço ou 0x40|endereço)');
  I(0x23, 'STN', [], ['AO ' + DW + ' SR'], 'RAM[ponteiro] ← A; ponteiro avança');
  I(0x25, 'BIP', [], ['BZ SR'], 'Um clique no buzzer; repetido num laço, vira um tom');
  I(0x24, 'GRV', [], ['LI', DR + ' BK', DR + ' BI', 'BO J', 'AO WR', DR + ' BK', 'LO J SR'],
    'EEPROM[RAM[p]:RAM[p+1]] ← A; volta para o banco RAM[p+2] (usa B)');
  I(0x26, 'CPN', [], [DR + ' BI', 'BO AI SR'], 'Compara A com RAM[ponteiro] (só flags); ponteiro avança');
  I(0x27, 'ASL', [], ['AI SR'], 'A ← A × 2 (C = bit que saiu)');
  I(0x28, 'ROL', [], ['AI SR'], 'A ← A × 2 + C (C = bit que saiu)');
  I(0x2A, 'SHR', [], ['AI SR'], 'A ← A ÷ 2 (C = bit que saiu)');
  I(0x2B, 'ROR', [], ['AI SR'], 'A ← A ÷ 2 + 128 × C (C = bit que saiu)');
  I(0x2C, 'NOT', [], ['AI SR'], 'A ← not A');
  I(0x2D, 'HLT', [], ['LI', 'LO AI', 'AO J SR'], 'Para: fica saltando para si mesma (usa A)');
  I(0x2E, 'LDN', [], [DR + ' BI', 'BO AI SR'], 'A ← RAM[ponteiro]; ponteiro avança');
  I(0x2F, 'KEY', [], ['KO BI', 'BO AI SR'], 'A ← colunas da linha A do teclado (bit em 0 = tecla apertada)');
  // Linha 3: LCD, saltos longos e chamadas
  I(0x30, 'OUTC', [], ['AO E SR'], 'Envia A como comando ao LCD');
  I(0x31, 'OUT', [], ['AO E SR'], 'Escreve o caractere A no LCD');
  I(0x34, 'CMD1', ['n'], ['RO E CE SR'], 'Envia o comando n ao LCD');
  I(0x35, 'PRT', ['n'], ['RO E CE SR'], 'Escreve o caractere n no LCD');
  I(0x36, 'LJMP', ['b', 'a'], ['RO BI CE', 'RO J', 'BO BK SR'], 'Salta para outro banco (usa B)');
  I(0x37, 'CALL', ['a'], ['RO BI CE', 'LI', 'BO J SR'], 'Chama sub-rotina (1 nível; usa B)');
  // Tela gráfica ST7920 (128x64), no pulso E3. Como na LCD principal, RS = IR0 e RW = IR1.
  // A leitura vai para a RAM (por B): os opcodes livres com RW = 1 não têm a operação PASS da ALU.
  I(0x38, 'OUTC3', [], ['AO E3 SR'], 'Envia A como comando à tela gráfica');
  I(0x39, 'OUT3', [], ['AO E3 SR'], 'Escreve A na tela gráfica (letra ou 8 pixels)');
  I(0x3A, 'STAT3', [], ['E3 BI', 'BO ' + DW + ' SR'], 'RAM[ponteiro] ← ocupado (bit 7) e endereço da tela gráfica; ponteiro avança');
  I(0x3B, 'IN3', [], ['E3 BI', 'BO ' + DW + ' SR'], 'RAM[ponteiro] ← byte lido da tela gráfica; ponteiro avança');
  I(0x3C, 'CMD3', ['n'], ['RO E3 CE SR'], 'Envia o comando n à tela gráfica');
  I(0x3D, 'PRT3', ['n'], ['RO E3 CE SR'], 'Escreve n na tela gráfica (letra ou 8 pixels)');
  I(0x3E, 'STAT1', [], ['E BI', 'BO AI SR'], 'A ← ocupado (bit 7) e posição do cursor do LCD');
  I(0x3F, 'IN1', [], ['E BI', 'BO AI SR'], 'A ← caractere sob o cursor do LCD; cursor avança');

  // Conferências do mapa de opcodes
  ISA.forEach((ins) => {
    if (!ins) return;
    const all = typeof ins.steps === 'function' ? [].concat(ins.steps({ C: 0, Z: 0 }), ins.steps({ C: 1, Z: 1 })) : ins.steps;
    const opn = ALU_OPS[ins.op & 15];
    if (all.some((s) => /\bAI\b/.test(s))) {
      const loads = all.filter((s) => /\bAI\b/.test(s));
      const fromBus = loads.some((s) => /\b(RO|BO|KO|LO|E|E3|RW2)\b/.test(s));
      if (ins.m === 'HLT') { if (opn !== 'DECB') throw new Error('HLT precisa da operação DECB'); }
      else if (fromBus && UNARY.has(opn)) throw new Error(ins.m + ': operação ' + opn + ' ignora o barramento');
      else if (!fromBus && !UNARY.has(opn)) throw new Error(ins.m + ': operação ' + opn + ' sem barramento');
    }
    if (all.some((s) => /\bE\b/.test(s))) {
      const rw = (ins.op >> 1) & 1;
      const reads = all.some((s) => /\bE\b/.test(s) && /\b(AI|BI)\b/.test(s));
      if (rw !== (reads ? 1 : 0)) throw new Error(ins.m + ': RW (bit 1 do opcode) errado');
    }
    if (all.some((s) => /\bE3\b/.test(s))) {
      const reads = all.some((s) => /\bE3\b/.test(s) && /\b(AI|BI)\b/.test(s));
      if (((ins.op >> 1) & 1) !== (reads ? 1 : 0)) throw new Error(ins.m + ': RW (bit 1 do opcode) errado');
    }
  });

  // ---------------------------------------------------------------------
  // Geração do microcódigo (o mesmo conteúdo das 2 EEPROMs)
  // Endereço: A0-A2 passo, A3 C, A4 Z, A5-A12 opcode, A13 bit 3 do passo
  // ---------------------------------------------------------------------
  function microAddr(op, step, C, Z) {
    return ((step & 8) << 10) | (op << 5) | (Z << 4) | (C << 3) | (step & 7);
  }
  const INVALID = ['SR'];   // byte que não é instrução: passa adiante (0xFF apagado)
  function buildMicrocode() {
    const words = new Uint32Array(1 << 14);
    for (let op = 0; op < 256; op++) {
      const ins = ISA[op];
      for (let f = 0; f < 4; f++) {
        const C = f & 1, Z = (f >> 1) & 1;
        const steps = ins ? (typeof ins.steps === 'function' ? ins.steps({ C, Z }) : ins.steps) : INVALID;
        const all = [FETCH].concat(steps);
        if (all.length > 16) throw new Error(ins.m + ': mais de 16 passos');
        for (let st = 0; st < 16; st++) {
          // passos depois do fim: zeram o passo (não acontecem)
          words[microAddr(op, st, C, Z)] = st < all.length ? sig(all[st]) : sig('SR');
        }
      }
    }
    const roms = [0, 1].map(() => new Uint8Array(32768).fill(0));
    const phys = new Uint32Array(1 << 14);
    for (let a = 0; a < words.length; a++) {
      const w = words[a];
      const pulses = PULSES.filter((p) => w & S[p]);
      if (pulses.length > 1) throw new Error('Dois pulsos no mesmo passo: ' + pulses.join(' e '));
      const drv = ['RO', 'AO', 'KO', 'LO', 'BO'].filter((d) => w & S[d]);
      if ((w & S.E2) && (w & S.RW2)) drv.push('LCD de RAM');
      if ((w & S.E) && ((a >> 5) & 2)) drv.push('LCD principal');   // RW do LCD principal = IR1
      if ((w & S.E3) && ((a >> 5) & 2)) drv.push('tela gráfica');
      if (drv.length > 1) throw new Error('Dois no barramento: ' + drv.join(' e '));
      if ((w & (S.RS2 | S.RW2)) && !(w & S.E2)) throw new Error('RS2/RW2 sem E2');
      if ((w & S.E2) && (w & S.RW2) && (w & S.J)) throw new Error('Salto com dado do LCD de RAM: o PC carrega em S3, quando o LCD já soltou o barramento (passe por B)');
      if ((w & S.BI) && (w & S.BO)) throw new Error('BI com BO');
      if ((w & S.WR) && (w & S.RO)) throw new Error('WR precisa do barramento dirigido por outro');
      // O pulso do 74HCT138 termina na mesma borda (RCLK) em que os registradores
      // gravam. Se IR ou as flags mudassem nessa borda, o endereço das EEPROMs de
      // microcódigo mudaria com o pulso ainda no ar, e as saídas delas podem dar
      // um glitch (RS2/RW2 ou o código do 74HCT138, que inclui o /WE da EEPROM).
      // Por isso, num passo com pulso, quem lê vai para B ou para o banco.
      if (pulses.length && (w & (S.AI | S.II))) throw new Error('Pulso ' + pulses[0] + ' com ' + (w & S.AI ? 'AI' : 'II') + ' no mesmo passo: leia para B e passe para A no passo seguinte');
      // e o dado que vai ao LCD ou à EEPROM não pode mudar na borda em que o pulso acaba
      if (pulses.length && (w & S.RO) && (w & S.BK)) throw new Error('Pulso ' + pulses[0] + ' com RO e BK: o banco muda o dado da EEPROM com o pulso no ar');
      const p = phys[a] = physicalWord(w);
      roms[0][a] = p & 255;
      roms[1][a] = (p >> 8) & 255;
    }
    return { words, phys, roms };
  }

  // ---------------------------------------------------------------------
  // O que as EEPROMs de microcódigo entregam aos pinos (nomes das redes do
  // esquema). Sinais ativos em nível baixo vão gravados invertidos; os pulsos
  // vão no código P2 P1 P0 do 74HCT138.
  // ---------------------------------------------------------------------
  const pcode = (w) => PULSES.reduce((acc, p, i) => (w & S[p] ? i + 1 : acc), 0);
  const HW_BITS = [
    ['RO_N', (w) => !(w & S.RO)], ['AO_N', (w) => !(w & S.AO)], ['LO_N', (w) => !(w & S.LO)],
    ['BO_N', (w) => !(w & S.BO)], ['AI_N', (w) => !(w & S.AI)], ['II_N', (w) => !(w & S.II)],
    ['J_N', (w) => !(w & S.J)], ['BK_N', (w) => !(w & S.BK)],
    ['BI', (w) => w & S.BI], ['CE', (w) => w & S.CE], ['SR_N', (w) => !(w & S.SR)],
    ['P0', (w) => pcode(w) & 1], ['P1', (w) => pcode(w) & 2], ['P2', (w) => pcode(w) & 4],
    ['RS2', (w) => w & S.RS2], ['RW2', (w) => w & S.RW2],
  ];
  function physicalWord(w) {
    let p = 0;
    HW_BITS.forEach(([, f], i) => { if (f(w)) p |= 1 << i; });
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
  // ST7920 (LCD gráfico 128x64, modo paralelo de 8 bits). Instruções básicas
  // (RE = 0): texto de 16x4 em letras de 8x16; estendidas (RE = 1): a memória
  // gráfica (GDRAM). Cada endereço guarda 16 bits (2 bytes, o da esquerda
  // primeiro). Na GDRAM, o endereço vertical (0-31) vem antes do horizontal
  // (0-15): 0-7 é a metade de cima da tela e 8-15 a de baixo. Depois de mudar o
  // endereço, a primeira leitura é falsa. O texto e o gráfico se somam (XOR).
  // ---------------------------------------------------------------------
  const T3_CMD = 72e-6, T3_CLEAR = 1.6e-3, T3_POWER = 40e-3;
  const ROW3 = [0x00, 0x10, 0x08, 0x18];
  class ST7920 {
    constructor(name, warn) { this.name = name; this.warn = warn; this.reset(); }
    reset() {
      const lixo = (n) => { const a = new Uint8Array(n); for (let i = 0; i < n; i++) a[i] = (Math.random() * 256) | 0; return a; };
      this.ddram = new Uint8Array(64).fill(0x20);
      this.cgram = lixo(128);
      this.gdram = lixo(64 * 32);       // 64 linhas de endereço × 16 palavras × 2 bytes; começa com lixo
      this.ac = 0; this.half = 0; this.modo = 'dd'; this.re = 0; this.g = 0;
      this.disp = 0; this.cur = 0; this.blink = 0; this.id = 1;
      this.gv = 0; this.gh = 0; this.gpasso = 0; this.falsa = true; this.trava = 0xFF;
      this.busyUntil = T3_POWER;
      this.accesses = 0; this.mudou = 1;
    }
    idx() {
      if (this.modo === 'gd') return ((this.gv & 63) * 16 + (this.gh & 15)) * 2 + this.half;
      return (this.ac & (this.modo === 'cg' ? 63 : 31)) * 2 + this.half;
    }
    mem() { return this.modo === 'gd' ? this.gdram : this.modo === 'cg' ? this.cgram : this.ddram; }
    avanca() {
      this.half ^= 1;
      if (this.half) return;
      if (this.modo === 'gd') this.gh = (this.gh + 1) & 15;
      else this.ac = (this.ac + (this.id ? 1 : -1)) & (this.modo === 'cg' ? 63 : 31);
    }
    write(rs, v, t, turbo) {
      this.accesses++;
      if (!turbo && t < this.busyUntil) {
        this.warn(this.name + ': ' + (rs ? 'escrita de dado' : 'comando 0x' + hex(v)) + ' com a tela ocupada (faltavam ' + ((this.busyUntil - t) * 1e6).toFixed(0) + ' µs)');
        return;
      }
      this.busyUntil = t + T3_CMD;
      this.mudou = 1;
      if (rs) { this.mem()[this.idx()] = v; this.avanca(); this.falsa = true; return; }
      if (!(this.re && (v & 0x80))) this.gpasso = 0;
      if (v & 0x80) {
        if (this.re) {
          if (this.gpasso === 0) { this.gv = v & 63; this.gpasso = 1; }
          else { this.gh = v & 15; this.gpasso = 0; }
          this.modo = 'gd';
        } else {
          if ((v & 0x7F) > 0x1F) this.warn(this.name + ': endereço de texto 0x' + hex(v & 0x7F) + ' não existe (0x00-0x1F)');
          this.ac = v & 0x1F; this.modo = 'dd';
        }
        this.half = 0; this.falsa = true;
      } else if (v & 0x40) {
        if (!this.re) { this.ac = v & 0x3F; this.modo = 'cg'; this.half = 0; this.falsa = true; }
      } else if (v & 0x20) {
        if (!(v & 0x10)) this.warn(this.name + ': função em modo 4 bits, mas o barramento é de 8 bits');
        this.re = (v >> 2) & 1;
        if (this.re) this.g = (v >> 1) & 1;
      } else if (this.re) {
        // estendidas de 0x01 a 0x1F (espera, rolagem, inversão, sono): sem uso aqui
      } else if (v & 0x10) {
        if (!(v & 0x08)) { this.avanca(); this.avanca(); }
      } else if (v & 0x08) {
        this.disp = (v >> 2) & 1; this.cur = (v >> 1) & 1; this.blink = v & 1;
      } else if (v & 0x04) {
        this.id = (v >> 1) & 1;
      } else if (v & 0x02) {
        this.ac = 0; this.half = 0; this.modo = 'dd';
      } else if (v & 0x01) {
        this.ddram.fill(0x20); this.ac = 0; this.half = 0; this.modo = 'dd'; this.id = 1;
        this.busyUntil = t + T3_CLEAR;
      }
    }
    read(rs, t, turbo) {
      this.accesses++;
      if (!rs) return ((!turbo && t < this.busyUntil) ? 0x80 : 0) | (this.ac & 0x7F);
      if (!turbo && t < this.busyUntil) { this.warn(this.name + ': leitura com a tela ocupada'); return 0xFF; }
      this.busyUntil = t + T3_CMD;
      const v = this.trava;
      if (this.falsa) this.falsa = false; else this.avanca();
      this.trava = this.mem()[this.idx()];
      return v;
    }
    // 128x64 pontos (1 = aceso), texto XOR gráfico
    pixels(out) {
      out.fill(0);
      if (!this.disp) return out;
      for (let l = 0; l < 4; l++) {
        for (let w = 0; w < 8; w++) {
          const a = (ROW3[l] + w) * 2, hi = this.ddram[a], lo = this.ddram[a + 1];
          const x0 = w * 16, y0 = l * 16;
          if (hi === 0 && !(lo & 0xF9)) {            // 0x0000, 0x0002, 0x0004, 0x0006: figura 16x16 da CGRAM
            const b = (lo >> 1) * 32;
            for (let r = 0; r < 16; r++) { const p = (this.cgram[b + r * 2] << 8) | this.cgram[b + r * 2 + 1]; for (let c = 0; c < 16; c++) if (p & (0x8000 >> c)) out[(y0 + r) * 128 + x0 + c] = 1; }
          } else if (hi >= 0xA1) {                   // ideograma chinês (fonte de 16x16 da ROM): um quadrado
            for (let r = 1; r < 15; r++) for (let c = 1; c < 15; c++) if (r === 1 || r === 14 || c === 1 || c === 14 || r === c) out[(y0 + r) * 128 + x0 + c] = 1;
          } else {
            [hi, lo].forEach((code, k) => {
              if (code < 0x20) return;
              const g = romGlyph(code);
              for (let r = 0; r < 14; r++) { const bits = g[r >> 1]; for (let c = 0; c < 5; c++) if (bits & (16 >> c)) out[(y0 + 1 + r) * 128 + x0 + k * 8 + 1 + c] = 1; }
            });
          }
        }
      }
      if (this.g) {
        for (let y = 0; y < 64; y++) {
          const v = y & 31, hb = y >> 5 ? 8 : 0;
          for (let x = 0; x < 128; x++) {
            const byte = this.gdram[(v * 16 + hb + (x >> 4)) * 2 + ((x >> 3) & 1)];
            if (byte & (0x80 >> (x & 7))) out[y * 128 + x] ^= 1;
          }
        }
      }
      return out;
    }
  }

  // ---------------------------------------------------------------------
  // Teclado: matriz de 8 linhas elétricas × 5 colunas, lida por software.
  // KEY põe a linha A & 7 em nível baixo (74LS156, coletor aberto) e lê as
  // colunas no barramento (bits 0-4; 0 = tecla apertada; bits 5-7 ficam em 1
  // pelos resistores do barramento). Shift e Fn estão na própria matriz,
  // na linha 6 (colunas 0 e 1).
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
  const SHIFT_POS = [6, 0], FN_POS = [6, 1];   // físicas (3,0) e (3,1)
  function keyCode(v) { return typeof v === 'string' ? v.charCodeAt(0) : v; }
  const eletrica = (pr, pc) => [pr * 2 + (pc >= 5 ? 1 : 0), pc % 5];
  // Tabela de tradução (160 bytes): índice = linha × 5 + coluna + 40 × (Shift + 2 × Fn)
  function buildKeyTable() {
    const t = new Array(160).fill(0);
    for (let pr = 0; pr < 4; pr++) for (let pc = 0; pc < 10; pc++) {
      const k = KEYS[pr][pc];
      if (!k) continue;
      const [er, ec] = eletrica(pr, pc);
      for (let layer = 0; layer < 4; layer++) t[er * 5 + ec + 40 * layer] = keyCode(k[1 + layer]);
    }
    return t;
  }
  // Onde fica cada código: {linha, coluna, shift, fn}, preferindo a camada mais simples
  const KEY_WHERE = {};
  (function () {
    const t = buildKeyTable();
    for (let layer = 3; layer >= 0; layer--) for (let i = 0; i < 40; i++) {
      const v = t[i + 40 * layer];
      if (v) KEY_WHERE[v] = { row: (i / 5) | 0, col: i % 5, shift: layer & 1, fn: layer >> 1 };
    }
  })();

  // ---------------------------------------------------------------------
  // CPU
  // ---------------------------------------------------------------------
  class Machine {
    constructor() {
      this.mc = buildMicrocode();
      this.alu = buildAlu();
      this.rom = new Uint8Array(65536); // chip do sistema (bancos 0-127) + chip novo (128-255)
      this.livre = 0; this.catalogo = -1;   // bancos do sistema que não podem ser gravados (load com os símbolos)
      this.romBusy = [0, 0];
      this.warnings = [];
      this.onWarn = null;
      this.lcd1 = new HD44780('LCD', (m) => this.warn(m));
      this.lcd2 = new HD44780('LCD de RAM', (m) => this.warn(m));
      this.lcd3 = new ST7920('Tela gráfica', (m) => this.warn(m));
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
    load(rom, symbols) {
      this.rom.set(rom);
      if (symbols && symbols.LIVRE !== undefined) { this.livre = symbols.LIVRE; this.catalogo = symbols.CATALOGO; }
    }
    // Ao ligar, só o passo, o PC e as fases são zerados pelo circuito de reset;
    // o resto começa com lixo (randomPowerOn = false zera tudo, para depurar).
    reset() {
      const r = (n) => (this.randomPowerOn ? (Math.random() * n) | 0 : 0);
      this.A = r(256); this.IR = r(256); this.PC = 0; this.L = r(256); this.B = r(256);
      this.bank = r(256);
      this.romBusy = [0, 0]; this.C = r(2); this.Z = r(2);
      this.step = 0; this.halted = false; this.bus = 0; this.ctrl = 0; this.drivers = '';
      this.cycles = 0; this.instructions = 0; this.time = 0; this.instrPC = 0; this.bips = 0; this.bipT = -1; this.bipP = 0;
      this.kbd = new Uint8Array(8);    // 1 = tecla apertada (linha, bit da coluna)
      this.keyQueue = []; this.keyNow = null; this.idleScans = 0;
      this.ramFault = null;   // testes: {addr, mask} inverte bits ao gravar nessa célula (addr = r(n) ou cg(n))
      this.warnings.length = 0;
      this.lcd1.reset();
      this.lcd2.reset();
      this.lcd3.reset();
    }
    // Fila de teclas: cada uma fica apertada até o programa ler a linha dela
    // algumas vezes (e pelo menos 30 ms), e depois solta do mesmo jeito.
    // segura = true: continua apertada até releaseKey (a tecla de verdade
    // segurada na página), para jogos que leem a linha com pressed().
    pressKey(code, segura) {
      const w = KEY_WHERE[code & 255];
      if (!w) { this.warn('Tecla 0x' + hex(code) + ' não existe no teclado'); return; }
      this.keyQueue.push(Object.assign({}, w, { code: code & 255, segura: !!segura }));
      this.idleScans = 0;
    }
    releaseKey(code) {
      const solta = (w) => { if (w.code === (code & 255)) w.segura = false; };
      this.keyQueue.forEach(solta);
      if (this.keyNow) solta(this.keyNow.w);
    }
    keyBusy() { return this.keyQueue.length > 0 || this.keyNow !== null; }
    keyScan(row) {
      const k = this.keyNow;
      if (!k) {
        if (this.keyQueue.length) {
          const w = this.keyQueue.shift();
          this.keyNow = { w, fase: 0, lidas: 0, desde: this.time };
          this.kbd[w.row] |= 1 << w.col;
          if (w.shift) this.kbd[SHIFT_POS[0]] |= 1 << SHIFT_POS[1];
          if (w.fn) this.kbd[FN_POS[0]] |= 1 << FN_POS[1];
        } else if (row === 7) this.idleScans++;
      } else if (row === k.w.row) {
        k.lidas++;
        if (k.lidas >= 3 && this.time - k.desde >= 0.03 && !(k.fase === 0 && k.w.segura)) {
          if (k.fase === 0) { this.kbd.fill(0); k.fase = 1; k.lidas = 0; k.desde = this.time; }
          else this.keyNow = null;
        }
      }
      return 0xE0 | (~this.kbd[row] & 31);
    }
    clock() {
      const addr = microAddr(this.IR, this.step, this.C, this.Z);
      const c = this.ctrl = this.mc.words[addr];
      if (this.step === 0) { this.instrPC = (this.bank << 8) | this.PC; }
      if (this.step === 1 && ISA[this.IR] && ISA[this.IR].m === 'HLT') this.halted = true;
      if (this.step === 1 && !ISA[this.IR]) this.warn('Byte 0x' + hex(this.IR) + ' não é instrução (passa adiante)');
      const t = this.time;
      const rs = this.IR & 1, rw = (this.IR >> 1) & 1;

      // Quem dirige o barramento
      const drivers = [];
      let bus = null;
      if (c & S.RO) {
        drivers.push('ROM');
        const chip = this.bank >> 7;
        bus = this.rom[(this.bank << 8) | this.PC];
        if (t < this.romBusy[chip]) {
          // Durante a gravação a X28C256 devolve o bit 7 invertido (DATA polling).
          // LER faz isso de propósito para saber quando terminou; buscar
          // instrução ali é erro.
          if (!ISA[this.IR] || ISA[this.IR].m !== 'LER' || this.step === 0) this.warn('Leitura da EEPROM ' + (chip ? 'nova' : 'do sistema') + ' enquanto ela grava: o dado vem errado');
          bus ^= 0x80;
        }
      }
      if (c & S.AO) { drivers.push('A'); bus = this.A; }
      if (c & S.KO) { drivers.push('Teclado'); bus = this.keyScan(this.A & 7); }
      if (c & S.LO) { drivers.push('L'); bus = this.L; }
      if (c & S.BO) { drivers.push('B'); bus = this.B; }
      if ((c & S.E) && rw) { drivers.push('LCD'); bus = this.lcd1.read(rs, t, this.turbo); }
      if ((c & S.E2) && (c & S.RW2)) { drivers.push('LCD de RAM'); bus = this.lcd2.read((c & S.RS2) ? 1 : 0, t, this.turbo); }
      if ((c & S.E3) && rw) { drivers.push('Tela gráfica'); bus = this.lcd3.read(rs, t, this.turbo); }
      if (drivers.length > 1) this.warn('Conflito no barramento: ' + drivers.join(' e ') + ' ao mesmo tempo');
      const op = this.IR & 15;
      const usesBus = (c & (S.II | S.J | S.BK | S.BI | S.WR)) || ((c & (S.E | S.E3)) && !rw) || ((c & S.E2) && !(c & S.RW2)) ||
        ((c & S.AI) && !UNARY.has(ALU_OPS[op]));
      if (bus === null) {
        bus = 0xFF;   // resistores do barramento
        if (usesBus) this.warn('Leitura do barramento sem ninguém dirigindo (pull-ups dão 0xFF)');
      }
      this.bus = bus; this.drivers = drivers.join(',');

      // Fase S1: pulsos (o LCD trava o dado na descida de E)
      if ((c & S.E) && !rw) this.lcd1.write(rs, bus, t, this.turbo);
      if ((c & S.E3) && !rw) this.lcd3.write(rs, bus, t, this.turbo);
      if ((c & S.E2) && !(c & S.RW2)) {
        const rs2 = (c & S.RS2) ? 1 : 0;
        const f = this.ramFault;
        this.lcd2.write(rs2, (rs2 && f && f.addr === this.ramAddr()) ? bus ^ f.mask : bus, t, this.turbo);
      }
      if (c & S.BI) this.B = bus;
      if (c & S.LI) this.L = this.PC;
      if (c & S.BZ) { this.bips++; this.bipP = this.time - this.bipT; this.bipT = this.time; }   // intervalo entre cliques: o tom
      if (c & S.WR) {
        const chip = this.bank >> 7;
        if (t < this.romBusy[chip]) this.warn('Gravação na EEPROM ' + (chip ? 'nova' : 'do sistema') + ' antes de terminar a anterior');
        if (chip === 0 && this.bank < this.livre && this.bank !== this.catalogo) this.warn('Gravação no banco ' + this.bank + ', que guarda o sistema');
        if ((this.PC & 255) < VECTOR) this.warn('Gravação no vetor de partida do banco ' + this.bank);
        this.rom[(this.bank << 8) | this.PC] = bus;
        this.romBusy[chip] = t + T_WRITE;
      }

      // Começo de S2 (RCLK): A e flags (pela ALU), IR e banco
      if (c & S.AI) {
        const r = aluRoms(this.alu, op, this.A, bus, this.C, this.Z);
        this.A = r.y; this.C = r.c; this.Z = r.z;
      }
      if (c & S.II) this.IR = bus;
      if (c & S.BK) this.bank = bus;
      // Começo de S3 (PCLK): PC
      if (c & S.J) this.PC = bus;
      else if (c & S.CE) this.PC = (this.PC + 1) & 255;

      if (c & S.SR) { this.step = 0; this.instructions++; }
      else {
        this.step++;
        if (this.step > 15) { this.warn('Instrução passou de 16 passos sem SR'); this.step = 0; }
      }
      this.cycles++;
      this.time += 1 / this.freq;
      return true;
    }
    // Endereço da RAM para onde o ponteiro aponta, no formato de r(n)/cg(n)
    ramAddr() { const l = this.lcd2; return l.cg ? 0x40 | (l.ac & 63) : 0x80 | (l.ac & 127); }
    ramAt(a) { return a & 0x80 ? this.lcd2.ddram[a & 127] : this.lcd2.cgram[a & 63]; }
    run(n) { for (let i = 0; i < n && !this.halted; i++) this.clock(); }
    runInstruction() { let guard = 32; do { this.clock(); } while (this.step !== 0 && --guard); }
  }

  // ---------------------------------------------------------------------
  // Montador
  // ---------------------------------------------------------------------
  function lfsr(seed, n) { let x = seed & 255; for (let i = 0; i < n; i++) { x = (x << 1); if (x & 256) x ^= 0x11D; x &= 255; } return x; }
  const FUNCS = {
    // RAM = LCD de RAM: r(n) = célula n da DDRAM na ordem da tela (0..79), cg(n) = byte n da CGRAM.
    // O valor é o comando que posiciona o ponteiro.
    r: (n) => { if (n < 0 || n > 79) throw new Error('r(' + n + ') fora de 0..79'); return 0x80 | (ROW_ADDR[(n / 20) | 0] + (n % 20)); },
    pos: (row, col) => { if (row < 0 || row > 3 || col < 0 || col > 19) throw new Error('pos fora da tela'); return 0x80 | (ROW_ADDR[row] + col); },
    cg: (n) => { if (n < 0 || n > 63) throw new Error('cg(' + n + ') fora de 0..63'); return 0x40 | n; },
    lfsr,
  };

  function assemble(src) {
    const errors = [];
    const lines = src.split(/\r?\n/);
    const symbols = { NOPS, VECTOR };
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
        case 'FRET': out.push(['JBM', ['FRB']]); break;
        // Teclado (rotinas do sistema): ESPERA = A ← próxima tecla; TECLA = A ← tecla ou 0
        case 'ESPERA': case 'TECLA': { const l = L(); out.push(['LDI', ['bank(' + l + ')']], ['STA', ['KRB']], ['LDI', [l + ' & 255']], ['STA', ['KRA']], ['LJMP', [mn === 'ESPERA' ? 'tc_espera' : 'tc_tecla']], ['__LABEL', [l]]); break; }
        // A ← EEPROM[ROM_TB:ROM_TA]
        case 'LE': { const l = L(); out.push(['LDI', ['bank(' + l + ')']], ['STA', ['ROM_TR']], ['LDI', ['ROM_TB']], ['PTR', []], ['LER', []], ['__LABEL', [l]]); break; }
        // EEPROM[ROM_TB:ROM_TA] ← A, pela rotina "grava" do sistema (espera o fim da gravação)
        case 'GRAVA': out.push(['STA', ['ROM_V']], ...expand('FCALL', ['grava'], ln)); break;
        case 'DELAY': { const l = L(); out.push(['LDI', [args[0] || '10']], ['__LABEL', [l]], ['SUI', ['1']], ['JNZ', [l]]); break; }
        // LCD de RAM: o comando é o próprio PTRI; CLS2 enche a DDRAM com espaços (0x20)
        case 'CMD2': out.push(['PTRI', args]); break;
        case 'CLS2': { const l = L(); out.push(['PTRI', ['1']], ['LDI', ['12']], ['__LABEL', [l]], ['SUI', ['1']], ['JNZ', [l]]); break; }
        case 'CLS1': { const l = L(); out.push(['CMD1', ['1']], ['LDI', ['12']], ['__LABEL', [l]], ['SUI', ['1']], ['JNZ', [l]]); break; }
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
        for (let op = a; op < b; op++) ((ISA[op] ? ISA[op].m : '') + '     ').slice(0, 5).split('').forEach((c) => bytes.push(String(c.charCodeAt(0))));
        items.push({ ln, kind: 'byte', addr, args: bytes }); addr += bytes.length; return;
      }
      if (mn === '.TIPOS') {
        const T = (ins) => (ins.args.length === 2 ? 4 : ins.args.length === 0 ? 0 : { n: 1, m: 2, a: 3 }[ins.args[0]]);
        const bytes = [];
        for (let op = 0; op < NOPS; op++) bytes.push(String(ISA[op] ? T(ISA[op]) : 0xFF));
        items.push({ ln, kind: 'byte', addr, args: bytes }); addr += bytes.length; return;
      }
      if (mn === '.BYTE') { const args = splitArgs(rest); items.push({ ln, kind: 'byte', addr, args }); addr += args.length; return; }
      if (mn === '.TECLAS') { const b = buildKeyTable().map(String); items.push({ ln, kind: 'byte', addr, args: b }); addr += b.length; return; }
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
    rom.fill(0xFF);          // byte livre = 0xFF (como a EEPROM vem de fábrica e como a IDE apaga)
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


  const api = { SIGNALS, S, PULSES, HW_BITS, T_WRITE, physicalWord, VECTOR, NOPS, ISA, BY_NAME, buildMicrocode, microAddr,
    ALU_OPS, UNARY, aluFunc, buildAlu, aluRoms, HD44780, ROW_ADDR, ST7920, ROW3, Machine, assemble, evaluate, romGlyph, KEYS, K, KEY_WHERE,
    buildKeyTable, SHIFT_POS, FN_POS, lfsr, hex, FETCH, sig };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PC = api;
})(typeof self !== 'undefined' ? self : this);
