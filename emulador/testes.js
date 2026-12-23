// Testes do emulador no Node: monta os programas, roda com teclas simuladas
// e confere telas, memória e avisos de hardware (conflitos, LCD ocupado...).
// Uso: node testes.js
const fs = require('fs');
const path = require('path');
const PC = require('./core.js');

let falhas = 0;
function confere(cond, msg) {
  if (cond) console.log('  ok   ' + msg);
  else { console.log('  FALHA ' + msg); falhas++; }
}

const src = fs.readFileSync(path.join(__dirname, 'programas.asm'), 'utf8');
const asm = PC.assemble(src);
console.log('Montagem');
asm.errors.forEach((e) => console.log('  linha ' + e.line + ': ' + e.msg));
confere(asm.errors.length === 0, 'sem erros de montagem');
Object.keys(asm.bankEnd).forEach((b) => console.log('  banco ' + b + ': ' + asm.bankEnd[b] + ' de 256 bytes'));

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
function nova(freq) {
  const m = new PC.Machine();
  m.freq = freq || 10000;
  m.load(asm.rom);
  m.reset();
  return m;
}
// Espera o programa pedir tecla (preso em JNK) e entrega a tecla
function tecla(m, code, limite) {
  limite = limite || 2000000;
  let n = 0;
  while (n < limite && m.keyReady) { m.clock(); n++; }
  m.pressKey(typeof code === 'string' ? code.charCodeAt(0) : code);
  while (n < limite && m.keyReady) { m.clock(); n++; }
  m.run(4000); // deixa terminar o processamento
}
function digita(m, texto) { for (const ch of texto) tecla(m, ch); }
function avisos(m) { return m.warnings.map((w) => w.msg + (w.count > 1 ? ' (x' + w.count + ')' : '')); }

// ---------- Microcódigo ----------
console.log('Microcódigo');
const mc = PC.buildMicrocode();
confere(mc.roms.length === 3 && mc.roms[0].length === 32768, '3 EEPROMs de 32 KB');
confere(PC.ISA.length <= 256, PC.ISA.length + ' instruções');
const maxPassos = Math.max(...PC.ISA.map((i) => 1 + (typeof i.steps === 'function' ? Math.max(i.steps({ C: 0, Z: 0, K: 0 }).length, i.steps({ C: 1, Z: 1, K: 1 }).length) : i.steps.length)));
confere(maxPassos <= 8, 'no máximo ' + maxPassos + ' passos por instrução');

// ---------- Partida e menu ----------
console.log('Partida e menu (10 kHz)');
let m = nova();
m.run(3000);
let t = tela(m.lcd1);
console.log('  | ' + t.join('\n  | '));
confere(t[0].includes('PC DE PORTAS') && t[3].includes('5 Teste'), 'menu aparece');
confere(m.warnings.length === 0, 'sem avisos de hardware: ' + avisos(m).join('; '));

// ---------- Calculadora ----------
console.log('Calculadora');
tecla(m, '1');
digita(m, '12+30=');
t = tela(m.lcd1);
confere(t[1].startsWith('= 42'), '12+30 = 42  [' + t[1] + ']');
digita(m, '7*9=');
confere(tela(m.lcd1)[1].startsWith('= 63'), '7*9 = 63');
digita(m, '200/7=');
confere(tela(m.lcd1)[1].startsWith('= 28'), '200/7 = 28');
digita(m, '100-58=');
confere(tela(m.lcd1)[1].startsWith('= 42'), '100-58 = 42');
digita(m, '200+100=');
confere(tela(m.lcd1)[1].startsWith('= ERRO'), '200+100 estoura → ERRO');
digita(m, '255=');
confere(tela(m.lcd1)[1].startsWith('= 255'), '255 = 255');
digita(m, '5-9=');
confere(tela(m.lcd1)[1].startsWith('= ERRO'), '5-9 negativo → ERRO');
digita(m, '3+4*2=');
confere(tela(m.lcd1)[1].startsWith('= 14'), '3+4*2 = 14 (da esquerda para a direita)');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);
confere(tela(m.lcd1)[0].includes('PC DE PORTAS'), 'Esc volta ao menu');

// ---------- Notas ----------
console.log('Bloco de notas');
tecla(m, '2');
digita(m, 'Ola, mundo!');
t = tela(m.lcd1);
confere(t[0].startsWith('Ola, mundo!'), 'texto digitado [' + t[0] + ']');
tecla(m, 0x08); tecla(m, 0x08);
confere(tela(m.lcd1)[0].startsWith('Ola, mund  '), 'apagar 2 letras');
tecla(m, 0x0D);
digita(m, 'linha dois');
t = tela(m.lcd1);
confere(t[1].startsWith('linha dois'), 'Enter vai para a linha 2 [' + t[1] + ']');
tecla(m, 0x0D);
digita(m, '0123456789abcdefghijKLM');
t = tela(m.lcd1);
confere(t[2] === '0123456789abcdefghij' && t[3].startsWith('KLM'), 'passa da linha 3 para a 4 [' + t[2] + '|' + t[3] + ']');
tecla(m, 0x81); // F1 salva
t = tela(m.lcd2);
confere(t[0].startsWith('Ola, mund') && t[1].startsWith('linha dois') && t[3].startsWith('KLM'), 'F1 copia o texto para a tela de RAM');
tecla(m, 0x0C); // limpa
confere(tela(m.lcd1)[0].trim() === '', 'Fn+apagar limpa a tela');
tecla(m, 0x82); // F2 carrega
confere(tela(m.lcd1)[1].startsWith('linha dois'), 'F2 carrega de volta');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);

// ---------- Desenho ----------
console.log('Desenho');
tecla(m, '3');
m.run(20000);
tecla(m, ' '); // pinta (10,8)
tecla(m, 0x1D); tecla(m, ' '); // (11,8)
tecla(m, 0x1E); tecla(m, ' '); // (11,7)
tecla(m, 0x1D); tecla(m, 0x1D); tecla(m, 0x1E); // afasta o cursor (que pisca) para (13,6)
m.run(30000);
// ponto (10,8): figura 4 + 10/5 = 6, linha 0, bit 4 - 0 = 4
const fig6 = m.lcd1.cgram[6 * 8 + 0], fig2 = m.lcd1.cgram[2 * 8 + 7];
confere((fig6 & 0x18) === 0x18, 'pontos (10,8) e (11,8) acesos no LCD principal');
confere((fig2 & 0x08) === 0x08, 'ponto (11,7) aceso');
confere(m.lcd2.cgram[6 * 8] === m.lcd1.cgram[6 * 8], 'cópia igual na CGRAM da RAM');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);

// ---------- Pontos ----------
console.log('Pontos aleatórios');
tecla(m, '4');
m.run(50000);
confere(tela(m.lcd2)[0] === '####################', 'tela de RAM cheia de figuras');
const antes = Array.from(m.lcd2.cgram).join(',');
m.run(5000);
confere(Array.from(m.lcd2.cgram).join(',') !== antes, 'pontos mudando');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);

// ---------- Teste da RAM ----------
console.log('Teste da RAM');
tecla(m, '5');
m.run(40000);
confere(tela(m.lcd1)[1].startsWith('RAM OK!'), 'memória boa → RAM OK! [' + tela(m.lcd1)[1] + ']');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
// Agora com um bit da RAM "quebrado"
m = nova();
m.run(3000);
const lcd = m.lcd2, orig = lcd.write.bind(lcd);
lcd.write = (rs, v, tt, turbo) => orig(rs, (rs && !lcd.cg && lcd.ac === 0x45) ? v ^ 4 : v, tt, turbo);
tecla(m, '5');
m.run(40000);
confere(tela(m.lcd1)[1].startsWith('RAM COM FALHA'), 'bit quebrado → RAM COM FALHA');

// ---------- IDE: programa digitado e gravado pelo próprio PC ----------
console.log('IDE');
const h2 = (v) => v.toString(16).toUpperCase().padStart(2, '0');
const OK = [PC.BY_NAME.CMD1.op, 0x80, PC.BY_NAME.PRT.op, 0x4F, PC.BY_NAME.PRT.op, 0x4B, PC.BY_NAME.HLT.op];
for (const banco of [0x81, 0x10]) {
  const chip = banco >= 0x80 ? 'EEPROM nova' : 'EEPROM do sistema';
  m = nova();
  m.run(3000);
  tecla(m, '6');
  digita(m, h2(banco));
  t = tela(m.lcd1);
  confere(t[0].startsWith('03:') && t[0].slice(18) === h2(banco), chip + ': editor abre no banco ' + h2(banco) + '  [' + t[0] + ']');
  digita(m, OK.map(h2).join('').toLowerCase());
  const gravado = Array.from(m.rom.slice(banco * 256 + 3, banco * 256 + 3 + OK.length));
  confere(gravado.join() === OK.join(), chip + ': bytes gravados ' + gravado.map(h2).join(' '));
  confere(m.warnings.length === 0, chip + ': sem avisos (a espera de 10 ms funciona): ' + avisos(m).join('; '));
  tecla(m, 0x81);
  m.run(2000);
  confere(tela(m.lcd1)[0].startsWith('OK') && m.halted, chip + ': F1 roda o programa e mostra OK');
  // desliga e liga: o programa continua lá
  const rom = m.rom.slice();
  m = nova();
  m.load(rom);
  m.reset();
  m.run(3000);
  tecla(m, '6');
  digita(m, h2(banco));
  t = tela(m.lcd1);
  confere(t[0].startsWith('03:' + OK.slice(0, 5).map(h2).join(' ')), chip + ': depois de religar, a IDE mostra o programa  [' + t[0] + ']');
}
{
  m = nova();
  m.run(3000);
  tecla(m, '6');
  digita(m, '05');
  confere(tela(m.lcd1)[0].startsWith('IDE'), 'banco do sistema (05) é recusado');
}

// ---------- Limites do hardware ----------
console.log('Velocidade do relógio');
[1000, 25000, 40000].forEach((f) => {
  const mm = nova(f);
  mm.run(3000);
  tecla(mm, '1');
  digita(mm, '9*9=');
  const ok = tela(mm.lcd1)[1].startsWith('= 81');
  console.log('  ' + (f / 1000) + ' kHz: ' + (ok ? 'calcula certo' : 'erro') + ', ' + mm.warnings.length + ' aviso(s)' + (mm.warnings[0] ? ' — ' + mm.warnings[0].msg : ''));
  if (f <= 25000) confere(ok && mm.warnings.length === 0, 'funciona a ' + f / 1000 + ' kHz');
  else confere(mm.warnings.length > 0, 'a ' + f / 1000 + ' kHz o emulador avisa que o LCD não acompanha');
});

console.log(falhas ? '\n' + falhas + ' FALHA(S)' : '\nTudo certo');
process.exit(falhas ? 1 : 0);
