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
// Roda até o programa estar parado esperando tecla (duas varreduras sem tecla)
function ocioso(m, limite) {
  limite = limite || 5000000;
  m.idleScans = 0;
  for (let n = 0; n < limite && !m.halted; n++) {
    m.clock();
    if (m.idleScans >= 2 && !m.keyBusy()) return true;
  }
  return m.halted;
}
// Aperta uma tecla (o programa precisa ler a linha dela) e espera o processamento
function tecla(m, code, limite) {
  limite = limite || 5000000;
  m.pressKey(typeof code === 'string' ? code.charCodeAt(0) : code);
  let n = 0;
  while (n < limite && m.keyBusy() && !m.halted) { m.clock(); n++; }
  ocioso(m, limite);
}
function digita(m, texto) { for (const ch of texto) tecla(m, ch); }
function avisos(m) { return m.warnings.map((w) => w.msg + (w.count > 1 ? ' (x' + w.count + ')' : '')); }

// ---------- ALU e microcódigo ----------
console.log('ALU e microcódigo');
const alu = PC.buildAlu();
let difs = 0;
for (let op = 0; op < 16; op++) for (let a = 0; a < 256; a++) for (let b = 0; b < 256; b += 3) for (let c = 0; c < 2; c++) for (let z = 0; z < 2; z++) {
  const r = PC.aluRoms(alu, op, a, b, c, z), f = PC.aluFunc(op, a, b, c, z);
  if (r.y !== f.y || r.c !== f.c || r.z !== f.z) difs++;
}
confere(difs === 0, 'as duas EEPROMs da ALU fazem as 16 operações certas');
const mc = PC.buildMicrocode();
confere(mc.roms.length === 2 && mc.roms[0].length === 32768, '2 EEPROMs de microcódigo de 32 KB');
const ins = PC.ISA.filter(Boolean);
confere(ins.length <= PC.NOPS, ins.length + ' instruções nos opcodes 0x00-0x' + (PC.NOPS - 1).toString(16));
const maxPassos = Math.max(...ins.map((i) => 1 + (typeof i.steps === 'function' ? Math.max(i.steps({ C: 0, Z: 0 }).length, i.steps({ C: 1, Z: 1 }).length) : i.steps.length)));
confere(maxPassos <= 8, 'no máximo ' + maxPassos + ' passos por instrução');

// ---------- Partida e menu ----------
console.log('Partida e menu (10 kHz)');
let m = nova();
ocioso(m);
let t = tela(m.lcd1);
console.log('  | ' + t.join('\n  | '));
confere(t[0].includes('PC 74XX MINI') && t[3].includes('3 Desenho'), 'menu aparece');
confere(m.warnings.length === 0, 'sem avisos de hardware: ' + avisos(m).join('; '));
{
  // r(72..79) = linha 4, colunas 12-19 do LCD de RAM (endereços 0x60-0x67)
  const l4 = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => m.ramAt(0xE0 + i));
  confere(l4.join(',') === '0,1,2,3,4,5,6,7', 'LCD de RAM mostra a CGRAM (caracteres 0-7) no fim da linha 4 [' + l4 + ']');
}
confere(m.bips === 80, 'bipe de partida: 80 cliques no buzzer [' + m.bips + ']');

// ---------- Buzzer ----------
{
  const b0 = m.bips;
  tecla(m, '1');
  confere(m.bips === b0 + 1, 'cada tecla nova dá um clique [' + (m.bips - b0) + ']');
}

// ---------- Calculadora ----------
console.log('Calculadora');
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
confere(tela(m.lcd1)[0].includes('PC 74XX MINI'), 'Esc volta ao menu');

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
// a RAM é o LCD de RAM: o texto aparece nele, na mesma posição da tela
const t2 = tela(m.lcd2);
confere(t2[0].startsWith('Ola, mund') && t2[1].startsWith('linha dois') && t2[2] === '0123456789abcdefghij' && t2[3].startsWith('KLM'), 'F1 copia o texto para o LCD de RAM [' + t2.join('|') + ']');
tecla(m, 0x0C); // limpa
confere(tela(m.lcd1)[0].trim() === '', 'Fn+apagar limpa a tela');
tecla(m, 0x82); // F2 carrega
confere(tela(m.lcd1)[1].startsWith('linha dois'), 'F2 carrega de volta');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);

// ---------- Desenho ----------
console.log('Desenho');
tecla(m, '3');
tecla(m, ' '); // pinta (10,8)
tecla(m, 0x1D); tecla(m, ' '); // (11,8)
tecla(m, 0x1E); tecla(m, ' '); // (11,7)
tecla(m, 0x1D); tecla(m, 0x1D); tecla(m, 0x1E); // afasta o cursor (que pisca) para (13,6)
m.run(30000);
// ponto (10,8): figura 4 + 10/5 = 6, linha 0, bit 4 - 0 = 4
const fig6 = m.lcd1.cgram[6 * 8 + 0], fig2 = m.lcd1.cgram[2 * 8 + 7];
confere((fig6 & 0x18) === 0x18, 'pontos (10,8) e (11,8) acesos');
confere((fig2 & 0x08) === 0x08, 'ponto (11,7) aceso');
// cópia: figuras 0-3 a partir de r(8), figuras 4-7 a partir de r(28) (memória do LCD de RAM)
const copia = (a) => m.ramAt((a < 32 ? asm.symbols.COPIA + a : asm.symbols.COPIA2 + a - 32));
confere(copia(6 * 8) === m.lcd1.cgram[6 * 8] && copia(2 * 8 + 7) === m.lcd1.cgram[2 * 8 + 7], 'cópia igual na RAM');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);

// ---------- Pontos ----------
console.log('Pontos aleatórios');
m.pressKey('4'.charCodeAt(0));
m.run(200000);
confere(tela(m.lcd1)[1].includes('########'), 'figuras na tela [' + tela(m.lcd1)[1] + ']');
const antes = Array.from(m.lcd1.cgram).join(',');
m.run(20000);
confere(Array.from(m.lcd1.cgram).join(',') !== antes, 'pontos mudando');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);
confere(tela(m.lcd1)[0].includes('PC 74XX MINI'), 'Esc volta ao menu');

// ---------- Teste da RAM ----------
console.log('Teste da RAM');
tecla(m, '5');
confere(tela(m.lcd1)[1].startsWith('RAM OK!'), 'memória boa → RAM OK! [' + tela(m.lcd1)[1] + ']');
confere(m.warnings.length === 0, 'sem avisos: ' + avisos(m).join('; '));
tecla(m, 0x1B);
confere(tela(m.lcd1)[0].includes('PC 74XX MINI'), 'depois do teste, Esc volta ao menu');
// Agora com um bit da RAM "quebrado"
m = nova();
ocioso(m);
m.ramFault = { addr: 0xC5, mask: 4 };   // linha 2, coluna 5 do LCD de RAM
tecla(m, '5');
confere(tela(m.lcd1)[1].startsWith('RAM COM FALHA'), 'bit quebrado → RAM COM FALHA');

// ---------- IDE: programas escritos com mnemônicos e gravados pelo próprio PC ----------
console.log('IDE');
const h2 = (v) => v.toString(16).toUpperCase().padStart(2, '0');
function aperta(mm, k) { tecla(mm, k); }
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
  m.run(30000);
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
[1000, 20000, 40000].forEach((f) => {
  const mm = nova(f);
  ocioso(mm);
  tecla(mm, '1');
  digita(mm, '9*9=');
  const ok = tela(mm.lcd1)[1].startsWith('= 81');
  console.log('  ' + (f / 1000) + ' kHz: ' + (ok ? 'calcula certo' : 'erro') + ', ' + mm.warnings.length + ' aviso(s)' + (mm.warnings[0] ? ' — ' + mm.warnings[0].msg : ''));
  if (f <= 20000) confere(ok && mm.warnings.length === 0, 'funciona a ' + f / 1000 + ' kHz');
  else confere(mm.warnings.length > 0, 'a ' + f / 1000 + ' kHz o emulador avisa que o LCD não acompanha');
});

// ---------- Compilador C/JS ----------
console.log('Compilador C/JS');
{
  const PCC = require('./compilador.js');
  // compila, grava nas EEPROMs como a página faz e roda pelo menu
  const roda = (codigo, teclas, rom, otimizar) => {
    const r = PCC.build(src, codigo, { base: asm, rom, nome: 'Teste C', otimizar });
    if (!r.ok) return { r, t: r.errors.map((e) => e.line + ': ' + e.msg) };
    const mm = new PC.Machine();
    mm.freq = 10000;
    mm.load(r.rom, asm.symbols);
    mm.reset();
    ocioso(mm);
    tecla(mm, String(r.item));
    (teclas || []).forEach((k) => tecla(mm, k));
    return { r, mm, t: tela(mm.lcd1) };
  };
  let x = roda([
    'var x = 0;',
    'while (x < 10) { print(x); x++; }',
    'cursor(1, 0); print(7 * 9, " ", 200 / 7, " ", 200 % 7, " ", soma3(1, 3, 2));',
    'var a[5];',
    'for (let i = 0; i < 5; i++) a[i] = i * 3;',
    'cursor(2, 0);',
    'for (let i = 4; i < 255; i--) { print(a[i]); putc(\' \'); }',
    'cursor(3, 0); print(x > 9 && !(x == 3), (5 - 7) == 254, 0x0F << 4 >> 6);',
    'waitkey();',
    'int quadrado(int n) { return n * n; }',
    'int soma3(int a, int b, int c) { return a + quadrado(b) + c; }',
  ].join('\n'));
  confere(x.r.ok, 'compila: ' + (x.r.ok ? x.r.bytes + ' bytes em ' + x.r.bancos.length + ' bancos, item ' + x.r.item + ' do menu' : x.t.join('; ')));
  if (x.mm) {
    confere(x.t[0].startsWith('0123456789'), 'while, print e ++  [' + x.t[0] + ']');
    confere(x.t[1].startsWith('63 28 4 12'), 'multiplicação, divisão, resto e funções aninhadas  [' + x.t[1] + ']');
    confere(x.t[2].startsWith('12 9 6 3 0'), 'listas e for  [' + x.t[2] + ']');
    confere(x.t[3].startsWith('113'), 'condições, contas de 8 bits e deslocamentos  [' + x.t[3] + ']');
    confere(x.mm.warnings.length === 0, 'sem avisos de hardware: ' + avisos(x.mm).join('; '));
  }
  x = roda([
    'var x = 5, y = 1, k = 0;',
    'while (k != ESC) {',
    '  cursor(y, x); putc(\'*\');',
    '  k = waitkey();',
    '  cursor(y, x); putc(\' \');',
    '  if (k == LEFT && x > 0) x--; else if (k == RIGHT && x < 19) x++;',
    '  else if (k == DOWN && y < 3) y += 1; else if (k == \' \') tone(10, 10);',
    '  cursor(3, 15); print(x, ",", y, " ");',
    '}',
  ].join('\n'), [PC.K.RIGHT, PC.K.RIGHT, PC.K.DOWN, PC.K.DOWN, PC.K.LEFT]);
  confere(x.t[3].startsWith('      *        6,3'), 'setas movem o asterisco  [' + x.t[3] + ']');
  const b0 = x.mm.bips;
  tecla(x.mm, ' ');
  confere(x.mm.bips === b0 + 11, 'tone(10, 10): 10 cliques (mais o da tecla)  [' + (x.mm.bips - b0) + ']');
  tecla(x.mm, PC.K.ESC);
  confere(tela(x.mm.lcd1)[0].includes('PC 74XX MINI'), 'ao terminar, volta ao menu');
  // otimizador: mesma tela com e sem ele, e o programa fica menor
  const conta = [
    'var x = 7, y = 0, a[4];',
    'cls(); print(x * 3, " ", 10 * x, " ", x * 255, " ", x * 0, " ", x * 1);',
    'for (y = 0; y < 4; y++) a[y] = y * 5 + x;',
    'cursor(1, 0); print(a[0], " ", a[3], " ", a[1] + a[2]);',
    'y = 3; while (y) { y--; putc(48 + y); }',
    'cursor(2, 0); if (x - 7) print("errado"); else print("certo");',
    'cursor(3, 0); print(dobro(x) + 1, " ", 123, " ", rnd() != 0);',
    'waitkey();',
    'int dobro(int n) { return n * 2; }',
  ].join('\n');
  const com = roda(conta), sem = roda(conta, [], undefined, false);
  confere(com.t.join('|') === sem.t.join('|') && com.t[0].startsWith('21 70 249 0 7') && com.t[1].startsWith('7 22 29210') &&
    com.t[2].startsWith('certo') && com.t[3].startsWith('15 123 1'),
    'otimizado mostra o mesmo que sem otimizar  [' + com.t.join('|') + ']');
  confere(com.r.bytes < sem.r.bytes, 'otimizador: ' + sem.r.bytes + ' → ' + com.r.bytes + ' bytes');
  // laços de contagem fixa desenrolados, globais nas funções e >> 6 / >> 7
  x = roda([
    'var a[4], s = 0, i, g = 200;',
    'for (i = 0; i < 4; i++) a[i] = i * 3;',
    'for (i = 0; i < 4; i++) s = s + a[i];',
    'print(s, " ", i, " ", g >> 6, " ", g >> 7, " ", mais());',
    'for (let j = 9; j >= 7; j--) print(" ", j);',
    'waitkey();',
    'function mais() { return s + 1; }',
  ].join('\n'));
  confere(x.t[0].startsWith('18 4 3 1 19 9 8 7'), 'for desenrolado, variável global numa função, >> 6 e >> 7  [' + x.t[0] + ']');
  confere(!/cc_laco/.test(PCC.compile('var a[3], i; for (i = 0; i < 3; i++) a[i] = 1;', [0x20]).asm), 'for de contagem fixa vira código sem laço');
  // programa grande: vários bancos, com saltos entre eles
  const longo = ['var t = 0;'];
  for (let i = 0; i < 40; i++) longo.push('if (t < 200) { t = t + ' + (i % 5 + 1) + '; }');
  longo.push('print(t); waitkey();');
  x = roda(longo.join('\n'));
  confere(x.r.ok && x.r.bancos.length >= 3 && x.t[0].startsWith('120'), 'programa em ' + (x.r.bancos || []).length + ' bancos: os saltos de um banco a outro funcionam  [' + x.t[0] + ']');
  // recompilar com o mesmo nome reaproveita a entrada e os bancos
  const r1 = PCC.build(src, 'print("A"); waitkey();', { base: asm, nome: 'Mesmo' });
  const r2 = PCC.build(src, 'print("B"); waitkey();', { base: asm, rom: r1.rom, nome: 'Mesmo', antigos: r1.bancos.slice(1) });
  confere(r2.ok && r2.slot === r1.slot && r2.bancos[0] === r1.bancos[0], 'recompilar com o mesmo nome substitui o programa');
  // erros com a linha
  const erro = (c) => { const r = PCC.compile(c, [0x20, 0x21]); return r.ok ? 'ok' : r.errors[0].line + ': ' + r.errors[0].msg; };
  confere(/^2: A variável y/.test(erro('var x;\nprint(y);')), 'erro de variável não criada mostra a linha');
  confere(/Recursão/.test(erro('function f() { return g(); }\nfunction g() { return f(); }\nf();')), 'recursão é recusada');
  // a IDE do PC abre o programa compilado
  const r3 = PCC.build(src, 'print("Oi"); waitkey();', { base: asm, nome: 'Oi' });
  m = new PC.Machine(); m.freq = 10000; m.load(r3.rom, asm.symbols); m.reset();
  ocioso(m);
  tecla(m, '7');
  for (let i = 0; i < 5; i++) tecla(m, PC.K.DOWN);
  tecla(m, PC.K.ENTER);
  t = tela(m.lcd1);
  confere(t[0].startsWith('03>CMD1  0C'), 'a IDE do PC abre o programa compilado  [' + t[0] + ']');
}

// ---------- Exemplo: Corrida ----------
console.log('Corrida (exemplo do compilador)');
{
  const PCC = require('./compilador.js');
  const EX = require('./exemplos.js');
  const corrida = EX.find((x) => x.nome === 'Corrida').codigo;
  const r = PCC.build(src, corrida, { base: asm, nome: 'Corrida' });
  confere(r.ok, 'compila: ' + (r.ok ? r.bytes + ' bytes em ' + r.bancos.length + ' bancos, ' + r.celulas + ' células' : r.errors.map((e) => e.line + ': ' + e.msg).join('; ')));
  if (r.ok) {
    const M = r.mapa, op = PC.BY_NAME.CMD1.op;
    let quadro = null;   // endereço do cursor(0, 0): começo do desenho de cada quadro
    r.bancos.forEach((b) => { for (let a = b * 256; a < b * 256 + 255; a++) if (r.rom[a] === op && r.rom[a + 1] === 0x80) quadro = a; });
    const nova = (freq, turbo) => {
      const mm = new PC.Machine(); mm.freq = freq; mm.turbo = !!turbo; mm.load(r.rom, asm.symbols); mm.reset();
      ocioso(mm); tecla(mm, String(r.item)); return mm;
    };
    const ate = (mm, n, cada) => {   // roda n quadros; devolve os instantes
      const ts = [];
      for (let k = 0; k < 3e6 && ts.length < n; k++) { mm.clock(); if (mm.step === 0 && mm.instrPC === quadro) { ts.push(mm.time); if (cada) cada(ts.length); } }
      return ts;
    };
    const ram = (mm, c) => mm.ramAt(c);
    let mm = nova(10000);
    confere(tela(mm.lcd1)[0].includes('CORRIDA'), 'abertura  [' + tela(mm.lcd1)[0] + ']');
    mm.pressKey(32);
    const ts = ate(mm, 4);
    const ms = (ts[3] - ts[1]) / 2 * 1000;
    confere(ms < 250, 'um quadro leva ' + ms.toFixed(0) + ' ms a 10 kHz (com a espera do começo)');
    confere(tela(mm.lcd1).join('').includes('#'), 'a estrada aparece em pixels (figuras da CGRAM)  [' + tela(mm.lcd1)[0] + ']');
    confere(mm.warnings.length === 0, 'sem avisos de hardware: ' + avisos(mm).join('; '));
    // controles: um toque move uma linha; segurando, move de novo a partir do terceiro quadro
    const y0 = ram(mm, M.y);
    mm.pressKey(PC.K.DOWN);
    ate(mm, 4);
    const y1 = ram(mm, M.y);
    mm.pressKey(PC.K.UP, true);
    ate(mm, 3);
    mm.releaseKey(PC.K.UP);
    ate(mm, 3);
    const y2 = ram(mm, M.y);
    confere(y1 === y0 + 1 && y2 === y1 - 2, 'toque em ↓ desce 1; ↑ segurado por 3 quadros sobe 2  [' + y0 + ' → ' + y1 + ' → ' + y2 + ']');
    mm = nova(10000);
    mm.pressKey(32);
    ate(mm, 2);
    tecla(mm, PC.K.ESC);
    confere(tela(mm.lcd1)[0].includes('PC 74XX MINI'), 'Esc volta ao menu  [' + tela(mm.lcd1).join('|') + ']');
    // a estrada sempre tem saída: piloto perfeito, uma linha por quadro, direto na RAM
    mm = nova(20000, true);
    mm.pressKey(32);
    let semSaida = false;
    const cel = (c) => (c & 0x80 ? ['ddram', c & 127] : ['cgram', c & 63]);
    ate(mm, 400, () => {
      const y = ram(mm, M.y), cs = Array.from({ length: 16 }, (_, i) => ram(mm, M.col + 3 + i));
      const livre = (c, l) => l >= 0 && l < 8 && !(c & (1 << l));
      const memo = {};
      const vivo = (l, n) => (memo[l * 32 + n] !== undefined ? memo[l * 32 + n] : (memo[l * 32 + n] = n >= 16 || (livre(cs[n], l) && [l, l - 1, l + 1].some((x) => vivo(x, n + 1)))));
      const nx = [y, y - 1, y + 1].find((l) => vivo(l, 0));
      if (nx === undefined) { semSaida = true; return; }
      const [k, i] = cel(M.y); mm.lcd2[k][i] = nx;
    });
    confere(!semSaida && !tela(mm.lcd1)[0].includes('BATIDA'), '400 quadros sem batida com um piloto perfeito: a estrada sempre tem saída  [' + (ram(mm, M.hi) * 100 + ram(mm, M.lo)) + ' pontos]');
    // sem ninguém no volante, bate e mostra os pontos
    mm = nova(20000, true);
    mm.pressKey(32);
    for (let k = 0; k < 4e6 && !tela(mm.lcd1)[0].includes('BATIDA'); k++) mm.clock();
    ocioso(mm);
    const tb = tela(mm.lcd1);
    confere(tb[0].includes('BATIDA') && /Pontos: \d+/.test(tb[1]), 'sem desviar, bate  [' + tb[0].trim() + ' / ' + tb[1].trim() + ']');
    tecla(mm, ' ');
    confere(tela(mm.lcd1)[0].includes('CORRIDA'), 'depois da batida, uma tecla volta à abertura');
  }
}

console.log('Estrada (exemplo do compilador)');
{
  const PCC = require('./compilador.js');
  const EX = require('./exemplos.js');
  const estrada = EX.find((x) => x.nome === 'Estrada').codigo;
  const r = PCC.build(src, estrada, { base: asm, nome: 'Estrada' });
  confere(r.ok, 'compila: ' + (r.ok ? r.bytes + ' bytes em ' + r.bancos.length + ' bancos, ' + r.celulas + ' células' : r.errors.map((e) => e.line + ': ' + e.msg).join('; ')));
  if (r.ok) {
    const M = r.mapa, op = PC.BY_NAME.CMD1.op;
    let quadro = null;   // endereço do lcd(64): as figuras animadas, uma vez por quadro
    r.bancos.forEach((b) => { for (let a = b * 256; a < b * 256 + 255; a++) if (r.rom[a] === op && r.rom[a + 1] === 0x40) quadro = a; });
    const nova = (freq, turbo) => {
      const mm = new PC.Machine(); mm.freq = freq; mm.turbo = !!turbo; mm.load(r.rom, asm.symbols); mm.reset();
      ocioso(mm); tecla(mm, String(r.item)); return mm;
    };
    const ate = (mm, n, cada) => {
      const ts = [];
      for (let k = 0; k < 3e6 && ts.length < n; k++) { mm.clock(); if (mm.step === 0 && mm.instrPC === quadro) { ts.push(mm.time); if (cada) cada(ts.length); } }
      return ts;
    };
    const ram = (mm, c) => mm.ramAt(c);
    const letra = (mm, l, c) => mm.lcd1.ddram[mm.lcd1.cellAddr(l, c)];
    let mm = nova(10000);
    confere(tela(mm.lcd1)[0].includes('ESTRADA'), 'abertura  [' + tela(mm.lcd1)[0] + ']');
    mm.pressKey(32);
    const ts = ate(mm, 4);
    const ms = (ts[3] - ts[1]) / 2 * 1000;
    confere(ms < 250, 'um quadro leva ' + ms.toFixed(0) + ' ms a 10 kHz (com a espera do começo)');
    const px = ram(mm, M.px);
    confere(letra(mm, 0, 9) === 0 && letra(mm, 0, 11) === 1 && letra(mm, 3, 3) === 0 && letra(mm, 3, 17) === 1 && letra(mm, 3, px) === 6 && letra(mm, 3, px + 1) === 7,
      'perspectiva: a estrada vai de 3 letras no horizonte a 15 embaixo, com o carro de trás (figuras 6 e 7)  [' + tela(mm.lcd1).join('|') + ']');
    const fig = Array.from(mm.lcd1.cgram.slice(0, 8)).join(',');
    ate(mm, 1);
    confere(Array.from(mm.lcd1.cgram.slice(0, 8)).join(',') !== fig, 'as bordas mudam a cada quadro (listras andando)');
    confere(mm.warnings.length === 0, 'sem avisos de hardware: ' + avisos(mm).join('; '));
    // controles: segurando ←, o carro vai para a esquerda; segurando →, para a direita (reta do começo)
    const poeRam = (mm, c, v) => { if (c & 0x80) mm.lcd2.ddram[c & 127] = v; else mm.lcd2.cgram[c & 63] = v; };
    poeRam(mm, M.cnt, 200);   // fica na reta e sem outros carros durante o teste
    const vazia = () => { poeRam(mm, M.el, 3); poeRam(mm, M.el + 1, 3); };
    vazia();
    const p0 = ram(mm, M.px);
    mm.pressKey(PC.K.LEFT, true); ate(mm, 3, vazia); mm.releaseKey(PC.K.LEFT); ate(mm, 3, vazia);
    const p1 = ram(mm, M.px);
    mm.pressKey(PC.K.RIGHT, true); ate(mm, 4, vazia); mm.releaseKey(PC.K.RIGHT); ate(mm, 3, vazia);
    const p2 = ram(mm, M.px);
    confere(p1 <= p0 - 2 && p2 >= p1 + 1, '← segurado leva o carro para a esquerda, → para a direita  [' + p0 + ' → ' + p1 + ' → ' + p2 + ']');
    mm = nova(10000);
    mm.pressKey(32);
    ate(mm, 2);
    tecla(mm, PC.K.ESC);
    confere(tela(mm.lcd1)[0].includes('PC 74XX MINI'), 'Esc volta ao menu  [' + tela(mm.lcd1).join('|') + ']');
    // sempre dá para desviar: piloto perfeito (uma coluna por quadro, direto na RAM)
    mm = nova(20000);
    mm.pressKey(32);
    const empurra = (cc, fr) => ((cc === 0 || cc === 4 ? fr & 1 : fr & 3) ? 0 : cc > 2 ? -1 : cc < 2 ? 1 : 0);
    const cel = (c) => (c & 0x80 ? ['ddram', c & 127] : ['cgram', c & 63]);
    const KEY = PC.BY_NAME.KEY.op;
    let pend = null, semSaida = false, curvas = new Set();
    const anda = (cars) => cars.map((o) => ({ z: o.z + 1 >= 8 ? -99 : o.z + 1, c: o.c }));
    const bate = (cars, q) => q < 4 || q > 15 || cars.some((o) => o.c !== null && o.z >= 6 && Math.abs(o.c - q) <= 1);
    const vivo = (p, f, d, cars, cc) => d === 6 || [0, -1, 1].some((k) => { const q = p + k + empurra(cc, f), nz = anda(cars); return !bate(nz, q) && vivo(q, f + 1, d + 1, nz, cc); });
    for (let k = 0, n = 0; k < 4e7 && n < 400 && !semSaida; k++) {
      mm.clock();
      if (pend !== null && mm.step === 0 && mm.IR === KEY) { const [a, i] = cel(M.px); mm.lcd2[a][i] = pend; pend = null; }
      if (!(mm.step === 0 && mm.instrPC === quadro)) continue;
      n++;
      const p = ram(mm, M.px), cc = ram(mm, M.cc), fr = ram(mm, M.fr);
      curvas.add(cc);
      const cars = [0, 1].map((i) => ({ z: ram(mm, M.ez + i), c: ram(mm, M.el + i) === 3 ? null : 6 + 3 * ram(mm, M.el + i) }));
      const ok = [0, -1, 1].filter((k) => { const q = p + k + empurra(cc, fr + 1), nz = anda(cars); return !bate(nz, q) && vivo(q, fr + 2, 1, nz, cc); });
      if (!ok.length) { semSaida = true; break; }
      // entre as saídas, fica longe dos carros e da grama (a curva pode mudar e empurrar)
      const nota = (k) => { const q = p + k; return Math.min(3, ...cars.filter((o) => o.c !== null && o.z >= 1).map((o) => Math.abs(o.c - q))) + (q >= 5 && q <= 14 ? 4 : 0) - Math.abs(q - 9.5) / 10; };
      ok.sort((a, b) => nota(b) - nota(a));
      pend = p + ok[0];
    }
    const pts = ram(mm, M.s2) * 100 + ram(mm, M.s1) * 10 + ram(mm, M.s0);
    confere(!semSaida && !tela(mm.lcd1)[0].includes('BATIDA') && pts > 20, '400 quadros sem batida com um piloto perfeito: sempre dá para desviar  [' + pts + ' pontos]');
    confere(curvas.size >= 3, 'a estrada faz curvas para os dois lados  [curvas: ' + [...curvas].sort().join(', ') + ']');
    // sem ninguém no volante, bate e mostra os pontos
    mm = nova(20000, true);
    mm.pressKey(32);
    for (let k = 0; k < 6e6 && !tela(mm.lcd1)[0].includes('BATIDA'); k++) mm.clock();
    ocioso(mm);
    const tb = tela(mm.lcd1);
    confere(tb[0].includes('BATIDA') && /Pontos: \d{3}/.test(tb[1]), 'sem desviar, bate  [' + tb[0].trim() + ' / ' + tb[1].trim() + ']');
    tecla(mm, ' ');
    confere(tela(mm.lcd1)[0].includes('ESTRADA'), 'depois da batida, uma tecla volta à abertura');
  }
}

console.log('Tela gráfica ST7920 (pulso E3, opcional)');
{
  // modelo: endereços da GDRAM (metade de baixo = palavras 8-15), leitura falsa, texto XOR gráfico
  const g = new PC.ST7920('G', (msg) => { throw new Error(msg); });
  const T = (() => { let t = 1; return () => (t += 2e-3); })();
  g.gdram.fill(0);
  [0x30, 0x0C, 0x01, 0x34, 0x36].forEach((c) => g.write(0, c, T()));
  g.write(0, 0x80 | 5, T()); g.write(0, 0x80 | 9, T()); g.write(1, 0xA5, T()); g.write(1, 0x0F, T());
  const px = g.pixels(new Uint8Array(8192)), lin = (y, x0) => Array.from(px.slice(y * 128 + x0, y * 128 + x0 + 16)).join('');
  confere(lin(37, 16) === '1010010100001111', 'GDRAM: vertical 5, horizontal 9 é a linha 37, pixels 16-31  [' + lin(37, 16) + ']');
  g.write(0, 0x80 | 5, T()); g.write(0, 0x80 | 9, T());
  const lidos = [g.read(1, T()), g.read(1, T()), g.read(1, T())];
  confere(lidos[1] === 0xA5 && lidos[2] === 0x0F, 'leitura: a primeira é falsa, depois os 2 bytes da palavra  [' + lidos.map((v) => v.toString(16)).join(' ') + ']');
  g.write(0, 0x30, T()); g.write(0, 0x80 | PC.ROW3[2], T()); g.write(1, 0x48, T());
  const px2 = g.pixels(new Uint8Array(8192));
  confere(px2[(32 + 3) * 128 + 1] === 1 && g.g === 1, 'texto na linha 2 (endereço 0x08) sem desligar o gráfico (0x30 mantém G)');
  let pegou = '';
  const g2 = new PC.ST7920('G', (msg) => { pegou = msg; });
  g2.write(0, 0x30, 1); g2.write(0, 0x0C, 1 + 30e-6);
  confere(/ocupada/.test(pegou), 'comando antes de 72 µs gera aviso  [' + pegou + ']');
  confere(PC.BY_NAME.IN3.op === 0x3B && PC.PULSES.indexOf('E3') === 6, 'IN3 = 0x3B; E3 é o código 7 do 74HCT138 (Y7)');

  // o exemplo Gráficos: moldura com gbyte, montanhas com pixel, texto e o carro com as setas
  const PCC = require('./compilador.js');
  const EX = require('./exemplos.js');
  const r = PCC.build(src, EX.find((x) => x.nome === 'Gráficos').codigo, { base: asm, nome: 'Graficos' });
  confere(r.ok, 'Gráficos compila: ' + (r.ok ? r.bytes + ' bytes, ' + r.celulas + ' células' : r.errors.map((e) => e.line + ': ' + e.msg).join('; ')));
  if (r.ok) {
    const mm = new PC.Machine(); mm.freq = 10000; mm.load(r.rom, asm.symbols); mm.reset();
    ocioso(mm); tecla(mm, String(r.item));
    for (let k = 0; k < 400 && mm.lcd3.accesses < 3000; k++) mm.run(5000);
    ocioso(mm);
    const p = mm.lcd3.pixels(new Uint8Array(8192)), pt = (x, y) => p[y * 128 + x];
    const carroEm = (col) => [52, 53, 54, 55, 56, 57].every((y) => [0, 1, 2, 3, 4, 5, 6, 7].some((x) => pt(col * 8 + x, y)));
    confere(pt(5, 0) && pt(100, 63) && pt(0, 30) && pt(127, 30), 'moldura nas quatro bordas');
    let montanha = 0; for (let x = 2; x < 126; x++) for (let y = 34; y <= 50; y++) if (pt(x, y)) { montanha++; break; }
    confere(montanha >= 120, 'montanhas: um ponto em cada coluna  [' + montanha + ' de 124]');
    confere(carroEm(7) && !carroEm(8), 'carro na posição 7');
    tecla(mm, PC.K.RIGHT); ocioso(mm);
    const p2 = mm.lcd3.pixels(new Uint8Array(8192));
    confere([52, 56].every((y) => p2[y * 128 + 8 * 8 + 3] || p2[y * 128 + 8 * 8 + 4]) && !p2[56 * 128 + 7 * 8 + 3], '→ leva o carro 8 pixels para a direita');
    confere(tela(mm.lcd1)[0].includes('Veja a tela grafica'), 'a LCD de texto continua funcionando junto  [' + tela(mm.lcd1)[0] + ']');
    confere(mm.warnings.length === 0, 'sem avisos de hardware: ' + avisos(mm).join('; '));
    tecla(mm, PC.K.ESC);
    confere(tela(mm.lcd1)[0].includes('PC 74XX MINI'), 'Esc volta ao menu');
  }
}

console.log(falhas ? '\n' + falhas + ' FALHA(S)' : '\nTudo certo');
process.exit(falhas ? 1 : 0);
