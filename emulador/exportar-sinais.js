// Exporta para o verificador do esquema o que cada pino das EEPROMs de
// microcódigo recebe. Uso: node exportar-sinais.js > sinais.json
const PC = require('./core.js');
const endereco = ['STEP0', 'STEP1', 'STEP2', 'FLAG_C', 'FLAG_Z', 'KEY_READY']
  .concat([0, 1, 2, 3, 4, 5, 6, 7].map((i) => 'IR' + i), ['GND']);
process.stdout.write(JSON.stringify({ bits: PC.HW_BITS.map(([n]) => n), endereco }, null, 1) + '\n');
