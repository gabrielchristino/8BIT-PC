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
  ];
  if (typeof module !== 'undefined' && module.exports) module.exports = EXEMPLOS;
  else root.EXEMPLOS = EXEMPLOS;
})(typeof self !== 'undefined' ? self : globalThis);
