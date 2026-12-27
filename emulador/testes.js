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

console.log(falhas ? '\n' + falhas + ' FALHA(S)' : '\nTudo certo');
process.exit(falhas ? 1 : 0);
