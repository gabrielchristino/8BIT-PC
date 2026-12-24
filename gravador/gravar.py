#!/usr/bin/env python3
"""Grava um .bin de 32 KB na EEPROM do gravador (Arduino Nano com gravador.ino).

    python gravar.py COM5 ../emulador/bins/programa.bin   grava e confere
    python gravar.py COM5 --ler copia.bin                  só lê a EEPROM

Precisa do pyserial:  pip install pyserial
"""
import sys
import time

try:
    import serial
except ImportError:
    sys.exit("Falta o pyserial: pip install pyserial")

TAMANHO = 32768


def abre(porta):
    s = serial.Serial(porta, 115200, timeout=10)
    time.sleep(2.5)                      # o Nano reinicia ao abrir a porta
    s.reset_input_buffer()
    s.write(b"\n")
    time.sleep(0.2)
    return s


def le(s):
    s.reset_input_buffer()
    s.write(b"R")
    dados = s.read(TAMANHO)
    if len(dados) != TAMANHO:
        sys.exit(f"Li só {len(dados)} bytes")
    return dados


def grava(s, dados):
    s.write(b"D")
    if s.readline().strip() != b"OK":
        sys.exit("O gravador não respondeu (porta certa? gravador.ino carregado?)")
    s.write(b"W")
    t0 = time.time()
    for b in range(TAMANHO // 64):
        s.write(dados[b * 64:(b + 1) * 64])
        r = s.read(1)
        if r != b".":
            sys.exit(f"Erro no bloco {b}: {(r + s.readline()).decode(errors='replace').strip()}")
        if b % 16 == 15:
            print(f"\r  {100 * (b + 1) * 64 // TAMANHO:3d}%  {time.time() - t0:5.0f} s", end="", flush=True)
    print()
    if s.readline().strip() != b"OK":
        sys.exit("O gravador não terminou")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    porta = sys.argv[1]
    if sys.argv[2] == "--ler":
        s = abre(porta)
        open(sys.argv[3], "wb").write(le(s))
        print("lido em", sys.argv[3])
        return
    dados = open(sys.argv[2], "rb").read()
    if len(dados) != TAMANHO:
        sys.exit(f"{sys.argv[2]} tem {len(dados)} bytes; precisa de {TAMANHO}")
    s = abre(porta)
    print("gravando", sys.argv[2])
    grava(s, dados)
    print("conferindo")
    lido = le(s)
    erros = [a for a in range(TAMANHO) if lido[a] != dados[a]]
    if erros:
        sys.exit(f"{len(erros)} bytes diferentes; o primeiro em {erros[0]:04X}")
    print("ok: a EEPROM tem exatamente o arquivo")


if __name__ == "__main__":
    main()
