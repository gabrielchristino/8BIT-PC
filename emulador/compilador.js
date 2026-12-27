// Compilador de uma linguagem no estilo C/JS para o PC 74xx mini.
// Roda no computador (no navegador ou no Node) e gera os mesmos comandos
// que a IDE do PC mostra: o programa compilado vira um programa comum do
// catálogo, que o menu roda e a IDE abre.
//
// A linguagem trabalha com números de 8 bits (0 a 255, as contas dão a volta).
//   var x = 5;  let y;  const N = 10;  int z = 1;  var lista[8];
//   if (...) { } else { }   while (...) { }   for (i = 0; i < 10; i++) { }
//   break; continue; return x;
//   function soma(a, b) { return a + b; }   (ou: int soma(int a, int b) { ... })
//   + - * / %  & | ^ ~  << >> (por número fixo)  == != < > <= >=  && || !
//   Prontas: cls(), print("texto", x, ...), putc(c), cursor(linha, coluna),
//   key(), waitkey(), beep(), tone(periodo, vezes), delay(n), rnd(), exit()
//   Teclas: ESC, ENTER, BS, LEFT, RIGHT, UP, DOWN, F1..F10
//   Tela gráfica (ST7920, 128x64): gcls() liga e apaga; gpos(coluna 0-7, y 0-63)
//   e gbyte(b) escrevem 8 pixels de uma vez (dois gbyte por coluna de 16);
//   pixel(x, y) acende um ponto; gcursor(linha 0-3, coluna 0-15), gprint(...)
//   e gputc(c) escrevem no texto da tela gráfica (16x4, por cima do desenho).
// Não há recursão (cada função tem as suas células fixas na RAM).
(function (root) {
  const PC = root.PC || (typeof require !== 'undefined' ? require('./core.js') : null);

  class Erro extends Error { constructor(msg, line) { super(msg); this.line = line; } }

  // ------------------------------------------------------------ léxico
  const OPS = ['<<=', '>>=', '&&', '||', '==', '!=', '<=', '>=', '<<', '>>', '++', '--', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=',
    '+', '-', '*', '/', '%', '&', '|', '^', '~', '!', '<', '>', '=', '(', ')', '{', '}', '[', ']', ';', ','];
  function lex(src) {
    const toks = [];
    let i = 0, line = 1;
    const esc = (c) => ({ n: 10, t: 9, '0': 0, '\\': 92, "'": 39, '"': 34 }[c]);
    while (i < src.length) {
      const ch = src[i];
      if (ch === '\n') { line++; i++; continue; }
      if (/\s/.test(ch)) { i++; continue; }
      if (src.startsWith('//', i)) { while (i < src.length && src[i] !== '\n') i++; continue; }
      if (src.startsWith('/*', i)) {
        const e = src.indexOf('*/', i + 2);
        if (e < 0) throw new Erro('Comentário /* sem */', line);
        for (let k = i; k < e; k++) if (src[k] === '\n') line++;
        i = e + 2; continue;
      }
      let m;
      if ((m = /^(0x[0-9a-fA-F]+|0b[01]+|\d+)/.exec(src.slice(i, i + 20)))) {
        const t = m[1];
        const v = t.startsWith('0b') ? parseInt(t.slice(2), 2) : Number(t);
        toks.push({ t: 'num', v, line }); i += t.length; continue;
      }
      if ((m = /^[A-Za-z_]\w*/.exec(src.slice(i, i + 64)))) { toks.push({ t: 'id', v: m[0], line }); i += m[0].length; continue; }
      if (ch === "'") {
        let c = src[i + 1], n = 3;
        if (c === '\\') { c = esc(src[i + 2]); n = 4; if (c === undefined) throw new Erro('Caractere especial desconhecido', line); } else c = c.charCodeAt(0);
        if (src[i + n - 1] !== "'") throw new Erro("Caractere entre aspas simples: 'a'", line);
        toks.push({ t: 'num', v: c, line }); i += n; continue;
      }
      if (ch === '"') {
        let s = []; i++;
        while (i < src.length && src[i] !== '"') {
          if (src[i] === '\n') throw new Erro('Texto sem aspas no fim', line);
          if (src[i] === '\\') { const c = esc(src[i + 1]); if (c === undefined) throw new Erro('Caractere especial desconhecido', line); s.push(c); i += 2; } else { s.push(src.charCodeAt(i)); i++; }
        }
        if (src[i] !== '"') throw new Erro('Texto sem aspas no fim', line);
        i++; toks.push({ t: 'str', v: s, line }); continue;
      }
      const op = OPS.find((o) => src.startsWith(o, i));
      if (!op) throw new Erro('Símbolo desconhecido: ' + ch, line);
      toks.push({ t: 'op', v: op, line }); i += op.length;
    }
    toks.push({ t: 'eof', v: '', line });
    return toks;
  }

  // ------------------------------------------------------------ sintaxe
  const TIPOS = new Set(['var', 'let', 'int', 'byte', 'char', 'unsigned', 'uint8_t', 'auto']);
  const RESERVADAS = new Set(['if', 'else', 'while', 'for', 'do', 'break', 'continue', 'return', 'function', 'void', 'const', 'true', 'false', ...TIPOS]);
  function parse(toks) {
    let p = 0;
    const peek = (k = 0) => toks[p + k];
    const is = (v, k = 0) => (toks[p + k].t === 'op' || toks[p + k].t === 'id') && toks[p + k].v === v;
    const next = () => toks[p++];
    const expect = (v) => { if (!is(v)) throw new Erro('Esperava "' + v + '" e veio "' + (peek().v || 'fim') + '"', peek().line); return next(); };
    const ident = () => {
      const t = next();
      if (t.t !== 'id' || RESERVADAS.has(t.v)) throw new Erro('Esperava um nome e veio "' + (t.v || 'fim') + '"', t.line);
      return t.v;
    };

    function program() {
      const body = [];
      while (peek().t !== 'eof') body.push(statement(true));
      return body;
    }
    function isFuncDecl() {
      if (is('function')) return true;
      if ((is('void') || TIPOS.has(peek().v)) && peek(1).t === 'id' && peek(2).t === 'op' && peek(2).v === '(') return true;
      return false;
    }
    function funcDecl() {
      const line = peek().line;
      next();
      const name = ident();
      expect('(');
      const params = [];
      if (!is(')')) {
        do {
          while (TIPOS.has(peek().v) && peek(1).t === 'id') next();
          params.push(ident());
        } while (is(',') && next());
      }
      expect(')');
      const body = block();
      return { k: 'func', name, params, body, line };
    }
    function block() {
      expect('{');
      const body = [];
      while (!is('}')) { if (peek().t === 'eof') throw new Erro('Falta fechar "}"', peek().line); body.push(statement(false)); }
      next();
      return { k: 'block', body };
    }
    function declaration(isConst) {
      const line = peek().line;
      const out = [];
      do {
        const name = ident();
        if (is('[')) {
          next();
          const n = expr();
          expect(']');
          if (isConst) throw new Erro('const não pode ser lista', line);
          let init = null;
          if (is('=')) { next(); init = arrayInit(); }
          out.push({ k: 'arr', name, size: n, init, line });
        } else {
          let init = null;
          if (is('=')) { next(); init = expr(); }
          if (isConst && !init) throw new Erro('const precisa de valor: const ' + name + ' = ...', line);
          out.push({ k: isConst ? 'const' : 'var', name, init, line });
        }
      } while (is(',') && next());
      return out.length === 1 ? out[0] : { k: 'multi', list: out };
    }
    function arrayInit() {
      const line = peek().line;
      if (peek().t === 'str') return next().v.map((v) => ({ k: 'num', v, line }));
      expect('{');
      const list = [];
      if (!is('}')) do { list.push(expr()); } while (is(',') && next());
      expect('}');
      return list;
    }
    function simple() {
      // declaração ou expressão (sem o ;), usada também no for
      if (is('const')) { next(); while (TIPOS.has(peek().v) && peek(1).t === 'id') next(); return declaration(true); }
      if (TIPOS.has(peek().v)) { next(); while (TIPOS.has(peek().v)) next(); return declaration(false); }
      const line = peek().line;
      return { k: 'expr', e: expr(), line };
    }
    function statement(top) {
      const t = peek();
      if (is(';')) { next(); return { k: 'block', body: [] }; }
      if (is('{')) return block();
      if (isFuncDecl()) {
        if (!top) throw new Erro('Funções só podem ser criadas fora de outras funções', t.line);
        return funcDecl();
      }
      if (is('if')) {
        next(); expect('(');
        const c = expr(); expect(')');
        const a = statement(false);
        let b = null;
        if (is('else')) { next(); b = statement(false); }
        return { k: 'if', c, a, b, line: t.line };
      }
      if (is('while')) {
        next(); expect('(');
        const c = expr(); expect(')');
        return { k: 'while', c, body: statement(false), line: t.line };
      }
      if (is('do')) {
        next();
        const body = statement(false);
        expect('while'); expect('(');
        const c = expr(); expect(')'); expect(';');
        return { k: 'dowhile', c, body, line: t.line };
      }
      if (is('for')) {
        next(); expect('(');
        const init = is(';') ? null : simple(); expect(';');
        const c = is(';') ? null : expr(); expect(';');
        const step = is(')') ? null : { k: 'expr', e: expr(), line: t.line }; expect(')');
        return { k: 'for', init, c, step, body: statement(false), line: t.line };
      }
      if (is('break') || is('continue')) { next(); expect(';'); return { k: t.v, line: t.line }; }
      if (is('return')) {
        next();
        const e = is(';') ? null : expr();
        expect(';');
        return { k: 'return', e, line: t.line };
      }
      const s = simple();
      expect(';');
      return s;
    }

    // expressões, da menor para a maior precedência
    const BIN = [['||'], ['&&'], ['|'], ['^'], ['&'], ['==', '!='], ['<', '>', '<=', '>='], ['<<', '>>'], ['+', '-'], ['*', '/', '%']];
    const ASSIGN = ['=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>='];
    function expr() {
      const left = binary(0);
      const t = peek();
      if (t.t === 'op' && ASSIGN.includes(t.v)) {
        next();
        if (left.k !== 'id' && left.k !== 'index') throw new Erro('Só dá para atribuir a uma variável ou item de lista', t.line);
        const right = expr();
        return { k: 'assign', op: t.v, target: left, e: right, line: t.line };
      }
      return left;
    }
    function binary(level) {
      if (level >= BIN.length) return unary();
      let left = binary(level + 1);
      while (peek().t === 'op' && BIN[level].includes(peek().v)) {
        const t = next();
        const right = binary(level + 1);
        left = { k: 'bin', op: t.v, a: left, b: right, line: t.line };
      }
      return left;
    }
    function unary() {
      const t = peek();
      if (t.t === 'op' && ['-', '~', '!', '+'].includes(t.v)) { next(); return { k: 'un', op: t.v, a: unary(), line: t.line }; }
      if (t.t === 'op' && (t.v === '++' || t.v === '--')) {
        next();
        const a = unary();
        if (a.k !== 'id' && a.k !== 'index') throw new Erro(t.v + ' só em variável', t.line);
        return { k: 'assign', op: t.v === '++' ? '+=' : '-=', target: a, e: { k: 'num', v: 1, line: t.line }, line: t.line };
      }
      return postfix();
    }
    function postfix() {
      let e = primary();
      for (;;) {
        const t = peek();
        if (is('[')) {
          next();
          const i = expr();
          expect(']');
          if (e.k !== 'id') throw new Erro('Só listas têm [ ]', t.line);
          e = { k: 'index', name: e.name, i, line: t.line };
        } else if (is('++') || is('--')) {
          next();
          if (e.k !== 'id' && e.k !== 'index') throw new Erro(t.v + ' só em variável', t.line);
          e = { k: 'post', op: t.v, target: e, line: t.line };
        } else return e;
      }
    }
    function primary() {
      const t = next();
      if (t.t === 'num') return { k: 'num', v: t.v, line: t.line };
      if (t.t === 'str') return { k: 'str', v: t.v, line: t.line };
      if (t.t === 'id') {
        if (t.v === 'true') return { k: 'num', v: 1, line: t.line };
        if (t.v === 'false') return { k: 'num', v: 0, line: t.line };
        if (RESERVADAS.has(t.v)) throw new Erro('"' + t.v + '" não pode ficar aqui', t.line);
        if (is('(')) {
          next();
          const args = [];
          if (!is(')')) do { args.push(expr()); } while (is(',') && next());
          expect(')');
          return { k: 'call', name: t.v, args, line: t.line };
        }
        return { k: 'id', name: t.v, line: t.line };
      }
      if (t.t === 'op' && t.v === '(') { const e = expr(); expect(')'); return e; }
      throw new Erro('Não esperava "' + (t.v || 'fim') + '" aqui', t.line);
    }
    return program();
  }

  // ------------------------------------------------------------ memória
  // RAM = DDRAM do LCD de RAM. Duas faixas de endereços seguidos (para as
  // listas): 0x00-0x27 (linhas 1 e 3) e 0x40-0x5F (linha 2 e começo da 4).
  // O fim da linha 4 (0x60-0x67) mostra as variáveis do sistema.
  const FAIXAS = [[0x00, 0x28], [0x40, 0x60]];
  class Memoria {
    constructor() { this.fr = FAIXAS.map(([a, b]) => ({ lo: a, hi: b })); this.usadas = 0; }
    // da frente: variáveis e listas
    frente(n, line) {
      for (const f of this.fr) if (f.hi - f.lo >= n) { const a = f.lo; f.lo += n; this.usadas += n; return 0x80 | a; }
      throw new Erro('A RAM acabou: o PC tem 72 células para variáveis, listas e contas', line);
    }
    // do fim: células de trabalho do compilador
    fundo(n, line) {
      for (let i = this.fr.length - 1; i >= 0; i--) { const f = this.fr[i]; if (f.hi - f.lo >= n) { f.hi -= n; this.usadas += n; return 0x80 | f.hi; } }
      throw new Erro('A RAM acabou: o PC tem 72 células para variáveis, listas e contas', line);
    }
  }

  const TECLAS = { ESC: 0x1B, ENTER: 0x0D, BS: 0x08, LEFT: 0x1C, RIGHT: 0x1D, UP: 0x1E, DOWN: 0x1F, CLEAR: 0x0C };
  for (let i = 1; i <= 10; i++) TECLAS['F' + i] = 0x80 + i;
  const PRONTAS = { cls: 0, print: -1, putc: 1, cursor: 2, key: 0, waitkey: 0, beep: 0, tone: 2, delay: 1, rnd: 0, exit: 0, lcd: 1, pressed: 1,
    gcls: 0, gpos: 2, gbyte: 1, pixel: 2, gcursor: 2, gprint: -1, gputc: 1 };
  const ROW = [0x00, 0x40, 0x14, 0x54];
  const h2 = (v) => '0x' + (v & 255).toString(16).toUpperCase().padStart(2, '0');
  // letra visível entre aspas (fica legível no assembly), senão o número
  const letra = (c) => (c >= 0x20 && c < 0x7F && c !== 0x27 && c !== 0x5C ? "'" + String.fromCharCode(c) + "'" : String(c));

  // ------------------------------------------------------------ geração
  function gerar(ast, usos) {
    const mem = new Memoria();
    const code = [];          // {lab} ou {m, a: [..], line}
    let nl = 0;
    const L = (s) => 'cc_' + (s || 'l') + (nl++);
    const emit = (m, ...a) => code.push({ m, a: a.map(String) });
    const label = (l) => code.push({ lab: l });

    // funções do usuário: primeiro registra todas (podem ser chamadas antes de criadas)
    const funcs = {};
    const globais = { vars: {}, parent: null };
    for (const s of ast) {
      if (s.k !== 'func') continue;
      if (funcs[s.name] || PRONTAS[s.name] !== undefined) throw new Erro('A função ' + s.name + ' já existe', s.line);
      funcs[s.name] = { node: s, label: 'cc_f_' + s.name, ret: null, params: [], calls: new Set(), temps: [] };
    }
    // constantes de teclas
    Object.keys(TECLAS).forEach((k) => { globais.vars[k] = { k: 'const', v: TECLAS[k] }; });

    const helpers = {};       // rotinas prontas usadas: nome → {label, cells}
    function helper(nome) {
      if (helpers[nome]) return helpers[nome];
      // usada uma vez só (contado numa primeira passada): vai direto no lugar
      const dentro = !!usos && usos[nome] === 1;
      const h = { nome, dentro, label: 'cc_h_' + nome, ret: dentro ? null : mem.fundo(2, 0), cel: {} };
      const n = { pn: ['v', 'c', 'd'], pn3: ['v', 'c', 'd'], gcl: [], gp: ['c', 'y'], px: ['x', 'y', 'k', 'm'], mul: ['a', 'b', 'r', 'n'], div: ['a', 'b', 'q'], cur: ['l', 'c', 't'], tone: ['p', 'n'], delay: ['n'] }[nome];
      n.forEach((c) => { h.cel[c] = mem.fundo(1, 0); });
      if (nome === 'px') { const b = mem.fundo(2, 0); h.cel.hi = b; h.cel.lo = b + 1; }   // duas células seguidas: IN3 avança o ponteiro
      helpers[nome] = h;
      return h;
    }
    const contagem = {};
    const corpo = (h) => corpoDe(h, emit, label, L);
    function usa(h) {
      contagem[h.nome] = (contagem[h.nome] || 0) + 1;
      if (h.dentro) corpo(h); else chama(h.label, h.ret);
    }
    let semente = null;

    // ---- contexto de função
    let ctx = null;
    // o programa principal declara direto nas globais: as funções também as veem
    function novoCtx(nome, f) { return { nome, f, scope: f ? { vars: {}, parent: globais } : globais, loops: [], temps: f ? f.temps : [] }; }
    function temp(d) { while (ctx.temps.length <= d) ctx.temps.push(mem.fundo(1, 0)); return ctx.temps[d]; }
    function acha(name, line) {
      for (let s = ctx.scope; s; s = s.parent) if (s.vars[name]) return s.vars[name];
      if (funcs[name] || PRONTAS[name] !== undefined) throw new Erro(name + ' é uma função: use ' + name + '(...)', line);
      throw new Erro('A variável ' + name + ' não foi criada (use var ' + name + ')', line);
    }

    // ---- avaliação de constantes
    function cte(e) {
      if (e.k === 'num') return e.v & 255;
      if (e.k === 'id') { try { const v = acha(e.name, e.line); return v.k === 'const' ? v.v : null; } catch (x) { return null; } }
      if (e.k === 'un') {
        const a = cte(e.a); if (a === null) return null;
        return ({ '-': -a, '+': a, '~': ~a, '!': a ? 0 : 1 })[e.op] & 255;
      }
      if (e.k === 'bin') {
        const a = cte(e.a), b = cte(e.b); if (a === null || b === null) return null;
        const r = {
          '+': a + b, '-': a - b, '*': a * b, '/': b ? Math.floor(a / b) : 255, '%': b ? a % b : a, '&': a & b, '|': a | b, '^': a ^ b,
          '<<': b >= 8 ? 0 : a << b, '>>': b >= 8 ? 0 : a >> b, '==': +(a === b), '!=': +(a !== b), '<': +(a < b), '>': +(a > b), '<=': +(a <= b), '>=': +(a >= b),
          '&&': +(!!a && !!b), '||': +(!!a || !!b),
        }[e.op];
        return r & 255;
      }
      return null;
    }
    // operando direto: número fixo ou variável simples (célula)
    function direto(e) {
      const c = cte(e);
      if (c !== null) return { imm: c };
      if (e.k === 'id') { const v = acha(e.name, e.line); if (v.k === 'var') return { cell: v.cell }; }
      if (e.k === 'index') { const v = acha(e.name, e.line); const i = cte(e.i); if (v.k === 'arr' && i !== null) return { cell: v.cell + i }; }
      return null;
    }
    // sem efeito em células de rotinas ou de funções: pode ser calculada depois
    // de outro argumento já estar no lugar
    function puro(e) {
      if (!e || typeof e !== 'object') return true;
      if (e.k === 'call') return e.name === 'rnd';
      if (e.k === 'bin' && (e.op === '*' || e.op === '/' || e.op === '%')) return false;
      return ['a', 'b', 'i', 'e', 'target'].every((k) => puro(e[k]));
    }
    // dois argumentos para as células c0 e c1
    function dois(a0, a1, c0, c1, d) {
      if (puro(a1)) { valor(a0, d); emit('STA', h2(c0)); valor(a1, d); emit('STA', h2(c1)); return; }
      const t = temp(d);
      valor(a0, d + 1);
      emit('STA', h2(t));
      valor(a1, d + 1);
      emit('STA', h2(c1));
      emit('LDA', h2(t));
      emit('STA', h2(c0));
    }
    const OPIMM = { '+': 'ADI', '-': 'SUI', '&': 'ANI', '|': 'ORI', '^': 'XRI' };
    const OPMEM = { '+': 'ADD', '-': 'SUB', '&': 'AND', '|': 'OR', '^': 'XOR' };

    // ---- chamada com volta (funções e rotinas prontas): a volta fica em ret, ret+1
    function chama(lab, ret) {
      const v = L('v');
      emit('LDI', 'bank(' + v + ')');
      emit('STA', h2(ret));
      emit('LDI', v + ' & 255');
      emit('STA', h2(ret + 1));
      emit('LJMP', lab);
      label(v);
    }

    // ---- expressão → A
    function valor(e, d) {
      const c = cte(e);
      if (c !== null) { emit('LDI', c); return; }
      switch (e.k) {
        case 'id': { const v = acha(e.name, e.line); if (v.k === 'arr') throw new Erro(e.name + ' é uma lista: use ' + e.name + '[i]', e.line); emit('LDA', h2(v.cell)); return; }
        case 'index': {
          const v = acha(e.name, e.line);
          if (v.k !== 'arr') throw new Erro(e.name + ' não é uma lista', e.line);
          const i = cte(e.i);
          if (i !== null) { if (i >= v.size) throw new Erro(e.name + '[' + i + '] passa do tamanho (' + v.size + ')', e.line); emit('LDA', h2(v.cell + i)); return; }
          valor(e.i, d);
          emit('ADI', h2(v.cell));
          emit('PTR');
          emit('LDN');
          return;
        }
        case 'str': throw new Erro('Texto só dentro de print("...")', e.line);
        case 'call': chamada(e, d, true); return;
        case 'assign': atribui(e, d); return;
        case 'post': {
          // valor antigo em A, variável atualizada
          const t = temp(d);
          valor(e.target, d + 1);
          emit('STA', h2(t));
          atribui({ k: 'assign', op: e.op === '++' ? '+=' : '-=', target: e.target, e: { k: 'num', v: 1 }, line: e.line }, d + 1);
          emit('LDA', h2(t));
          return;
        }
        case 'un': {
          if (e.op === '+') { valor(e.a, d); return; }
          if (e.op === '!') { comoValor(e, d); return; }
          valor(e.a, d);
          emit('NOT');
          if (e.op === '-') emit('ADI', 1);
          return;
        }
        case 'bin': {
          const op = e.op;
          if (['==', '!=', '<', '>', '<=', '>=', '&&', '||'].includes(op)) { comoValor(e, d); return; }
          if (op === '<<' || op === '>>') {
            const k = cte(e.b);
            if (k === null) throw new Erro('Deslocamento só por número fixo (x << 2)', e.line);
            valor(e.a, d);
            if (k >= 8) { emit('LDI', 0); return; }
            if (op === '>>' && k >= 6) {        // 2 bits de cima: girar para a esquerda é mais curto
              emit('ASL'); for (let i = 7; i > k; i--) emit('ROL'); emit('ROL'); emit('ANI', 255 >> k);
              return;
            }
            for (let i = 0; i < k; i++) emit(op === '<<' ? 'ASL' : 'SHR');
            return;
          }
          if (op === '*' || op === '/' || op === '%') {
            if (op === '*' && cte(e.a) !== null && cte(e.b) === null) e = { k: 'bin', op, a: e.b, b: e.a, line: e.line };
            const k = cte(e.b);
            if (op === '*' && k !== null && (k & (k - 1)) === 0) {     // potência de 2: desloca
              if (k === 0) { valor(e.a, d); emit('LDI', 0); return; }
              valor(e.a, d);
              for (let i = 1; i < k; i <<= 1) emit('ASL');
              return;
            }
            if (op === '*' && k !== null) {                              // número fixo: desloca e soma
              const dir = direto(e.a);
              let x;
              if (dir && dir.cell !== undefined) { x = dir.cell; emit('LDA', h2(x)); } else { x = temp(d); valor(e.a, d + 1); emit('STA', h2(x)); }
              for (let b = 30 - Math.clz32(k); b >= 0; b--) { emit('ASL'); if (k & (1 << b)) emit('ADD', h2(x)); }
              return;
            }
            if ((op === '/' || op === '%') && k !== null && k !== 0 && (k & (k - 1)) === 0) {
              valor(e.a, d);
              if (op === '/') for (let i = 1; i < k; i <<= 1) emit('SHR');
              else emit('ANI', k - 1);
              return;
            }
            const h = helper(op === '*' ? 'mul' : 'div');
            dois(e.a, e.b, h.cel.a, h.cel.b, d);
            usa(h);
            if (op === '%') emit('LDA', h2(h.cel.a));
            return;
          }
          const dir = direto(e.b);
          if (dir) {
            valor(e.a, d);
            if (dir.imm !== undefined) emit(OPIMM[op], dir.imm); else emit(OPMEM[op], h2(dir.cell));
            return;
          }
          const t = temp(d);
          valor(e.b, d + 1);
          emit('STA', h2(t));
          valor(e.a, d + 1);
          emit(OPMEM[op], h2(t));
          return;
        }
      }
      throw new Erro('Expressão que não sei compilar', e.line);
    }
    // condição como valor 0/1
    function comoValor(e, d) {
      const nao = L('f'), fim = L('e');
      salto(e, nao, false, d);
      emit('LDI', 1);
      emit('JMP', fim);
      label(nao);
      emit('LDI', 0);
      label(fim);
    }
    // salta para lab se a condição for igual a seVerdade
    function salto(e, lab, seVerdade, d) {
      const c = cte(e);
      if (c !== null) { if (!!c === seVerdade) emit('JMP', lab); return; }
      if (e.k === 'un' && e.op === '!') { salto(e.a, lab, !seVerdade, d); return; }
      if (e.k === 'bin' && (e.op === '&&' || e.op === '||')) {
        const ehE = e.op === '&&';
        if (ehE !== seVerdade) { salto(e.a, lab, seVerdade, d); salto(e.b, lab, seVerdade, d); return; }
        const pula = L('s');
        salto(e.a, pula, !seVerdade, d);
        salto(e.b, lab, seVerdade, d);
        label(pula);
        return;
      }
      if (e.k === 'bin' && ['==', '!=', '<', '>', '<=', '>='].includes(e.op)) {
        let { op, a, b } = e;
        let kb = cte(b);
        if (kb === null && cte(a) !== null && (op === '<' || op === '>' || op === '<=' || op === '>=' || op === '==' || op === '!=')) {
          // número à esquerda: troca os lados
          [a, b] = [b, a]; kb = cte(b);
          op = { '<': '>', '>': '<', '<=': '>=', '>=': '<=', '==': '==', '!=': '!=' }[op];
        }
        if (kb !== null) {
          if (op === '>') { if (kb === 255) { if (!seVerdade) emit('JMP', lab); return; } op = '>='; kb++; }
          if (op === '<=') { if (kb === 255) { if (seVerdade) emit('JMP', lab); return; } op = '<'; kb++; }
          valor(a, d);
          emit('CPI', kb);
        } else {
          if (op === '>' || op === '<=') { [a, b] = [b, a]; op = op === '>' ? '<' : '>='; }
          const dir = direto(b);
          if (dir) { valor(a, d); emit('CMP', h2(dir.cell)); } else {
            const t = temp(d);
            valor(b, d + 1);
            emit('STA', h2(t));
            valor(a, d + 1);
            emit('CMP', h2(t));
          }
        }
        // CMP/CPI: Z = iguais, C = A ≥ outro
        const sim = { '==': 'JZ', '!=': 'JNZ', '<': 'JNC', '>=': 'JC' }[op];
        const nao = { JZ: 'JNZ', JNZ: 'JZ', JC: 'JNC', JNC: 'JC' }[sim];
        emit(seVerdade ? sim : nao, lab);
        return;
      }
      valor(e, d);
      emit('CPI', 0);
      emit(seVerdade ? 'JNZ' : 'JZ', lab);
    }

    // ---- atribuição (deixa o valor novo em A)
    function atribui(e, d) {
      const tg = e.target;
      let rhs = e.e;
      if (e.op !== '=') rhs = { k: 'bin', op: e.op.slice(0, -1), a: tg, b: e.e, line: e.line };
      if (tg.k === 'id') {
        const v = acha(tg.name, tg.line);
        if (v.k === 'const') throw new Erro(tg.name + ' é const e não pode mudar', e.line);
        if (v.k === 'arr') throw new Erro(tg.name + ' é uma lista: use ' + tg.name + '[i] = ...', e.line);
        // x = x + 1 e parecidos: LDA x; ADI 1; STA x
        valor(rhs, d);
        emit('STA', h2(v.cell));
        return;
      }
      const v = acha(tg.name, tg.line);
      if (v.k !== 'arr') throw new Erro(tg.name + ' não é uma lista', e.line);
      const i = cte(tg.i);
      if (i !== null) {
        if (i >= v.size) throw new Erro(tg.name + '[' + i + '] passa do tamanho (' + v.size + ')', e.line);
        valor(rhs, d);
        emit('STA', h2(v.cell + i));
        return;
      }
      const t = temp(d);
      valor(tg.i, d + 1);
      emit('ADI', h2(v.cell));
      emit('STA', h2(t));
      valor(rhs, d + 1);
      emit('PTRM', h2(t));     // ponteiro ← endereço do item; A fica
      emit('STN');
    }

    // ---- chamadas
    function chamada(e, d, querValor) {
      const nome = e.name;
      if (PRONTAS[nome] !== undefined) {
        const n = PRONTAS[nome];
        if (n >= 0 && e.args.length !== n) throw new Erro(nome + ' recebe ' + n + ' valor(es)', e.line);
        const sistema = (rot) => {   // ESPERA / TECLA do sistema
          const v = L('k');
          emit('LDI', 'bank(' + v + ')');
          emit('STA', 'KRB');
          emit('LDI', v + ' & 255');
          emit('STA', 'KRA');
          emit('LJMP', rot);
          label(v);
        };
        switch (nome) {
          case 'cls': {
            emit('CMD1', 1);
            const l = L('w');
            emit('LDI', 12); label(l); emit('SUI', 1); emit('JNZ', l);   // o LCD leva 1,5 ms para limpar
            return;
          }
          case 'print':
            for (const a of e.args) {
              if (a.k === 'str') { a.v.forEach((ch) => emit('PRT', letra(ch))); continue; }
              const c = cte(a);
              if (c !== null) { String(c).split('').forEach((ch) => emit('PRT', "'" + ch + "'")); continue; }
              const h = helper('pn');
              valor(a, d);
              emit('STA', h2(h.cel.v));
              usa(h);
            }
            return;
          case 'putc': {
            const c = cte(e.args[0]);
            if (c !== null) emit('PRT', letra(c)); else { valor(e.args[0], d); emit('OUT'); }
            return;
          }
          case 'cursor': {
            const l = cte(e.args[0]), c = cte(e.args[1]);
            if (l !== null && c !== null) {
              if (l > 3 || c > 19) throw new Erro('cursor(linha 0-3, coluna 0-19)', e.line);
              emit('CMD1', h2(0x80 | (ROW[l] + c)));
              return;
            }
            if (l !== null) {
              if (l > 3) throw new Erro('cursor(linha 0-3, coluna 0-19)', e.line);
              valor(e.args[1], d);
              emit('ADI', h2(0x80 | ROW[l]));
              emit('OUTC');
              return;
            }
            const h = helper('cur');
            dois(e.args[0], e.args[1], h.cel.l, h.cel.c, d);
            usa(h);
            return;
          }
          case 'key': sistema('tc_tecla'); return;
          case 'waitkey': sistema('tc_espera'); return;
          case 'beep': emit('BIP'); return;
          case 'pressed': {             // tecla segurada agora (1) ou não (0): lê a linha dela direto, sem esperar
            const c = cte(e.args[0]);
            const w = c === null ? null : PC.KEY_WHERE[c];
            if (!w || w.shift || w.fn) throw new Erro('pressed(tecla) precisa de uma tecla fixa sem Shift, como UP ou \'a\'', e.line);
            emit('LDI', w.row); emit('KEY'); emit('ANI', 1 << w.col); emit('XRI', 1 << w.col);
            if (querValor && w.col) for (let i = 0; i < w.col; i++) emit('SHR');
            return;
          }
          case 'lcd': {                 // comando direto ao LCD principal (ex.: 64 = figuras da CGRAM)
            const c = cte(e.args[0]);
            if (c !== null) emit('CMD1', h2(c)); else { valor(e.args[0], d); emit('OUTC'); }
            return;
          }
          case 'tone': case 'delay': {
            const h = helper(nome);
            if (nome === 'tone') {
              dois(e.args[0], e.args[1], h.cel.p, h.cel.n, d);
            } else {
              valor(e.args[0], d);
              emit('STA', h2(h.cel.n));
            }
            usa(h);
            return;
          }
          case 'rnd': {
            if (semente === null) semente = mem.fundo(1, e.line);
            const l = L('r');
            emit('LDA', h2(semente)); emit('ASL'); emit('JNC', l); emit('XRI', 0x1D); label(l); emit('STA', h2(semente));
            return;
          }
          case 'exit': emit('LJMP', 'menu'); return;
          case 'gcls': usa(helper('gcl')); return;
          case 'gbyte': {
            const c = cte(e.args[0]);
            if (c !== null) emit('PRT3', h2(c)); else { valor(e.args[0], d); emit('OUT3'); }
            return;
          }
          case 'gpos': {
            const c = cte(e.args[0]), y = cte(e.args[1]);
            if (c !== null && y !== null) {
              if (c > 7 || y > 63) throw new Erro('gpos(coluna 0-7, y 0-63)', e.line);
              emit('CMD3', 0x36); emit('CMD3', h2(0x80 | (y & 31))); emit('CMD3', h2(0x80 | (c + (y & 32 ? 8 : 0))));
              return;
            }
            const h = helper('gp');
            dois(e.args[0], e.args[1], h.cel.c, h.cel.y, d);
            usa(h);
            return;
          }
          case 'pixel': {
            const h = helper('px');
            dois(e.args[0], e.args[1], h.cel.x, h.cel.y, d);
            usa(h);
            return;
          }
          case 'gcursor': {
            const l = cte(e.args[0]), c = cte(e.args[1]);
            if (l === null || l > 3) throw new Erro('gcursor(linha fixa 0-3, coluna 0-15)', e.line);
            emit('CMD3', 0x30);
            if (c !== null) {
              if (c > 15) throw new Erro('gcursor(linha 0-3, coluna 0-15)', e.line);
              emit('CMD3', h2(0x80 | (PC.ROW3[l] + (c >> 1))));
              if (c & 1) emit('PRT3', 0x20);   // o ST7920 começa nas colunas pares: um espaço antes
              return;
            }
            valor(e.args[1], d); emit('SHR'); emit('ADI', h2(0x80 | PC.ROW3[l])); emit('OUTC3');
            return;
          }
          case 'gprint':
            for (const a of e.args) {
              if (a.k === 'str') { a.v.forEach((ch) => emit('PRT3', letra(ch))); continue; }
              const c = cte(a);
              if (c !== null) { String(c).split('').forEach((ch) => emit('PRT3', "'" + ch + "'")); continue; }
              const h = helper('pn3');
              valor(a, d);
              emit('STA', h2(h.cel.v));
              usa(h);
            }
            return;
          case 'gputc': {
            const c = cte(e.args[0]);
            if (c !== null) emit('PRT3', letra(c)); else { valor(e.args[0], d); emit('OUT3'); }
            return;
          }
        }
      }
      const f = funcs[nome];
      if (!f) throw new Erro('A função ' + nome + ' não existe', e.line);
      if (e.args.length !== f.node.params.length) throw new Erro(nome + ' recebe ' + f.node.params.length + ' valor(es)', e.line);
      if (ctx.f) ctx.f.calls.add(nome);
      prepara(f);
      if (e.args.every((a, i) => i === 0 || puro(a))) {
        e.args.forEach((a, i) => { valor(a, d); emit('STA', h2(f.params[i])); });
      } else {
        e.args.forEach((a, i) => { valor(a, d + i); emit('STA', h2(temp(d + i))); });
        e.args.forEach((a, i) => { emit('LDA', h2(temp(d + i))); emit('STA', h2(f.params[i])); });
      }
      chama(f.label, f.ret);
    }
    function prepara(f) {
      if (f.ret !== null) return;
      f.ret = mem.fundo(2, f.node.line);
      f.params = f.node.params.map(() => mem.frente(1, f.node.line));
    }

    // ---- comandos
    function declara(s) {
      if (ctx.scope.vars[s.name] && !TECLAS[s.name]) throw new Erro(s.name + ' já foi criada aqui', s.line);
      if (funcs[s.name] || PRONTAS[s.name] !== undefined) throw new Erro(s.name + ' é o nome de uma função', s.line);
      if (s.k === 'const') {
        const v = cte(s.init);
        if (v === null) throw new Erro('const precisa de um valor fixo', s.line);
        ctx.scope.vars[s.name] = { k: 'const', v };
        return;
      }
      if (s.k === 'arr') {
        const n = cte(s.size);
        if (n === null || n < 1) throw new Erro('O tamanho da lista precisa ser um número fixo', s.line);
        if (n > 40) throw new Erro('Uma lista tem no máximo 40 itens', s.line);
        const v = { k: 'arr', cell: mem.frente(n, s.line), size: n };
        ctx.scope.vars[s.name] = v;
        if (s.init) {
          if (s.init.length > n) throw new Erro('Valores demais para ' + s.name + '[' + n + ']', s.line);
          s.init.forEach((x, i) => { valor(x, 0); emit('STA', h2(v.cell + i)); });
        }
        return;
      }
      const v = { k: 'var', cell: mem.frente(1, s.line) };
      // o valor é calculado antes de a variável existir (var x = x + 1 usa o x de fora)
      valor(s.init || { k: 'num', v: 0 }, 0);
      ctx.scope.vars[s.name] = v;
      emit('STA', h2(v.cell));
    }
    // for de contagem fixa (for (i = 0; i < 20; i++) ...): repete o corpo com i
    // já valendo cada número. Sem a variável na RAM, a[i] vira célula direta
    // e o laço deixa de gastar tempo com comparações e saltos.
    function nos(e, f) {                  // visita a árvore; f devolve true para parar
      if (!e || typeof e !== 'object') return false;
      if (Array.isArray(e)) return e.some((x) => nos(x, f));
      if (f(e)) return true;
      return Object.keys(e).some((k) => k !== 'line' && typeof e[k] === 'object' && nos(e[k], f));
    }
    function desenrola(s) {
      let V, v0, novo = false;
      const ini = s.init;
      if (!ini || !s.c || !s.step) return false;
      if (ini.k === 'var' && ini.init) { V = ini.name; v0 = cte(ini.init); novo = true; }
      else if (ini.k === 'expr' && ini.e.k === 'assign' && ini.e.op === '=' && ini.e.target.k === 'id') { V = ini.e.target.name; v0 = cte(ini.e.e); }
      else return false;
      if (v0 === null) return false;
      let cel = null;
      if (!novo) { let x; try { x = acha(V, s.line); } catch (er) { return false; } if (x.k !== 'var') return false; cel = x.cell; }
      // passo: V++, V--, V += n, V -= n
      const st = s.step.e;
      let passo = null;
      if (st.k === 'post' && st.target.k === 'id' && st.target.name === V) passo = st.op === '++' ? 1 : 255;
      else if (st.k === 'assign' && st.target.k === 'id' && st.target.name === V && (st.op === '+=' || st.op === '-=')) {
        const n = cte(st.e); if (n === null) return false; passo = st.op === '+=' ? n : (256 - n) & 255;
      }
      if (passo === null) return false;
      // o corpo não pode mudar V, sair do meio, criar variáveis nem chamar funções (que veriam V)
      let usos = 0;
      const ruim = nos(s.body, (e) => {
        usos++;
        if (e.k === 'break' || e.k === 'continue' || e.k === 'var' || e.k === 'arr' || e.k === 'multi' || e.k === 'const') return true;
        if ((e.k === 'assign' || e.k === 'post') && e.target.k === 'id' && e.target.name === V) return true;
        if (e.k === 'call' && PRONTAS[e.name] === undefined) return true;
        return false;
      });
      if (ruim) return false;
      const antes = ctx.scope;
      const vale = (x) => { ctx.scope = { vars: { [V]: { k: 'const', v: x } }, parent: antes }; };
      const vals = [];
      let x = v0;
      for (;;) {
        vale(x);
        const c = cte(s.c);
        if (c === null) { ctx.scope = antes; return false; }
        if (!c) break;
        vals.push(x);
        if (vals.length > 32 || vals.length * usos > 600) { ctx.scope = antes; return false; }
        x = (x + passo) & 255;
      }
      vals.forEach((n) => { vale(n); cmd(s.body); });
      ctx.scope = antes;
      if (cel !== null) { emit('LDI', x); emit('STA', h2(cel)); }   // V fica com o valor do fim
      return true;
    }
    function cmd(s) {
      switch (s.k) {
        case 'func': return;
        case 'multi': s.list.forEach(cmd); return;
        case 'var': case 'const': case 'arr': declara(s); return;
        case 'expr':
          if (s.e.k === 'call') chamada(s.e, 0, false);
          else if (s.e.k === 'assign') atribui(s.e, 0);
          else if (s.e.k === 'post') atribui({ k: 'assign', op: s.e.op === '++' ? '+=' : '-=', target: s.e.target, e: { k: 'num', v: 1 }, line: s.line }, 0);
          else throw new Erro('Este comando não faz nada', s.line);
          return;
        case 'block': {
          const antes = ctx.scope;
          ctx.scope = { vars: {}, parent: antes };
          s.body.forEach(cmd);
          ctx.scope = antes;
          return;
        }
        case 'if': {
          const senao = L('else'), fim = L('fi');
          salto(s.c, s.b ? senao : fim, false, 0);
          cmd(s.a);
          if (s.b) { emit('JMP', fim); label(senao); cmd(s.b); }
          label(fim);
          return;
        }
        case 'while': case 'for': case 'dowhile': {
          if (s.k === 'for' && desenrola(s)) return;
          const antes = ctx.scope;
          ctx.scope = { vars: {}, parent: antes };
          if (s.k === 'for' && s.init) cmd(s.init);
          const topo = L('laco'), cont = L('cont'), fim = L('fim');
          if (s.k === 'dowhile') {
            label(topo);
            ctx.loops.push({ brk: fim, cont });
            cmd(s.body);
            ctx.loops.pop();
            label(cont);
            salto(s.c, topo, true, 0);
          } else {
            label(topo);
            if (s.c) salto(s.c, fim, false, 0);
            ctx.loops.push({ brk: fim, cont });
            cmd(s.body);
            ctx.loops.pop();
            label(cont);
            if (s.step) cmd(s.step);
            emit('JMP', topo);
          }
          label(fim);
          ctx.scope = antes;
          return;
        }
        case 'break': case 'continue': {
          const lp = ctx.loops[ctx.loops.length - 1];
          if (!lp) throw new Erro(s.k + ' fora de um laço', s.line);
          emit('JMP', s.k === 'break' ? lp.brk : lp.cont);
          return;
        }
        case 'return':
          if (!ctx.f) { emit('LJMP', 'menu'); return; }
          if (s.e) valor(s.e, 0);
          emit('JBM', h2(ctx.f.ret));
          return;
      }
      throw new Erro('Comando que não sei compilar', s.line);
    }

    // programa principal: comandos de fora das funções, depois main() se existir
    label('cc_inicio');
    ctx = novoCtx('principal', null);
    Object.keys(funcs).forEach((n) => prepara(funcs[n]));
    emit('CMD1', h2(0x0C));          // tela ligada, sem cursor, e limpa
    chamada({ k: 'call', name: 'cls', args: [], line: 0 }, 0, false);
    ast.forEach(cmd);
    if (funcs.main) chamada({ k: 'call', name: 'main', args: [], line: funcs.main.node.line }, 0, false);
    emit('LJMP', 'menu');
    if (semente !== null) code.splice(1, 0, { m: 'LDI', a: ['1'] }, { m: 'STA', a: [h2(semente)] });

    // funções (só as chamadas de algum lugar; main sempre)
    const feitas = new Set();
    const fila = Object.keys(funcs);
    while (fila.length) {
      const nome = fila.shift();
      if (feitas.has(nome)) continue;
      feitas.add(nome);
      const f = funcs[nome];
      ctx = novoCtx(nome, f);
      f.node.params.forEach((p, i) => {
        if (ctx.scope.vars[p]) throw new Erro('Parâmetro repetido: ' + p, f.node.line);
        ctx.scope.vars[p] = { k: 'var', cell: f.params[i] };
      });
      label(f.label);
      f.node.body.body.forEach(cmd);
      emit('JBM', h2(f.ret));
      Object.keys(funcs).forEach((n) => { if (funcs[n].ret !== null && !feitas.has(n)) fila.push(n); });
    }
    // recursão: cada função tem uma volta só
    const visit = (n, pilha) => {
      if (pilha.includes(n)) throw new Erro('Recursão não funciona neste PC: ' + pilha.concat(n).join(' → '), funcs[n].node.line);
      funcs[n].calls.forEach((c) => visit(c, pilha.concat(n)));
    };
    feitas.forEach((n) => visit(n, []));

    // rotinas prontas (as usadas uma vez já foram para o lugar da chamada)
    Object.keys(helpers).forEach((nome) => {
      const h = helpers[nome];
      if (h.dentro) return;
      label(h.label);
      corpo(h);
      emit('JBM', h2(h.ret));
    });
    const mapa = {};                // variáveis globais → célula (r(n) no LCD de RAM)
    Object.keys(globais.vars).forEach((n) => { const v = globais.vars[n]; if (v.k !== 'const') mapa[n] = v.cell; });
    return { code, mem, contagem, mapa };
  }

  // ------------------------------------------------------------ rotinas prontas
  // corpo de cada rotina; deixa o resultado em A
  function corpoDe(h, emit, label, L) {
      const nome = h.nome, c = (k) => h2(h.cel[k]);
      const a = (m, ...x) => emit(m, ...x);
      const l = () => L(nome);
      if (nome === 'pn' || nome === 'pn3') {   // número em decimal, sem zeros à esquerda
        const OUT = nome === 'pn' ? 'OUT' : 'OUT3';
        const l1 = l(), l2 = l(), l3 = l(), l4 = l(), l5 = l(), l6 = l(), l7 = l();
        a('LDI', 0); a('STA', c('c'));
        label(l1); a('LDA', c('v')); a('CPI', 100); a('JNC', l2); a('SUI', 100); a('STA', c('v')); a('LDA', c('c')); a('ADI', 1); a('STA', c('c')); a('JMP', l1);
        label(l2); a('LDI', 0); a('STA', c('d'));
        label(l3); a('LDA', c('v')); a('CPI', 10); a('JNC', l4); a('SUI', 10); a('STA', c('v')); a('LDA', c('d')); a('ADI', 1); a('STA', c('d')); a('JMP', l3);
        label(l4); a('LDA', c('c')); a('CPI', 0); a('JZ', l5); a('ADI', 0x30); a(OUT); a('LDA', c('d')); a('JMP', l6);
        label(l5); a('LDA', c('d')); a('CPI', 0); a('JZ', l7);
        label(l6); a('ADI', 0x30); a(OUT);
        label(l7); a('LDA', c('v')); a('ADI', 0x30); a(OUT);
      } else if (nome === 'gcl') {  // liga a tela gráfica e apaga o texto e os 1024 bytes de pixels
        const w = l(), lp = l();
        a('CMD3', 0x30); a('CMD3', 0x0C); a('CMD3', 1);
        a('LDI', 12); label(w); a('SUI', 1); a('JNZ', w);            // apagar o texto leva 1,6 ms
        a('CMD3', 0x34); a('CMD3', 0x36);
        a('LDI', 0x80);                                              // A = endereço vertical (0x80-0x9F)
        label(lp); a('OUTC3'); a('CMD3', 0x80);
        for (let i = 0; i < 32; i++) a('PRT3', 0);                   // 16 palavras: metade de cima e de baixo
        a('ADI', 1); a('CPI', 0xA0); a('JNZ', lp);
      } else if (nome === 'gp') {   // gpos com valores calculados
        a('CMD3', 0x36);
        a('LDA', c('y')); a('ANI', 31); a('ORI', 0x80); a('OUTC3');
        a('LDA', c('y')); a('ANI', 32); a('SHR'); a('SHR'); a('ADD', c('c')); a('ORI', 0x80); a('OUTC3');
      } else if (nome === 'px') {   // pixel(x, y): lê a palavra de 16 pontos, acende um e grava de volta
        const lp = l(), ok = l(), baixo = l(), grava = l();
        a('CMD3', 0x36);
        a('LDA', c('y')); a('ANI', 32); a('SHR'); a('SHR'); a('STA', c('k'));
        a('LDA', c('x')); a('SHR'); a('SHR'); a('SHR'); a('SHR'); a('ADD', c('k')); a('ORI', 0x80); a('STA', c('k'));   // k = horizontal
        a('LDA', c('y')); a('ANI', 31); a('ORI', 0x80); a('STA', c('y')); a('OUTC3'); a('LDA', c('k')); a('OUTC3');
        a('PTRI', c('hi')); a('IN3'); a('PTRI', c('hi')); a('IN3'); a('IN3');   // a primeira leitura é falsa
        a('LDI', 0x80); a('STA', c('m')); a('LDA', c('x')); a('ANI', 15); a('STA', c('x'));
        label(lp); a('LDA', c('x')); a('ANI', 7); a('JZ', ok); a('LDA', c('x')); a('SUI', 1); a('STA', c('x'));
        a('LDA', c('m')); a('SHR'); a('STA', c('m')); a('JMP', lp);
        label(ok); a('LDA', c('x')); a('ANI', 8); a('JNZ', baixo);
        a('LDA', c('hi')); a('OR', c('m')); a('STA', c('hi')); a('JMP', grava);
        label(baixo); a('LDA', c('lo')); a('OR', c('m')); a('STA', c('lo'));
        label(grava); a('LDA', c('y')); a('OUTC3'); a('LDA', c('k')); a('OUTC3'); a('LDA', c('hi')); a('OUT3'); a('LDA', c('lo')); a('OUT3');
      } else if (nome === 'mul') {  // r = a × b, oito somas com deslocamento
        const lp = l(), sk = l();
        a('LDI', 0); a('STA', c('r')); a('LDI', 8); a('STA', c('n'));
        label(lp); a('LDA', c('r')); a('ASL'); a('STA', c('r'));
        a('LDA', c('b')); a('ASL'); a('STA', c('b')); a('JNC', sk);
        a('LDA', c('r')); a('ADD', c('a')); a('STA', c('r'));
        label(sk); a('LDA', c('n')); a('SUI', 1); a('STA', c('n')); a('JNZ', lp);
        a('LDA', c('r'));
      } else if (nome === 'div') {  // q = a / b, resto em a (b = 0: q = 255)
        const lp = l(), fim = l();
        a('LDI', 0); a('STA', c('q'));
        a('LDA', c('b')); a('CPI', 0); a('JNZ', lp); a('LDI', 255); a('STA', c('q')); a('JMP', fim);
        label(lp); a('LDA', c('a')); a('CMP', c('b')); a('JNC', fim); a('SUB', c('b')); a('STA', c('a'));
        a('LDA', c('q')); a('ADI', 1); a('STA', c('q')); a('JMP', lp);
        label(fim); a('LDA', c('q'));
      } else if (nome === 'cur') {  // cursor(l, c) com valores calculados
        const s1 = l(), s2 = l(), s3 = l();
        a('LDA', c('l')); a('ANI', 1); a('JZ', s1); a('LDI', 0x40); a('JMP', s2);
        label(s1); a('LDI', 0);
        label(s2); a('STA', c('t')); a('LDA', c('l')); a('ANI', 2); a('JZ', s3); a('LDA', c('t')); a('ADI', 0x14); a('STA', c('t'));
        label(s3); a('LDA', c('t')); a('ADD', c('c')); a('ORI', 0x80); a('OUTC');
      } else if (nome === 'tone') { // n cliques, com uma espera de p voltas entre eles
        const lp = l(), es = l(), fim = l();
        label(lp); a('LDA', c('n')); a('CPI', 0); a('JZ', fim); a('SUI', 1); a('STA', c('n'));
        a('BIP'); a('LDA', c('p'));
        label(es); a('SUI', 1); a('JNZ', es); a('JMP', lp);
        label(fim);
      } else if (nome === 'delay') { // cerca de n × 10 ms a 10 kHz
        const lp = l(), es = l(), fim = l();
        label(lp); a('LDA', c('n')); a('CPI', 0); a('JZ', fim); a('SUI', 1); a('STA', c('n'));
        a('LDI', 21);
        label(es); a('SUI', 1); a('JNZ', es); a('JMP', lp);
        label(fim);
      }
  }

  // ------------------------------------------------------------ bancos
  // Distribui o código pelos bancos livres. Onde um banco acaba, um LJMP leva
  // ao próximo; saltos para outro banco viram LJMP (o condicional inverte e
  // pula o LJMP).
  const TERMINAL = new Set(['JMP', 'LJMP', 'JBM', 'RETM', 'HLT', 'RET']);
  const SALTOS = new Set(['JMP', 'JZ', 'JNZ', 'JC', 'JNC']);
  const INV = { JZ: 'JNZ', JNZ: 'JZ', JC: 'JNC', JNC: 'JC' };
  function tamanho(it) {
    if (it.longe) return it.m === 'JMP' ? 3 : 5;
    if (it.m === 'LJMP') return 3;
    return 1 + PC.BY_NAME[it.m].args.length;
  }
  function distribui(code, bancos) {
    const longe = new Set();
    for (let volta = 0; volta < 50; volta++) {
      code.forEach((it, i) => { it.longe = longe.has(i); });
      const pos = {};       // rótulo → índice do banco
      const saida = [[]];
      let bi = 0, off = PC.VECTOR, prevTerm = false, pend = [], nc = 0;
      code.forEach((it, i) => {
        if (it.lab) { pend.push(it.lab); return; }
        const s = tamanho(it);
        const term = TERMINAL.has(it.m) && !(it.longe && it.m !== 'JMP');
        if (off + s + (term ? 0 : 3) > 256) {
          if (!prevTerm) { const c = 'cc_banco' + (nc++); saida[bi].push({ m: 'LJMP', a: [c] }); pend.unshift(c); }
          bi++; off = PC.VECTOR; saida.push([]);
        }
        pend.forEach((l) => { pos[l] = bi; saida[bi].push({ lab: l }); });
        pend = [];
        saida[bi].push(Object.assign({ i }, it));
        off += s; prevTerm = term;
      });
      pend.forEach((l) => { pos[l] = bi; saida[bi].push({ lab: l }); });
      // saltos que caíram em outro banco
      let mudou = false;
      saida.forEach((b, nb) => b.forEach((it) => {
        if (it.lab || !SALTOS.has(it.m) || it.longe) return;
        if (pos[it.a[0]] !== nb) { longe.add(it.i); mudou = true; }
      }));
      if (mudou) continue;
      if (saida.length > bancos.length) throw new Erro('O programa precisa de ' + saida.length + ' bancos e há ' + bancos.length + ' livres', 0);
      let txt = '', bytes = 0, nk = 0;
      saida.forEach((b, nb) => {
        txt += '.bank ' + h2(bancos[nb]) + '\n';
        b.forEach((it) => {
          if (it.lab) { txt += it.lab + ':\n'; return; }
          bytes += tamanho(it);
          if (it.longe && it.m === 'JMP') txt += '    LJMP ' + it.a[0] + '\n';
          else if (it.longe) { const k = 'cc_perto' + (nk++); txt += '    ' + INV[it.m] + ' ' + k + '\n    LJMP ' + it.a[0] + '\n' + k + ':\n'; }
          else txt += '    ' + it.m + (it.a.length ? ' ' + it.a.join(', ') : '') + '\n';
        });
      });
      return { txt, bancos: bancos.slice(0, saida.length), bytes };
    }
    throw new Erro('Não consegui distribuir o programa pelos bancos', 0);
  }

  // ------------------------------------------------------------ otimizador
  // Passo final "olho mágico" sobre a lista de instruções, antes de dividir
  // em bancos. Repete até nada mudar:
  //  - rótulos que nenhum salto usa somem (assim o que se sabe de A segue adiante);
  //  - o que vem depois de um salto incondicional, até o próximo rótulo, nunca roda;
  //  - salto para a instrução seguinte some; salto para um JMP vai direto ao destino;
  //  - "Jcc a; JMP b; a:" vira "Jinv b; a:";
  //  - acompanha o que A guarda: LDA x, LDI n e STA x que não mudam nada somem;
  //    CPI 0 antes de JZ/JNZ some quando a última conta já deixou Z valendo A = 0.
  // Supõe o que o gerador faz: C só é lido logo depois de quem o calculou.
  const MUDA_A_Z = new Set(['ADD', 'ADC', 'SUB', 'SBC', 'XOR', 'AND', 'OR', 'ADI', 'ACI', 'SUI', 'SCI', 'XRI', 'ANI', 'ORI', 'ASL', 'ROL', 'SHR', 'ROR', 'NOT']);
  const CARREGA = new Set(['LDN', 'KEY', 'STAT1', 'STAT2', 'IN1']);       // A muda, flags ficam
  const NEUTRAS = new Set(['OUT', 'OUTC', 'PRT', 'CMD1', 'OUT3', 'OUTC3', 'PRT3', 'CMD3', 'BIP', 'PTR', 'PTRI', 'PTRM', 'NOP', 'STN', 'JZ', 'JNZ', 'JC', 'JNC']);
  const num = (s) => (/^(0x[0-9a-f]+|\d+)$/i.test(s) ? String(Number(s) & 255) : s);
  const assina = (c) => c.map((it) => (it.lab ? it.lab + ':' : it.m + ' ' + it.a.join(','))).join(';');
  function otimiza(code, fixos) {
    let c = code.slice();
    for (let volta = 0; volta < 30; volta++) {
      const antes = assina(c);
      // rótulos usados (também os de LDI bank(x) / x & 255 das voltas)
      const usados = new Set(fixos);
      c.forEach((it) => { if (!it.lab) it.a.forEach((s) => (s.match(/[A-Za-z_]\w*/g) || []).forEach((w) => usados.add(w))); });
      c = c.filter((it) => !it.lab || usados.has(it.lab));
      // código que nunca roda
      let morto = false;
      c = c.filter((it) => {
        if (it.lab) { morto = false; return true; }
        if (morto) return false;
        if (TERMINAL.has(it.m)) morto = true;
        return true;
      });
      // salto para um JMP: vai direto
      const onde = {};
      c.forEach((it, i) => { if (it.lab) { let j = i; while (j < c.length && c[j].lab) j++; onde[it.lab] = c[j]; } });
      c = c.map((it) => {
        if (it.lab || !(SALTOS.has(it.m) || it.m === 'LJMP')) return it;
        let l = it.a[0], t, n = 0;
        while (n++ < 10 && (t = onde[l]) && t.m === 'JMP' && t.a[0] !== l) l = t.a[0];
        return l === it.a[0] ? it : { m: it.m, a: [l] };
      });
      // salto para a seguinte; condicional que pula um JMP
      const segue = (i) => { const s = new Set(); while (i < c.length && c[i].lab) s.add(c[i++].lab); return s; };
      const sj = [];
      for (let i = 0; i < c.length; i++) {
        const it = c[i];
        if (!it.lab && (SALTOS.has(it.m) || it.m === 'LJMP')) {
          if (segue(i + 1).has(it.a[0])) continue;
          const n1 = c[i + 1];
          if (INV[it.m] && n1 && n1.m === 'JMP' && segue(i + 2).has(it.a[0])) { sj.push({ m: INV[it.m], a: [n1.a[0]] }); i++; continue; }
        }
        sj.push(it);
      }
      c = sj;
      // o que A guarda: células iguais a A, o número em A e se Z diz "A = 0"
      let cel = new Set(), k = null, zA = false;
      const esquece = () => { cel = new Set(); k = null; zA = false; };
      const fica = [];
      for (let i = 0; i < c.length; i++) {
        const it = c[i], a0 = it.a ? it.a[0] : null;
        if (it.lab) { esquece(); fica.push(it); continue; }
        if (it.m === 'LDA') {
          if (cel.has(a0)) continue;
          cel = new Set([a0]); k = null; zA = false;
        } else if (it.m === 'LDI') {
          if (k === num(a0)) continue;
          cel = new Set(); k = num(a0); zA = false;
        } else if (it.m === 'STA') {
          if (cel.has(a0)) continue;
          cel.add(a0);
        } else if (it.m === 'CPI') {
          const n1 = c[i + 1], n2 = c[i + 2];
          if (num(a0) === '0' && zA && n1 && (n1.m === 'JZ' || n1.m === 'JNZ') && !(n2 && (n2.m === 'JC' || n2.m === 'JNC'))) continue;
          zA = num(a0) === '0';
        } else if (it.m === 'CMP' || it.m === 'CPN') {
          zA = false;
        } else if (it.m === 'ANI' && fica.length && fica[fica.length - 1].m === 'ANI' && /^\d+$/.test(num(a0)) && /^\d+$/.test(num(fica[fica.length - 1].a[0]))) {
          fica[fica.length - 1] = { m: 'ANI', a: [String(Number(num(a0)) & Number(num(fica[fica.length - 1].a[0])))] };   // ANI a; ANI b → ANI a&b
          continue;
        } else if (MUDA_A_Z.has(it.m)) {
          cel = new Set(); k = null; zA = true;
        } else if (CARREGA.has(it.m)) {
          cel = new Set(); k = null; zA = false;
        } else if (!NEUTRAS.has(it.m)) {
          esquece();
        }
        fica.push(it);
      }
      c = fica;
      if (assina(c) === antes) break;
    }
    return c;
  }

  function compile(src, bancos, opts) {
    try {
      const ast = parse(lex(src));
      // duas passadas: a primeira conta quantas vezes cada rotina pronta é usada
      const otimizar = !(opts && opts.otimizar === false);
      const cru = gerar(ast, null);
      const { code, mem, mapa } = otimizar ? gerar(ast, cru.contagem) : cru;
      const fim = otimizar ? otimiza(code, ['cc_inicio']) : code;
      const soma = (c) => c.reduce((s, it) => s + (it.lab ? 0 : tamanho(it)), 0);
      const economia = soma(cru.code) - soma(fim);
      const d = distribui(fim, bancos);
      return { ok: true, asm: d.txt, bancos: d.bancos, bytes: d.bytes, economia, mapa, celulas: mem.usadas, errors: [] };
    } catch (e) {
      if (!(e instanceof Erro)) throw e;
      return { ok: false, errors: [{ line: e.line, msg: e.message }] };
    }
  }

  // ------------------------------------------------------------ montagem
  // Compila e monta junto com o sistema. rom = EEPROMs como estão agora
  // (com o que a IDE já gravou); antigos = bancos de uma versão anterior com
  // o mesmo nome, que voltam a ficar livres.
  function build(baseSrc, src, opts) {
    opts = opts || {};
    const base = opts.base || PC.assemble(baseSrc);
    if (base.errors.length) return { ok: false, errors: [{ line: 0, msg: 'O assembly do sistema tem erros: monte-o primeiro' }] };
    const rom = new Uint8Array(opts.rom || base.rom);
    const S = base.symbols;
    const CAT = S.CATALOGO, LIVRE = S.LIVRE;
    const nome = ((opts.nome || 'Programa C').replace(/[^\x20-\x7E]/g, '?') + '               ').slice(0, 15);
    // entrada do catálogo: a de mesmo nome, senão a primeira livre
    let slot = -1;
    for (let o = 16; o < 256; o += 16) {
      const a = CAT * 256 + o;
      const n = String.fromCharCode(...rom.slice(a + 1, a + 16));
      if (rom[a] !== 0xFF && n === nome && base.rom[a] === 0xFF) { slot = a; break; }
    }
    const antigos = [];
    if (slot >= 0) {
      // a versão anterior: o primeiro banco está no catálogo; os seguintes vêm de opts.antigos
      antigos.push(rom[slot], ...(opts.antigos || []));
      antigos.forEach((b) => { if (!base.bankEnd[b] && base.rom[b * 256 + PC.VECTOR] === 0xFF) rom.fill(0xFF, b * 256 + PC.VECTOR, b * 256 + 256); });
    } else {
      for (let o = 16; o < 256; o += 16) { const a = CAT * 256 + o; if (rom[a] === 0xFF && base.rom[a] === 0xFF) { slot = a; break; } }
    }
    if (slot < 0) return { ok: false, errors: [{ line: 0, msg: 'O catálogo está cheio (15 programas): apague um na IDE' }] };
    const livres = [];
    for (let b = LIVRE; b < 256; b++) {
      if (b === 0x80 || base.bankEnd[b] || b === CAT) continue;
      if (rom[b * 256 + PC.VECTOR] === 0xFF && base.rom[b * 256 + PC.VECTOR] === 0xFF) livres.push(b);
    }
    const c = compile(src, livres, opts);
    if (!c.ok) return c;
    const cat = '\n.bank ' + h2(CAT) + '\n.org ' + (slot & 255) + '\n    .byte bank(cc_inicio)\n    .ascii "' + nome.replace(/["\\]/g, '?') + '"\n';
    const tudo = PC.assemble(baseSrc + '\n; ---- programa compilado ----\n' + c.asm + cat);
    if (tudo.errors.length) return { ok: false, errors: tudo.errors.map((e) => ({ line: 0, msg: 'Montagem: ' + e.msg })), asm: c.asm };
    // aplica só os bancos novos e a entrada do catálogo
    c.bancos.forEach((b) => rom.set(tudo.rom.slice(b * 256 + PC.VECTOR, b * 256 + 256), b * 256 + PC.VECTOR));
    rom.set(tudo.rom.slice(slot, slot + 16), slot);
    return Object.assign(c, { rom, slot, nome: nome.trim(), item: ((slot & 255) >> 4) });
  }

  const api = { lex, parse, compile, build, TECLAS, Erro };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PCC = api;
})(typeof self !== 'undefined' ? self : globalThis);
