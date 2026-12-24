// Gera os arquivos para gravar as 6 EEPROMs 28C256 com o gravador (pasta gravador/).
// Uso: node gerar-bins.js [programa.asm]
const fs = require('fs');
const path = require('path');
const PC = require('./core.js');

const fonte = process.argv[2] || path.join(__dirname, 'programas.asm');
const asm = PC.assemble(fs.readFileSync(fonte, 'utf8'));
if (asm.errors.length) {
  asm.errors.forEach((e) => console.error('linha ' + e.line + ': ' + e.msg));
  process.exit(1);
}
const saida = path.join(__dirname, 'bins');
fs.mkdirSync(saida, { recursive: true });
const mc = PC.buildMicrocode();
const alu = PC.buildAlu();
const arquivos = [
  ['programa.bin', asm.rom.slice(0, 32768)],   // EEPROM do sistema (bancos 0-127)
  ['usuario.bin', asm.rom.slice(32768)],       // EEPROM nova: vetores e a espera do sistema (bancos 128-255)
  ['microcodigo0.bin', mc.roms[0]],
  ['microcodigo1.bin', mc.roms[1]],
  ['alu_baixa.bin', alu.lo],
  ['alu_alta.bin', alu.hi],
];
for (const [nome, dados] of arquivos) {
  fs.writeFileSync(path.join(saida, nome), Buffer.from(dados));
  console.log(nome + ': ' + dados.length + ' bytes');
}
console.log('Arquivos em ' + saida);
