// Interface do emulador: desenha os LCDs, painéis e teclado, e roda a máquina.
{
  const P = self.PC;
  const $ = (id) => document.getElementById(id);
  const hex = P.hex;
  const rapida = new P.Machine();
  let m = rapida;          // a máquina rápida ou a placa simulada fio a fio (modo "Fios e pinos")
  let placa = null;
  let original = '';
  let running = false;
  let shift = false, fn = false;
  let lastFrame = 0, credit = 0, blinkOn = true;

  // ---------- LCD em canvas ----------
  const DOT = 4, GAP = 1, CW = 5 * (DOT + GAP) + 3, CH = 8 * (DOT + GAP) + 4, PAD = 10;
  function setupCanvas(cv) {
    const w = PAD * 2 + 20 * CW, h = PAD * 2 + 4 * CH;
    const r = Math.min(2, self.devicePixelRatio || 1);
    cv.width = w * r; cv.height = h * r;
    const ctx = cv.getContext('2d');
    ctx.scale(r, r);
    return { ctx, w, h };
  }
  const css = getComputedStyle(document.documentElement);
  const look = [
    { c: setupCanvas($('lcd1')), n: 1, bg: css.getPropertyValue('--lcd1').trim(), on: css.getPropertyValue('--lcd1-on').trim(), off: 'rgba(255,255,255,0.08)' },
    { c: setupCanvas($('lcd2')), n: 2, bg: css.getPropertyValue('--lcd2').trim(), on: css.getPropertyValue('--lcd2-on').trim(), off: 'rgba(0,0,0,0.07)' },
  ];
  // Tela gráfica: 128x64 pontos, redesenhada só quando muda
  const G = 4, gcv = $('lcd3'), gctx = gcv.getContext('2d');
  gcv.width = 128 * G + 16; gcv.height = 64 * G + 16;
  const gimg = gctx.createImageData(128 * G, 64 * G), gpx = new Uint8Array(8192);
  const cor = (s) => { const n = parseInt(s.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
  const GBG = cor('#1f3fd8'), GON = cor('#f4f7ff'), GOFF = [40, 72, 225];
  let gVisto = null;
  function drawGrafica() {
    const l = m.lcd3;
    if (!l) { gctx.fillStyle = '#0c0d0f'; gctx.fillRect(0, 0, gcv.width, gcv.height); gVisto = null; return; }
    if (gVisto === l && !l.mudou) return;
    gVisto = l; l.mudou = 0;
    l.pixels(gpx);
    const d = gimg.data, W = 128 * G;
    for (let y = 0; y < 64 * G; y++) for (let x = 0; x < W; x++) {
      const gap = (x % G === G - 1) || (y % G === G - 1);
      const c = gap ? GBG : gpx[(y / G | 0) * 128 + (x / G | 0)] ? GON : GOFF, i = (y * W + x) * 4;
      d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; d[i + 3] = 255;
    }
    gctx.fillStyle = '#1f3fd8'; gctx.fillRect(0, 0, gcv.width, gcv.height);
    gctx.putImageData(gimg, 8, 8);
  }
  function drawLcd(v) {
    const { ctx, w, h } = v.c, lcd = v.n === 1 ? m.lcd1 : m.lcd2;
    ctx.fillStyle = v.bg;
    ctx.fillRect(0, 0, w, h);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 20; c++) {
      const addr = lcd.cellAddr(r, c);
      const g = lcd.disp ? lcd.glyph(lcd.ddram[addr]) : null;
      const isCur = lcd.disp && !lcd.cg && addr === lcd.ac;
      const x0 = PAD + c * CW, y0 = PAD + r * CH;
      for (let y = 0; y < 8; y++) for (let x = 0; x < 5; x++) {
        let on = g && (g[y] >> (4 - x)) & 1;
        if (isCur && lcd.cur && y === 7) on = 1;
        if (isCur && lcd.blink && blinkOn) on = !on;
        ctx.fillStyle = on ? v.on : v.off;
        ctx.fillRect(x0 + x * (DOT + GAP), y0 + y * (DOT + GAP), DOT, DOT);
      }
    }
  }

  // ---------- Teclado na tela ----------
  const kb = $('kb');
  function label(v) {
    if (v >= 0x81 && v <= 0x8A) return 'F' + (v - 0x80);
    if (v === P.K.CLEAR) return 'limpa';
    return v >= 0x20 && v < 0x7F ? String.fromCharCode(v) : '';
  }
  // símbolo que o Shift dá, quando não é só a letra maiúscula (como : e ;)
  const doShift = (k) => (typeof k[2] === 'number' && k[2] >= 0x20 && k[2] < 0x7F && String.fromCharCode(k[2]) !== k[0] ? String.fromCharCode(k[2]) : '');
  P.KEYS.forEach((row, r) => {
    const div = document.createElement('div');
    div.className = 'kr';
    let html = '';
    for (let c = 0; c < 10; c++) {
      const k = row[c];
      if (r === 3 && c === 0) { html += '<button class="mod" id="kshift">Shift</button>'; continue; }
      if (r === 3 && c === 1) { html += '<button class="mod" id="kfn">Fn</button>'; continue; }
      if (r === 3 && c === 4) continue;
      if (!k) { html += '<span></span>'; continue; }
      const wide = r === 3 && c === 3 ? ' wide' : '';
      html += '<button class="key' + wide + '" data-r="' + r + '" data-c="' + c + '">' + k[0] + '<small>' + (doShift(k) ? doShift(k) + ' ' : '') + label(k[3]) + '</small></button>';
    }
    div.innerHTML = html;
    kb.appendChild(div);
  });
  function setMods() {
    $('kshift').classList.toggle('on', shift);
    $('kfn').classList.toggle('on', fn);
    document.querySelectorAll('.key').forEach((b) => {
      const k = P.KEYS[b.dataset.r][b.dataset.c];
      b.firstChild.textContent = fn && shift && k[4] !== k[3] ? label(k[4]) : fn ? (label(k[3]) || k[0]) : shift ? (doShift(k) || k[0]) : k[0];
    });
  }
  $('kshift').onclick = () => { shift = !shift; setMods(); };
  $('kfn').onclick = () => { fn = !fn; setMods(); };
  kb.addEventListener('click', (e) => {
    const b = e.target.closest('.key');
    if (!b) return;
    const k = P.KEYS[b.dataset.r][b.dataset.c];
    press(k[1 + (shift ? 1 : 0) + (fn ? 2 : 0)]);
    if (shift || fn) { shift = fn = false; setMods(); }
  });
  // Fila: o emulador aperta uma tecla de cada vez, até o programa a ler
  const queue = { get length() { return m.keyQueue.length; }, set length(v) { m.keyQueue.length = v; } };
  function feed() { }
  function press(v, segura) {
    if (m.keyQueue.length < 32) m.pressKey(typeof v === 'string' ? v.charCodeAt(0) : v, segura);
    if (m.halted) { $('stat').textContent = 'Parado (HLT): aperte Reiniciar'; return; }
    if (!running) start();
  }
  const SPECIAL = { Enter: 0x0D, Backspace: 0x08, Escape: 0x1B, ArrowLeft: 0x1C, ArrowRight: 0x1D, ArrowUp: 0x1E, ArrowDown: 0x1F, Delete: 0x0C };
  // Botões e a frequência não ficam com o foco: senão Espaço e Enter os
  // acionariam e as teclas não chegariam ao PC.
  document.addEventListener('click', (e) => {
    const c = e.target.closest('button, input[type=checkbox]');
    if (c) c.blur();
  });
  document.addEventListener('change', (e) => { if (e.target.tagName === 'SELECT') e.target.blur(); });
  // Aviso quando a página não recebe as teclas (a página está dentro de outra
  // e precisa de um clique antes).
  const foco = $('foco');
  function mostraFoco() {
    const editando = document.activeElement && document.activeElement.tagName === 'TEXTAREA';
    foco.hidden = document.hasFocus() && !editando;
    foco.textContent = editando ? 'O editor de código está com o foco: clique no teclado do PC para digitar nele'
      : 'Clique aqui para o PC receber as teclas do seu teclado';
  }
  window.addEventListener('focus', mostraFoco);
  window.addEventListener('blur', mostraFoco);
  document.addEventListener('focusin', mostraFoco);
  document.addEventListener('focusout', () => setTimeout(mostraFoco, 0));
  foco.addEventListener('click', () => { if (document.activeElement) document.activeElement.blur(); window.focus(); mostraFoco(); });
  setTimeout(mostraFoco, 300);
  document.addEventListener('keydown', (e) => {
    const t = e.target;
    if (t && (t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.tagName === 'INPUT')) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    let v = SPECIAL[e.key];
    const f = /^F(\d+)$/.exec(e.key);
    if (f && +f[1] <= 10) v = 0x80 + +f[1];
    if (v === undefined && e.key.length === 1) {
      const ch = e.key.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
      if (ch.charCodeAt(0) >= 0x20 && ch.charCodeAt(0) < 0x7F) v = ch.charCodeAt(0);
    }
    if (v === undefined) return;
    e.preventDefault();
    if (e.repeat) return;           // segurar não repete: a tecla fica apertada até soltar
    press(v, true);
    segurando[e.code] = v;
  });
  const segurando = {};
  document.addEventListener('keyup', (e) => {
    if (segurando[e.code] === undefined) return;
    m.releaseKey(segurando[e.code]);
    delete segurando[e.code];
  });
  window.addEventListener('blur', () => { Object.keys(segurando).forEach((c) => { m.releaseKey(segurando[c]); delete segurando[c]; }); });

  // ---------- Painéis ----------
  $('bus').innerHTML = Array.from({ length: 8 }, () => '<i class="led"></i>').join('');
  const busLeds = Array.from($('bus').children);
  const REGS = ['A', 'IR', 'PC', 'Banco', 'L', 'B', 'Ponteiro', 'Passo'];
  // CGRAM do LCD de RAM (variáveis do sistema) em hexadecimal; em destaque, o ponteiro
  $('ram').innerHTML = Array.from({ length: 64 }, () => '<i></i>').join('');
  const ramCells = Array.from($('ram').children);
  function drawRam() {
    const l = m.lcd2;
    for (let i = 0; i < 64; i++) {
      const c = ramCells[i], v = hex(l.cgram[i]);
      if (c.textContent !== v) c.textContent = v;
      const k = l.cg && (l.ac & 63) === i ? 'p' : '';
      if (c.className !== k) c.className = k;
    }
  }
  function ptrText() {
    const l = m.lcd2;
    if (l.cg) return ['cg(' + (l.ac & 63) + ')', 'CGRAM'];
    const a = l.ac & 127;
    for (let r = 0; r < 4; r++) { const c = a - P.ROW_ADDR[r]; if (c >= 0 && c < 20) return ['r(' + (r * 20 + c) + ')', 'linha ' + (r + 1) + ', coluna ' + (c + 1)]; }
    return [hex(a), 'DDRAM'];
  }
  $('regs').innerHTML = REGS.map((r) => '<div class="reg"><b>' + r + '</b><i id="r' + r + '"></i><em id="e' + r + '"></em></div>').join('');
  $('sig').innerHTML = P.SIGNALS.map((s) => '<div title="' + s[1] + '">' + s[0] + '</div>').join('');
  const sigs = Array.from($('sig').children);
  function bin(v) { return v.toString(2).padStart(8, '0'); }
  function mnemonic(op) { const i = P.ISA[op]; return i ? i.m : '?'; }
  function updatePanels() {
    busLeds.forEach((l, i) => l.classList.toggle('on', (m.bus >> (7 - i)) & 1));
    $('busv').textContent = hex(m.bus) + 'h  ' + m.bus;
    const vals = {
      A: [hex(m.A), m.A + ''], IR: [hex(m.IR), mnemonic(m.IR)], PC: [hex(m.PC), 'end. ' + hex((m.bank << 8) | m.PC, 4)],
      Banco: [m.bank + '', m.bank >= 128 ? 'EEPROM nova' : 'EEPROM do sistema'], L: [hex(m.L), 'retorno'], B: [hex(m.B), 'salto / ponteiro'],
      Ponteiro: ptrText(),
      Passo: [m.step + '', (m.C ? 'C' : '·') + (m.Z ? 'Z' : '·') + (m.halted ? ' parado' : m.keyNow ? ' tecla' : '')],
    };
    for (const r of REGS) { $('r' + r).textContent = vals[r][0]; $('e' + r).textContent = vals[r][1]; }
    sigs.forEach((d, i) => d.classList.toggle('on', (m.ctrl >> i) & 1));
    $('drv').textContent = m.drivers ? 'no barramento: ' + m.drivers : '';
    const t = m.time;
    $('stat').textContent = m.cycles.toLocaleString('pt-BR') + ' pulsos · ' + m.instructions.toLocaleString('pt-BR') + ' instruções · ' +
      (t < 1 ? (t * 1000).toFixed(1) + ' ms' : t.toFixed(2) + ' s') + ' simulados' + (running ? ' · ' + speedText : '');
  }
  let warnSig = '';
  function updateWarns() {
    const sig = m.warnings.length + ':' + m.warnings.reduce((a, w) => a + w.count, 0);
    if (sig === warnSig) return;
    warnSig = sig;
    const ul = $('warns');
    ul.textContent = '';
    if (!m.warnings.length) {
      const li = document.createElement('li'); li.className = 'none'; li.textContent = 'Nenhum: o hardware acompanharia.'; ul.appendChild(li); return;
    }
    m.warnings.slice().reverse().forEach((w) => {
      const li = document.createElement('li');
      const c = document.createElement('code'); c.textContent = hex(w.pc, 4) + ' ';
      li.appendChild(c);
      li.appendChild(document.createTextNode(w.msg + (w.count > 1 ? ' (×' + w.count + ')' : '')));
      ul.appendChild(li);
    });
  }
  let speedText = '', spC = 0, spT = 0;
  function measure(now) {
    if (now - spT < 1000) return;
    const hz = spT ? (m.cycles - spC) * 1000 / (now - spT) : 0;
    spC = m.cycles; spT = now;
    if (hz) speedText = 'agora ' + (hz >= 1000 ? (hz / 1000).toFixed(1) + ' kHz' : Math.round(hz) + ' Hz') + ' reais';
  }
  function render() {
    look.forEach(drawLcd);
    drawGrafica();
    drawRam();
    updatePanels();
    updateWarns();
    if (m === placa) { drawPinos(); if (vista) vista.desenha(); }
  }

  // ---------- Som do buzzer ----------
  // Cada BIP é um clique (um pulso no Y6 do 74HCT138). Num quadro com vários
  // cliques, o tom é o inverso do intervalo entre dois cliques seguidos, no
  // tempo do emulador; um clique só
  // (ou um BIP passo a passo) vira um estalo curto. Em turbo o tempo não é
  // real, então só os estalos soam.
  let audio = null, osc = null, vol = null, bipsAntes = 0, tempoAntes = 0;
  function ligaSom() {
    if (audio) return;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    audio = new AC();
    osc = audio.createOscillator();
    osc.type = 'square';
    vol = audio.createGain();
    vol.gain.value = 0;
    osc.connect(vol).connect(audio.destination);
    osc.start();
  }
  // o navegador só deixa tocar depois de um clique: liga no primeiro clique em
  // qualquer lugar da página, se a caixa estiver marcada (ela pode já vir
  // marcada quando o navegador restaura a página)
  function acordaSom() {
    if (!$('som').checked) return;
    ligaSom();
    if (audio && audio.state !== 'running') audio.resume();
  }
  document.addEventListener('pointerdown', acordaSom, true);
  document.addEventListener('keydown', acordaSom, true);
  function estalo(agora) {
    osc.frequency.cancelScheduledValues(agora);
    osc.frequency.setValueAtTime(1500, agora);
    vol.gain.cancelScheduledValues(agora);
    vol.gain.setValueAtTime(0.15, agora);
    vol.gain.setTargetAtTime(0, agora + 0.02, 0.012);
  }
  function som() {
    const db = m.bips - bipsAntes, dt = m.time - tempoAntes;
    bipsAntes = m.bips; tempoAntes = m.time;
    if (!audio || !$('som').checked) return;
    const agora = audio.currentTime;
    if (db <= 0) { if (running) vol.gain.setTargetAtTime(0, agora, 0.01); return; }
    if (db <= 2 || !running || m.turbo || dt <= 0 || m.bipP <= 0) { estalo(agora); return; }
    osc.frequency.cancelScheduledValues(agora);
    osc.frequency.setTargetAtTime(Math.min(12000, Math.max(20, 1 / m.bipP)), agora, 0.005);
    vol.gain.cancelScheduledValues(agora);
    vol.gain.setTargetAtTime(0.06, agora, 0.005);
  }
  $('som').onchange = () => { if ($('som').checked) acordaSom(); else if (vol) vol.gain.value = 0; };

  // ---------- Execução ----------
  function frame(now) {
    if (!running) return;
    const dt = Math.min(0.1, (now - (lastFrame || now)) / 1000);
    lastFrame = now;
    blinkOn = (now % 1000) < 500;
    if (m.turbo) {
      const end = performance.now() + 12, lote = m === placa ? 100 : 2000;
      while (performance.now() < end && !m.halted) { feed(); m.run(lote); }
    } else {
      credit += m.freq * dt;
      const n = Math.floor(credit);
      credit -= n;
      // a placa fio a fio pode não acompanhar a frequência: no máximo 30 ms por quadro
      const fim = performance.now() + 30;
      for (let done = 0; done < n && !m.halted; done += 100) {
        feed(); m.run(Math.min(100, n - done));
        if (performance.now() > fim) { credit = 0; break; }
      }
    }
    if (m.halted) stop();
    measure(now);
    som();
    render();
    if (running) requestAnimationFrame(frame);
  }
  function start() { if (running || m.halted) return; running = true; lastFrame = 0; credit = 0; $('run').textContent = 'Pausar'; requestAnimationFrame(frame); }
  function stop() { running = false; $('run').textContent = 'Rodar'; som(); render(); }
  $('run').onclick = () => (running ? stop() : start());
  $('stepc').onclick = () => { stop(); m.clock(); som(); render(); };
  $('stepi').onclick = () => { stop(); m.runInstruction(); som(); render(); };
  $('reset').onclick = () => { queue.length = 0; m.reset(); render(); };
  $('freq').onchange = () => { m.freq = +$('freq').value; };
  $('turbo').onchange = () => { m.turbo = $('turbo').checked; };
  m.freq = +$('freq').value;
  m.turbo = $('turbo').checked;
  setInterval(() => { if (!running) { blinkOn = !blinkOn; look.forEach(drawLcd); } }, 500);

  // ---------- Montador ----------
  function assemble(autoStart) {
    const a = P.assemble($('src').value);
    const errs = $('errs');
    errs.textContent = '';
    a.errors.forEach((e) => { const li = document.createElement('li'); li.textContent = 'Linha ' + e.line + ': ' + e.msg; errs.appendChild(li); });
    $('banks').innerHTML = Object.keys(a.bankEnd).map((b) => {
      const n = a.bankEnd[b];
      return '<div class="bank"><span>Banco ' + (+b) + '</span><div><i class="' + (n > 240 ? 'full' : '') + '" style="width:' + Math.min(100, n / 2.56) + '%"></i></div><span>' + n + ' / 256</span></div>';
    }).join('');
    if (a.errors.length) return false;
    stop();
    rapida.load(a.rom, a.symbols);
    if (m !== rapida) m.load(rapida.rom, a.symbols);
    m.reset();
    render();
    if (autoStart) start();
    return true;
  }
  $('asm').onclick = () => { save(); assemble(true); };
  $('orig').onclick = () => { $('src').value = original; save(); assemble(true); };
  function save() { try { localStorage.setItem('pc74mini-src', $('src').value); } catch (e) { /* sem armazenamento */ } }
  $('src').addEventListener('input', save);
  $('src').addEventListener('keydown', (e) => {
    if (e.key === 'Tab') { e.preventDefault(); const t = e.target, s = t.selectionStart; t.setRangeText('    ', s, t.selectionEnd, 'end'); save(); }
  });

  // ---------- Compilador C/JS ----------
  const EXEMPLO = self.EXEMPLOS[0].codigo;
  const guarda = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* sem armazenamento */ } };
  const le = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  $('csrc').value = le('pc74mini-csrc') || EXEMPLO;
  $('cnome').value = le('pc74mini-cnome') || 'Meu programa';
  $('csrc').addEventListener('input', () => guarda('pc74mini-csrc', $('csrc').value));
  // exemplos: troca o texto do editor (pergunta antes se ele tem algo que não é exemplo)
  self.EXEMPLOS.forEach((x, i) => { const o = document.createElement('option'); o.value = i; o.textContent = x.nome; $('cexemplo').appendChild(o); });
  $('cexemplo').addEventListener('change', (e) => {
    const x = self.EXEMPLOS[e.target.value];
    e.target.value = '';
    if (!x) return;
    const atual = $('csrc').value;
    if (atual.trim() && !self.EXEMPLOS.some((y) => y.codigo === atual) && !confirm('Trocar o programa do editor pelo exemplo "' + x.nome + '"?')) return;
    $('csrc').value = x.codigo;
    $('cnome').value = x.nome;
    guarda('pc74mini-csrc', x.codigo);
    guarda('pc74mini-cnome', x.nome);
  });
  $('cnome').addEventListener('input', () => guarda('pc74mini-cnome', $('cnome').value));
  $('csrc').addEventListener('keydown', (e) => {
    if (e.key === 'Tab') { e.preventDefault(); const t = e.target, s = t.selectionStart; t.setRangeText('  ', s, t.selectionEnd, 'end'); guarda('pc74mini-csrc', t.value); }
  });
  $('ccomp').onclick = () => {
    const errs = $('cerrs');
    errs.textContent = '';
    let extras = {};
    try { extras = JSON.parse(le('pc74mini-cbancos') || '{}'); } catch (e) { extras = {}; }
    const nome = ($('cnome').value || 'Meu programa').trim();
    const r = self.PCC.build($('src').value, $('csrc').value, { rom: m.rom, nome, antigos: extras[nome] });
    if (!r.ok) {
      r.errors.forEach((e) => { const li = document.createElement('li'); li.textContent = (e.line ? 'Linha ' + e.line + ': ' : '') + e.msg; errs.appendChild(li); });
      $('cstat').textContent = '';
      return;
    }
    extras[nome] = r.bancos.slice(1);
    guarda('pc74mini-cbancos', JSON.stringify(extras));
    $('casm').textContent = r.asm;
    $('cstat').textContent = '"' + r.nome + '": ' + r.bytes + ' bytes em ' + r.bancos.length + (r.bancos.length > 1 ? ' bancos (' : ' banco (') +
      r.bancos.map((b) => hex(b)).join(', ') + ')' + (r.economia > 0 ? ' (o otimizador tirou ' + r.economia + ' bytes)' : '') + ', ' + r.celulas + ' de 72 células de RAM. É o item ' + r.item + ' do menu' + (r.item <= 9 ? ': o PC reinicia e o abre.' : ' (chegue a ele com as setas).');
    stop();
    m.rom.set(r.rom);
    queue.length = 0;
    m.reset();
    render();
    start();
    if (r.item <= 9) press(String(r.item).charCodeAt(0));
  };
  $('cver').onclick = () => {
    const pre = $('casm');
    if (!pre.textContent) { pre.textContent = 'Compile primeiro.'; }
    pre.hidden = !pre.hidden;
    $('cver').textContent = pre.hidden ? 'Ver assembly gerado' : 'Esconder assembly';
  };
  $('cbins').onclick = () => {
    // as EEPROMs como estão agora (com o que a IDE e o compilador gravaram)
    [['programa.bin', m.rom.slice(0, 32768)], ['usuario.bin', m.rom.slice(32768)]].forEach(([nome, dados], i) => {
      setTimeout(() => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([dados], { type: 'application/octet-stream' }));
        a.download = nome;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
      }, i * 400);
    });
  };

  // ---------- Tabela de instruções ----------
  $('isa').innerHTML = P.ISA.filter(Boolean).map((i) => {
    const st = typeof i.steps === 'function'
      ? (1 + i.steps({ C: 0, Z: 0 }).length) + '–' + (1 + i.steps({ C: 1, Z: 1 }).length)
      : 1 + i.steps.length;
    const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
    return '<tr><td>' + hex(i.op) + '</td><td>' + esc(i.m + (i.args.length ? ' ' + i.args.join(',') : '')) + '</td><td>' + esc(i.desc) + '</td><td>' + st + '</td></tr>';
  }).join('');

  // ---------- Fios e pinos: a placa simulada pelo netlist do esquema ----------
  // Carrega o simulador e o netlist só quando o modo é escolhido. Na pasta do
  // repositório eles ficam em ../simulacao e ../hardware; publicados, ao lado.
  function carregaScript(urls) {
    return new Promise((ok, falha) => {
      const tenta = (i) => {
        if (i >= urls.length) { falha(new Error('não achei ' + urls[0])); return; }
        const s = document.createElement('script');
        s.src = urls[i];
        s.onload = () => ok();
        s.onerror = () => { s.remove(); tenta(i + 1); };
        document.head.appendChild(s);
      };
      tenta(0);
    });
  }
  function carregaJson(urls) {
    return urls.reduce((p, u) => p.catch(() => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); })), Promise.reject(new Error('')));
  }
  let netlist = null, vista = null;
  async function preparaPlaca() {
    if (placa) return placa;
    if (!self.NETSIM) await carregaScript(['netsim.js', '../simulacao/netsim.js']);
    if (!self.DEFINITIVA) await carregaScript(['definitiva.js', '../montagem/definitiva.js']);
    if (!netlist) netlist = await carregaJson(['projeto.json', '../hardware/projeto.json']);
    placa = new self.Placa(netlist, self.NETSIM, rapida.rom);
    placa.livre = rapida.livre; placa.catalogo = rapida.catalogo;
    const sel = $('chip');
    sel.innerHTML = placa.chips().map((c) => '<option value="' + c.ref + '">' + c.ref + ' · ' + c.tipo + ' · ' + c.funcao + '</option>').join('');
    sel.value = 'U12';
    $('placaviva').hidden = false;      // o canvas precisa estar à mostra para medir a largura
    vista = new self.VistaPlaca($('vplaca'), $('vinfo'), self.DEFINITIVA, placa, (ref) => {
      $('chip').value = ref; pinosSig = ''; drawPinos();
    });
    vista.sel = 'U12';
    vista.telas = $('vtelas').checked;
    return placa;
  }
  async function modo(fios) {
    const rodando = running;
    stop();
    if (fios) {
      $('modo').disabled = true;
      $('stat').textContent = 'Carregando o netlist do esquema…';
      try { await preparaPlaca(); } catch (e) {
        $('stat').textContent = 'Não consegui carregar o simulador do esquema (' + e.message + ')';
        $('modo').value = 'rapido'; $('modo').disabled = false; return;
      }
      $('modo').disabled = false;
      m = placa;
    } else m = rapida;
    m.freq = +$('freq').value;
    m.turbo = $('turbo').checked;
    queue.length = 0;
    m.reset();
    $('fios').hidden = !fios;
    $('placaviva').hidden = !fios;
    if (placa) placa.amostrar = fios;
    guarda('pc74mini-modo', fios ? 'fios' : 'rapido');
    pinosSig = '';
    spT = 0; speedText = '';
    render();
    if (rodando || fios) start();
  }
  $('modo').addEventListener('change', (e) => modo(e.target.value === 'fios'));
  $('chip').addEventListener('change', () => { pinosSig = ''; if (vista) vista.sel = $('chip').value; drawPinos(); if (vista) vista.desenha(); });
  $('vtelas').addEventListener('change', () => { if (vista) { vista.telas = $('vtelas').checked; vista.desenha(); } });
  // aproximar: o canvas fica 2 ou 3 vezes mais largo, dentro de uma área com rolagem
  $('vtam').addEventListener('change', () => {
    const k = +$('vtam').value, rola = $('vrola');
    const cx = (rola.scrollLeft + rola.clientWidth / 2) / rola.scrollWidth, cy = (rola.scrollTop + rola.clientHeight / 2) / rola.scrollHeight;
    $('vplaca').style.width = k * 100 + '%';
    requestAnimationFrame(() => { rola.scrollLeft = cx * rola.scrollWidth - rola.clientWidth / 2; rola.scrollTop = cy * rola.scrollHeight - rola.clientHeight / 2; });
  });
  $('meio').onclick = () => { if (m !== placa) return; stop(); placa.halfClock(); som(); render(); };

  // O CI escolhido como um DIP visto de cima: pino 1 no alto à esquerda, os
  // outros descendo e subindo pelo lado direito. Cada pino com o nível da rede
  // (aceso = 1), se o CI o está dirigindo e a rede ligada nele.
  let pinosSig = '';
  function drawPinos() {
    const ref = $('chip').value;
    if (!ref || !placa) return;
    const ps = placa.pinos(ref);
    const sig = ref + ps.map((p) => p.nivel + '' + p.dir + (p.conflito ? 'x' : '')).join('');
    $('fase').textContent = 'fase ' + placa.fase + ' · passo ' + placa.step;
    if (sig === pinosSig) return;
    pinosSig = sig;
    const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
    const nome = (n) => esc(n).replace(/^~/, '/');
    const pino = (p, lado) => {
      const nv = p.conflito ? 'x' : p.nivel === null ? 'n' : p.dir === 0 ? 'z' : p.nivel ? 'h' : 'l';
      const titulo = nome(p.nome) + ' (pino ' + p.num + '): ' + (p.rede ? 'rede ' + esc(p.rede) + ', nível ' + p.nivel : 'sem ligação') +
        (p.dir === 1 ? ', o CI dirige' : p.dir === 0 ? ', saída desligada (alta impedância)' : '') + (p.conflito ? ', CONFLITO' : '');
      const partes = ['<span class="rede">' + (p.rede ? esc(p.rede) : '—') + '</span>', '<i class="nv ' + nv + '"></i>',
        '<span class="num">' + p.num + '</span>', '<span class="nome' + (p.dir === 1 ? ' sai' : '') + '">' + nome(p.nome) + '</span>'];
      return '<div class="pino" title="' + titulo + '">' + (lado ? partes.reverse() : partes).join('') + '</div>';
    };
    const c = placa.chips().find((x) => x.ref === ref);
    const corpo = '<div class="corpo"><b>' + ref + '</b><span>' + esc(c.tipo) + '</span><em>' + esc(c.funcao) + '</em></div>';
    if (/^LCD/.test(ref)) { $('dip').innerHTML = '<div class="pinos">' + ps.map((p) => pino(p, 0)).join('') + '</div>' + corpo; return; }
    const meia = ps.length / 2;
    const esq = ps.slice(0, meia), dir = ps.slice(meia).reverse();
    $('dip').innerHTML = '<div class="pinos">' + esq.map((p) => pino(p, 0)).join('') + '</div>' + corpo +
      '<div class="pinos dir">' + dir.map((p) => pino(p, 1)).join('') + '</div>';
  }

  self.emulador = { get m() { return m; }, rapida, get placa() { return placa; }, press, queue }; // para inspecionar pelo console

  // ---------- Partida ----------
  const hot = self.claude && self.claude.hot;
  function boot(data) {
    fetch('programas.txt').then((r) => (r.ok ? r : fetch('programas.asm'))).then((r) => r.text()).then((txt) => {
      original = txt;
      let src = data && data.src;
      if (!src) { try { src = localStorage.getItem('pc74mini-src'); } catch (e) { src = null; } }
      $('src').value = src || txt;
      if (!assemble(true)) { $('src').value = txt; assemble(true); }
      if (le('pc74mini-modo') === 'fios') { $('modo').value = 'fios'; modo(true); }
    }).catch(() => { $('errs').textContent = 'Não consegui carregar programas.txt'; });
    render();
  }
  if (hot) { hot.snapshot(() => ({ src: $('src').value })); hot.ready(boot); } else boot({});
}
