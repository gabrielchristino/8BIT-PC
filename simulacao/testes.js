// Testes do netlist do PC 74xx mini: simula o esquema chip por chip e compara com o emulador.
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
    if (!(code in TECLA)) TECLA[code] = { ref: 'K' + pr + pc, linha: pr * 2 + (pc >= 5 ? 1 : 0), shift, fn };
  });
}));
const KEY = PC.BY_NAME.KEY.op;
// Roda instruções e conta as leituras do teclado (KEY) na linha pedida
function varre(s, linha, vezes, limite = 400000) {
  for (let n = 0, k = 0; n < limite; n++) {
    const a = s.valor('RA', 8);
    s.instrucao();
    if (s.valor('IR', 8) === KEY && (a & 7) === linha && ++k >= vezes) return true;
  }
  return false;
}
// Um dedo de verdade: segura até o programa ler a linha da tecla 3 vezes,
// solta e espera três varreduras (a linha 7 é a última; o programa só aceita
// a próxima tecla depois de duas varreduras inteiras sem nenhuma)
function tecla(s, ch) {
  const code = typeof ch === 'string' ? ch.charCodeAt(0) : ch;
  const t = TECLA[code];
  if (!t) throw new Error('tecla sem posição: ' + ch);
  if (t.shift) s.apertar('K30', true);
  if (t.fn) s.apertar('K31', true);
  s.apertar(t.ref, true);
  varre(s, t.linha, 3);
  s.apertar(t.ref, false);
  if (t.shift) s.apertar('K30', false);
  if (t.fn) s.apertar('K31', false);
  varre(s, 7, 3);
}
const ocioso = (s) => varre(s, 7, 3);

const inicio = Date.now();

// ---------- 1. Passo a passo contra o emulador ----------
console.log('Partida: instrução por instrução contra o emulador');
{
  const s = nova(false), m = emulador();
  const N = 1500;
  let diverge = null;
  for (let i = 0; i < N && !diverge; i++) {
    const ok = s.instrucao();
    m.runInstruction();
    const a = s.estado(), b = { bank: m.bank, PC: m.PC, A: m.A, C: m.C, Z: m.Z };
    if (!ok || JSON.stringify(a) !== JSON.stringify(b)) diverge = { i, sim: a, emu: b, ok };
  }
  confere(!diverge, N + ' instruções iguais (banco, PC, A, C, Z)' + (diverge ? ': ' + JSON.stringify(diverge) : ''));
  const t1 = tela(s.lcd(1)), t2 = tela(m.lcd1);
  console.log('  | ' + t1.join('\n  | '));
  confere(t1.join('|') === t2.join('|'), 'LCD igual ao do emulador');
  const r1 = tela(s.lcd(2)), r2 = tela(m.lcd2);
  console.log('  LCD de RAM:\n  | ' + r1.join('\n  | '));
  confere(r1.join('|') === r2.join('|') && r1[3].endsWith('########'), 'LCD de RAM igual ao do emulador, com a CGRAM à mostra');
  // variáveis já gravadas pela partida e pelo menu (as outras ainda têm o lixo de quando ligou)
  const VARS = [8, 9, 10, 11, 51];
  const cg1 = VARS.map((i) => s.lcd(2).cgram[i]).join(), cg2 = VARS.map((i) => m.lcd2.cgram[i]).join();
  confere(cg1 === cg2, 'variáveis do sistema na CGRAM (lista e teclado) iguais às do emulador [' + cg1 + ']');
  confere(t1[0].includes('PC 74XX MINI'), 'menu aparece');
  confere((s.bips || 0) === m.bips && m.bips === 80, 'bipe de partida: ' + (s.bips || 0) + ' pulsos no Y6 do 74HCT138, como no emulador (' + m.bips + ')');
  confere(problemas(s).length === 0, 'sem conflitos nem avisos: ' + problemas(s).slice(0, 5).join('; '));
}

// ---------- 2. Calculadora pelo teclado de verdade ----------
console.log('Calculadora pelas teclas da matriz');
{
  const s = nova(false);
  ocioso(s);
  tecla(s, '1');
  const b0 = s.bips || 0;
  for (const ch of '12+30=') tecla(s, ch);
  confere(s.bips - b0 === 6, 'um clique por tecla [' + (s.bips - b0) + ' em 6 teclas]');
  let t = tela(s.lcd(1));
  console.log('  | ' + t.join('\n  | '));
  confere(t[1].startsWith('= 42'), '12+30 = 42  [' + t[1] + ']');
  for (const ch of '7*9=') tecla(s, ch);
  t = tela(s.lcd(1));
  confere(t[1].startsWith('= 63'), '7*9 = 63  [' + t[1] + ']');
  confere(problemas(s).length === 0, 'sem conflitos nem avisos: ' + problemas(s).slice(0, 5).join('; '));
  // Teste da RAM: grava e confere os 144 bytes do LCD de RAM pelo esquema
  tecla(s, 0x1B);
  tecla(s, '5');
  t = tela(s.lcd(1));
  confere(t[1].startsWith('RAM OK!'), 'Teste da RAM no LCD de RAM: ' + t[1].trim());
  confere(problemas(s).length === 0, 'sem conflitos nem avisos: ' + problemas(s).slice(0, 5).join('; '));
}

// ---------- 3. Ligar com lixo nos registradores ----------
console.log('Partida com registradores, banco, RAM e flip-flops aleatórios');
for (let k = 1; k <= 3; k++) {
  const s = nova(true);
  ocioso(s);
  const t = tela(s.lcd(1));
  confere(t[0].includes('PC 74XX MINI') && t[3].includes('3 Desenho'), 'tentativa ' + k + ': menu aparece');
}

// ---------- 4. IDE: digitar um programa em mnemônicos e gravar na EEPROM ----------
console.log('IDE pelas teclas da matriz, gravando nas duas EEPROMs');
{
  const s = nova(false);
  ocioso(s);
  tecla(s, '6');
  for (let i = 0; i < 5; i++) tecla(s, PC.K.DOWN);
  tecla(s, PC.K.ENTER);
  for (const ch of 'Ok') tecla(s, ch);
  tecla(s, PC.K.ENTER);
  for (const l of ['cmd1 80', 'prt "OK"', 'hlt']) {
    tecla(s, PC.K.ENTER);
    for (const ch of l) tecla(s, ch);
    tecla(s, PC.K.ENTER);
  }
  const OK = [PC.BY_NAME.CMD1.op, 0x80, PC.BY_NAME.PRT.op, 0x4F, PC.BY_NAME.PRT.op, 0x4B, PC.BY_NAME.HLT.op];
  const L = asm.symbols.LIVRE, CAT = asm.symbols.CATALOGO;
  const sis = s.parts.find((p) => p.ref === 'U12').st.mem;
  const gravado = Array.from(sis.slice(L * 256 + 3, L * 256 + 3 + OK.length));
  console.log('  | ' + tela(s.lcd(1)).join('\n  | '));
  confere(gravado.join() === OK.join(), 'U12 (banco ' + L.toString(16) + ', EEPROM do sistema): bytes gravados ' + gravado.map((v) => v.toString(16).padStart(2, '0')).join(' '));
  confere(sis[CAT * 256 + 16 + 16 * 5] === L, 'catálogo (U12) ganhou o programa');
  tecla(s, 0x81);                      // F1 = Fn + Q; o programa termina em HLT
  for (let i = 0; i < 3000; i++) s.instrucao();
  confere(tela(s.lcd(1))[0].startsWith('OK'), 'F1 roda o programa e mostra OK');
  confere(problemas(s).length === 0, 'sem conflitos nem avisos: ' + problemas(s).slice(0, 5).join('; '));

  // sistema cheio: a cópia vai para a EEPROM nova (U13)
  const s2 = nova(false);
  const m12 = s2.parts.find((p) => p.ref === 'U12').st.mem, m13 = s2.parts.find((p) => p.ref === 'U13').st.mem;
  for (let b = L; b < 0x80; b++) m12[b * 256 + 3] = PC.BY_NAME.HLT.op;
  ocioso(s2);
  tecla(s2, '6');
  for (let i = 0; i < 3; i++) tecla(s2, PC.K.DOWN);     // Pontos
  tecla(s2, 'c');
  tecla(s2, 'P');
  tecla(s2, PC.K.ENTER);
  const p0 = (asm.symbols.pontos & 0xFF00) - 0x8000;
  confere(Array.from(m13.slice(0x0800, 0x0900)).join() === Array.from(m13.slice(p0, p0 + 256)).join(), 'U13: cópia dos Pontos no banco 88');
  confere(problemas(s2).length === 0, 'sem conflitos nem avisos: ' + problemas(s2).slice(0, 5).join('; '));
}

// ---------- 5. Controle negativo: um fio trocado tem de ser percebido ----------
console.log('Controle negativo: BUS0 e BUS1 trocados na saída do 74HC541 (A → barramento)');
{
  const ruim = JSON.parse(JSON.stringify(netlist));
  const u = ruim.pecas.find((p) => p.ref === 'U15');
  [u.redes['18'], u.redes['17']] = [u.redes['17'], u.redes['18']];
  const s = new Sim(ruim, conteudo, { freq: 10000 }), m = emulador();
  s.ligar();
  let diverge = -1;
  for (let i = 0; i < 1200 && diverge < 0; i++) {
    s.instrucao(); m.runInstruction();
    const a = s.estado();
    if (a.A !== m.A || a.PC !== m.PC || a.bank !== m.bank || a.C !== m.C || a.Z !== m.Z) diverge = i;
  }
  confere(diverge >= 0, 'o simulador percebe o erro (diverge na instrução ' + diverge + ')');
}

// ---------- 6. A placa da página do emulador (modo "Fios e pinos") ----------
console.log('Placa do emulador (modo "Fios e pinos"): o mesmo simulador por trás da página');
{
  const { Placa } = require('../emulador/placa.js');
  const NS = require('./netsim.js');
  const nova = (rom, random) => {
    const r = new Uint8Array(65536);
    r.set(rom);
    const p = new Placa(netlist, NS, r);
    p.randomPowerOn = random;
    p.load(rom, asm.symbols);
    p.reset();
    return p;
  };
  let menus = 0;
  const avisos = [];
  for (let k = 0; k < 8; k++) {
    const p = nova(asm.rom, true);
    p.run(30000);
    if (tela(p.lcd1)[0].includes('PC 74XX MINI')) menus++;
    avisos.push(...p.warnings.map((w) => w.msg));
  }
  confere(menus === 8 && avisos.length === 0, 'ligar com lixo 8 vezes: menu em ' + menus + ', avisos: ' + avisos.slice(0, 3).join('; '));
  const p = nova(asm.rom, false);
  const t0 = Date.now();
  p.run(20000);
  console.log('  ' + Math.round(20000 / ((Date.now() - t0) / 1000)).toLocaleString('pt-BR') + ' passos/s neste computador');
  for (const ch of '1') p.pressKey(ch.charCodeAt(0));
  p.run(20000);
  for (const ch of '12+30=') p.pressKey(ch.charCodeAt(0));
  p.run(60000);
  confere(tela(p.lcd1)[1].startsWith('= 42'), 'Calculadora pela fila de teclas da página (chaves da matriz)  [' + tela(p.lcd1)[1] + ']');
  confere(p.instructions > 0 && p.bips >= 7 && p.drivers !== undefined && p.pinos('U12').length === 28, 'instruções, cliques, quem dirige o barramento e os 28 pinos da U12');

  // Estrada: compilada, jogada segurando as setas
  const PCC = require('../emulador/compilador.js');
  const EX = require('../emulador/exemplos.js');
  const fonte = fs.readFileSync(path.join(__dirname, '..', 'emulador', 'programas.asm'), 'utf8');
  const r = PCC.build(fonte, EX.find((x) => x.nome === 'Estrada').codigo, { base: asm, nome: 'Estrada' });
  const e = nova(r.rom, false);
  e.run(30000);
  e.pressKey(String(r.item).charCodeAt(0));
  e.run(30000);
  confere(tela(e.lcd1)[0].includes('ESTRADA'), 'Estrada abre  [' + tela(e.lcd1)[0] + ']');
  e.pressKey(32);
  e.run(6000);
  const cel = r.mapa.cnt;
  const poe = (c, v) => { if (c & 0x80) e.lcd2.ddram[c & 127] = v; else e.lcd2.cgram[c & 63] = v; };
  poe(cel, 200);                       // fica na reta durante o teste
  const px0 = e.ramAt(r.mapa.px);
  e.pressKey(PC.K.LEFT, true);
  e.run(5500);
  e.releaseKey(PC.K.LEFT);
  e.run(1700);
  const px1 = e.ramAt(r.mapa.px);
  e.pressKey(PC.K.RIGHT, true);
  e.run(5500);
  e.releaseKey(PC.K.RIGHT);
  e.run(1700);
  const px2 = e.ramAt(r.mapa.px);
  confere(px1 < px0 && px2 > px1, 'segurando ← e → o carro anda pela matriz: ' + px0 + ' → ' + px1 + ' → ' + px2 + '  [' + tela(e.lcd1)[3] + ']');
  confere(e.warnings.length === 0, 'sem conflitos nem avisos: ' + e.warnings.map((w) => w.msg).slice(0, 3).join('; '));
  // Tela gráfica opcional: Y7 do 74HCT138 → R8 → Q1 (com R9 de pull-up) → E do ST7920
  const g = PCC.build(fonte, 'gcls(); gpos(0, 0); gbyte(255); gbyte(129); gcursor(1, 0); gprint("OI"); pixel(100, 40); waitkey();', { base: asm, nome: 'G' });
  const pg = nova(g.rom, false);
  pg.run(30000);
  pg.pressKey(String(g.item).charCodeAt(0));
  pg.run(120000);
  if (!pg.lcd3) confere(false, 'tela gráfica: o netlist não tem a LCD3');
  else {
    const gp = pg.lcd3.pixels(new Uint8Array(8192));
    confere(Array.from(gp.slice(0, 16)).join('') === '1111111110000001' && gp[19 * 128 + 1] === 1 && gp[40 * 128 + 100] === 1 && pg.warnings.length === 0,
      'tela gráfica pelo transistor: gbyte, texto e pixel (que lê a tela) chegam ao ST7920, sem avisos  [' + Array.from(gp.slice(0, 16)).join('') + ']');
  }
}

console.log('\n' + ((Date.now() - inicio) / 1000).toFixed(1) + ' s');
if (falhas) { console.log(falhas + ' falha(s)'); process.exit(1); }
console.log('Tudo certo');
