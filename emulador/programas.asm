; =====================================================================
;  PC de portas lógicas — programas da EEPROM
;  Cada banco tem 256 bytes. LJMP troca de banco; JMP e CALL ficam no banco.
;  Memória de dados = LCD de RAM: r(n) é a célula n (0..79, na ordem da tela),
;  cg(n) é o byte n da CGRAM (0..63). pos(linha, coluna) posiciona o cursor.
; =====================================================================

; ================= Banco 0: partida e menu =================
.bank 0
partida:
    IN                  ; apaga uma "tecla pronta" que o flip-flop tenha ligado com lixo
    DELAY 255           ; espera os LCDs ligarem (mais de 15 ms)
    CMD1 0x38           ; 8 bits, 2 linhas, fonte 5x8
    CMD2 0x38
    CMD1 0x06           ; cursor avança, a tela não desliza
    CMD2 0x06
    CMD2 0x0C           ; LCD de RAM ligado, sem cursor
    CLS2
menu:
    CMD1 0x0C           ; LCD principal ligado, sem cursor
    CLS1
    CMD1 pos(0,1)
    PRINT "== PC DE PORTAS =="
    CMD1 pos(1,0)
    PRINT "1 Calculadora 6 IDE"
    CMD1 pos(2,0)
    PRINT "2 Notas   3 Desenho"
    CMD1 pos(3,0)
    PRINT "4 Pontos  5 Teste"
m_tecla:
    JNK m_tecla
    IN
    CPI '1'
    JNZ m2
    LJMP calc
m2: CPI '2'
    JNZ m3
    LJMP notas
m3: CPI '3'
    JNZ m4
    LJMP desenho
m4: CPI '4'
    JNZ m5
    LJMP pontos
m5: CPI '5'
    JNZ m6
    LJMP teste
m6: CPI '6'
    JNZ m_tecla
    LJMP ide

; ================= Banco 1: bloco de notas =================
; O texto fica na memória do próprio LCD principal (80 letras).
; F1 salva na RAM (LCD de RAM), F2 carrega de volta, Fn+apagar limpa.
.bank 1
notas:
    CMD1 0x0E           ; tela ligada com cursor
    CLS1
n_tecla:
    JNK n_tecla
    IN
    CPI 0x1B            ; Esc
    JNZ n1
    LJMP menu
n1: CPI 0x08            ; apagar
    JZ n_apaga
    CPI 0x1C            ; seta para a esquerda
    JZ n_esq
    CPI 0x1D            ; seta para a direita
    JZ n_dir
    CPI 0x0D            ; Enter
    JZ n_enter
    CPI 0x0C            ; Fn+apagar
    JZ notas
    CPI 0x81            ; F1
    JZ n_salva
    CPI 0x82            ; F2
    JZ n_carrega
    CPI 0x20
    JNC n_tecla         ; outros códigos de controle: ignora
    CPI 0x80
    JC n_tecla
    OUT                 ; letra comum
    CALL n_ajdir
    JMP n_tecla
n_dir:
    CMD1 0x14
    CALL n_ajdir
    JMP n_tecla
n_esq:
    CMD1 0x10
    CALL n_ajesq
    JMP n_tecla
n_apaga:
    CMD1 0x10
    CALL n_ajesq
    PRT ' '
    CMD1 0x10
    JMP n_tecla
n_enter:                ; vai para o começo da próxima linha
    STAT1
    CPI 0x14
    JNC n_e1            ; estava na linha 1
    CPI 0x28
    JNC n_e3            ; estava na linha 3
    CPI 0x54
    JNC n_e2            ; estava na linha 2
    CMD1 pos(0,0)       ; estava na linha 4
    JMP n_tecla
n_e1: CMD1 pos(1,0)
    JMP n_tecla
n_e2: CMD1 pos(2,0)
    JMP n_tecla
n_e3: CMD1 pos(3,0)
    JMP n_tecla

; No 20x4 a memória segue a ordem linha 1, 3, 2, 4. Estas rotinas corrigem
; o cursor quando ele passa do fim (ou do começo) de uma linha.
n_ajdir:
    STAT1
    CPI 0x14            ; passou do fim da linha 1
    JNZ ad1
    CMD1 pos(1,0)
    RET
ad1: CPI 0x54           ; passou do fim da linha 2
    JNZ ad2
    CMD1 pos(2,0)
    RET
ad2: CPI 0x40           ; passou do fim da linha 3
    JNZ ad3
    CMD1 pos(3,0)
ad3: RET
n_ajesq:
    STAT1
    CPI 0x27            ; voltou do começo da linha 2
    JNZ ae1
    CMD1 pos(0,19)
    RET
ae1: CPI 0x13           ; voltou do começo da linha 3
    JNZ ae2
    CMD1 pos(1,19)
    RET
ae2: CPI 0x53           ; voltou do começo da linha 4
    JNZ ae3
    CMD1 pos(2,19)
ae3: RET

n_salva:                ; copia as 80 letras para a RAM
    STAT1
    STA cg(63)          ; guarda a posição do cursor
    LDI 0x80            ; os dois LCDs usam a mesma ordem de memória
    OUTC
    PTR
s1: IN1
    STN
    STAT2
    CPI 0x00            ; 80 bytes depois, o endereço volta a 0
    JNZ s1
n_volta:
    LDA cg(63)
    ADI 0x80
    OUTC                ; devolve o cursor
    JMP n_tecla

n_carrega:              ; copia a RAM de volta para a tela
    STAT1
    STA cg(63)
    LDI 0x80
    OUTC
    PTR
c1: LDN
    OUT
    STAT2
    CPI 0x00
    JNZ c1
    JMP n_volta

; ================= Banco 2: calculadora (8 bits, 0 a 255) =================
.bank 2
ACC = r(0)              ; resultado acumulado
NUM = r(1)              ; número sendo digitado
OPR = r(2)              ; operação pendente
TMP = r(3)
CNT = r(4)
DIG = r(5)
calc:
    CMD1 0x0C
    CLS1
    CMD1 pos(3,0)
    PRINT "Esc menu  = conta"
c_novo:
    LDI 0
    STA ACC
    STA NUM
    LDI '+'
    STA OPR
    CMD1 pos(0,0)
c_lp: PRT ' '           ; apaga a linha 1
    STAT1
    CPI 0x14
    JNZ c_lp
    CMD1 pos(0,0)
c_tecla:
    JNK c_tecla
    IN
    CPI 0x1B
    JNZ c_k1
    LJMP menu
c_k1: CPI '='
    JZ c_igual
    CPI 0x0D
    JZ c_igual
    CPI 0x0C
    JZ c_novo
    CPI '0'
    JNC c_op            ; abaixo de '0': talvez seja operação
    CPI '9'+1
    JC c_tecla          ; acima de '9': ignora
    OUT                 ; dígito: mostra
    SUI '0'
    STA DIG
    LDA NUM             ; NUM = NUM × 10 + dígito
    ASL
    JC c_erro
    STA TMP             ; NUM × 2
    ASL
    JC c_erro
    ASL
    JC c_erro           ; NUM × 8
    ADD TMP
    JC c_erro
    ADD DIG
    JC c_erro
    STA NUM
    JMP c_tecla
c_op:
    CPI '+'
    JZ c_op2
    CPI '-'
    JZ c_op2
    CPI '*'
    JZ c_op2
    CPI '/'
    JNZ c_tecla
c_op2:
    OUT
    STA DIG             ; guarda a nova operação
    LJMP c6_op          ; aplica a anterior (banco 6)
c_op_volta:
    LDA DIG
    STA OPR
    LDI 0
    STA NUM
    JMP c_tecla
c_igual:
    LJMP c6_igual
c_erro:
    CMD1 pos(1,0)
    PRINT "= ERRO   "
    JMP c_novo

; ================= Banco 3: desenho 20x16 pontos =================
; As 8 figuras da CGRAM, num bloco 4x2 na tela, formam a área de desenho.
.bank 3
DX = r(0)
DY = r(1)
MSK = r(2)
ADR = r(3)
DT = r(4)
desenho:
    LJMP d7_inicio      ; a preparação fica no banco 7
d_espera:               ; pisca o ponto do cursor enquanto espera
    CALL d_troca
    DELAY 255
    CALL d_troca
    JK d_tecla
    DELAY 255
    JNK d_espera
d_tecla:
    IN
    CPI 0x1B
    JNZ d1
    LJMP menu
d1: CPI ' '
    JNZ d2
    CALL d_troca
    JMP d_espera
d2: CPI 0x1C
    JNZ d3
    LDA DX
    CPI 0
    JZ d_espera
    SUI 1
    STA DX
    JMP d_espera
d3: CPI 0x1D
    JNZ d4
    LDA DX
    CPI 19
    JZ d_espera
    ADI 1
    STA DX
    JMP d_espera
d4: CPI 0x1E
    JNZ d5
    LDA DY
    CPI 0
    JZ d_espera
    SUI 1
    STA DY
    JMP d_espera
d5: CPI 0x1F
    JNZ d6
    LDA DY
    CPI 15
    JZ d_espera
    ADI 1
    STA DY
    JMP d_espera
d6: CPI 0x0C            ; Fn+apagar limpa o desenho
    JNZ d_espera
    JMP desenho

d_troca:                ; inverte o ponto (DX, DY)
    LDI 0
    STA ADR             ; ADR = DX / 5
    LDA DX
dt1: CPI 5
    JNC dt2
    SUI 5
    STA DT
    LDA ADR
    ADI 1
    STA ADR
    LDA DT
    JMP dt1
dt2: STA DT             ; resto = DX % 5
    LDI 4
    SUB DT
    STA DT              ; deslocamentos = 4 - resto
    LDI 1
    STA MSK
dt3: LDA DT
    CPI 0
    JZ dt4
    SUI 1
    STA DT
    LDA MSK
    ASL
    STA MSK
    JMP dt3
dt4: LDA DY             ; figura = DX/5 + (DY >= 8 ? 4 : 0)
    CPI 8
    LDA ADR
    JNC dt5
    ADI 4
dt5: ASL
    ASL
    ASL                 ; figura × 8
    STA ADR
    LDA DY
    CPI 8
    JNC dt6
    SUI 8
dt6: ADD ADR            ; + linha dentro da figura
    ADI 0x40            ; comando "endereço da CGRAM"
    STA ADR
    OUTC
    IN1                 ; lê a linha da figura no LCD principal
    XOR MSK             ; inverte o ponto
    TAB
    LDA ADR
    OUTC
    TBA
    OUT                 ; grava de volta
    LDA ADR
    PTR
    TBA
    STN                 ; e a mesma linha na cópia da RAM
    RET

; ================= Banco 4: pontos aleatórios na RAM =================
.bank 4
pontos:
    CMD1 0x0C
    CLS1
    CMD1 pos(0,0)
    PRINT "Pontos aleatorios"
    CMD1 pos(1,0)
    PRINT "na CGRAM da RAM"
    CMD1 pos(3,0)
    PRINT "Esc volta"
    LDI 0x80            ; enche a tela de RAM com as figuras 0..7
    PTR
p0: LDI 0
p1: STN
    ADI 1
    CPI 8
    JNZ p1
    STAT2
    CPI 0
    JNZ p0
    LDI 0x40            ; e sorteia os pontos das figuras sem parar
    PTR
    LDI 1
p2: ASL
    JNC p3
    XRI 0x1D
p3: STN
    JNK p2
    IN
    CPI 0x1B
    JNZ p2
    LJMP menu

; ================= Banco 5: teste da RAM (144 bytes) =================
; Grava uma sequência pseudoaleatória nos 80 bytes da DDRAM e nos 64 da
; CGRAM do LCD de RAM, depois confere. Serve para testar o hardware real.
.bank 5
SEED = 0x2B
teste:
    CMD1 0x0C
    CLS1
    CMD1 pos(0,0)
    PRINT "Teste da RAM"
    CMD1 pos(1,0)
    PRINT "gravando"
    LDI 0x80
    PTR
    LDI SEED
w1: STN
    ASL
    JNC w2
    XRI 0x1D
w2: CPI lfsr(SEED,80)
    JNZ w1
    TAB
    LDI 0x40
    PTR
    TBA
w3: STN
    ASL
    JNC w4
    XRI 0x1D
w4: CPI lfsr(SEED,144)
    JNZ w3
    CMD1 pos(1,0)
    PRINT "conferindo"
    LDI 0x80
    PTR
    LDI SEED
    TAB                 ; B = valor esperado
v1: LDN
    CPB
    JNZ falha
    TBA
    ASL
    JNC v2
    XRI 0x1D
v2: CPI lfsr(SEED,80)
    JZ v3
    TAB
    JMP v1
v3: TAB
    LDI 0x40
    PTR
    TBA
v4: LDN
    CPB
    JNZ falha
    TBA
    ASL
    JNC v5
    XRI 0x1D
v5: CPI lfsr(SEED,144)
    JZ ok
    TAB
    JMP v4
ok: CMD1 pos(1,0)
    PRINT "RAM OK!   "
    JMP fim
falha:
    CMD1 pos(1,0)
    PRINT "RAM COM FALHA"
fim:
    CMD1 pos(3,0)
    PRINT "Esc volta"
f1: JNK f1
    IN
    CPI 0x1B
    JNZ f1
    LJMP menu

; ================= Banco 6: contas da calculadora =================
.bank 6
c6_op:
    CALL c_aplica
    LJMP c_op_volta
c6_igual:
    CALL c_aplica
    CMD1 pos(1,0)
    PRT '='
    PRT ' '
    LDA ACC
    CALL c_imprime
    PRT ' '
    PRT ' '
    PRT ' '
    LJMP c_novo
c6_erro:
    LJMP c_erro

c_aplica:               ; ACC = ACC (OPR) NUM
    LDA OPR
    CPI '+'
    JNZ ap1
    LDA ACC
    ADD NUM
    JC c6_erro
    STA ACC
    RET
ap1: CPI '-'
    JNZ ap2
    LDA ACC
    SUB NUM
    JNC c6_erro          ; ficou negativo
    STA ACC
    RET
ap2: CPI '*'
    JNZ ap3
    LDA NUM
    STA CNT
    LDA ACC
    STA TMP
    LDI 0
    STA ACC
apm: LDA CNT            ; soma TMP, CNT vezes
    CPI 0
    JZ apf
    SUI 1
    STA CNT
    LDA ACC
    ADD TMP
    JC c6_erro
    STA ACC
    JMP apm
apf: RET
ap3: LDA NUM            ; divisão: subtrai até não caber
    CPI 0
    JZ c6_erro
    LDI 0
    STA CNT
apd: LDA ACC
    CMP NUM
    JNC apdf
    SUB NUM
    STA ACC
    LDA CNT
    ADI 1
    STA CNT
    JMP apd
apdf: LDA CNT
    STA ACC
    RET

c_imprime:              ; mostra A (0..255) em decimal, sem zeros à esquerda
    STA TMP
    LDI 0
    STA CNT             ; centenas
ci1: LDA TMP
    CPI 100
    JNC ci2
    SUI 100
    STA TMP
    LDA CNT
    ADI 1
    STA CNT
    JMP ci1
ci2: LDI 0
    STA DIG             ; dezenas
ci3: LDA TMP
    CPI 10
    JNC ci4
    SUI 10
    STA TMP
    LDA DIG
    ADI 1
    STA DIG
    JMP ci3
ci4: LDA CNT
    CPI 0
    JZ ci5
    ADI '0'
    OUT
    LDA DIG
    JMP ci6
ci5: LDA DIG
    CPI 0
    JZ ci7
ci6: ADI '0'
    OUT
ci7: LDA TMP
    ADI '0'
    OUT
    RET

; ================= Banco 7: preparação do desenho =================
.bank 7
d7_inicio:
    CMD1 0x0C
    CLS1
    CMD1 0x40           ; apaga as 8 figuras do LCD principal
d_lp1: PRT 0
    STAT1
    CPI 0
    JNZ d_lp1
    LDI 0x40            ; e a cópia no LCD de RAM
    PTR
d_lp2: STNI 0
    STAT2
    CPI 0
    JNZ d_lp2
    LDI r(16)           ; mostra a cópia na tela de RAM
    PTR
    STNI 0
    STNI 1
    STNI 2
    STNI 3
    LDI r(36)
    PTR
    STNI 4
    STNI 5
    STNI 6
    STNI 7
    CMD1 pos(0,7)
    PRT '|'
    PRT 0
    PRT 1
    PRT 2
    PRT 3
    PRT '|'
    CMD1 pos(1,7)
    PRT '|'
    PRT 4
    PRT 5
    PRT 6
    PRT 7
    PRT '|'
    CMD1 pos(3,0)
    PRINT "Setas  Espaco pinta"
    LDI 10
    STA DX
    LDI 8
    STA DY
    LJMP d_espera

; =====================================================================
;  IDE: cria programas byte a byte e grava nas EEPROMs pelo próprio PC.
;  Bancos 0x10-0x7F: espaço livre da EEPROM do sistema.
;  Bancos 0x81-0xFF: EEPROM nova (0x80 guarda a espera do sistema).
;  Cada programa começa no byte 3 do banco (0-2 são o vetor de partida).
;  F1 roda o programa; Esc volta. Os bytes ficam gravados ao digitar.
; =====================================================================
I_AD    = r(71)         ; endereço sendo desenhado / temporário
I_K     = r(72)         ; contador / temporário
I_LIN   = r(73)         ; linha da tela
I_TB    = r(74)         ; GRV/LER: banco de destino,
I_TA    = r(75)         ; byte de destino
I_TR    = r(76)         ; e banco de volta (três células seguidas)
I_BANCO = r(77)         ; banco do programa
I_END   = r(78)         ; byte sob o cursor
I_JAN   = r(79)         ; primeiro byte da tela
I_NIB   = r(69)         ; primeiro dígito já digitado (0xFF = nenhum)
H_TMP   = r(70)

.bank 8
ide:
    CMD1 0x0C
    CLS1
    CMD1 pos(0,0)
    PRINT "IDE  banco:"
    CMD1 pos(1,0)
    PRINT "10-7F antiga"
    CMD1 pos(2,0)
    PRINT "81-FF nova"
    CMD1 pos(3,0)
    PRINT "Esc menu"
    CMD1 pos(0,12)
    CMD1 0x0F           ; cursor piscando
    CALL i_hex
    ASL
    ASL
    ASL
    ASL
    STA I_BANCO
    CALL i_hex
    ADD I_BANCO
    STA I_BANCO
    CPI 0x10            ; 0x00-0x0F: sistema e IDE
    JNC ide
    CPI 0x80            ; espera do sistema
    JZ ide
    LDI 3
    STA I_END
    STA I_JAN
    LDI 0xFF
    STA I_NIB
    LJMP editor

; espera um dígito hexadecimal, mostra e devolve o valor em A (Esc volta ao menu)
i_hex:
    JNK i_hex
    IN
    CPI 0x1B
    JNZ ih1
    LJMP menu
ih1: CPI '0'
    JNC i_hex
    CPI ':'
    JC ih2
    OUT
    SUI '0'
    RET
ih2: CPI 'a'
    JNC ih3
    SUI 0x20            ; minúscula → maiúscula
ih3: CPI 'A'
    JNC i_hex
    CPI 'G'
    JC i_hex
    OUT
    SUI 55              ; 'A' - 10
    RET

; ---------- desenho: 4 linhas de 5 bytes ----------
.bank 9
editor:
    CMD1 0x0C
    CLS1
e_desenha:
    CMD1 0x0C           ; sem cursor enquanto desenha
    LDA I_BANCO
    STA I_TB
    LDI bank(e_byte)
    STA I_TR
    LDA I_JAN
    STA I_AD
    LDI 0
    STA I_LIN
e_linha:
    LDA I_LIN
    CPI 1
    JC el1
    CMD1 pos(0,0)
    JMP el_ok
el1: CPI 2
    JC el2
    CMD1 pos(1,0)
    JMP el_ok
el2: CPI 3
    JC el3
    CMD1 pos(2,0)
    JMP el_ok
el3: CMD1 pos(3,0)
el_ok:
    LDA I_AD
    CALL hex2
    PRT ':'
    LDI 5
    STA I_K
e_byte:
    LDA I_AD
    STA I_TA
    LDI I_TB
    PTR
    LER
    CALL hex2
    LDA I_AD
    ADI 1
    STA I_AD
    LDA I_K
    SUI 1
    STA I_K
    JZ e_fimlin
    PRT ' '
    JMP e_byte
e_fimlin:
    LDA I_LIN
    ADI 1
    STA I_LIN
    CPI 4
    JNZ e_linha
    CMD1 pos(0,18)      ; banco no canto
    LDA I_BANCO
    CALL hex2
    JMP e_cursor

; posiciona o cursor no byte (ou no segundo dígito)
e_cursor:
    LDA I_END
    SUB I_JAN           ; posição na tela, 0-19
    STA I_AD
    LDI 0
    STA I_LIN
ec_div:
    LDA I_AD
    CPI 5
    JNC ec_col
    SUI 5
    STA I_AD
    LDA I_LIN
    ADI 1
    STA I_LIN
    JMP ec_div
ec_col:                 ; coluna = 3 + 3 * resto (+1 no segundo dígito)
    STA I_K
    ASL
    ADD I_K
    ADI 3
    STA I_K
    LDA I_NIB
    CPI 0xFF
    JZ ec_lin
    LDA I_K
    ADI 1
    STA I_K
ec_lin:
    LDA I_LIN
    CPI 1
    JC ecl1
    LDI 0x80
    JMP ec_pos
ecl1: CPI 2
    JC ecl2
    LDI 0xC0
    JMP ec_pos
ecl2: CPI 3
    JC ecl3
    LDI 0x94
    JMP ec_pos
ecl3: LDI 0xD4
ec_pos:
    ADD I_K
    OUTC
    CMD1 0x0F
    LJMP e_tecla

; escreve A em hexadecimal (2 dígitos) no LCD principal
hex2:
    STA H_TMP
    ROL                 ; 5 rotações de 9 bits trazem o nibble alto para baixo
    ROL
    ROL
    ROL
    ROL
    NDI 0x0F
    NOT
    CPI 10
    JC hx1
    ADI '0'
    JMP hx2
hx1: ADI 55
hx2: OUT
    LDA H_TMP
    NDI 0x0F
    NOT
    CPI 10
    JC hx3
    ADI '0'
    JMP hx4
hx3: ADI 55
hx4: OUT
    RET

; ---------- teclas e gravação ----------
.bank 10
e_tecla:
    JNK e_tecla
    IN
    CPI 0x1B
    JNZ et1
    LJMP ide
et1: CPI 0x81           ; F1: roda
    JNZ et2
    LDA I_BANCO
    TAB
    LDI 3
    JBA
et2: CPI 0x1C           ; ←
    JNZ et3
    LDA I_END
    CPI 4
    JNC e_tecla
    SUI 1
    JMP e_move
et3: CPI 0x1D           ; →
    JNZ et4
    LDA I_END
    CPI 255
    JZ e_tecla
    ADI 1
    JMP e_move
et4: CPI 0x1E           ; ↑
    JNZ et5
    LDA I_END
    CPI 8
    JNC e_tecla
    SUI 5
    JMP e_move
et5: CPI 0x1F           ; ↓
    JNZ et6
    LDA I_END
    CPI 251
    JC e_tecla
    ADI 5
    JMP e_move
et6: CPI 'a'            ; dígito hexadecimal?
    JNC et7
    SUI 0x20
et7: CPI '0'
    JNC e_tecla
    CPI ':'
    JC et8
    SUI '0'
    JMP e_digito
et8: CPI 'A'
    JNC e_tecla
    CPI 'G'
    JC e_tecla
    SUI 55
e_digito:
    STA I_K
    CPI 10              ; mostra o dígito
    JC ed1
    ADI '0'
    JMP ed2
ed1: ADI 55
ed2: OUT
    LDA I_NIB
    CPI 0xFF
    JNZ e_byte2
    LDA I_K             ; primeiro dígito: guarda
    STA I_NIB
    LJMP e_cursor
e_byte2:
    ASL                 ; segundo dígito: monta o byte em B
    ASL
    ASL
    ASL
    ADD I_K
    STA H_TMP           ; o byte (CPI usa o B, então ele só vai para o B no fim)
    LDI 0xFF
    STA I_NIB
    LDA I_BANCO
    STA I_TB
    LDA I_END
    STA I_TA
    LDA I_BANCO         ; (decide antes do PTR: LDA mexe no ponteiro)
    CPI 0x80
    JC g_nova
    LDI 0x80            ; EEPROM do sistema: espera rodando na EEPROM nova
    STA I_TR
    LDA H_TMP
    TAB
    LDI I_TB
    PTR
    TBA                 ; o byte volta para o A sem mexer no ponteiro
    GRV
g_volta_sis:            ; (o banco 0x80 continua daqui, no mesmo endereço)
g_nova:
    LDI bank(g_nova)    ; EEPROM nova: espera aqui mesmo
    STA I_TR
    LDA H_TMP
    TAB
    LDI I_TB
    PTR
    TBA
    GRV
    DELAY 60            ; mais de 10 ms mesmo a 25 kHz
g_fim:
    LDA I_END
    CPI 255
    JZ e_ajusta
    ADI 1
    STA I_END
    JMP e_ajusta
e_move:
    STA I_END
    LDI 0xFF
    STA I_NIB
e_ajusta:               ; rola a tela se o cursor saiu dela
    LDA I_END
    CMP I_JAN
    JC ea1
    LDA I_JAN
    SUI 5
    STA I_JAN
    LJMP e_desenha
ea1: LDA I_JAN
    ADI 20
    JC e_fimaj          ; a tela já chega ao fim do banco
    STA I_AD
    LDA I_END
    CMP I_AD
    JNC e_fimaj
    LDA I_JAN
    ADI 5
    STA I_JAN
    LJMP e_desenha
e_fimaj:
    LJMP e_cursor

; ---------- espera do sistema, na EEPROM nova ----------
.bank 0x80
.org g_volta_sis & 255
    DELAY 60
    LJMP g_fim

