// Simulador do netlist do PC 74xx mini, chip por chip.
// Lê o netlist (o exportado pelo KiCad e normalizado pelo verificador, ou o
// hardware/projeto.json) e simula cada CI pelo seu comportamento lógico:
// portas, flip-flops, contadores, EEPROMs com o conteúdo gerado pelo emulador
// e os dois LCDs (a tela e a RAM) com o mesmo modelo HD44780 do emulador.
//
// Modelo de tempo: atraso zero, em ondas (delta cycles). Numa onda, todas as
// peças afetadas leem as redes como estavam no começo da onda e só depois as
// saídas são aplicadas. Assim um flip-flop vê o D de antes da borda.
'use strict';
// Roda no Node (testes da CI) e no navegador (modo "Fios e pinos" do emulador)
const PC = typeof module !== 'undefined' && module.exports ? require('../emulador/core.js') : self.PC;

class Sim {
  constructor(netlist, conteudo, opts = {}) {
    this.tipos = netlist.tipos;
    this.netId = new Map();
    this.netName = [];
    this.id('GND'); this.id('+5V');
    this.time = 0;
    this.warnings = [];
    this.conflitos = [];
    this.freq = opts.freq || 10000;
    this.random = !!opts.random;
    this.parts = netlist.pecas.map((p) => this.criarPeca(p, conteudo));
    // Transistor: a base é ligada por um resistor; o modelo lê direto a rede do outro lado dele
    for (const q of this.parts) {
      if (q.tipo !== 'Q_NPN') continue;
      const b = q.net[q.pin.B];
      const r = this.parts.find((p) => p.tipo === 'R' && (p.net[1] === b || p.net[2] === b));
      q.net.BX = r ? (r.net[1] === b ? r.net[2] : r.net[1]) : -1;
      q.pinTipo.BX = 'input';
    }
    const n = this.netName.length;
    this.val = new Uint8Array(n);
    this.val[1] = 1;
    this.forced = new Int8Array(n).fill(-1);
    this.pull = new Int8Array(n).fill(-1);   // pull-up (1) ou pull-down (0) por resistor
    this.fanout = Array.from({ length: n }, () => []);
    this.drivers = Array.from({ length: n }, () => []); // [part, pinNum]
    for (const p of this.parts) {
      for (const [num, net] of Object.entries(p.net)) {
        if (net < 0) continue;
        const tipo = p.pinTipo[num];
        if (tipo === 'input' || tipo === 'bidirectional') if (!this.fanout[net].includes(p)) this.fanout[net].push(p);
        if (tipo === 'output' || tipo === 'tri_state' || tipo === 'open_collector' || tipo === 'bidirectional') this.drivers[net].push([p, num]);
      }
      this.marcarPull(p);
    }
    this.grupo = Int32Array.from({ length: n }, (_, i) => i);
    this.membros = null;
    this.conflito = new Uint8Array(n);
    this.marca = new Uint8Array(n);       // rede já anotada como mudada nesta onda
    this.mudadas = [];                    // redes cujas saídas mudaram nesta onda
    this.dirty = [];                      // peças a reavaliar na próxima onda
    for (const p of this.parts) p.sujo = false;
    this.reagrupar();
    for (const p of this.parts) if (p.eval) this.sujar(p);
    // Primeira acomodação, no instante em que a fonte liga: pulsos espúrios em E
    // caem na janela de 15 ms em que o HD44780 ainda está se reiniciando.
    this.assentar();
    this.warnings.length = 0;
    this.conflitos.length = 0;
  }

  id(nome) {
    if (nome === null || nome === undefined) return -1;
    if (!this.netId.has(nome)) { this.netId.set(nome, this.netName.length); this.netName.push(nome); }
    return this.netId.get(nome);
  }

  criarPeca(p, conteudo) {
    const t = this.tipos[p.peca];
    const part = { ref: p.ref, tipo: p.peca, valor: p.valor, net: {}, pinTipo: {}, pin: {}, idx: {}, out: {}, last: {}, st: {} };
    for (const [num, nome, tipo] of t.pinos) {
      part.net[num] = this.id(p.redes[String(num)]);
      part.pinTipo[num] = tipo;
      part.pin[nome] = num;
      part.idx[nome] = part.net[num];     // rede de cada pino, pelo nome
    }
    // O diodo das teclas: o catodo em nível baixo (dirigido por alguém) puxa o anodo
    if (p.peca === 'DIODO') { part.pinTipo[part.pin.A] = 'open_collector'; part.pinTipo[part.pin.K] = 'input'; }
    const m = MODELOS[p.peca];
    if (m) {
      part.eval = m.eval;
      if (m.init) m.init(part, this, conteudo);
    }
    if (p.peca === 'SW' || p.peca === 'SW_SPDT') part.fechada = p.peca === 'SW_SPDT' ? 'A' : false;
    return part;
  }

  marcarPull(p) {
    const ligar = (a, b) => {
      if (a < 0 || b < 0) return;
      if (b === 1) this.pull[a] = 1; else if (b === 0) this.pull[a] = 0;
    };
    const n = (nome) => p.net[p.pin[nome]];
    if (p.tipo === 'R') { ligar(n('1'), n('2')); ligar(n('2'), n('1')); }
    if (p.tipo === 'R_NET9') for (let i = 0; i < 8; i++) ligar(n('R' + i), n('COM'));
    // Linha do teclado solta: com uma tecla apertada, o resistor do barramento a
    // puxa para cima pelo diodo. Sem tecla, o valor dela não importa.
    if (p.tipo === 'DIODO' && n('K') >= 0 && this.pull[n('K')] < 0) this.pull[n('K')] = 1;
  }

  // ---- leitura e escrita pelas peças ----
  // Pelo nome do pino (modelos simples) ou pelo número (modelos que resolvem
  // os pinos uma vez no init, mais rápidos). Pino sem ligação lê 1.
  v(part, nome) { const net = part.idx[nome]; return net < 0 ? 1 : this.val[net]; }
  out(part, nome, valor) { this.w(part, part.pin[nome], valor); }
  r(part, num) { const net = part.net[num]; return net < 0 ? 1 : this.val[net]; }
  le(part, nums) { let x = 0; for (let i = 0; i < nums.length; i++) x |= this.r(part, nums[i]) << i; return x; }
  sobe(part, num) { const x = this.r(part, num), s = part.last[num] === 0 && x === 1; part.last[num] = x; return s; }
  // 0, 1 ou null (alta impedância). A rede só é revista se a saída mudou.
  w(part, num, valor) {
    if (part.out[num] === valor) return;
    part.out[num] = valor;
    const net = part.net[num];
    if (net >= 0 && !this.marca[net]) { this.marca[net] = 1; this.mudadas.push(net); }
  }
  sujar(p) { if (!p.sujo) { p.sujo = true; this.dirty.push(p); } }
  rising(part, nome) { const x = this.v(part, nome), r = part.last[nome] === 0 && x === 1; part.last[nome] = x; return r; }
  falling(part, nome) { const x = this.v(part, nome), r = part.last[nome] === 1 && x === 0; part.last[nome] = x; return r; }
  bus(part, prefixo, n) { let x = 0; for (let i = 0; i < n; i++) x |= this.v(part, prefixo + i) << i; return x; }

  // ---- chaves: redes ligadas por chaves fechadas viram um grupo ----
  reagrupar() {
    const n = this.netName.length;
    const pai = Int32Array.from({ length: n }, (_, i) => i);
    const raiz = (x) => { while (pai[x] !== x) { pai[x] = pai[pai[x]]; x = pai[x]; } return x; };
    const unir = (a, b) => { if (a >= 0 && b >= 0) pai[raiz(a)] = raiz(b); };
    for (const p of this.parts) {
      if (p.tipo === 'SW' && p.fechada) unir(p.net[1], p.net[2]);
      if (p.tipo === 'SW_SPDT') unir(p.net[2], p.net[p.fechada === 'A' ? 1 : 3]);
    }
    const membros = new Map();
    for (let i = 0; i < n; i++) { const r = raiz(i); this.grupo[i] = r; if (!membros.has(r)) membros.set(r, []); membros.get(r).push(i); }
    this.membros = membros;
    for (let i = 0; i < n; i++) this.resolver(i, true);
  }

  resolver(net, inicial) {
    const nets = this.membros.get(this.grupo[net]);
    let forte = -1, conflito = false, fraco = -1;
    for (const k of nets) {
      if (this.forced[k] >= 0) { forte = this.forced[k]; conflito = false; break; }
      if (k === 0 || k === 1) { if (forte >= 0 && forte !== k) conflito = true; forte = k; }
      for (const [p, num] of this.drivers[k]) {
        const o = p.out[num];
        if (o === null || o === undefined) continue;
        if (forte >= 0 && forte !== o) conflito = true;
        forte = o;
      }
      if (this.pull[k] >= 0) fraco = this.pull[k];
    }
    if (forte < 0) forte = fraco >= 0 ? fraco : this.val[net]; // sem ninguém: mantém o último valor
    for (const k of nets) {
      this.conflito[k] = conflito ? 1 : 0;
      if (this.val[k] !== forte || inicial) {
        this.val[k] = forte;
        for (const p of this.fanout[k]) this.sujar(p);
      }
    }
  }

  forcar(nome, valor) {
    const net = this.netId.get(nome);
    if (net === undefined) throw new Error('rede não existe: ' + nome);
    this.forced[net] = valor === null ? -1 : valor;
    this.aplicarRedes([net]);
    this.assentar();
  }

  apertar(ref, fechada) {
    const p = this.parts.find((x) => x.ref === ref);
    if (!p) throw new Error('chave não existe: ' + ref);
    p.fechada = fechada;
    this.reagrupar();
    for (const q of this.parts) if (q.eval) this.sujar(q);
    this.assentar();
  }

  aplicarRedes(nets) {
    for (const net of nets) this.resolver(net);
  }

  // Ondas até nada mais mudar. Numa onda, cada peça lê as redes como estavam
  // no começo dela; as saídas novas só valem na onda seguinte.
  assentar() {
    let ondas = 0, houveConflito = false;
    while (this.dirty.length) {
      if (++ondas > 2000) throw new Error('o circuito não estabiliza (oscilação?) em t=' + this.time);
      const lista = this.dirty;
      this.dirty = [];
      for (const p of lista) p.sujo = false;
      for (const p of lista) p.eval(this, p);
      const redes = this.mudadas;
      this.mudadas = [];
      for (const net of redes) {
        this.marca[net] = 0;
        this.resolver(net);
        if (this.conflito[net]) houveConflito = true;
      }
    }
    // conflito que sobra depois de estabilizar é real
    if (!houveConflito && !this.conflitoAntes) return;
    this.conflitoAntes = false;
    for (let k = 0; k < this.conflito.length; k++) {
      if (!this.conflito[k]) continue;
      this.conflitoAntes = true;
      const nome = this.netName[k];
      const quem = this.drivers[k].filter(([p, num]) => p.out[num] !== null && p.out[num] !== undefined).map(([p]) => p.ref);
      this.conflitos.push({ t: this.time, rede: nome, quem });
      if (this.conflitos.length > 50) this.conflitos.shift();
    }
  }

  // Meio período do oscilador (a rede OSC_C faz o papel do capacitor do RC)
  meioPeriodo() {
    this.time += 1 / (8 * this.freq);
    const net = this.netId.get('OSC_C');
    this.forced[net] = this.forced[net] === 1 ? 0 : 1;
    this.aplicarRedes([net]);
    this.assentar();
    // conta os cliques do buzzer: descidas do Y6 do 74HCT138
    const bz = this.netId.get('BZ_N');
    if (bz !== undefined) {
      if (this.bzAntes === 1 && this.val[bz] === 0) this.bips = (this.bips || 0) + 1;
      this.bzAntes = this.val[bz];
    }
  }

  valor(prefixo, n) { let x = 0; for (let i = 0; i < n; i++) x |= this.val[this.netId.get(prefixo + i)] << i; return x; }
  get passo() { return this.valor('STEP', 4); }
  estado() {
    return { bank: this.valor('BANK', 8), PC: this.valor('PC', 8), A: this.valor('RA', 8),
      C: this.val[this.netId.get('FLAG_C')], Z: this.val[this.netId.get('FLAG_Z')] };
  }
  lcd(n) { return this.parts.find((p) => p.ref === 'LCD' + n).st.lcd; }

  ligar() {
    this.forcar('OSC_C', 0);
    this.forcar('RST_RC', 1);           // capacitor do reset carregando
    for (let i = 0; i < 16; i++) this.meioPeriodo();
    this.forcar('RST_RC', null);        // o resistor puxa para o GND: reset solto
  }

  // Roda até completar n passos de microcódigo (4 períodos do oscilador cada)
  ciclos(n) { for (let i = 0; i < 8 * n; i++) this.meioPeriodo(); }

  // Roda uma instrução: até o passo voltar a 0
  instrucao(limite = 64) {
    let antes = this.passo, k = 0;
    do {
      this.meioPeriodo();
      const agora = this.passo;
      if (agora === 0 && antes !== 0) return true;
      antes = agora;
    } while (++k < limite * 8);
    return false;
  }
}

const rnd = (sim, n) => (sim.random ? (Math.random() * n) | 0 : 0);
// Números dos pinos pelo nome: pinos(p, 'A B') → {A, B}; pinosL → [A, B]; seq(p, 'D', 8) → [D0..D7]
const pinosL = (p, nomes) => nomes.split(' ').map((n) => { if (!(n in p.pin)) throw new Error(p.ref + ': sem pino ' + n); return p.pin[n]; });
const pinos = (p, nomes) => { const l = pinosL(p, nomes); return Object.fromEntries(nomes.split(' ').map((n, i) => [n, l[i]])); };
const seq = (p, pre, n) => pinosL(p, Array.from({ length: n }, (_, i) => pre + i).join(' '));

// ------------------------------------------------------------------------
// Modelos dos CIs
// ------------------------------------------------------------------------
function portas(fn, n = 4) {
  return { eval(s, p) { for (let g = 1; g <= n; g++) s.out(p, g + 'Y', fn(s.v(p, g + 'A'), s.v(p, g + 'B'))); } };
}
const MODELOS = {
  '74HC132': portas((a, b) => (a & b ? 0 : 1)),
  // Os modelos dos chips do PC mini resolvem os números dos pinos no init
  // (p.k) e leem/escrevem por número: é o que deixa a simulação rápida.
  DIODO: {
    init(p) { p.k = pinos(p, 'A K'); },
    eval(s, p) { s.w(p, p.k.A, s.r(p, p.k.K) ? null : 0); },
  },
  '74HC14': {
    init(p) { p.k = { A: [1, 2, 3, 4, 5, 6].map((g) => p.pin[g + 'A']), Y: [1, 2, 3, 4, 5, 6].map((g) => p.pin[g + 'Y']) }; },
    eval(s, p) { const { A, Y } = p.k; for (let g = 0; g < 6; g++) s.w(p, Y[g], 1 - s.r(p, A[g])); },
  },
  '74HC138': {
    init(p) { p.k = pinos(p, 'G1 ~G2A ~G2B'); p.k.S = pinosL(p, 'A B C'); p.k.Y = seq(p, 'Y', 8); },
    eval(s, p) {
      const k = p.k, sel = s.le(p, k.S);
      const en = s.r(p, k.G1) && !s.r(p, k['~G2A']) && !s.r(p, k['~G2B']);
      for (let i = 0; i < 8; i++) s.w(p, k.Y[i], en && sel === i ? 0 : 1);
    },
  },
  '74HC541': {
    init(p) { p.k = pinos(p, '~OE1 ~OE2'); p.k.A = seq(p, 'A', 8); p.k.Y = seq(p, 'Y', 8); },
    eval(s, p) {
      const k = p.k, en = !s.r(p, k['~OE1']) && !s.r(p, k['~OE2']);
      for (let i = 0; i < 8; i++) s.w(p, k.Y[i], en ? s.r(p, k.A[i]) : null);
    },
  },
  62256: {
    init(p, s, conteudo) { p.st.mem = (conteudo && conteudo[p.ref]) || Uint8Array.from({ length: 32768 }, () => rnd(s, 256)); },
    eval(s, p) {
      const ce = !s.v(p, '~CE'), we = !s.v(p, '~WE'), antes = p.last.WE;
      p.last.WE = we;
      // grava na subida de /WE (fim do pulso), com o dado e o endereço do momento
      if (ce && antes && !we) p.st.mem[s.bus(p, 'A', 15)] = s.bus(p, 'IO', 8);
      const en = ce && !we && !s.v(p, '~OE'), d = p.st.mem[s.bus(p, 'A', 15)];
      for (let i = 0; i < 8; i++) s.out(p, 'IO' + i, en ? (d >> i) & 1 : null);
    },
  },
  '74HC386': portas((a, b) => a ^ b),
  '74HCT05': { eval(s, p) { for (let g = 1; g <= 6; g++) s.out(p, g + 'Y', s.v(p, g + 'A') ? 0 : null); } },
  '74HC393': {
    init(p, s) { p.st.q = [rnd(s, 16), rnd(s, 16)]; },
    eval(s, p) {
      for (const h of [1, 2]) {
        if (s.falling(p, h + 'CLK')) p.st.q[h - 1] = (p.st.q[h - 1] + 1) & 15;
        if (s.v(p, h + 'CLR')) p.st.q[h - 1] = 0;
        'ABCD'.split('').forEach((c, i) => s.out(p, h + 'Q' + c, (p.st.q[h - 1] >> i) & 1));
      }
    },
  },
  '74LS139': {
    eval(s, p) {
      for (const h of [1, 2]) {
        const sel = s.v(p, h + 'A') | (s.v(p, h + 'B') << 1), en = !s.v(p, h + '~G');
        for (let k = 0; k < 4; k++) s.out(p, h + 'Y' + k, en && sel === k ? 0 : 1);
      }
    },
  },
  '74LS279': {
    init(p, s) { p.st.q = [rnd(s, 2), rnd(s, 2), rnd(s, 2), rnd(s, 2)]; },
    eval(s, p) {
      const latch = (i, sBar, rBar) => { if (!sBar) p.st.q[i] = 1; else if (!rBar) p.st.q[i] = 0; s.out(p, (i + 1) + 'Q', p.st.q[i]); };
      latch(0, s.v(p, '1~S1') & s.v(p, '1~S2'), s.v(p, '1~R'));
      latch(1, s.v(p, '2~S'), s.v(p, '2~R'));
      latch(2, s.v(p, '3~S1') & s.v(p, '3~S2'), s.v(p, '3~R'));
      latch(3, s.v(p, '4~S'), s.v(p, '4~R'));
    },
  },
  '74HCT74': {
    init(p, s) {
      p.st.q = [rnd(s, 2), rnd(s, 2)];
      p.k = [1, 2].map((h) => ({ CLK: p.pin[h + 'CLK'], D: p.pin[h + 'D'], PRE: p.pin[h + '~PRE'], CLR: p.pin[h + '~CLR'], Q: p.pin[h + 'Q'], QN: p.pin[h + '~Q'] }));
    },
    eval(s, p) {
      for (let h = 0; h < 2; h++) {
        const k = p.k[h];
        if (s.sobe(p, k.CLK)) p.st.q[h] = s.r(p, k.D);
        const pre = !s.r(p, k.PRE), clr = !s.r(p, k.CLR);
        if (pre) p.st.q[h] = 1; else if (clr) p.st.q[h] = 0;
        s.w(p, k.Q, pre && clr ? 1 : p.st.q[h]);
        s.w(p, k.QN, pre && clr ? 1 : 1 - p.st.q[h]);
      }
    },
  },
  '74HC161': {
    init(p, s) { p.st.q = rnd(s, 16); p.k = pinos(p, '~CLR CLK ~LOAD ENP ENT RCO'); p.k.D = pinosL(p, 'A B C D'); p.k.Q = pinosL(p, 'QA QB QC QD'); },
    eval(s, p) {
      const k = p.k;
      if (s.sobe(p, k.CLK)) {
        if (!s.r(p, k['~LOAD'])) p.st.q = s.le(p, k.D);
        else if (s.r(p, k.ENP) && s.r(p, k.ENT)) p.st.q = (p.st.q + 1) & 15;
      }
      if (!s.r(p, k['~CLR'])) p.st.q = 0;
      for (let i = 0; i < 4; i++) s.w(p, k.Q[i], (p.st.q >> i) & 1);
      s.w(p, k.RCO, s.r(p, k.ENT) && p.st.q === 15 ? 1 : 0);
    },
  },
  '74HCT377': {
    init(p, s) { p.st.q = rnd(s, 256); p.k = pinos(p, '~E CLK'); p.k.D = seq(p, 'D', 8); p.k.Q = seq(p, 'Q', 8); },
    eval(s, p) {
      const k = p.k;
      if (s.sobe(p, k.CLK) && !s.r(p, k['~E'])) p.st.q = s.le(p, k.D);
      for (let i = 0; i < 8; i++) s.w(p, k.Q[i], (p.st.q >> i) & 1);
    },
  },
  // S1 = S0 = 1 carrega os I/O na subida de CP (saídas desligadas); 00 guarda
  '74HC299': {
    init(p, s) { p.st.q = rnd(s, 256); p.k = pinos(p, 'S0 S1 CP ~MR ~OE1 ~OE2'); p.k.IO = seq(p, 'IO', 8); },
    eval(s, p) {
      const k = p.k, s0 = s.r(p, k.S0), s1 = s.r(p, k.S1);
      if (s.sobe(p, k.CP) && s0 && s1) p.st.q = s.le(p, k.IO);
      if (!s.r(p, k['~MR'])) p.st.q = 0;
      const en = !s.r(p, k['~OE1']) && !s.r(p, k['~OE2']) && !(s0 && s1);
      for (let i = 0; i < 8; i++) s.w(p, k.IO[i], en ? (p.st.q >> i) & 1 : null);
    },
  },
  '74HCT574': {
    init(p, s) { p.st.q = rnd(s, 256); p.k = pinos(p, '~OE CLK'); p.k.D = seq(p, 'D', 8); p.k.Q = seq(p, 'Q', 8); },
    eval(s, p) {
      const k = p.k;
      if (s.sobe(p, k.CLK)) p.st.q = s.le(p, k.D);
      const en = !s.r(p, k['~OE']);
      for (let i = 0; i < 8; i++) s.w(p, k.Q[i], en ? (p.st.q >> i) & 1 : null);
    },
  },
  '74LS241': {
    eval(s, p) {
      const e1 = !s.v(p, '1~G'), e2 = s.v(p, '2G');
      for (let i = 1; i <= 4; i++) {
        s.out(p, '1Y' + i, e1 ? s.v(p, '1A' + i) : null);
        s.out(p, '2Y' + i, e2 ? s.v(p, '2A' + i) : null);
      }
    },
  },
  '74HC253': {
    eval(s, p) {
      const sel = s.v(p, 'S0') | (s.v(p, 'S1') << 1);
      for (const h of [1, 2]) s.out(p, h + 'Y', s.v(p, h + '~OE') ? null : s.v(p, h + 'I' + sel));
    },
  },
  '74LS156': {
    init(p) { p.k = pinos(p, '1~G 1C 2~G 2~C'); p.k.S = pinosL(p, 'A B'); p.k.Y1 = seq(p, '1Y', 4); p.k.Y2 = seq(p, '2Y', 4); },
    eval(s, p) {
      const k = p.k, sel = s.le(p, k.S);
      const e1 = !s.r(p, k['1~G']) && s.r(p, k['1C']), e2 = !s.r(p, k['2~G']) && !s.r(p, k['2~C']);
      for (let i = 0; i < 4; i++) {
        s.w(p, k.Y1[i], e1 && sel === i ? 0 : null);
        s.w(p, k.Y2[i], e2 && sel === i ? 0 : null);
      }
    },
  },
  '74LS251': {
    eval(s, p) {
      const en = !s.v(p, '~G'), y = s.v(p, 'D' + (s.v(p, 'A') | (s.v(p, 'B') << 1) | (s.v(p, 'C') << 2)));
      s.out(p, 'Y', en ? y : null);
      s.out(p, 'W', en ? 1 - y : null);
    },
  },
  X28C256: {
    init(p, s, conteudo) {
      p.st.mem = conteudo[p.ref];
      if (!p.st.mem) throw new Error('sem conteúdo para a EEPROM ' + p.ref);
      p.st.ocupada = 0;
      p.k = pinos(p, '~CE ~OE ~WE'); p.k.A = seq(p, 'A', 15); p.k.IO = seq(p, 'IO', 8);
    },
    eval(s, p) {
      const k = p.k, ce = !s.r(p, k['~CE']), we = s.r(p, k['~WE']), antes = p.last.WE;
      p.last.WE = we;
      // Gravação: endereço travado na descida de /WE, dado na subida
      if (ce && antes === 1 && we === 0) p.st.endereco = s.le(p, k.A);
      if (ce && antes === 0 && we === 1 && p.st.endereco !== undefined) {
        if (s.time < p.st.ocupada) s.warnings.push({ t: s.time, msg: p.ref + ': gravação antes de terminar a anterior' });
        p.st.mem[p.st.endereco] = s.le(p, k.IO);
        p.st.ocupada = s.time + PC.T_WRITE;
        p.st.endereco = undefined;
      }
      const en = ce && !s.r(p, k['~OE']) && we;
      let d = p.st.mem[s.le(p, k.A)];
      if (en && s.time < p.st.ocupada) {
        // DATA polling: o bit 7 vem invertido até terminar. LER faz isso de
        // propósito; buscar instrução ali seria erro.
        const msg = p.ref + ': lida enquanto grava (o dado vem errado)';
        if (s.valor('IR', 8) !== PC.BY_NAME.LER.op && !s.warnings.some((w) => w.msg === msg)) s.warnings.push({ t: s.time, msg });
        d ^= 0x80;
      }
      for (let i = 0; i < 8; i++) s.w(p, k.IO[i], en ? (d >> i) & 1 : null);
    },
  },
  // NPN em emissor comum: base em 1 (pelo resistor) → coletor em 0; senão solto (pull-up)
  Q_NPN: {
    init(p) { p.k = { c: p.pin.C }; },
    eval(s, p) { s.w(p, p.k.c, s.r(p, 'BX') ? 0 : null); },
  },
  LCD12864: {
    init(p, s) { p.st.lcd = new PC.ST7920(p.valor, (m) => s.warnings.push({ t: s.time, msg: m })); p.st.lido = null; p.k = pinos(p, 'RS RW E'); p.k.D = seq(p, 'D', 8); },
    eval(s, p) {
      const k = p.k, lcd = p.st.lcd, rw = s.r(p, k.RW), rs = s.r(p, k.RS);
      const e = s.r(p, k.E), antes = p.last.E;
      p.last.E = e;
      if (antes === 0 && e === 1 && rw) p.st.lido = lcd.read(rs, s.time, false);
      if (antes === 1 && e === 0 && !rw) lcd.write(rs, s.le(p, k.D), s.time, false);
      const dirige = e && rw && p.st.lido !== null;
      if (!e) p.st.lido = null;
      for (let i = 0; i < 8; i++) s.w(p, k.D[i], dirige ? (p.st.lido >> i) & 1 : null);
    },
  },
  LCD2004: {
    init(p, s) { p.st.lcd = new PC.HD44780(p.valor, (m) => s.warnings.push({ t: s.time, msg: m })); p.st.lido = null; p.k = pinos(p, 'RS RW E'); p.k.D = seq(p, 'D', 8); },
    eval(s, p) {
      const k = p.k, lcd = p.st.lcd, rw = s.r(p, k.RW), rs = s.r(p, k.RS);
      const e = s.r(p, k.E), antes = p.last.E;
      p.last.E = e;
      if (antes === 0 && e === 1 && rw) p.st.lido = lcd.read(rs, s.time, false);
      if (antes === 1 && e === 0 && !rw) lcd.write(rs, s.le(p, k.D), s.time, false);
      const dirige = e && rw && p.st.lido !== null;
      if (!e) p.st.lido = null;
      for (let i = 0; i < 8; i++) s.w(p, k.D[i], dirige ? (p.st.lido >> i) & 1 : null);
    },
  },
};
// as versões HCT (entradas TTL) têm a mesma lógica
for (const n of ['74HC138', '74HC161', '74HC541', '74HC299']) MODELOS[n.replace('HC', 'HCT')] = MODELOS[n];

// Conteúdo das EEPROMs a partir do emulador
function conteudoPadrao(rom) {
  const mc = PC.buildMicrocode(), alu = PC.buildAlu();
  return { U12: rom.slice(0, 32768), U13: rom.slice(32768), U6: mc.roms[0], U7: mc.roms[1], U17: alu.lo, U18: alu.hi };
}

if (typeof module !== 'undefined' && module.exports) module.exports = { Sim, MODELOS, conteudoPadrao };
else self.NETSIM = { Sim, MODELOS, conteudoPadrao };
