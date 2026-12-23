// Testes do netlist: simula o esquema chip por chip e compara com o emulador.
// Uso: node testes.js [netlist.json]   (padrão: ../hardware/projeto.json)
'use strict';
const fs = require('fs');
const path = require('path');
const PC = require('../emulador/core.js');
const { Sim, conteudoPadrao } = require('./netsim.js');

const arquivo = process.argv[2] || path.join(__dirname, '..', 'hardware', 'projeto.json');
const netlist = JSON.parse(fs.readFileSync(arquivo, 'utf8'));
const asm = PC.assemble(fs.readFileSync(path.join(__dirname, '..', 'emulador', 'programas.asm'), 'utf8'));
if (asm.errors.length) { console.error(asm.errors); process.exit(1); }
const conteudo = conteudoPadrao(asm.rom);

let falhas = 0;
function confere(cond, msg) {
  console.log((cond ? '  ok   ' : '  FALHA ') + msg);
  if (!cond) falhas++;
}
function tela(lcd) {
  const out = [];
  for (let r = 0; r < 4; r++) {
    let s = '';
    for (let c = 0; c < 20; c++) {
      const v = lcd.ddram[lcd.cellAddr(r, c)];
      s += v < 16 ? '#' : v >= 0x20 && v < 0x7E ? String.fromCharCode(v) : '?';
    }
    out.push(s);
  }
  return out;
}
function nova(random) {
  // cada simulação com as próprias EEPROMs (a IDE grava nelas)
  const proprio = Object.fromEntries(Object.entries(conteudo).map(([k, v]) => [k, v.slice()]));
  const s = new Sim(netlist, proprio, { random, freq: 10000 });
  s.ligar();
  return s;
}
function emulador() {
  const m = new PC.Machine();
  m.randomPowerOn = false;
  m.freq = 10000;
  m.load(asm.rom);
  m.reset();
  return m;
}
function problemas(s) {
  const out = s.conflitos.map((c) => 'conflito em ' + c.rede + ' (' + c.quem.join(', ') + ')');
  return out.concat(s.warnings.map((w) => w.msg));
}

// Posição física e camada de cada caractere
const TECLA = {};
PC.KEYS.forEach((linha, pr) => linha.forEach((k, pc) => {
  if (!k) return;
  [[1, 0, 0], [2, 1, 0], [3, 0, 1], [4, 1, 1]].forEach(([i, shift, fn]) => {
    const code = typeof k[i] === 'string' ? k[i].charCodeAt(0) : k[i];
    if (!(code in TECLA)) TECLA[code] = { ref: 'K' + pr + pc, shift, fn };
  });
}));
function tecla(s, ch) {
  const code = typeof ch === 'string' ? ch.charCodeAt(0) : ch;
  const t = TECLA[code];
  if (!t) throw new Error('tecla sem posição: ' + ch);
  if (t.shift) s.apertar('K_SHIFT', true);
  if (t.fn) s.apertar('K_FN', true);
  s.apertar(t.ref, true);
  s.ciclos(700);                     // a varredura passa pela tecla em até 256 ciclos
  s.apertar(t.ref, false);
  if (t.shift) s.apertar('K_SHIFT', false);
  if (t.fn) s.apertar('K_FN', false);
  s.ciclos(4000);
}

const inicio = Date.now();

// ---------- 1. Passo a passo contra o emulador ----------
console.log('Partida: instrução por instrução contra o emulador');
{
  const s = nova(false), m = emulador();
  const N = 1200;
  let diverge = null;
  for (let i = 0; i < N && !diverge; i++) {
    const ok = s.instrucao();
    m.runInstruction();
    // IN sem tecla: o emulador lê 0, o hardware lê o código da posição onde a varredura está
    if (PC.ISA[m.IR].m === 'IN') m.A = s.estado().A;
    const a = s.estado(), b = { bank: m.bank, PC: m.PC, A: m.A, B: m.B, C: m.C, Z: m.Z };
    if (!ok || JSON.stringify(a) !== JSON.stringify(b)) diverge = { i, sim: a, emu: b, ok };
  }
  confere(!diverge, N + ' instruções iguais (banco, PC, A, B, C, Z)' + (diverge ? ': ' + JSON.stringify(diverge) : ''));
  const t1 = tela(s.lcd(1)), t2 = tela(m.lcd1);
  console.log('  | ' + t1.join('\n  | '));
  confere(t1.join('|') === t2.join('|'), 'LCD principal igual ao do emulador');
  confere(t1[0].includes('PC DE PORTAS'), 'menu aparece');
  confere(problemas(s).length === 0, 'sem conflitos nem avisos: ' + problemas(s).slice(0, 5).join('; '));
}

// ---------- 2. Calculadora pelo teclado de verdade ----------
console.log('Calculadora pelas teclas da matriz');
{
  const s = nova(false);
  s.ciclos(7000);
  tecla(s, '1');
  for (const ch of '12+30=') tecla(s, ch);
  let t = tela(s.lcd(1));
  console.log('  | ' + t.join('\n  | '));
  confere(t[1].startsWith('= 42'), '12+30 = 42  [' + t[1] + ']');
  for (const ch of '7*9=') tecla(s, ch);
  t = tela(s.lcd(1));
  confere(t[1].startsWith('= 63'), '7*9 = 63  [' + t[1] + ']');
  confere(problemas(s).length === 0, 'sem conflitos nem avisos: ' + problemas(s).slice(0, 5).join('; '));
}

// ---------- 3. Ligar com lixo nos registradores ----------
console.log('Partida com registradores, banco e flip-flops aleatórios');
for (let k = 1; k <= 3; k++) {
  const s = nova(true);
  s.ciclos(7000);
  const t = tela(s.lcd(1));
  confere(t[0].includes('PC DE PORTAS') && t[3].includes('3 Desenho'), 'tentativa ' + k + ': menu aparece');
}

// ---------- 4. IDE: digitar um programa em mnemônicos e gravar na EEPROM nova ----------
console.log('IDE pelas teclas da matriz, gravando nas duas EEPROMs');
{
  const net = (s, n) => s.val[s.netId.get(n)];
  // roda até o programa esperar tecla (JNK) sem nenhuma pronta
  function ocioso(s) {
    for (let i = 0; i < 400000; i++) {
      s.instrucao();
      if (PC.ISA[s.valor('IR', 8)].m === 'JNK' && !net(s, 'KEY_READY')) { s.ciclos(300); return true; }
    }
    return false;
  }
  function aperta(s, ch) { tecla(s, ch); ocioso(s); }
  const ocioso2 = ocioso, aperta2 = aperta;
  const s = nova(false);
  ocioso(s);
  aperta(s, '6');
  for (let i = 0; i < 5; i++) aperta(s, PC.K.DOWN);
  aperta(s, PC.K.ENTER);
  for (const ch of 'Ok') aperta(s, ch);
  aperta(s, PC.K.ENTER);
  for (const l of ['cmd1 80', 'prt "OK"', 'hlt']) {
    aperta(s, PC.K.ENTER);
    for (const ch of l) aperta(s, ch);
    aperta(s, PC.K.ENTER);
  }
  const OK = [PC.BY_NAME.CMD1.op, 0x80, PC.BY_NAME.PRT.op, 0x4F, PC.BY_NAME.PRT.op, 0x4B, PC.BY_NAME.HLT.op];
  const L = asm.symbols.LIVRE, CAT = asm.symbols.CATALOGO;
  const u9 = s.parts.find((p) => p.ref === 'U9').st.mem;
  const gravado = Array.from(u9.slice(L * 256 + 3, L * 256 + 3 + OK.length));
  console.log('  | ' + tela(s.lcd(1)).join('\n  | '));
  confere(gravado.join() === OK.join(), 'U9 (banco ' + L.toString(16) + ', EEPROM do sistema): bytes gravados ' + gravado.map((v) => v.toString(16).padStart(2, '0')).join(' '));
  confere(u9[CAT * 256 + 16 + 16 * 5] === L, 'catálogo (U9) ganhou o programa');
  tecla(s, 0x81);                      // F1 = Fn + Shift + Q; o programa termina em HLT
  s.ciclos(3000);
  confere(tela(s.lcd(1))[0].startsWith('OK'), 'F1 roda o programa e mostra OK');
  confere(problemas(s).length === 0, 'sem conflitos nem avisos: ' + problemas(s).slice(0, 5).join('; '));

  // sistema cheio: a cópia vai para a EEPROM nova (U45)
  const s2 = nova(false);
  const m9 = s2.parts.find((p) => p.ref === 'U9').st.mem, m45 = s2.parts.find((p) => p.ref === 'U45').st.mem;
  for (let b = L; b < 0x80; b++) m9[b * 256 + 3] = PC.BY_NAME.HLT.op;
  ocioso2(s2);
  aperta2(s2, '6');
  for (let i = 0; i < 3; i++) aperta2(s2, PC.K.DOWN);     // Pontos (139 bytes)
  aperta2(s2, 'c');
  aperta2(s2, 'P');
  aperta2(s2, PC.K.ENTER);
  const p0 = (asm.symbols.pontos & 0xFF00) - 0x8000;
  confere(Array.from(m45.slice(0x0800, 0x0900)).join() === Array.from(m45.slice(p0, p0 + 256)).join(), 'U45: cópia dos Pontos no banco 88');
  confere(problemas(s2).length === 0, 'sem conflitos nem avisos: ' + problemas(s2).slice(0, 5).join('; '));
}

// ---------- 5. Controle negativo: um fio trocado tem de ser percebido ----------
console.log('Controle negativo: BUS0 e BUS1 trocados na saída do primeiro 74HC253');
{
  const ruim = JSON.parse(JSON.stringify(netlist));
  const u = ruim.pecas.find((p) => p.ref === 'U40');
  [u.redes['7'], u.redes['9']] = [u.redes['9'], u.redes['7']];
  const s = new Sim(ruim, conteudo, { freq: 10000 }), m = emulador();
  s.ligar();
  let diverge = -1;
  for (let i = 0; i < 1200 && diverge < 0; i++) {
    s.instrucao(); m.runInstruction();
    if (PC.ISA[m.IR].m === 'IN') m.A = s.estado().A;
    const a = s.estado();
    if (a.A !== m.A || a.PC !== m.PC || a.bank !== m.bank || a.C !== m.C || a.Z !== m.Z) diverge = i;
  }
  confere(diverge >= 0, 'o simulador percebe o erro (diverge na instrução ' + diverge + ')');
}

console.log('\n' + ((Date.now() - inicio) / 1000).toFixed(1) + ' s');
if (falhas) { console.log(falhas + ' falha(s)'); process.exit(1); }
console.log('Tudo certo');
