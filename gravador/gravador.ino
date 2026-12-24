// Gravador das EEPROMs X28C256 do PC 74xx (Arduino Nano).
//
// Ligações (veja montagem/, protoboard 10):
//   D2 -> SER do 1º 74HC595     D3 -> SRCLK dos dois     D4 -> RCLK dos dois
//   QH' do 1º -> SER do 2º; 1º QA-QH = A0-A7; 2º QA-QG = A8-A14, QH = /OE
//   D5-D12 = IO0-IO7 da EEPROM  A0 = /WE (10 kΩ para o +5 V)   /CE no GND
//
// Conversa com o gravar.py pela serial a 115200:
//   'D'  desliga a proteção de escrita (SDP) da X28C256       -> "OK"
//   'W'  512 blocos de 64 bytes; cada um volta '.' (ou "E" e o endereço)
//   'R'  devolve os 32768 bytes
// Só grava os bytes que mudaram, e espera cada gravação por DATA polling.

const uint16_t TAMANHO = 32768;

static inline void endereco(uint16_t a, bool leitura) {
  // 16 bits; o primeiro a sair vai parar no QH do 2º 595 (/OE: 1 = desligada)
  uint16_t v = (a & 0x7FFF) | (leitura ? 0 : 0x8000);
  for (int8_t i = 15; i >= 0; i--) {
    if (v & (1u << i)) PORTD |= _BV(2); else PORTD &= ~_BV(2);
    PORTD |= _BV(3);
    PORTD &= ~_BV(3);
  }
  PORTD |= _BV(4);
  PORTD &= ~_BV(4);
}

static inline void dadosSaida() { DDRD |= 0xE0; DDRB |= 0x1F; }
static inline void dadosEntrada() {
  DDRD &= ~0xE0; DDRB &= ~0x1F;
  PORTD &= ~0xE0; PORTB &= ~0x1F;      // sem pull-up
}
static inline void poeDado(uint8_t v) {
  PORTD = (PORTD & 0x1F) | ((v & 0x07) << 5);
  PORTB = (PORTB & 0xE0) | (v >> 3);
}
static inline uint8_t leDado() { return ((PIND >> 5) & 0x07) | ((PINB & 0x1F) << 3); }

static inline void pulsoWE() {
  PORTC &= ~_BV(0);
  __asm__ __volatile__("nop\n nop\n nop\n nop\n");   // 250 ns (mínimo 100 ns)
  PORTC |= _BV(0);
}

uint8_t leByte(uint16_t a) {
  dadosEntrada();
  endereco(a, false);
  endereco(a, true);
  delayMicroseconds(1);
  uint8_t v = leDado();
  endereco(a, false);
  return v;
}

bool gravaByte(uint16_t a, uint8_t v) {
  endereco(a, false);                  // /OE desligada antes de pôr o dado
  dadosSaida();
  poeDado(v);
  pulsoWE();
  dadosEntrada();
  unsigned long t0 = millis();
  while (millis() - t0 < 20) {         // durante a gravação o IO7 volta invertido
    if (leByte(a) == v) return true;
  }
  return false;
}

void semProtecao() {
  static const uint16_t A[6] = {0x5555, 0x2AAA, 0x5555, 0x5555, 0x2AAA, 0x5555};
  static const uint8_t V[6] = {0xAA, 0x55, 0x80, 0xAA, 0x55, 0x20};
  dadosSaida();
  for (uint8_t i = 0; i < 6; i++) {    // tudo em menos de 100 µs por byte
    endereco(A[i], false);
    poeDado(V[i]);
    pulsoWE();
  }
  dadosEntrada();
  delay(15);
}

void setup() {
  PORTC |= _BV(0);                     // /WE alto antes de virar saída
  DDRC |= _BV(0);
  DDRD |= _BV(2) | _BV(3) | _BV(4);
  dadosEntrada();
  endereco(0, false);
  Serial.begin(115200);
  Serial.setTimeout(5000);
  Serial.println(F("GRAVADOR PC74XX"));
}

void grava() {
  uint8_t bloco[64];
  for (uint16_t base = 0; base < TAMANHO; base += 64) {
    if (Serial.readBytes(bloco, 64) != 64) {
      Serial.println(F("E tempo"));
      return;
    }
    for (uint8_t i = 0; i < 64; i++) {
      uint16_t a = base + i;
      if (leByte(a) != bloco[i] && !gravaByte(a, bloco[i])) {
        Serial.print(F("E "));
        Serial.println(a, HEX);
        return;
      }
    }
    Serial.write('.');
  }
  Serial.println(F("OK"));
}

void le() {
  for (uint16_t a = 0; a < TAMANHO; a++) Serial.write(leByte(a));
}

void loop() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == 'D') { semProtecao(); Serial.println(F("OK")); }
  else if (c == 'W') grava();
  else if (c == 'R') le();
}
