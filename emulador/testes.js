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
  m.load(asm.rom, asm.symbols);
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
m.run(6000);
let t = tela(m.lcd1);
console.log('  | ' + t.join('\n  | '));
confere(t[0].includes('PC DE PORTAS') && t[3].includes('3 Desenho'), 'menu aparece');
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

// ---------- IDE: programas escritos com mnemônicos e gravados pelo próprio PC ----------
console.log('IDE');
const h2 = (v) => v.toString(16).toUpperCase().padStart(2, '0');
// Roda até o programa parar num laço de espera de tecla (JNK) sem tecla pendente
function ocioso(mm, limite) {
  limite = limite || 5000000;
  for (let i = 0; i < limite; i++) {
    mm.clock();
    const ins = PC.ISA[mm.rom[(mm.bank << 8) | mm.PC]];
    if (mm.halted) return true;
    if (mm.step === 0 && ins && ins.m === 'JNK' && !mm.keyReady) { mm.run(300); return true; }
  }
  return false;
}
function aperta(mm, k) { ocioso(mm); mm.pressKey(typeof k === 'string' ? k.charCodeAt(0) : k); ocioso(mm); }
function escreve(mm, texto) { for (const ch of texto) aperta(mm, ch); }
function linha(mm, texto) { aperta(mm, PC.K.ENTER); escreve(mm, texto); aperta(mm, PC.K.ENTER); }
const CAT = asm.symbols.CATALOGO * 256, LIVRE = asm.symbols.LIVRE;
const nomeNoCatalogo = (rom, i) => String.fromCharCode(...rom.slice(CAT + 16 + 16 * i + 1, CAT + 32 + 16 * i)).trim();
{
  m = nova();
  ocioso(m);
  t = tela(m.lcd1);
  confere(t[1].includes('1 Calculadora') && t[3].includes('3 Desenho'), 'menu lista o catálogo da EEPROM nova  [' + t.slice(1).join(' | ') + ']');
  for (let i = 0; i < 5; i++) aperta(m, PC.K.DOWN);
  t = tela(m.lcd1);
  confere(t[3].startsWith('>6 IDE'), 'setas rolam a lista até a IDE  [' + t[3] + ']');

  // programa novo: Enter no "+ Novo", nome, linhas em mnemônicos
  m = nova();
  ocioso(m);
  aperta(m, '6');
  for (let i = 0; i < 5; i++) aperta(m, PC.K.DOWN);
  confere(tela(m.lcd1)[3].startsWith('>  + Novo'), 'IDE: último item é "+ Novo"');
  aperta(m, PC.K.ENTER);
  escreve(m, 'Ola');
  aperta(m, PC.K.ENTER);
  t = tela(m.lcd1);
  confere(t[0] === '03>LJMP  00:' + h2(asm.symbols.menu & 255) + '      ' && t[1].startsWith('06:--- fim'), 'programa novo começa com "volta ao menu"  [' + t[0] + ']');
  const banco = m.rom[CAT + 16 + 16 * 5];
  confere(banco === LIVRE && nomeNoCatalogo(m.rom, 5) === 'Ola', 'catálogo ganhou "Ola" no primeiro banco livre da EEPROM do sistema (' + h2(banco) + ')');
  linha(m, 'cmd1 80');
  linha(m, 'prt "Ola!"');
  linha(m, 'HLT');
  t = tela(m.lcd1);
  confere(t[0].startsWith('03:CMD1  80') && t[1].startsWith('05:PRT  "Ola!"') && t[2].startsWith('0D:HLT') && t[3].startsWith('0E>LJMP'),
    'linhas montadas e mostradas com mnemônicos  [' + t.join(' | ') + ']');
  const B = banco * 256;
  const esperado = [PC.BY_NAME.CMD1.op, 0x80, ...[...'Ola!'].flatMap((c) => [PC.BY_NAME.PRT.op, c.charCodeAt(0)]), PC.BY_NAME.HLT.op, PC.BY_NAME.LJMP.op, 0, asm.symbols.menu & 255];
  confere(Array.from(m.rom.slice(B + 3, B + 3 + esperado.length)).join() === esperado.join(), 'bytes gravados na EEPROM do sistema (espera na ponte, banco 0x80)');
  confere(m.warnings.length === 0, 'sem avisos (a gravação espera o fim de cada byte): ' + avisos(m).join('; '));
  aperta(m, PC.K.ENTER); escreve(m, 'xyz'); aperta(m, PC.K.ENTER);
  confere(tela(m.lcd1)[3].endsWith('?'), 'mnemônico desconhecido: "?" e continua digitando');
  aperta(m, PC.K.ESC);
  aperta(m, 0x81);
  m.run(3000);
  confere(m.halted && tela(m.lcd1)[0].startsWith('Ola!'), 'F1 roda o programa  [' + tela(m.lcd1)[0] + ']');

  // saltos: inserir e apagar linhas corrige os endereços
  m.reset();
  ocioso(m);
  aperta(m, '7');                                       // com 6 programas, a IDE é o item 7
  for (let i = 0; i < 6; i++) aperta(m, PC.K.DOWN);   // e há 6 programas antes do "+ Novo"
  aperta(m, PC.K.ENTER); escreve(m, 'Laco'); aperta(m, PC.K.ENTER);
  const L = m.rom[CAT + 16 + 16 * 6] * 256;
  ['ldi 03', 'sui 1', 'jnz 05', "prt 'x'", 'jmp 07'].forEach((l) => linha(m, l));
  // 03 LDI 03 / 05 SUI 01 / 07 JNZ 05 / 09 PRT 'x' / 0B JMP 07 / 0D LJMP
  for (let i = 0; i < 4; i++) aperta(m, PC.K.UP);          // cursor no SUI (05)
  linha(m, 'nop');                                        // entra antes do SUI
  confere(m.rom[L + 9] === 5 && m.rom[L + 13] === 8, 'inserir: JNZ 05 continua no começo do laço, JMP 07 vira 08');
  aperta(m, PC.K.CLEAR);                                  // apaga o SUI (agora em 06)
  confere(m.rom[L + 7] === 5 && m.rom[L + 11] === 6 && m.rom[L + 12] === PC.BY_NAME.LJMP.op && m.rom[L + 15] === 0xFF,
    'apagar: os saltos voltam e o fim fica livre  [' + Array.from(m.rom.slice(L + 3, L + 18)).map(h2).join(' ') + ']');
  confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));

  // desliga e liga: os programas continuam na EEPROM, no menu
  const rom = m.rom.slice();
  m = nova();
  m.load(rom, asm.symbols);
  m.reset();
  ocioso(m);
  for (let i = 0; i < 6; i++) aperta(m, PC.K.DOWN);
  t = tela(m.lcd1);
  confere(t[2].includes('6 Ola') && t[3].includes('7 Laco'), 'depois de religar, o menu mostra os programas novos  [' + t.slice(1).join(' | ') + ']');

  // copiar e apagar
  aperta(m, PC.K.ESC);
  m = nova();
  ocioso(m);
  aperta(m, '6');
  aperta(m, 'c');
  escreve(m, 'Calc2');
  aperta(m, PC.K.ENTER);
  confere(tela(m.lcd1)[0].startsWith('03>CMD1  0C'), 'copia a Calculadora e abre a cópia no editor');
  const C2 = m.rom[CAT + 16 + 16 * 5] * 256, C1 = asm.symbols.calc & 0xFF00;
  confere(Array.from(m.rom.slice(C2, C2 + 256)).join() === Array.from(m.rom.slice(C1, C1 + 256)).join(), 'a cópia é igual ao original');
  aperta(m, PC.K.ESC);
  for (let i = 0; i < 5; i++) aperta(m, PC.K.DOWN);
  aperta(m, 'a');
  aperta(m, PC.K.ENTER);
  confere(m.rom[CAT + 16 + 16 * 5] === 0xFF && m.rom[C2 + 3] === 0xFF, 'apagar tira do catálogo e libera o banco');
  confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));

  // com os bancos livres do sistema ocupados, o programa novo vai para a EEPROM nova
  m = nova();
  for (let b = LIVRE; b < 0x80; b++) m.rom[b * 256 + 3] = PC.BY_NAME.HLT.op;
  ocioso(m);
  aperta(m, '6');
  for (let i = 0; i < 5; i++) aperta(m, PC.K.DOWN);
  aperta(m, PC.K.ENTER); escreve(m, 'Nova'); aperta(m, PC.K.ENTER);
  linha(m, 'nop');
  const N = m.rom[CAT + 16 + 16 * 5];
  confere(N === 0x88 && m.rom[N * 256 + 3] === PC.BY_NAME.NOP.op, 'sistema cheio: o programa vai para o banco ' + h2(N) + ' da EEPROM nova (0x80 é a ponte)');
  confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));

  // a Calculadora original pode ser editada: → segue o LJMP para o segundo banco
  m = nova();
  ocioso(m);
  aperta(m, '6');
  aperta(m, PC.K.ENTER);
  t = tela(m.lcd1);
  confere(t[0].startsWith('03>CMD1  0C') && t[1].startsWith('05:CMD1  01'), 'IDE abre a Calculadora  [' + t[0] + ' | ' + t[1] + ']');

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
