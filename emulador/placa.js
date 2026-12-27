// Placa: o PC 74xx mini simulado fio a fio. Usa o netlist do esquema do KiCad
// (hardware/projeto.json) e o simulador chip por chip (simulacao/netsim.js), e
// oferece a mesma interface da Machine do core.js, para a página do emulador
// trocar de modo sem mudar o resto.
//
// Cada passo do microcódigo são 4 períodos do oscilador (8 meios períodos); a
// cada meio período o 74HC14 vira, as fases andam e os 20 CIs reagem pelos
// fios. As EEPROMs de programa usam a mesma memória do emulador rápido: o que a
// IDE ou o compilador gravam vale nos dois modos.
'use strict';
{
  const node = typeof module !== 'undefined' && module.exports;
  const P = node ? require('./core.js') : self.PC;
  const HLT = P.BY_NAME.HLT.op;

  // Cada código de tecla: a chave K<linha><coluna> do esquema, a linha ROWn
  // que a lê e se ela vem com Shift (chave K30) ou Fn (K31)
  const TECLA = {};
  P.KEYS.forEach((linha, pr) => linha.forEach((k, pc) => {
    if (!k) return;
    [[1, 0, 0], [2, 1, 0], [3, 0, 1], [4, 1, 1]].forEach(([i, shift, fn]) => {
      const code = typeof k[i] === 'string' ? k[i].charCodeAt(0) : k[i];
      if (!(code in TECLA)) TECLA[code] = { ref: 'K' + pr + pc, linha: pr * 2 + (pc >= 5 ? 1 : 0), shift, fn };
    });
  }));

  // Nome de quem dirige o barramento, como no emulador rápido
  const NO_BARRAMENTO = { U12: 'ROM', U13: 'ROM nova', U15: 'A', U9: 'L', U14: 'B', LCD1: 'LCD', LCD2: 'LCD de RAM', LCD3: 'Tela gráfica' };

  // O que cada CI faz, para a vista de pinos
  const FUNCAO = {
    U1: 'Oscilador, reset e pulsos E dos LCDs (Schmitt)', U2: 'Fases S0 a S3 (contador Johnson)',
    U3: 'Pulsos: E, E2, /WE, L, teclado e buzzer', U4: 'Passo do microcódigo', U5: 'Registrador de instrução (IR)',
    U6: 'Microcódigo, bits 0 a 7', U7: 'Microcódigo, bits 8 a 15', U8: 'Banco', U9: 'Retorno L',
    U10: 'Contador de programa, bits 0 a 3', U11: 'Contador de programa, bits 4 a 7',
    U12: 'EEPROM de programa (sistema)', U13: 'EEPROM nova (bancos 128 a 255)', U14: 'Registrador B',
    U15: 'A → barramento', U16: 'Linhas do teclado', U17: 'ALU, metade baixa', U18: 'ALU, metade alta',
    U19: 'Registrador A', U20: 'Flags C e Z', LCD1: 'LCD da tela', LCD2: 'LCD de RAM', LCD3: 'Tela gráfica ST7920 (opcional)',
  };

  class Placa {
    // netlist: o JSON do esquema; NS: o módulo netsim; rom: as duas EEPROMs de
    // programa (64 KB), compartilhadas com o emulador rápido
    constructor(netlist, NS, rom) {
      this.netlist = netlist;
      this.NS = NS;
      this.rom = rom || new Uint8Array(65536);
      this.mc = P.buildMicrocode();
      this.alu = P.buildAlu();
      this.livre = 0; this.catalogo = -1;
      this.warnings = [];
      this.onWarn = null;
      this._freq = 10000;
      this.turbo = false;
      this.randomPowerOn = true;
      this.amostrar = false;     // a vista da placa pede a média de cada rede entre dois desenhos
      this.reset();
    }
    get freq() { return this._freq; }
    set freq(v) { this._freq = v; if (this.sim) this.sim.freq = v; }

    warn(msg) {
      const last = this.warnings[this.warnings.length - 1];
      if (last && last.msg === msg) { last.count++; last.cycle = this.cycles; return; }
      const item = { msg, cycle: this.cycles, pc: this.instrPC, count: 1 };
      this.warnings.push(item);
      if (this.warnings.length > 200) this.warnings.shift();
      if (this.onWarn) this.onWarn(item);
    }
    load(rom, symbols) {
      if (rom !== this.rom) this.rom.set(rom);
      if (symbols && symbols.LIVRE !== undefined) { this.livre = symbols.LIVRE; this.catalogo = symbols.CATALOGO; }
    }

    // Reiniciar é desligar e ligar a placa: os chips sem reset começam com lixo
    // (randomPowerOn) e os LCDs passam pela inicialização deles.
    reset() {
      const conteudo = {
        U12: this.rom.subarray(0, 32768), U13: this.rom.subarray(32768),
        U6: this.mc.roms[0], U7: this.mc.roms[1], U17: this.alu.lo, U18: this.alu.hi,
      };
      const s = this.sim = new this.NS.Sim(this.netlist, conteudo, { freq: this._freq, random: this.randomPowerOn });
      const ids = (pre, n) => Int32Array.from({ length: n }, (_, i) => s.netId.get(pre + i));
      this.redes = {
        BUS: ids('BUS', 8), RA: ids('RA', 8), IR: ids('IR', 8), PC: ids('PC', 8), BANK: ids('BANK', 8),
        STEP: ids('STEP', 4), ROW: ids('ROW', 8), C: s.netId.get('FLAG_C'), Z: s.netId.get('FLAG_Z'),
      };
      this.peca = {};
      for (const p of s.parts) this.peca[p.ref] = p;
      this.halted = false;
      this.meios = 0; this.instructions = 0; this.instrPC = 0;
      this.bips = 0; this.bipT = -1; this.bipP = 0;
      this.keyQueue = []; this.keyNow = null;
      this.warnings.length = 0;
      s.ligar();
      // Com os flip-flops em estado aleatório, um pulso espúrio em E/E2 pode
      // sair enquanto o reset segura a CPU: cai nos 15 ms em que o HD44780
      // ainda se inicializa e ignora comandos, então não é aviso. Conflitos ficam.
      s.warnings.length = 0;
      this.lcd1 = s.lcd(1);
      this.lcd2 = s.lcd(2);
      this.lcd3 = s.parts.some((p) => p.ref === 'LCD3') ? s.lcd(3) : null;
      this.passoAntes = this.step;
      this.bipsSim = s.bips || 0;
      this.soma = new Float32Array(s.netName.length);
      this.amostras = 0;
      this.drena();
    }

    // ---- teclado: um dedo fechando as chaves da matriz ----
    // Como no emulador rápido: a tecla fica fechada até o programa ler a linha
    // dela 3 vezes e passarem 30 ms (ou até soltar, se segura), e depois fica
    // aberta do mesmo jeito antes da próxima. Ler a linha é o 74LS156 baixar a
    // rede ROWn dela.
    pressKey(code, segura) {
      const t = TECLA[code & 255];
      if (!t) { this.warn('Tecla 0x' + P.hex(code) + ' não existe no teclado'); return; }
      this.keyQueue.push(Object.assign({ code: code & 255, segura: !!segura }, t));
    }
    releaseKey(code) {
      const solta = (w) => { if (w.code === (code & 255)) w.segura = false; };
      this.keyQueue.forEach(solta);
      if (this.keyNow) solta(this.keyNow.w);
    }
    keyBusy() { return this.keyQueue.length > 0 || this.keyNow !== null; }
    chaves(w, fechada) {
      if (w.shift) this.sim.apertar('K30', fechada);
      if (w.fn) this.sim.apertar('K31', fechada);
      this.sim.apertar(w.ref, fechada);
    }
    dedo() {
      const s = this.sim;
      let k = this.keyNow;
      if (!k) {
        if (!this.keyQueue.length) return;
        const w = this.keyQueue.shift();
        this.chaves(w, true);
        this.keyNow = { w, fase: 0, lidas: 0, desde: s.time, antes: 1 };
        return;
      }
      const v = s.val[this.redes.ROW[k.w.linha]];
      if (k.antes === 1 && v === 0) k.lidas++;
      k.antes = v;
      if (k.lidas >= 3 && s.time - k.desde >= 0.03 && !(k.fase === 0 && k.w.segura)) {
        if (k.fase === 0) { this.chaves(k.w, false); k.fase = 1; k.lidas = 0; k.desde = s.time; }
        else this.keyNow = null;
      }
    }

    // ---- execução ----
    meio() {
      const s = this.sim;
      s.meioPeriodo();
      this.meios++;
      const st = this.step;
      if (st !== this.passoAntes) {
        if (st === 0) { this.instructions++; this.instrPC = (this.bank << 8) | this.PC; }
        if (st === 1 && this.IR === HLT) this.halted = true;
        this.passoAntes = st;
      }
      if (s.bips !== this.bipsSim) { this.bipsSim = s.bips; this.bips++; this.bipP = s.time - this.bipT; this.bipT = s.time; }
      if (this.keyNow || this.keyQueue.length) this.dedo();
      // um meio período a cada 3 (3 e os 8 meios períodos do passo não têm
      // divisor comum, então todas as fases entram na média)
      if (this.amostrar && this.meios % 3 === 0) {
        const v = s.val, a = this.soma;
        for (let i = 0; i < a.length; i++) a[i] += v[i];
        this.amostras++;
      }
    }
    // Nível de cada rede para desenhar: a fração do tempo em 1 desde a última
    // vez (ou o nível agora, se a placa não rodou); zera a média
    niveis(saida) {
      const v = this.sim.val, a = this.soma, n = this.amostras;
      for (let i = 0; i < a.length; i++) saida[i] = n ? a[i] / n : v[i];
      a.fill(0);
      this.amostras = 0;
      return saida;
    }
    // Um meio período do oscilador (o botão "Meio período" da vista de pinos)
    halfClock() { this.meio(); this.drena(); }
    clock() { for (let i = 0; i < 8; i++) this.meio(); this.drena(); return true; }
    run(n) { for (let i = 0; i < n && !this.halted; i++) for (let j = 0; j < 8; j++) this.meio(); this.drena(); }
    runInstruction() {
      const n = this.instructions;
      for (let i = 0; i < 32 * 8 && this.instructions === n; i++) this.meio();
      this.drena();
    }
    // Avisos e conflitos do simulador viram avisos da página
    drena() {
      const s = this.sim;
      for (const w of s.warnings) this.warn(w.msg);
      s.warnings.length = 0;
      for (const c of s.conflitos) this.warn('Conflito na rede ' + c.rede + ': ' + c.quem.join(' e ') + ' dirigem ao mesmo tempo');
      s.conflitos.length = 0;
    }

    // ---- estado, lido dos fios ----
    bits(redes) { let x = 0; for (let i = 0; i < redes.length; i++) x |= this.sim.val[redes[i]] << i; return x; }
    get cycles() { return this.meios >> 3; }
    get time() { return this.sim.time; }
    get A() { return this.bits(this.redes.RA); }
    get IR() { return this.bits(this.redes.IR); }
    get PC() { return this.bits(this.redes.PC); }
    get bank() { return this.bits(this.redes.BANK); }
    get step() { return this.bits(this.redes.STEP); }
    get bus() { return this.bits(this.redes.BUS); }
    get C() { return this.sim.val[this.redes.C]; }
    get Z() { return this.sim.val[this.redes.Z]; }
    get L() { return this.peca.U9.st.q; }
    get B() { return this.peca.U14.st.q; }
    // a palavra de microcódigo que as EEPROMs U6 e U7 entregam agora
    get ctrl() { return this.mc.words[P.microAddr(this.IR, this.step, this.C, this.Z)]; }
    // quem está dirigindo o barramento agora (pelas saídas ligadas nas redes BUS)
    get drivers() {
      const s = this.sim, quem = new Set();
      for (const net of this.redes.BUS) {
        for (const k of s.membros.get(s.grupo[net])) {
          for (const [p, num] of s.drivers[k]) {
            const o = p.out[num];
            if (o === null || o === undefined) continue;
            quem.add(NO_BARRAMENTO[p.ref] || (p.tipo === 'DIODO' ? 'Teclado' : p.ref));
          }
        }
      }
      return [...quem].join(',');
    }
    ramAt(a) { return a & 0x80 ? this.lcd2.ddram[a & 127] : this.lcd2.cgram[a & 63]; }

    // ---- vista de pinos ----
    // Os CIs e LCDs, com o que fazem
    chips() {
      return this.sim.parts.filter((p) => /^(U|LCD)\d/.test(p.ref))
        .sort((a, b) => a.ref.localeCompare(b.ref, 'en', { numeric: true }))
        .map((p) => ({ ref: p.ref, tipo: p.tipo, funcao: FUNCAO[p.ref] || '' }));
    }
    // Cada pino de um CI: número, nome, rede, nível e se o CI o está dirigindo
    // (dir: 1 = sai nível, 0 = desligado/alta impedância, null = entrada ou alimentação)
    pinos(ref) {
      const s = this.sim, p = this.peca[ref];
      return this.netlist.tipos[p.tipo].pinos.map(([num, nome, tipo]) => {
        const net = p.net[num];
        const saida = tipo !== 'input' && tipo !== 'power_in' && tipo !== 'passive';
        const o = p.out[num];
        return {
          num, nome, tipo, rede: net >= 0 ? s.netName[net] : null,
          nivel: net >= 0 ? s.val[net] : null,
          dir: saida ? (o === 0 || o === 1 ? 1 : 0) : null,
          conflito: net >= 0 && !!s.conflito[net],
        };
      }).sort((a, b) => a.num - b.num);
    }
    get fase() { const v = (n) => this.sim.val[this.sim.netId.get(n)]; return ['S0', 'S1', 'S3', 'S2'][v('QA') | (v('QB') << 1)]; }
  }

  Placa.TECLA = TECLA;
  if (node) module.exports = { Placa, TECLA };
  else self.Placa = Placa;
}
