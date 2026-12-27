// Programas de exemplo do compilador C/JS: aparecem na página, em "Exemplos".
(function (root) {
  const EXEMPLOS = [
    { nome: 'Contar', codigo: `// Conta de 0 a 9 e toca uma nota a cada número.
// "Compilar e carregar" põe o programa num banco livre e no menu.
print("Contando:");
for (var i = 0; i < 10; i++) {
  cursor(1, i * 2);
  print(i);
  tone(12 - i, 30);
  delay(10);
}
cursor(3, 0);
print("Tecla: volta");
waitkey();
` },
    { nome: 'Corrida', codigo: `// Corrida: a estrada passa da direita para a esquerda, com curvas, e o seu
// carro (o pixel na coluna 3) desvia dos outros. Segure as setas para cima
// e para baixo como num joystick; bater na grama ou num carro acaba a
// corrida. Esc volta ao menu.
//
// Pixels grandes: cada letra da tela vira 2 pixels, um em cima e outro
// embaixo (figuras 0-3 da CGRAM). A tela fica com 20 x 8 pixels.
// Cada coluna da estrada é um byte: bit 0 = pixel de cima ... bit 7 = de baixo.

var col[20];          // as 20 colunas da tela, da esquerda para a direita
var p, y, m;          // carro: linha (0-7) e o bit dele
var t, w;             // estrada: primeira linha livre e largura
var dir, cnt, sem;    // curva atual, colunas que faltam nela, espera entre carros
var v, g, i, k, kk, seg, dl, lo, hi;
var bit[9] = {1, 2, 4, 8, 16, 32, 64, 128, 0};   // bit[n]: só o bit n ligado

// figuras: 0 = nada, 1 = pixel de cima, 2 = de baixo, 3 = os dois
lcd(64);
for (i = 0; i < 32; i++) {
  g = 0;
  if ((i & 7) < 3 && (i & 8)) g = 31;
  if ((i & 7) >= 4 && (i & 7) < 7 && (i & 16)) g = 31;
  putc(g);
}

// próxima coluna da estrada
function coluna() {
  if (cnt == 0) { dir = rnd() & 3; cnt = 4 + (rnd() & 7); }   // 0, 1: reta; 2: sobe; 3: desce
  cnt--;
  if (cnt & 1) {                               // curva: uma linha a cada duas colunas
    if (dir == 2 && t > 0) t--;
    if (dir == 3 && t + w < 8) t++;
  }
  v = ~(bit[t + w] - bit[t]);                  // livres só as linhas t até t + w - 1
  if (sem) sem--;
  else if ((rnd() & 3) == 0) {                 // outro carro na estrada
    k = rnd() & 3;
    if (k >= w) k = 1;
    v = v | bit[t + k];
    sem = 3;
  }
  return v;
}


while (1) {
  // abertura; o tempo até a tecla embaralha o rnd()
  cls();
  print("      CORRIDA");
  cursor(1, 0); print("Segure as setas");
  cursor(3, 0); print("Tecla: largar");
  while (key() == 0) rnd();

  t = 2; w = 4; y = 3; dir = 0; cnt = 4; sem = 8; dl = 6; kk = 0; lo = 0; hi = 0;
  for (p = 0; p < 20; p++) col[p] = coluna();

  while (1) {
    // a estrada anda: tudo uma coluna para a esquerda, e uma nova entra à direita
    for (p = 0; p < 19; p++) col[p] = col[p + 1];
    col[19] = coluna();
    // pressed(): a tecla está segurada agora? Move ao apertar e, segurando,
    // de novo a cada quadro a partir do terceiro (como um joystick)
    if (pressed(ESC)) exit();
    k = 0;
    if (pressed(UP)) k = 1; else if (pressed(DOWN)) k = 2;
    if (k != kk) seg = 0; else if (k) seg++;
    if (k != kk || seg >= 2) {
      if (k == 1 && y > 0) y--;
      if (k == 2 && y < 7) y++;
    }
    kk = k;
    m = bit[y];
    v = col[2];
    if (v & m) break;                          // bateu
    col[2] = v | m;                            // o carro entra no desenho
    cursor(0, 0); for (p = 0; p < 20; p++) putc(col[p] & 3);
    cursor(1, 0); for (p = 0; p < 20; p++) putc(col[p] >> 2 & 3);
    cursor(2, 0); for (p = 0; p < 20; p++) putc(col[p] >> 4 & 3);
    cursor(3, 0); for (p = 0; p < 20; p++) putc(col[p] >> 6);
    col[2] = v;
    delay(dl);

    lo++;                                       // pontos
    if (lo == 100) { lo = 0; hi++; if (dl > 0) dl--; if (hi == 3) w = 3; }
  }

  tone(20, 40);
  cls();
  print("      BATIDA!");
  cursor(1, 0); print("Pontos: ");
  if (hi) { print(hi); if (lo < 10) putc('0'); }
  print(lo);
  cursor(3, 0); print("Tecla: de novo");
  delay(50);
  waitkey();
}
` },
    { nome: 'Estrada', codigo: `// Estrada: a corrida vista de trás do carro, em perspectiva. A estrada se
// estreita até o horizonte, faz curvas e os outros carros vêm de longe,
// crescendo até chegar ao seu lado. Segure as setas para a esquerda e para a
// direita; nas curvas o carro é empurrado para fora. Bater num carro ou sair
// da estrada acaba a corrida. Esc volta ao menu.
//
// Figuras da CGRAM: 0, 1 e 2 = bordas inclinadas para um lado, para o outro e
// retas; 3 = faixa do meio. As quatro mudam a cada quadro (as listras grossas
// descem) e dão a sensação de andar.
// 4 = carro longe, 5 = carro perto, 6 e 7 = carro visto de trás (2 letras).

var cc, alvo, cnt;      // curva: 0 (esquerda) a 4 (direita), 2 = reta
var px, np;             // seu carro: coluna da metade esquerda, na linha 3
var ph, fr, dl, k, r, x, y, a;
var cl, cr, cm;         // figuras das bordas e da faixa
var s0, s1, s2;         // pontos, um dígito em cada
var X[4];               // centro da estrada em cada linha
var B[4] = {128, 192, 148, 212};   // comando do LCD para o começo de cada linha
var ez[2], el[2];       // outros carros: distância (0-7) e faixa (0-2; 3 = nenhum)

// centro de cada linha: quanto mais longe, mais a curva desloca a estrada
function centros() { X[0] = 4 + cc * 3; X[1] = 6 + cc * 2; X[2] = 8 + cc; X[3] = 10; }

// bordas e faixa das quatro linhas (a linha r tem meia largura 2r + 1)
function estrada() {
  for (r = 0; r < 4; r++) {
    lcd(X[r] + (128 + (r & 1) * 64 + (r >> 1) * 20 - 2 * r - 1)); putc(cl);
    lcd(X[r] + (128 + (r & 1) * 64 + (r >> 1) * 20 + 2 * r + 1)); putc(cr);
  }
}
function faixa() {
  for (r = 1; r < 4; r++) { lcd(X[r] + (128 + (r & 1) * 64 + (r >> 1) * 20)); putc(cm); }
}

// onde fica um carro: comando do LCD em a, coluna em x; devolve a linha
function onde(z, l) {
  r = z >> 1;
  x = X[r];
  if (l == 0) x = x - r; else if (l == 2) x = x + r;
  if (r == 3) x--;
  a = B[r] + x;
  return r;
}
function apaga(z, l) {
  if (l != 3) { if (onde(z, l) == 3) { lcd(a); putc(32); putc(32); } else { lcd(a); putc(32); } }
  return 0;
}
function poe(z, l) {
  if (l != 3) {
    r = onde(z, l);
    lcd(a);
    if (r == 3) { putc(6); putc(7); } else if (r == 2) putc(5); else putc(4);
  }
  return 0;
}
function bate(z, l) {
  if (l != 3 && z >= 6) { onde(z, l); if (x + 1 >= px && px + 1 >= x) return 1; }
  return 0;
}
function ponto() {
  s0++;
  if (s0 == 10) { s0 = 0; s1++; if (dl > 1) dl--; if (s1 == 10) { s1 = 0; s2++; } }
  return 0;
}

while (1) {
  cls();
  print("      ESTRADA");
  cursor(1, 0); print("Segure as setas");
  cursor(2, 0); print("esquerda e direita");
  cursor(3, 0); print("Tecla: largar");
  while (key() == 0) rnd();

  // figuras fixas: carros
  lcd(96);
  putc(0); putc(0); putc(0); putc(0); putc(0); putc(14); putc(31); putc(17);
  putc(0); putc(0); putc(0); putc(14); putc(17); putc(31); putc(31); putc(27);
  putc(0); putc(3); putc(4); putc(15); putc(31); putc(19); putc(31); putc(28);
  putc(0); putc(24); putc(4); putc(30); putc(31); putc(25); putc(31); putc(7);

  cls();
  cc = 2; alvo = 2; cnt = 10; px = 9; ph = 0; fr = 0; dl = 5;
  s0 = 0; s1 = 0; s2 = 0;
  ez[0] = 0; el[0] = 3; ez[1] = 4; el[1] = 3;
  centros();
  cl = 0; cr = 1; cm = 3;
  estrada();
  lcd(128); putc('0'); putc('0'); putc('0');

  while (1) {
    if (pressed(ESC)) exit();
    apaga(ez[0], el[0]);
    apaga(ez[1], el[1]);

    // curvas: um novo destino de tempos em tempos; a estrada muda aos poucos
    if (cnt) cnt--;
    else { cnt = 8 + (rnd() & 7); k = rnd() & 7; if (k > 4) k = 2; alvo = k; }
    if ((fr & 3) == 0 && cc != alvo) {
      cl = 32; cr = 32; cm = 32; estrada(); faixa(); cm = 3;
      if (cc < alvo) cc++; else cc--;
      centros();
      if (cc >= 2) cl = 0; else cl = 2;
      if (cc <= 2) cr = 1; else cr = 2;
      estrada();
    }

    // seu carro: as setas e a força da curva
    np = px;
    if (pressed(LEFT)) np--;
    if (pressed(RIGHT)) np++;
    k = fr & 3;                                 // empurra a cada 2 quadros na curva forte,
    if (cc == 0 || cc == 4) k = fr & 1;         // a cada 4 na suave
    if (k == 0) { if (cc > 2) np--; if (cc < 2) np++; }
    if (np != px) { lcd(212 + px); putc(32); putc(32); px = np; }

    // os outros carros chegam mais perto; quem passa vale um ponto
    ez[0]++;
    if (ez[0] == 8) { ez[0] = 0; if (el[0] != 3) ponto(); el[0] = rnd() & 3; }
    ez[1]++;
    if (ez[1] == 8) { ez[1] = 0; if (el[1] != 3) ponto(); el[1] = rnd() & 3; }

    faixa();
    poe(ez[0], el[0]);
    poe(ez[1], el[1]);
    lcd(212 + px); putc(6); putc(7);
    lcd(128); putc('0' + s2); putc('0' + s1); putc('0' + s0);

    // bordas e faixa andam: listras grossas descem a cada quadro
    ph = ph + 2;
    lcd(64);
    for (y = 0; y < 8; y++) if ((y - ph) & 4) putc(1 << (y * 5 >> 3)); else putc(3 << (y * 5 >> 3) & 31);
    for (y = 0; y < 8; y++) if ((y - ph) & 4) putc(16 >> (y * 5 >> 3)); else putc(24 >> (y * 5 >> 3));
    for (y = 0; y < 8; y++) if ((y - ph) & 4) putc(4); else putc(14);
    for (y = 0; y < 8; y++) if ((y - ph) & 4) putc(0); else putc(4);

    if (px < 4 || px > 15) break;              // saiu da estrada
    if (bate(ez[0], el[0])) break;             // bateu num carro
    if (bate(ez[1], el[1])) break;
    fr++;
    delay(dl);
  }

  tone(20, 40);
  delay(30);
  cls();
  print("      BATIDA!");
  cursor(1, 0); print("Pontos: ");
  putc('0' + s2); putc('0' + s1); putc('0' + s0);
  cursor(3, 0); print("Tecla: de novo");
  delay(50);
  waitkey();
}
` },
    { nome: 'Gráficos', codigo: `// Gráficos: a tela ST7920 de 128x64, a opcional, ligada junto com a LCD.
// gbyte escreve 8 pixels de uma vez (rápido); pixel acende um ponto lendo e
// gravando 16 pixels (bem mais lento: dá para ver as montanhas surgindo).
// O texto da tela gráfica (16x4) fica por cima do desenho.
var i; var y; var x; var t; var k;
var p = 7;
var forma[8];
function carro(q, liga) {
  var r; var v;
  for (r = 0; r < 8; r++) {
    if (liga) { v = forma[r]; } else { v = 0; }
    gpos(q >> 1, 52 + r);
    if (q & 1) { gbyte(0); gbyte(v); } else { gbyte(v); gbyte(0); }
  }
}
cursor(0, 0); print("Veja a tela grafica");
cursor(1, 0); print("<- -> movem o carro");
cursor(2, 0); print("Esc volta ao menu");
gcls();
gpos(0, 0); for (i = 0; i < 16; i++) { gbyte(255); }
gpos(0, 63); for (i = 0; i < 16; i++) { gbyte(255); }
for (y = 1; y < 63; y++) { gpos(0, y); gbyte(128); gpos(7, y); gbyte(0); gbyte(1); }
gcursor(0, 2); gprint("PC 74XX MINI");
gcursor(1, 4); gprint("128x64");
t = 0;
for (x = 0; x < 128; x++) {
  if (x > 1 && x < 126) { pixel(x, 50 - t); }
  if (x & 16) { t--; } else { t++; }
}
forma[0] = 0x18; forma[1] = 0x3C; forma[2] = 0x3C; forma[3] = 0x7E;
forma[4] = 0xFF; forma[5] = 0xFF; forma[6] = 0x66; forma[7] = 0x66;
carro(p, 1);
while (1) {
  k = waitkey();
  if (k == ESC) { exit(); }
  if (k == LEFT && p > 2) { carro(p, 0); p--; carro(p, 1); beep(); }
  if (k == RIGHT && p < 13) { carro(p, 0); p++; carro(p, 1); beep(); }
}
` },
  ];
  if (typeof module !== 'undefined' && module.exports) module.exports = EXEMPLOS;
  else root.EXEMPLOS = EXEMPLOS;
})(typeof self !== 'undefined' ? self : globalThis);
