// A placa ao vivo: a placa definitiva de 20 × 30 cm do guia de montagem
// (montagem/definitiva.js, gerada de hardware/definitiva.py) desenhada com os
// fios e os pinos acesos pelo nível das redes na simulação fio a fio
// (placa.js). O que não muda (placa, furos, trilhos, corpos das peças) é
// desenhado uma vez num canvas à parte; a cada quadro entram só os fios, os
// pinos, as teclas apertadas e o buzzer.
'use strict';
{
  const CORES = { vermelho: '#e5484d', preto: '#111111', amarelo: '#f5d90a', laranja: '#f76b15', verde: '#30a46c', azul: '#3e8ef7' };
  const PECA = { R: '#d8c29a', C: '#d9a441', CP: '#2b4c8c', R_POT: '#3e7fd6', R_NET9: '#1c1c1c', SW: '#444', SW_SPDT: '#444', BORNE2: '#2f8f4e', Q_NPN: '#202020' };
  const M = 2.2;          // margem em furos
  const NIVEIS = 6;       // brilhos diferentes (os fios são desenhados em lotes por cor e brilho)
  const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const mistura = (a, b, t) => 'rgb(' + a.map((x, i) => Math.round(x + (b[i] - x) * t)).join(',') + ')';
  const LED = rgb('#ff3b30'), LED_OFF = rgb('#3a2422');

  class VistaPlaca {
    // D: os dados da placa definitiva; placa: a Placa (placa.js);
    // escolhe(ref): clique num chip ou LCD
    constructor(canvas, info, D, placa, escolhe) {
      this.cv = canvas; this.info = info; this.D = D; this.placa = placa; this.escolhe = escolhe;
      this.telas = false;
      this.sel = null;
      this.nv = null;
      this.bipsAntes = 0; this.bipAte = 0;
      this.pinos = [];
      for (const p of D.pecas) {
        const ref = p.forma === 'barra' && p.liga ? p.liga : p.ref;       // barra do LCD → pinos do LCD
        for (const [num, xy] of Object.entries(p.pinos)) this.pinos.push({ x: xy[0], y: xy[1], peca: p, ref, num: +num, nome: p.nomes ? p.nomes[num] : num });
      }
      this.teclas = D.pecas.filter((p) => p.forma === 'tecla');
      new ResizeObserver(() => this.prepara()).observe(canvas);
      canvas.addEventListener('pointermove', (e) => this.passa(e));
      canvas.addEventListener('pointerleave', () => { this.info.textContent = this.dica; });
      canvas.addEventListener('click', (e) => this.clica(e));
      this.dica = 'Passe o mouse num pino ou numa peça; clique num chip para ver os pinos dele.';
      this.info.textContent = this.dica;
      this.prepara();
    }

    // ---- escala e parte fixa ----
    prepara() {
      const D = this.D, css = this.cv.clientWidth || 900;
      const r = Math.min(2, self.devicePixelRatio || 1);
      this.s = css / (D.larg + 2 * M);                   // pixels (CSS) por furo
      this.r = r;
      this.cv.width = Math.round(css * r);
      this.cv.height = Math.round((D.alt + 2 * M) * this.s * r);
      this.cv.style.height = (D.alt + 2 * M) * this.s + 'px';
      this.fixo = this.desenhaFixo(false);
      this.cima = this.desenhaFixo(true);
      this.rotulos = this.desenhaRotulos();
      this.redesFeitas = null;
      this.desenha();
    }
    X(x) { return (x + M) * this.s; }
    Y(y) { return (y + M) * this.s; }
    novoCanvas() {
      const c = document.createElement('canvas');
      c.width = this.cv.width; c.height = this.cv.height;
      const g = c.getContext('2d');
      g.scale(this.r, this.r);
      return [c, g];
    }
    desenhaFixo(cima) {
      const D = this.D, s = this.s, X = (x) => this.X(x), Y = (y) => this.Y(y);
      const [c, g] = this.novoCanvas();
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      if (cima) {
        // os LCDs presos por cima dos chips, sobre os apoios
        for (const l of D.lcds) {
          const [x, y, w, h] = l.caixa;
          g.fillStyle = 'rgba(31,95,168,0.16)';
          g.strokeStyle = '#7fb2ff';
          g.lineWidth = Math.max(1.5, s * 0.25);
          g.setLineDash([s, s * 0.6]);
          g.beginPath(); g.roundRect(X(x), Y(y), w * s, h * s, s * 0.6); g.fill(); g.stroke();
          g.setLineDash([]);
          g.fillStyle = 'rgba(207,226,255,0.85)';
          g.font = '700 ' + (s * 2) + 'px Inter, sans-serif';
          g.fillText(l.ref + ' (por cima)', X(x + w / 2), Y(y + h / 2));
        }
        return c;
      }
      // placa e furos
      g.fillStyle = '#4a6b3f';
      g.beginPath(); g.roundRect(X(-1.3), Y(-1.3), (D.larg + 1.6) * s, (D.alt + 1.6) * s, s); g.fill();
      g.fillStyle = '#b5833c';
      const rf = Math.max(0.6, s * 0.2);
      for (let y = 0; y < D.alt; y++) for (let x = 0; x < D.larg; x++) { g.beginPath(); g.arc(X(x), Y(y), rf, 0, 7); g.fill(); }
      // trilhos de alimentação de cada fileira
      g.lineCap = 'round';
      D.fileiras.forEach((f, i) => {
        for (const t of f.trilhos) {
          g.strokeStyle = t.rede === 'GND' ? '#111' : '#e5484d';
          g.lineWidth = Math.max(1.5, s * 0.32);
          g.beginPath(); g.moveTo(X(D.trilho_x[0]), Y(t.y)); g.lineTo(X(D.trilho_x[1]), Y(t.y)); g.stroke();
        }
        g.fillStyle = '#f2efe6';
        g.font = '700 ' + (s * 1.4) + 'px Inter, sans-serif';
        g.fillText(String(i + 1), X(D.trilho_x[1] + 1.8), Y(f.y0 + 5));
      });
      // corpos das peças
      for (const p of D.pecas) {
        const [x, y, w, h] = p.caixa;
        if (p.forma === 'dip') {
          const x0 = X(x) - s * 0.5, y0 = Y(y) + s * 0.4, ww = w * s + s, hh = h * s - s * 0.8;
          g.fillStyle = '#26292d'; g.strokeStyle = '#555'; g.lineWidth = 1;
          g.beginPath(); g.rect(x0, y0, ww, hh); g.fill(); g.stroke();
          g.fillStyle = '#4a6b3f';
          g.beginPath(); g.arc(x0, y0 + hh / 2, s * 0.55, -Math.PI / 2, Math.PI / 2); g.fill();
          g.fillStyle = '#fff'; g.font = '700 ' + (s * 1.05) + 'px Inter, sans-serif';
          g.fillText(p.ref, x0 + ww / 2, y0 + hh / 2 - s * 0.45);
          g.fillStyle = '#aab0b6'; g.font = (s * 0.78) + 'px Inter, sans-serif';
          g.fillText(p.tipo, x0 + ww / 2, y0 + hh / 2 + s * 0.6);
        } else if (p.forma === 'barra') {
          g.fillStyle = '#111'; g.strokeStyle = '#666';
          g.beginPath(); g.rect(X(x) - s / 2, Y(y) - s / 2, w * s + s, h * s + s); g.fill(); g.stroke();
        } else if (p.forma === 'tecla') {
          const [cx, cy] = p.centro;
          g.fillStyle = 'rgba(233,228,214,0.16)';
          g.beginPath(); g.roundRect(X(cx - 3.4), Y(cy - 3.4), 6.8 * s, 6.8 * s, s * 0.7); g.fill();
          g.fillStyle = '#2a2d31'; g.strokeStyle = '#777';
          g.beginPath(); g.roundRect(X(cx - 2.35), Y(cy - 2.35), 4.7 * s, 4.7 * s, s * 0.2); g.fill(); g.stroke();
        } else if (p.forma === 'diodo') {
          const a = p.pinos['2'], k = p.pinos['1'];
          g.strokeStyle = 'rgba(201,48,44,0.75)'; g.lineWidth = s * 0.45;
          g.beginPath(); g.moveTo(X(a[0]), Y(a[1])); g.lineTo(X(k[0]), Y(k[1])); g.stroke();
        } else if (p.forma === 'buzzer') {
          const cx = X(p.disco[0]), cy = Y(p.disco[1]), rr = 3.94 * s;
          g.fillStyle = '#c9a43a'; g.beginPath(); g.arc(cx, cy, rr, 0, 7); g.fill();
          g.fillStyle = '#e8e4da'; g.beginPath(); g.arc(cx, cy, rr * 0.7, 0, 7); g.fill();
        } else if (p.forma === 'desac') {
          g.fillStyle = p.tipo === 'CP' ? '#2b4c8c' : '#d9a441';
          g.beginPath(); g.roundRect(X(x) - s * 0.35, Y(y) + s * 0.4, s * 0.7, 2 * s - s * 0.8, s * 0.2); g.fill();
        } else {
          g.fillStyle = PECA[p.tipo] || '#666';
          g.beginPath(); g.roundRect(X(x) - s * 0.4, Y(y) - s * 0.45, w * s + s * 0.8, s * 0.9, s * 0.3); g.fill();
          g.fillStyle = '#fff'; g.font = (s * 0.8) + 'px Inter, sans-serif';
          g.fillText(p.ref, X(x) + w * s / 2, Y(y) - s * 1.05);
        }
      }
      return c;
    }

    // Nomes dos chips por cima dos fios, numa etiqueta escura
    desenhaRotulos() {
      const s = this.s, [c, g] = this.novoCanvas();
      g.textAlign = 'center'; g.textBaseline = 'middle';
      g.font = '700 ' + (s * 1.05) + 'px Inter, sans-serif';
      for (const p of this.D.pecas) {
        if (p.forma !== 'dip') continue;
        const [x, y, w, h] = p.caixa, cx = this.X(x + w / 2), cy = this.Y(y + h / 2);
        const tw = g.measureText(p.ref).width + s * 0.8;
        g.fillStyle = 'rgba(20,22,25,0.85)';
        g.beginPath(); g.roundRect(cx - tw / 2, cy - s * 0.7, tw, s * 1.4, s * 0.3); g.fill();
        g.fillStyle = '#fff';
        g.fillText(p.ref, cx, cy + 0.5);
      }
      return c;
    }

    // ---- a cada quadro ----
    // redes de cada fio e de cada pino (a placa troca de simulador ao reiniciar)
    liga() {
      const sim = this.placa.sim;
      if (this.redesFeitas === sim) return;
      this.redesFeitas = sim;
      const id = (nome) => { const k = sim.netId.get(nome); return k === undefined ? -1 : k; };
      this.fios = this.D.fios.map((f) => ({ f, net: id(f.rede), cor: f.porque === 'barra' ? '#d6d6d6' : CORES[f.cor] || '#999', energia: f.porque === 'alimentação' || f.porque === 'trilhos' }));
      for (const p of this.pinos) { const q = this.placa.peca[p.ref]; p.net = q ? q.net[p.num] : -1; }
      this.chaves = this.teclas.map((t) => this.placa.peca[t.ref]);
      this.nv = new Float32Array(sim.netName.length);
    }
    desenha() {
      if (!this.placa || !this.fixo) return;
      this.liga();
      const g = this.cv.getContext('2d'), s = this.s, X = (x) => this.X(x), Y = (y) => this.Y(y);
      const nv = this.placa.niveis(this.nv);
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.drawImage(this.fixo, 0, 0);
      g.setTransform(this.r, 0, 0, this.r, 0, 0);
      g.lineCap = 'round'; g.lineJoin = 'round';
      // fios em lotes por cor e brilho: apagado (0) fica fraco, aceso (1) brilha com halo
      const lotes = new Map();
      for (const w of this.fios) {
        const b = w.energia ? 1 : w.net >= 0 ? Math.round(nv[w.net] * (NIVEIS - 1)) / (NIVEIS - 1) : 0;
        const k = w.cor + '|' + b + '|' + (w.energia ? 1 : 0);
        if (!lotes.has(k)) lotes.set(k, { cor: w.cor, b, energia: w.energia, lista: [] });
        lotes.get(k).lista.push(w.f.caminho || [w.f.de, w.f.para]);
      }
      const traca = (lista) => {
        g.beginPath();
        for (const cam of lista) { g.moveTo(X(cam[0][0]), Y(cam[0][1])); for (let i = 1; i < cam.length; i++) g.lineTo(X(cam[i][0]), Y(cam[i][1])); }
        g.stroke();
      };
      // o fio na cor dele, fraco; aceso, vermelho de LED com halo (como os pinos)
      for (const l of lotes.values()) {
        g.globalAlpha = l.energia ? 0.35 : 0.3; g.strokeStyle = l.cor; g.lineWidth = s * 0.14; traca(l.lista);
        if (l.energia || l.b === 0) continue;
        // brilho com contraste: quem fica em 1 quase o tempo todo brilha com halo;
        // quem troca aparece tênue, proporcional ao tempo em 1
        if (l.b >= 0.8) { g.globalAlpha = 0.22; g.strokeStyle = '#ff3b30'; g.lineWidth = s * 0.6; traca(l.lista); }
        g.globalAlpha = 0.12 + 0.88 * l.b * l.b; g.strokeStyle = mistura([255, 59, 48], [255, 214, 200], l.b * 0.5); g.lineWidth = s * 0.2; traca(l.lista);
      }
      g.globalAlpha = 1;
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.drawImage(this.rotulos, 0, 0);
      g.setTransform(this.r, 0, 0, this.r, 0, 0);
      // pinos: aceso = 1, apagado = 0, cinza = sem rede
      const rp = Math.max(1.2, s * 0.26);
      for (const p of this.pinos) {
        g.fillStyle = p.net < 0 ? '#8a8f94' : mistura(LED_OFF, LED, nv[p.net]);
        g.beginPath(); g.arc(X(p.x), Y(p.y), rp, 0, 7); g.fill();
      }
      // teclas apertadas (chave fechada na simulação)
      this.teclas.forEach((t, i) => {
        const [cx, cy] = t.centro, ch = this.chaves[i], baixa = ch && ch.fechada;
        g.fillStyle = baixa ? '#f5d90a' : '#3a3f45';
        g.strokeStyle = '#888'; g.lineWidth = 1;
        g.beginPath(); g.arc(X(cx), Y(cy), s * (baixa ? 1.15 : 1.3), 0, 7); g.fill(); g.stroke();
        g.fillStyle = baixa ? '#17191c' : '#fff';
        const v = t.valor === '\b' ? '⌫' : t.valor === '\r' ? '↵' : t.valor;
        g.font = '700 ' + (s * (v.length > 2 ? 0.62 : 1)) + 'px Inter, sans-serif';
        g.textAlign = 'center'; g.textBaseline = 'middle';
        g.fillText(v, X(cx), Y(cy) + 0.5);
      });
      // buzzer: pisca a cada clique
      const bz = this.D.pecas.find((p) => p.forma === 'buzzer');
      if (this.placa.bips !== this.bipsAntes) { this.bipsAntes = this.placa.bips; this.bipAte = performance.now() + 120; }
      if (bz && performance.now() < this.bipAte) {
        g.strokeStyle = '#ffd75e'; g.lineWidth = s * 0.35;
        for (const k of [1.1, 1.35]) { g.beginPath(); g.arc(X(bz.disco[0]), Y(bz.disco[1]), 3.94 * s * k, 0, 7); g.stroke(); }
      }
      // chip escolhido
      if (this.sel) {
        const p = this.D.pecas.find((q) => q.ref === this.sel || (q.forma === 'barra' && q.liga === this.sel));
        if (p) {
          const [x, y, w, h] = p.caixa;
          g.strokeStyle = '#ffb020'; g.lineWidth = 2;
          g.strokeRect(X(x) - s * 0.9, Y(y) - s * 0.9, w * s + s * 1.8, h * s + s * 1.8);
        }
      }
      if (this.telas) { g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(this.cima, 0, 0); }
    }

    // ---- mouse ----
    ponto(e) {
      const b = this.cv.getBoundingClientRect();
      return [(e.clientX - b.left) / this.s - M, (e.clientY - b.top) / this.s - M];
    }
    acha(e) {
      const [x, y] = this.ponto(e);
      let melhor = null, d = 0.55;
      for (const p of this.pinos) { const q = Math.hypot(p.x - x, p.y - y); if (q < d) { d = q; melhor = p; } }
      if (melhor) return { pino: melhor };
      const p = this.D.pecas.find((q) => {
        const [px, py, w, h] = q.caixa;
        return q.forma !== 'diodo' && x >= px - 0.6 && x <= px + w + 0.6 && y >= py - 0.6 && y <= py + h + 0.6;
      });
      return p ? { peca: p } : null;
    }
    passa(e) {
      this.liga();
      const a = this.acha(e), sim = this.placa.sim;
      this.cv.style.cursor = a && ((a.peca && (a.peca.forma === 'dip' || a.peca.forma === 'barra')) || (a.pino && /^(U|LCD)\d/.test(a.pino.ref))) ? 'pointer' : 'default';
      if (!a) { this.info.textContent = this.dica; return; }
      if (a.pino) {
        const p = a.pino, nome = String(p.nome || '').replace(/^~/, '/');
        const rede = p.net >= 0 ? sim.netName[p.net] + ' = ' + sim.val[p.net] : 'sem ligação';
        this.info.textContent = p.ref + ' pino ' + p.num + (nome && nome !== String(p.num) ? ' (' + nome + ')' : '') + ' · ' + rede;
        return;
      }
      const p = a.peca;
      this.info.textContent = p.forma === 'tecla' ? 'Tecla ' + p.valor + ' (' + p.ref + ')' :
        p.forma === 'barra' ? p.ref + ': barra de pinos do ' + p.liga : p.ref + ' · ' + (p.forma === 'dip' ? p.tipo : p.valor);
    }
    clica(e) {
      const a = this.acha(e);
      if (!a) return;
      const ref = a.pino ? a.pino.ref : a.peca.forma === 'barra' ? a.peca.liga : a.peca.ref;
      if (!/^(U|LCD)\d/.test(ref)) return;
      this.sel = ref;
      this.escolhe(ref);
      this.desenha();
    }
  }
  self.VistaPlaca = VistaPlaca;
}
