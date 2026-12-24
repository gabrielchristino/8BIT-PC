; =====================================================================
;  PC 74xx mini — programas da EEPROM
;  Cada banco tem 256 bytes. LJMP troca de banco; JMP e CALL ficam no banco.
;  RAM = segundo LCD (LCD de RAM): cg(n) é o byte n da CGRAM dele (0..63,
;  variáveis do sistema), r(n) é a célula n da DDRAM na ordem da tela (0..79,
;  dados dos programas). O valor de r(n) e cg(n) é o comando que posiciona o
;  ponteiro (o contador de endereço do LCD); o ponteiro avança sozinho a cada
;  leitura ou gravação, e na DDRAM pula do fim da linha 1 para a linha 3 e do
;  fim da 3 para a 2 (a ordem da memória do LCD). LDA, STA e as contas com a
;  RAM mexem no ponteiro. pos(linha, coluna) posiciona o cursor do LCD.
;  O teclado é lido por software: ESPERA (A ← próxima tecla) e TECLA
;  (A ← tecla ou 0) chamam as rotinas do banco 19.
;  Na linha 4 do LCD de RAM, colunas 12-19, a partida escreve os caracteres
;  0-7: eles mostram a CGRAM, isto é, as variáveis do sistema mudando.
;
;  EEPROM do sistema (bancos 0x00-0x7F): partida, menu, IDE e o catálogo
;  nos primeiros bancos; os outros ficam para programas.
;  EEPROM nova (bancos 0x80-0xFF): programas. O banco 0x80 é a ponte de
;  gravação: enquanto a EEPROM do sistema grava (10 ms), o PC espera ali.
;  Os programas (inclusive os de fábrica) a IDE edita, copia e apaga. Cada
;  um começa no byte 3 do seu banco; os bytes 0-2 de todo banco são o vetor
;  de partida.
; =====================================================================

; ---- memória do sistema: CGRAM do LCD de RAM (cg(63) é das Notas) ----
ROM_TB  = cg(0)         ; LE / GRAVA: banco,
ROM_TA  = cg(1)         ; byte
ROM_TR  = cg(2)         ; e banco de volta (três células seguidas)
ROM_V   = cg(3)         ; byte gravado
FRB     = cg(4)         ; volta de FCALL: banco
FRA     = cg(5)         ; e endereço
RL1     = cg(6)         ; L guardado pelas sub-rotinas que leem a EEPROM
RL2     = cg(7)         ; (segundo nível)
L_N     = cg(8)         ; itens na lista
L_SEL   = cg(9)         ; item escolhido
L_TOP   = cg(10)        ; primeiro item na tela
L_MODO  = cg(11)        ; 0 = menu, 1 = IDE
T0      = cg(12)
T1      = cg(13)
T2      = cg(14)
T3      = cg(15)
T4      = cg(16)
T5      = cg(17)
E_BANCO = cg(18)        ; banco do programa editado
E_TOPO  = cg(19)        ; endereço da primeira linha na tela
E_CUR   = cg(20)        ; endereço da linha do cursor
E_FIM   = cg(21)        ; primeiro byte livre do programa
E_P     = cg(22)        ; inserir/apagar: posição
E_K     = cg(23)        ; e quantos bytes
E_LEN   = cg(24)        ; tamanho da linha (linha_len, disasm)
E_MODO  = cg(25)        ; corrige: 0 = inseriu, 1 = apagou
E_R0    = cg(26)        ; endereço de cada linha da tela
E_R1    = cg(27)
E_R2    = cg(28)
E_R3    = cg(29)
E_LIN   = cg(30)        ; linha da tela que está sendo escrita
E_W     = cg(31)        ; próximo byte a gravar
M0      = cg(32)        ; mnemônico digitado (5 letras)
P_OP    = cg(37)
P_TIPO  = cg(38)
V1      = cg(39)
V2      = cg(40)
P_COL   = cg(41)        ; letras que faltam ler da linha digitada
P_CH    = cg(42)
P_GRAVA = cg(43)        ; 0 = só conta os bytes, 1 = grava
P_N     = cg(44)        ; letras digitadas
L_BANCO = cg(45)
E_PRIM  = cg(46)        ; letra que abriu a linha digitada (0 = abriu com Enter)
KRB     = cg(47)        ; volta de ESPERA e TECLA: banco
KRA     = cg(48)        ; e endereço
K_COD   = cg(49)        ; teclado: tecla achada na varredura (linha × 5 + coluna)
K_MOD   = cg(50)        ; Shift (+40) e Fn (+80)
K_SOLTA = cg(51)        ; varreduras seguidas sem tecla (2 = pode aceitar outra)
K_R     = cg(52)        ; linha sendo lida
K_T     = cg(53)        ; colunas da linha / resultado
K_ESP   = cg(54)        ; 1 = ESPERA (repete até ter tecla), 0 = TECLA
K_TB    = cg(55)        ; leitura da tabela: banco,
K_TA    = cg(56)        ; byte
K_TR    = cg(57)        ; e banco de volta

CATALOGO = cat_ini >> 8 ; banco do catálogo: 15 entradas de 16 bytes a partir do byte 16
LIVRE   = (tab_teclas >> 8) + 1  ; primeiro banco do sistema livre para programas
                        ; (banco do programa ou 0xFF, e 15 letras do nome)
TIPOS_OFS = 80

; ================= Banco 0: partida =================
.bank 0
partida:
    DELAY 255           ; espera os LCDs ligarem (mais de 15 ms)
    CMD1 0x38           ; 8 bits, 2 linhas, fonte 5x8
    CMD2 0x38
    CMD1 0x06           ; cursor avança, a tela não desliza
    CMD2 0x06
    CMD2 0x0C           ; LCD de RAM ligado, sem cursor
    CLS2
    PTRI r(72)          ; mostra a CGRAM (variáveis do sistema) no fim da linha 4
    STNI 0
    STNI 1
    STNI 2
    STNI 3
    STNI 4
    STNI 5
    STNI 6
    STNI 7
    LDI 2               ; teclado: aceita a primeira tecla
    STA K_SOLTA
    LDI 80              ; bipe de partida: 80 cliques, um a cada 6 passos
pa_bip:
    BIP
    SUI 1
    JNZ pa_bip
menu:
    LDI 0
    STA L_MODO
li_ini:
    LDI 0
    STA L_SEL
    STA L_TOP
    LJMP lista
ide:
    LDI 1
    STA L_MODO
    JMP li_ini

; ---- lista (menu e IDE): conta os programas e escreve o título ----
lista:
    CMD1 0x0C
    CLS1
    LDI CATALOGO        ; conta os programas do catálogo
    STA ROM_TB
    LDI 16
    STA ROM_TA
    LDI 1               ; + o item fixo (IDE no menu, Novo na IDE)
    STA L_N
li_conta:
    LE
    CPI 0xFF
    JZ li_c2
    LDA L_N
    ADI 1
    STA L_N
li_c2:
    LDA ROM_TA
    ADI 16
    STA ROM_TA
    JNC li_conta
li_desenha:
    CMD1 pos(0,0)
    LDA L_MODO
    CPI 0
    JNZ li_t2
    PRINT " == PC 74XX MINI == "
    LJMP li_t3
li_t2:
    PRINT "IDE  C copia A apaga"
    LJMP li_t3

; ================= Banco 1: itens da lista =================
.bank 1
li_t3:
    LDI 0
    STA T3              ; linha 0..2 da lista
li_linha:
    LDA T3
    ADI 1
    CALL pos_lin
    LDA L_TOP
    ADD T3
    STA T2              ; item desta linha
    CMP L_SEL
    JNZ li_m1
    PRT '>'
    JMP li_m2
li_m1:
    PRT ' '
li_m2:
    LDA L_MODO          ; número de atalho (só no menu, itens 1 a 9)
    CPI 0
    JNZ li_sem
    LDA T2
    CPI 9
    JC li_sem
    CMP L_N
    JC li_sem
    ADI '1'
    OUT
    JMP li_d2
li_sem:
    PRT ' '
li_d2:
    PRT ' '
    LDA L_N
    SUI 1
    CMP T2              ; N-1 comparado com o item
    JZ li_fixo
    JNC li_vazio
    LDA T2
    CALL slot_de        ; A = endereço da entrada no catálogo
    STA T1
    LDI 15
    STA T0
li_nome:
    LDA T1
    ADI 1
    STA T1
    STA ROM_TA
    LDI CATALOGO
    STA ROM_TB
    LE
    OUT
    LDA T0
    SUI 1
    STA T0
    JNZ li_nome
    JMP li_prox
li_fixo:
    LDA L_MODO
    CPI 0
    JNZ li_f2
    PRINT "IDE"
    LDI 12
    CALL brancos
    JMP li_prox
li_f2:
    PRINT "+ Novo"
    LDI 9
    CALL brancos
    JMP li_prox
li_vazio:
    LDI 15
    CALL brancos
li_prox:
    LDA T3
    ADI 1
    STA T3
    CPI 3
    JNZ li_linha
    LJMP li_tecla

; A = item da lista → A = endereço da entrada no catálogo, L_BANCO = banco
slot_de:
    SVL RL1
    STA T0
    LDI CATALOGO
    STA ROM_TB
    LDI 16
    STA ROM_TA
sd_lp:
    LE
    STA L_BANCO
    CPI 0xFF
    JZ sd_prox
    LDA T0
    CPI 0
    JZ sd_fim
    SUI 1
    STA T0
sd_prox:
    LDA ROM_TA
    ADI 16
    STA ROM_TA
    JMP sd_lp
sd_fim:
    LDA ROM_TA
    RETM RL1

; A = linha 0..3 → cursor do LCD principal na coluna 0
pos_lin:
    CPI 1
    JC pl1
    CMD1 0x80
    RET
pl1: CPI 2
    JC pl2
    CMD1 0xC0
    RET
pl2: CPI 3
    JC pl3
    CMD1 0x94
    RET
pl3: CMD1 0xD4
    RET

; escreve A espaços (A > 0)
brancos:
    PRT ' '
    SUI 1
    JNZ brancos
    RET

; ================= Banco 2: teclas da lista =================
.bank 2
li_tecla:
    ESPERA
    STA T4
    CPI 0x1B
    JNZ lt1
    LDA L_MODO          ; Esc: da IDE volta ao menu
    CPI 0
    JZ li_tecla
    LJMP menu
lt1: CPI 0x1E           ; ↑
    JNZ lt2
    LDA L_SEL
    CPI 0
    JZ li_tecla
    SUI 1
    STA L_SEL
    CMP L_TOP
    JC lt_red
    STA L_TOP
lt_red:
    LJMP li_desenha
lt2: CPI 0x1F           ; ↓
    JNZ lt3
    LDA L_SEL
    ADI 1
    CMP L_N
    JC li_tecla
    STA L_SEL
    SUB L_TOP
    CPI 3
    JNC lt_red
    LDA L_SEL
    SUI 2
    STA L_TOP
    JMP lt_red
lt3: CPI 0x0D           ; Enter
    JZ lt_abre
    LDA L_MODO
    CPI 0
    JNZ lt_ide
    LDA T4              ; menu: 1 a 9 abrem direto
    CPI '1'
    JNC li_tecla
    CPI '9'+1
    JC li_tecla
    SUI '1'
    CMP L_N
    JC li_tecla
    STA L_SEL
    JMP lt_abre
lt_ide:                 ; IDE: C copia, A apaga (só programas do catálogo)
    LDA L_SEL
    ADI 1
    CMP L_N
    JC li_tecla
    LDA L_SEL
    CALL slot_de2
    STA T1
    LDA T4
    ANI 0xDF            ; maiúscula
    CPI 'C'
    JNZ lt_i2
    LJMP copia
lt_i2: CPI 'A'
    JNZ li_tecla
    LJMP apaga
lt_abre:
    LDA L_N
    SUI 1
    CMP L_SEL
    JNZ lt_prog
    LDA L_MODO          ; o item fixo
    CPI 0
    JNZ lt_novo
    LJMP ide
lt_novo:
    LJMP novo
lt_prog:
    LDA L_SEL
    CALL slot_de2
    LDA L_MODO
    CPI 0
    JNZ lt_edita
    LDA L_BANCO         ; roda: byte 3 do banco do programa
    STA T0
    LDI VECTOR
    STA T1
    JBM T0
lt_edita:
    LDA L_BANCO
    STA E_BANCO
    LJMP editor

; (cópia de slot_de, para não trocar de banco)
slot_de2:
    SVL RL1
    STA T0
    LDI CATALOGO
    STA ROM_TB
    LDI 16
    STA ROM_TA
sd2_lp:
    LE
    STA L_BANCO
    CPI 0xFF
    JZ sd2_prox
    LDA T0
    CPI 0
    JZ sd2_fim
    SUI 1
    STA T0
sd2_prox:
    LDA ROM_TA
    ADI 16
    STA ROM_TA
    JMP sd2_lp
sd2_fim:
    LDA ROM_TA
    RETM RL1

; ================= Banco 3: novo, copiar e apagar =================
.bank 3
novo:
    LDI 0xFF            ; sem origem: o programa começa só com "volta ao menu"
    STA L_BANCO
copia:                  ; L_BANCO = banco de origem
    LDI CATALOGO        ; entrada livre no catálogo → T1
    STA ROM_TB
    LDI 16
    STA ROM_TA
nv_ent:
    LE
    CPI 0xFF
    JZ nv_e_ok
    LDA ROM_TA
    ADI 16
    STA ROM_TA
    JNC nv_ent
    JMP nv_cheio
nv_e_ok:
    LDA ROM_TA
    STA T1
    LDI VECTOR          ; banco livre (byte 3 = 0xFF) → T2: primeiro os do
    STA ROM_TA          ; sistema depois do catálogo, depois os da EEPROM nova
    LDI LIVRE
    STA ROM_TB
nv_b:
    LE
    CPI 0xFF
    JZ nv_b_ok
nv_b2:
    LDA ROM_TB
    ADI 1
    STA ROM_TB
    JC nv_cheio
    CPI 0x80            ; a ponte de gravação não é de programa
    JZ nv_b2
    JMP nv_b
nv_cheio:
    CLS1
    PRINT "Sem espaco"
nv_ck:
    ESPERA
    LJMP lista
nv_b_ok:
    LDA ROM_TB
    STA T2
    CMD1 0x0C
    CLS1
    PRINT "Nome:"
    CMD1 pos(1,0)
    CMD1 0x0F
    LDI 0
    STA T0              ; letras digitadas
nv_k:
    ESPERA
    CPI 0x1B
    JNZ nv_k1
    LJMP lista
nv_k1: CPI 0x0D
    JNZ nv_k2
    LDA T0
    CPI 0
    JZ nv_k
    LJMP nv_grava
nv_k2: CPI 0x08
    JNZ nv_k3
    LDA T0
    CPI 0
    JZ nv_k
    SUI 1
    STA T0
    CMD1 0x10
    PRT ' '
    CMD1 0x10
    JMP nv_k
nv_k3: CPI 0x20
    JNC nv_k
    CPI 0x7F
    JC nv_k
    STA T3
    LDA T0
    CPI 15
    JC nv_k
    ADI 1
    STA T0
    LDA T3
    OUT
    JMP nv_k
; ================= Banco 4: editor (tela) =================
; Cada linha: endereço, ">" no cursor (":" nas outras) e a instrução.
.bank 4
ed_desenha:
    CMD1 0x0C
    LDA E_TOPO
    STA E_P
    LDI 0
    STA E_LIN
ed_linha:
    LDA E_LIN           ; E_R[linha] ← endereço (ADI usa o B: o ponteiro vem antes)
    ADI E_R0
    STA T4
    LDA E_P
    PTRM T4
    STN
    LDA E_LIN
    CALL pos_lin4
    LDI 20
    CALL brancos4
    LDA E_LIN
    CALL pos_lin4
    LDA E_P
    CMP E_FIM
    JZ ed_l_fim
    JC ed_l_prox        ; depois do fim: linha vazia
    CALL hex2
    CALL marca
    LDA E_P
    STA T0
    FCALL disasm
    LDA E_P
    ADD E_LEN
    STA E_P
    JMP ed_l_prox
ed_l_fim:
    CALL hex2
    CALL marca
    PRINT "--- fim"
    LDI 0xFF
    STA E_P
ed_l_prox:
    LDA E_LIN
    ADI 1
    STA E_LIN
    CPI 4
    JNZ ed_linha
    LDA E_CUR           ; o cursor ficou fora da tela? rola e desenha de novo
    CMP E_TOPO
    JC ed_v1
    STA E_TOPO
    JMP ed_desenha
ed_v1:
    CMP E_R0
    JZ ed_ok
    CMP E_R1
    JZ ed_ok
    CMP E_R2
    JZ ed_ok
    CMP E_R3
    JZ ed_ok
    LDA E_R1
    STA E_TOPO
    JMP ed_desenha
ed_ok:
    LJMP ed_tecla

marca:                  ; ">" se E_P é a linha do cursor
    LDA E_P
    CMP E_CUR
    JNZ mc1
    PRT '>'
    RET
mc1: PRT ':'
    RET

pos_lin4:
    CPI 1
    JC p4a
    CMD1 0x80
    RET
p4a: CPI 2
    JC p4b
    CMD1 0xC0
    RET
p4b: CPI 3
    JC p4c
    CMD1 0x94
    RET
p4c: CMD1 0xD4
    RET

brancos4:
    PRT ' '
    SUI 1
    JNZ brancos4
    RET

; escreve A em hexadecimal (2 dígitos)
hex2:
    STA T5
    ROL                 ; 5 rotações de 9 bits trazem o nibble alto para baixo
    ROL
    ROL
    ROL
    ROL
    ANI 0x0F
    CPI 10
    JC hx1
    ADI '0'
    JMP hx2
hx1: ADI 55
hx2: OUT
    LDA T5
    ANI 0x0F
    CPI 10
    JC hx3
    ADI '0'
    JMP hx4
hx3: ADI 55
hx4: OUT
    RET

; ================= Banco 5: desmontador =================
; T0 = endereço; escreve a instrução e devolve E_LEN. Textos seguidos
; (PRT com letras) aparecem juntos: PRT  "texto", até 10 letras por linha.
.bank 5
disasm:
    LDA E_BANCO
    STA ROM_TB
    LDA T0
    STA ROM_TA
    LE
    STA P_OP
    CPI OP_PRT
    JNZ da_n0
    LJMP da_prt
da_n0:
    CPI NOPS
    JC da_desc
    CPI 50              ; nome: 5 letras na tabela
    JC da_n2
    ASL
    ASL
    ADD P_OP
    ADI 3
    STA T1
    LDI bank(nomes1)
    JMP da_n3
da_n2:
    SUI 50
    STA T1
    ASL
    ASL
    ADD T1
    ADI 3
    STA T1
    LDI bank(nomes2)
da_n3:
    STA T2
    LDI 5
    STA T3
da_nl:
    LDA T2
    STA ROM_TB
    LDA T1
    STA ROM_TA
    LE
    OUT
    LDA T1
    ADI 1
    STA T1
    LDA T3
    SUI 1
    STA T3
    JNZ da_nl
    LDI bank(tipos)
    STA ROM_TB
    LDA P_OP
    ADI TIPOS_OFS
    STA ROM_TA
    LE
    STA P_TIPO
    CPI 0
    JNZ da_op
    LDI 1
    JMP da_fim
da_op:
    PRT ' '
    LDA E_BANCO
    STA ROM_TB
    LDA T0
    ADI 1
    STA ROM_TA
    LE
    CALL hex2b
    LDA P_TIPO
    CPI 4
    JZ da_ba
    LDI 2
    JMP da_fim
da_ba:
    PRT ':'
    LDA T0
    ADI 2
    STA ROM_TA
    LE
    CALL hex2b
    LDI 3
    JMP da_fim
da_desc:
    PRINT "?? "
    LDA P_OP
    CALL hex2b
    LDI 1
da_fim:
    STA E_LEN
    FRET

; escreve A em hexadecimal (cópia de hex2)
hex2b:
    STA T5
    ROL
    ROL
    ROL
    ROL
    ROL
    ANI 0x0F
    CPI 10
    JC hb1
    ADI '0'
    JMP hb2
hb1: ADI 55
hb2: OUT
    LDA T5
    ANI 0x0F
    CPI 10
    JC hb3
    ADI '0'
    JMP hb4
hb3: ADI 55
hb4: OUT
    RET

; ================= Banco 6: texto no desmontador e tamanho das linhas =================
.bank 6
da_prt:
    PRINT "PRT  "
    LDA T0              ; primeira letra imprimível?
    ADI 1
    STA ROM_TA
    LE
    CPI 0x20
    JNC da_phex
    CPI 0x7F
    JC da_phex
    PRT '"'
    LDI 0
    STA T3              ; letras
    LDA T0
    STA T1              ; endereço do PRT atual
da_pl:
    LDA T1
    ADI 1
    STA ROM_TA
    LE
    OUT
    LDA T3
    ADI 1
    STA T3
    LDA T1
    ADI 2
    STA T1
    LDA T3              ; continua se cabe, não passou do fim e é outro PRT com letra
    CPI 10
    JZ da_pf
    LDA T1
    CMP E_FIM
    JC da_pf
    STA ROM_TA
    LE
    CPI OP_PRT
    JNZ da_pf
    LDA T1
    ADI 1
    STA ROM_TA
    LE
    CPI 0x20
    JNC da_pf
    CPI 0x7F
    JC da_pf
    JMP da_pl
da_pf:
    PRT '"'
    LDA T3
    ASL                 ; 2 bytes por letra
    STA E_LEN
    FRET
da_phex:
    STA T3              ; não é letra: mostra o número
    CALL hex2c
    LDI 2
    STA E_LEN
    FRET

hex2c:
    STA T5
    ROL
    ROL
    ROL
    ROL
    ROL
    ANI 0x0F
    CPI 10
    JC hc1
    ADI '0'
    JMP hc2
hc1: ADI 55
hc2: OUT
    LDA T5
    ANI 0x0F
    CPI 10
    JC hc3
    ADI '0'
    JMP hc4
hc3: ADI 55
hc4: OUT
    RET

; ================= Banco 7: teclas do editor =================
; ↑ ↓ movem, Enter escreve uma linha nova antes do cursor, Fn+⌫ apaga a
; linha, → entra no banco de um LJMP, F1 roda, Esc volta à lista.
.bank 7
ed_tecla:
    ESPERA
    CPI 0x1B
    JNZ et1
    LJMP ide
et1: CPI 0x81           ; F1
    JNZ et2
    LDA E_BANCO
    STA T0
    LDI VECTOR
    STA T1
    JBM T0
et2: CPI 0x1F           ; ↓
    JNZ et3
    LDA E_CUR
    CMP E_FIM
    JC ed_tecla
    STA T0
    FCALL linha_len
    LDA E_CUR
    ADD E_LEN
    STA E_CUR
et_red:
    LJMP ed_desenha
et3: CPI 0x1E           ; ↑: a linha anterior vem de uma varredura desde o byte 3
    JNZ et4
    LDA E_CUR
    CPI 4
    JNC ed_tecla
    LDI 3
    STA T4
et3_lp:
    LDA T4
    STA T0
    FCALL linha_len
    LDA T4
    ADD E_LEN
    CMP E_CUR
    JC et3_ach
    STA T4
    JMP et3_lp
et3_ach:
    LDA T4
    STA E_CUR
    JMP et_red
et4: CPI 0x0D           ; Enter: linha nova antes do cursor
    JNZ et5
    LDI 0
    STA E_PRIM
    LJMP entrada
et5: CPI 0x0C           ; Fn+⌫
    JNZ et6
    LJMP apaga_linha
et6: CPI 0x1D           ; →
    JNZ et7
    LDA E_BANCO
    STA ROM_TB
    LDA E_CUR
    STA ROM_TA
    LE
    CPI OP_LJMP
    JNZ ed_tecla
    LDA E_CUR
    ADI 1
    STA ROM_TA
    LE
    CPI LIVRE           ; só bancos de programa
    JNC ed_tecla
    CPI 0x80
    JZ ed_tecla
    STA E_BANCO
    LJMP editor
et7: CPI 0x21           ; uma letra também abre a linha nova, já com ela
    JNC ed_tecla
    CPI 0x7F
    JC ed_tecla
    STA E_PRIM
    LJMP entrada

; ================= Banco 8: linha digitada =================
.bank 8
entrada:
    LDI 0               ; linha da tela onde está o cursor
    STA E_LIN
en_l:
    LDA E_LIN
    ADI E_R0
    PTR
    LDN
    CMP E_CUR
    JZ en_ach
    LDA E_LIN
    ADI 1
    STA E_LIN
    JMP en_l
en_ach:
    CALL en_pos3
    LDI 17
    CALL brancos8
    CALL en_pos3
    CMD1 0x0F
    LDI 0
    STA P_N
    LDA E_PRIM
    CPI 1
    JNC en_k
    JMP en_k3
en_k:
    ESPERA
    CPI 0x1B
    JNZ en_k1
    LJMP ed_desenha
en_k1: CPI 0x0D
    JNZ en_k2
    LJMP monta
en_k2: CPI 0x08
    JNZ en_k3
    LDA P_N
    CPI 0
    JZ en_k
    SUI 1
    STA P_N
    CMD1 0x10
    PRT ' '
    CMD1 0x10
    JMP en_k
en_k3: CPI 0x20
    JNC en_k
    CPI 0x7F
    JC en_k
    STA T3
    LDA P_N
    CPI 16
    JC en_k
    ADI 1
    STA P_N
    LDA T3
    OUT
    JMP en_k
en_erro:                ; o montador não entendeu: "?" no fim e continua
    CALL en_pos3
    LDI 16
    CALL direita
    PRT '?'
    CALL en_pos3
    LDA P_N
    CALL direita
    CMD1 0x0F
    JMP en_k

; cursor na coluna 3 da linha E_LIN
en_pos3:
    LDA E_LIN
    CPI 1
    JC ep1
    CMD1 0x83
    RET
ep1: CPI 2
    JC ep2
    CMD1 0xC3
    RET
ep2: CPI 3
    JC ep3
    CMD1 0x97
    RET
ep3: CMD1 0xD7
    RET

brancos8:
    PRT ' '
    SUI 1
    JNZ brancos8
    RET

; anda A colunas para a direita
direita:
    CPI 0
    JZ di_f
    CMD1 0x14
    SUI 1
    JMP direita
di_f: RET

; ================= Banco 9: montador =================
; Lê a linha digitada (de volta do LCD) duas vezes: a primeira só conta os
; bytes, para abrir espaço; a segunda grava. Aceita MNEM, MNEM xx,
; LJMP bb:aa, operando em hexadecimal ou 'c', e PRT "texto".
.bank 9
monta:
    CMD1 0x0C
    LDI 0
    STA P_GRAVA
    STA E_K
mt_passo:
    CALL mt_ini
mt_sp:
    CALL prox           ; pula espaços
    CPI ' '
    JZ mt_sp
    CPI 0
    JNZ mt_m
    LJMP ed_desenha     ; linha vazia
mt_m:
    STA T1
    LDI M0
    STA T2
mt_ml:                  ; mnemônico: até 5 letras
    LDA T1
    CALL maiusc
    PTRM T2
    STN
    LDA T2
    ADI 1
    STA T2
    CALL prox
    STA T1
    CPI ' '
    JZ mt_busca
    CPI 0
    JZ mt_busca
    LDA T2
    CPI M0+5
    JNZ mt_ml
    JMP mt_erro
mt_busca:
    LDI 0
    STA P_OP
mb_op:
    LDA P_OP
    CPI 50
    JC mb_n2
    ASL
    ASL
    ADD P_OP
    ADI 3
    STA T1
    LDI bank(nomes1)
    JMP mb_n3
mb_n2:
    SUI 50
    STA T1
    ASL
    ASL
    ADD T1
    ADI 3
    STA T1
    LDI bank(nomes2)
mb_n3:
    STA ROM_TB
    LDI M0
    STA T2
mb_c:
    LDA T1
    STA ROM_TA
    LE
    STA T3
    LDA T2
    PTR
    LDN
    CMP T3
    JNZ mb_prox
    LDA T1
    ADI 1
    STA T1
    LDA T2
    ADI 1
    STA T2
    CPI M0+5
    JNZ mb_c
    LJMP mt_achou
mb_prox:
    LDA P_OP
    ADI 1
    STA P_OP
    CPI NOPS
    JNZ mb_op
mt_erro:
    LJMP en_erro
; prepara a leitura da linha: cursor na coluna 3, 16 letras, mnemônico em branco
mt_ini:
    LDI 16
    STA P_COL
    LDI ' '
    STA M0
    STA M0+1
    STA M0+2
    STA M0+3
    STA M0+4
    LDA E_LIN
    CPI 1
    JC mi1
    CMD1 0x83
    RET
mi1: CPI 2
    JC mi2
    CMD1 0xC3
    RET
mi2: CPI 3
    JC mi3
    CMD1 0x97
    RET
mi3: CMD1 0xD7
    RET

; próxima letra da linha (0 no fim)
prox:
    LDA P_COL
    CPI 0
    JZ px_f
    SUI 1
    STA P_COL
    IN1
    RET
px_f: LDI 0
    RET

maiusc:
    CPI 'a'
    JNC mu_f
    CPI 'z'+1
    JC mu_f
    SUI 32
mu_f: RET

; ================= Banco 10: operandos, texto e fim da montagem =================
.bank 10
mt_achou:
    LDI bank(tipos)
    STA ROM_TB
    LDA P_OP
    ADI TIPOS_OFS
    STA ROM_TA
    LE
    STA P_TIPO
    LDA P_OP
    CALL emite10
    LDA P_TIPO
    CPI 0
    JZ mt_ok
mt_sp3:
    CALL prox10
    CPI ' '
    JZ mt_sp3
    CPI 0
    JZ mt_terro
    STA T1
    LDA P_OP            ; PRT "texto"?
    CPI OP_PRT
    JNZ mt_val
    LDA T1
    CPI '"'
    JNZ mt_val
    LJMP mt_texto
mt_val:
    LJMP mt_val16
mt_ok:
    LJMP mt_fim

prox10:
    LDA P_COL
    CPI 0
    JZ p10_f
    SUI 1
    STA P_COL
    IN1
    RET
p10_f: LDI 0
    RET

mt_terro:
    LJMP en_erro

; A = byte: no passo 1 só conta, no passo 2 grava em E_W
emite10:
    SVL RL1
    STA T5
    LDA P_GRAVA
    CPI 0
    JNZ e10_g
    LDA E_K
    ADI 1
    STA E_K
    RETM RL1
e10_g:
    LDA E_BANCO
    STA ROM_TB
    LDA E_W
    STA ROM_TA
    ADI 1
    STA E_W
    LDA T5
    GRAVA
    RETM RL1

; ================= Banco 11: inserir, apagar e corrigir saltos =================
.bank 11
abre_espaco:            ; desloca [P, FIM) para P+K, de trás para frente
    LDA E_FIM
    STA T1
ae_lp:
    LDA T1
    CMP E_P
    JZ ae_fim
    SUI 1
    STA T1
    LDA E_BANCO
    STA ROM_TB
    LDA T1
    STA ROM_TA
    LE
    STA T2
    LDA T1
    ADD E_K
    STA ROM_TA
    LDA T2
    CALL grava_se
    JMP ae_lp
ae_fim:
    LJMP mt_passo2

fim_insere:
    LDA E_FIM
    ADD E_K
    STA E_FIM
    LDI 0
    STA E_MODO
    LJMP corrige
fi_fim:
    LDA E_CUR           ; o cursor vai para depois da linha nova
    ADD E_K
    STA E_CUR
    LJMP ed_desenha

apaga_linha:
    LDA E_CUR
    CMP E_FIM
    JNC al_ok
    LJMP ed_tecla       ; no "fim" não há o que apagar
al_ok:
    STA T0
    FCALL linha_len
    LDA E_LEN
    STA E_K
    LDA E_CUR
    STA E_P
    ADD E_K
    STA T1
al_lp:                  ; desloca [P+K, FIM) para P
    LDA T1
    CMP E_FIM
    JZ al_ff
    LDA E_BANCO
    STA ROM_TB
    LDA T1
    STA ROM_TA
    LE
    STA T2
    LDA T1
    SUB E_K
    STA ROM_TA
    LDA T2
    CALL grava_se
    LDA T1
    ADI 1
    STA T1
    JMP al_lp
al_ff:                  ; 0xFF nos K bytes que sobraram no fim
    LDA E_FIM
    SUB E_K
    STA T1
al_f2:
    LDA T1
    CMP E_FIM
    JZ al_cor
    LDA E_BANCO
    STA ROM_TB
    LDA T1
    STA ROM_TA
    LDI 0xFF
    CALL grava_se
    LDA T1
    ADI 1
    STA T1
    JMP al_f2
al_cor:
    LDA E_FIM
    SUB E_K
    STA E_FIM
    LDI 1
    STA E_MODO
    LJMP corrige
al_fim:
    LJMP ed_desenha

; grava A em ROM_TB:ROM_TA só se mudou
grava_se:
    SVL RL1
    STA T3
    LE
    CMP T3
    JZ gs_f
    LDA T3
    GRAVA
gs_f:
    RETM RL1

; ================= Banco 12: tamanho das linhas e fim da montagem =================
.bank 12
; T0 = endereço → E_LEN (o mesmo tamanho que disasm usa, sem escrever)
linha_len:
    LDA E_BANCO
    STA ROM_TB
    LDA T0
    STA ROM_TA
    LE
    STA P_OP
    CPI OP_PRT
    JZ ln_prt
    CPI NOPS
    JC ln_1
    LDI bank(tipos)
    STA ROM_TB
    LDA P_OP
    ADI TIPOS_OFS
    STA ROM_TA
    LE
    CPI 0
    JZ ln_1
    CPI 4
    JZ ln_3
    LDI 2
    JMP ln_fim
ln_3: LDI 3
    JMP ln_fim
ln_1: LDI 1
    JMP ln_fim
ln_prt:
    LDA T0
    ADI 1
    STA ROM_TA
    LE
    CPI 0x20
    JNC ln_2
    CPI 0x7F
    JC ln_2
    LDI 0
    STA T3
    LDA T0
    STA T1
ln_pl:
    LDA T3
    ADI 1
    STA T3
    LDA T1
    ADI 2
    STA T1
    LDA T3
    CPI 10
    JZ ln_pf
    LDA T1
    CMP E_FIM
    JC ln_pf
    STA ROM_TA
    LE
    CPI OP_PRT
    JNZ ln_pf
    LDA T1
    ADI 1
    STA ROM_TA
    LE
    CPI 0x20
    JNC ln_pf
    CPI 0x7F
    JC ln_pf
    JMP ln_pl
ln_pf:
    LDA T3
    ASL
    JMP ln_fim
ln_2: LDI 2
ln_fim:
    STA E_LEN
    FRET

mt_fim:
    LDA P_GRAVA
    CPI 0
    JNZ mt_gravou
    LDA E_FIM           ; passo 1: cabe no banco?
    ADD E_K
    JC mt_terro12
    LDA E_CUR
    STA E_P
    LJMP abre_espaco
mt_passo2:
    LDI 1
    STA P_GRAVA
    LDA E_CUR
    STA E_W
    LJMP mt_passo
mt_gravou:
    LJMP fim_insere

mt_terro12:
    LJMP en_erro

; ================= Banco 13: grava o programa novo ou a cópia =================
.bank 13
nv_grava:
    CMD1 0x0C
    LDA L_BANCO
    CPI 0xFF
    JNZ nv_copia
    LDA T2              ; programa novo: LJMP menu
    STA ROM_TB
    LDI 3
    STA ROM_TA
    LDI OP_LJMP
    GRAVA
    LDI 4
    STA ROM_TA
    LDI bank(menu)
    GRAVA
    LDI 5
    STA ROM_TA
    LDI menu & 255
    GRAVA
    JMP nv_cat
nv_copia:               ; copia os bytes 3..254 que não são 0xFF
    LDI 3
    STA T3
nc_lp:
    LDA L_BANCO
    STA ROM_TB
    LDA T3
    STA ROM_TA
    LE
    CPI 0xFF
    JZ nc_prox
    STA T4
    LDA T2
    STA ROM_TB
    LDA T4
    GRAVA
nc_prox:
    LDA T3
    ADI 1
    STA T3
    CPI 255
    JNZ nc_lp
nv_cat:                 ; nome (lido de volta da tela) e por último o banco
    CMD1 pos(1,0)
    LDI CATALOGO
    STA ROM_TB
    LDA T1
    STA T3
nn_lp:
    LDA T3
    ADI 1
    STA T3
    STA ROM_TA
    IN1
    GRAVA
    LDA T3
    SUB T1
    CPI 15
    JNZ nn_lp
    LDA T1
    STA ROM_TA
    LDA T2
    GRAVA
    LDA T2
    STA E_BANCO
    LJMP editor

; ================= Banco 14: apagar programa =================
.bank 14
apaga:                  ; L_BANCO = banco, T1 = entrada do catálogo
    CLS1
    PRINT "Apagar? Enter: sim"
ap_k:
    ESPERA
    CPI 0x0D
    JZ ap_sim
    LJMP lista
ap_sim:
    CMD1 pos(1,0)
    PRINT "Apagando..."
    LDI CATALOGO        ; tira do catálogo primeiro
    STA ROM_TB
    LDA T1
    STA ROM_TA
    LDI 0xFF
    GRAVA
    LDI 3               ; e devolve o banco: 0xFF nos bytes 3..254
    STA T3
ap_lp:
    LDA L_BANCO
    STA ROM_TB
    LDA T3
    STA ROM_TA
    LE
    CPI 0xFF
    JZ ap_prox
    LDI 0xFF
    GRAVA
ap_prox:
    LDA T3
    ADI 1
    STA T3
    CPI 255
    JNZ ap_lp
    LJMP ide

; ================= Banco 15: abre o editor e monta textos =================
.bank 15
editor:
    LDA E_BANCO         ; fim do programa: depois do último byte que não é 0xFF
    STA ROM_TB
    LDI 255
    STA ROM_TA
ed_f:
    LDA ROM_TA
    SUI 1
    STA ROM_TA
    CPI 2
    JZ ed_f_ok
    LE
    CPI 0xFF
    JZ ed_f
ed_f_ok:
    LDA ROM_TA
    ADI 1
    STA E_FIM
    LDI 3
    STA E_TOPO
    STA E_CUR
    LJMP ed_desenha

mt_texto:               ; o primeiro PRT já foi contado
    CALL prox15
    CPI '"'
    JZ mt_terro15
    CPI 0
    JZ mt_terro15
    CALL emite15
mt_t2:
    CALL prox15
    CPI '"'
    JZ mt_fim15
    CPI 0
    JZ mt_terro15         ; falta fechar as aspas
    STA T3
    LDI OP_PRT
    CALL emite15
    LDA T3
    CALL emite15
    JMP mt_t2
mt_terro15:
    LJMP en_erro
mt_fim15:
    LJMP mt_fim

prox15:
    LDA P_COL
    CPI 0
    JZ p15_f
    SUI 1
    STA P_COL
    IN1
    RET
p15_f: LDI 0
    RET

emite15:
    SVL RL1
    STA T5
    LDA P_GRAVA
    CPI 0
    JNZ e15_g
    LDA E_K
    ADI 1
    STA E_K
    RETM RL1
e15_g:
    LDA E_BANCO
    STA ROM_TB
    LDA E_W
    STA ROM_TA
    ADI 1
    STA E_W
    LDA T5
    GRAVA
    RETM RL1

; ================= Banco 16: operandos =================
.bank 16
mt_val16:
    LDA T1
    CALL valor
    STA V1
    LDA T4
    CPI 0
    JNZ mt_terro16
    LDA V1
    CALL emite16
    LDA P_TIPO
    CPI 4
    JNZ mt_ok16
    LDA P_CH            ; LJMP bb:aa
    CPI ':'
    JZ mt_v2
    CPI ','
    JNZ mt_terro16
mt_v2:
    CALL prox16
    CPI ' '
    JZ mt_v2
    CALL valor
    STA V2
    LDA T4
    CPI 0
    JNZ mt_terro16
    LDA V2
    CALL emite16
mt_ok16:
    LJMP mt_fim

; A = primeira letra → A = valor, P_CH = letra seguinte, T4 = 1 se não entendeu
valor:
    SVL RL1
    STA P_CH
    LDI 0
    STA T4
    LDA P_CH
    CPI 0x27            ; 'c'
    JNZ vl_hex
    CALL prox16
    STA T3
    CALL prox16
    CPI 0x27
    JNZ vl_c2
    CALL prox16
vl_c2:
    STA P_CH
    LDA T3
    RETM RL1
vl_hex:
    CALL hexdig
    CPI 16
    JC vl_err
    STA T3
    CALL prox16
    STA P_CH
    CALL hexdig
    CPI 16
    JC vl_um
    STA T5
    LDA T3
    ASL
    ASL
    ASL
    ASL
    ADD T5
    STA T3
    CALL prox16
    STA P_CH
vl_um:
    LDA T3
    RETM RL1
vl_err:
    LDI 1
    STA T4
    RETM RL1

hexdig:                 ; letra → 0..15, ou 0xFF
    CPI '0'
    JNC hd_err
    CPI '9'+1
    JNC hd_num
    CPI 'a'
    JNC hd_mai
    SUI 32
hd_mai:
    CPI 'A'
    JNC hd_err
    CPI 'G'
    JC hd_err
    SUI 55
    RET
hd_num:
    SUI '0'
    RET
hd_err:
    LDI 0xFF
    RET

mt_terro16:
    LJMP en_erro

prox16:
    LDA P_COL
    CPI 0
    JZ p16_f
    SUI 1
    STA P_COL
    IN1
    RET
p16_f: LDI 0
    RET

emite16:
    SVL RL1
    STA T5
    LDA P_GRAVA
    CPI 0
    JNZ e16_g
    LDA E_K
    ADI 1
    STA E_K
    RETM RL1
e16_g:
    LDA E_BANCO
    STA ROM_TB
    LDA E_W
    STA ROM_TA
    ADI 1
    STA E_W
    LDA T5
    GRAVA
    RETM RL1

; ================= Banco 17: correção dos saltos =================
.bank 17
; Corrige os saltos do banco (JMP, Jcc, CALL e LJMP para o próprio banco)
; depois de inserir ou apagar E_K bytes em E_P.
corrige:
    LDI 3
    STA T1
co_lp:
    LDA T1
    CMP E_FIM
    JC co_fim
    LDA E_BANCO
    STA ROM_TB
    LDA T1
    STA ROM_TA
    LE
    STA P_OP
    CPI NOPS
    JC co_1
    LDI bank(tipos)
    STA ROM_TB
    LDA P_OP
    ADI TIPOS_OFS
    STA ROM_TA
    LE
    CPI 0
    JZ co_1
    CPI 3
    JZ co_a
    CPI 4
    JZ co_ba
    LDI 2
    JMP co_av
co_1: LDI 1
co_av:
    ADD T1
    STA T1
    JMP co_lp
co_a:
    LDA T1
    ADI 1
    STA T2
    CALL ajusta
    LDI 2
    JMP co_av
co_ba:
    LDA E_BANCO
    STA ROM_TB
    LDA T1
    ADI 1
    STA ROM_TA
    LE
    CMP E_BANCO
    JNZ co_ba2
    LDA T1
    ADI 2
    STA T2
    CALL ajusta
co_ba2:
    LDI 3
    JMP co_av
co_fim:
    LDA E_MODO
    CPI 0
    JNZ co_f2
    LJMP fi_fim
co_f2:
    LJMP al_fim

; T2 = endereço do alvo de um salto
ajusta:
    SVL RL2
    LDA E_BANCO
    STA ROM_TB
    LDA T2
    STA ROM_TA
    LE
    STA T4
    LDA E_MODO
    CPI 0
    JNZ aj_del
    LDA E_P             ; inseriu: alvo depois de P anda K
    CMP T4
    JC aj_f
    LDA T4
    ADD E_K
    JMP aj_g
aj_del:
    LDA E_P             ; apagou: alvo depois do trecho volta K,
    ADD E_K
    STA T5
    LDA T4
    CMP T5
    JNC aj_meio
    SUB E_K
    JMP aj_g
aj_meio:
    LDA E_P             ; alvo dentro do trecho apagado vai para P
    CMP T4
    JC aj_f
    LDA E_P
aj_g:
    CALL grava_s17
aj_f:
    RETM RL2

; grava A em ROM_TB:ROM_TA só se mudou
grava_s17:
    SVL RL1
    STA T3
    LE
    CMP T3
    JZ g17_f
    LDA T3
    GRAVA
g17_f:
    RETM RL1

; ================= Banco 19: teclado =================
; Varre as 8 linhas da matriz. Uma tecla vale quando aparece depois de pelo
; menos 2 varreduras sem nenhuma (isso também filtra o repique da chave).
; Segurar não repete. Shift e Fn ficam na linha 6 (colunas 0 e 1).
; ESPERA e TECLA (macros) guardam a volta em KRB/KRA e saltam para cá.
.bank 19
tc_espera:
    LDI 1
    JMP tc_ini
tc_tecla:
    LDI 0
tc_ini:
    STA K_ESP
tc_v:
    LDI 0xFF
    STA K_COD
    LDI 0
    STA K_MOD
    STA K_R
tv_lin:
    LDA K_R
    KEY                 ; colunas da linha K_R (0 = apertada)
    XRI 0xFF            ; agora 1 = apertada
    STA K_T
    LDA K_R
    CPI 6
    JNZ tv_n
    LDA K_T             ; linha 6: Shift (+40) e Fn (+80)
    ANI 1
    JZ tv_s
    LDI 40
    STA K_MOD
tv_s: LDA K_T
    ANI 2
    JZ tv_f
    LDA K_MOD
    ADI 80
    STA K_MOD
tv_f: LDA K_T
    ANI 0x1C            ; o resto da linha: Esc e Espaço
    STA K_T
tv_n:
    LDA K_COD
    CPI 0xFF
    JNZ tv_prox         ; já achou uma tecla nesta varredura
    LDA K_T
    ANI 0x1F
    JZ tv_prox
    STA K_T
    LDA K_R             ; código = linha × 5 + coluna
    ASL
    ASL
    ADD K_R
    STA K_COD
tv_col: LDA K_T
    SHR
    STA K_T
    JC tv_prox
    LDA K_COD
    ADI 1
    STA K_COD
    JMP tv_col
tv_prox:
    LDA K_R
    ADI 1
    STA K_R
    CPI 8
    JNZ tv_lin
    LDA K_COD           ; fim da varredura
    CPI 0xFF
    JNZ tv_tem
    LDA K_SOLTA         ; nenhuma tecla: conta até 2
    CPI 2
    JC tv_nada
    ADI 1
    STA K_SOLTA
    JMP tv_nada
tv_tem:
    LDA K_SOLTA
    CPI 2
    JNC tv_nada         ; ainda é a mesma (ou repique)
    BIP                 ; um clique a cada tecla nova
    LDI 0
    STA K_SOLTA
    LDA K_COD           ; traduz pela tabela
    ADD K_MOD
    ADI tab_teclas & 255
    STA K_TA
    LDI bank(tab_teclas)
    STA K_TB
    LDI bank(tv_lido)
    STA K_TR
    PTRI K_TB
    LER
tv_lido:
    JMP tv_fim
tv_nada:
    LDI 0
tv_fim:
    STA K_T
    LDA K_ESP
    CPI 0
    JZ tv_volta
    LDA K_T
    CPI 0
    JZ tc_v
tv_volta:
    LDA K_T
    JBM KRB

; ================= Banco 23: tabela do teclado =================
; Código ASCII por tecla: linha × 5 + coluna, + 40 com Shift, + 80 com Fn.
.bank 23
.org 16
tab_teclas:
    .teclas

; ================= Bancos 20 e 21: tabelas de nomes e tipos =================
.bank 20
nomes1:
    .nomes 0, 50
.bank 21
nomes2:
    .nomes 50, NOPS
.org 80                 ; = TIPOS_OFS
tipos:
    .tipos

; ================= Banco 22: catálogo (EEPROM do sistema, gravável) =================
.bank 22
cat_ini:
.org 16
    .byte bank(calc)
    .ascii "Calculadora    "
    .byte bank(notas)
    .ascii "Notas          "
    .byte bank(desenho)
    .ascii "Desenho        "
    .byte bank(pontos)
    .ascii "Pontos         "
    .byte bank(teste)
    .ascii "Teste da RAM   "

; ================= Banco 18: gravação na EEPROM =================
; GRAVA (macro) = STA ROM_V e FCALL grava: EEPROM[ROM_TB:ROM_TA] ← ROM_V.
; A EEPROM que grava fica uns 10 ms sem poder ser lida; enquanto isso ela
; devolve o bit 7 invertido (DATA polling). Quem grava lê de volta até o byte
; vir certo, rodando sempre no outro chip.
.bank 18
grava:
    LDA ROM_TB
    CPI 0x80
    JC gr_nova
    LDI 0x80            ; EEPROM do sistema: a espera roda no banco 0x80
    STA ROM_TR
    LDA ROM_V           ; LDA mexe no ponteiro: o ponteiro vem depois
    PTRI ROM_TB
    GRV                 ; volta no banco 0x80, no mesmo endereço de gr_volta
gr_volta:
    FRET
gr_nova:                ; EEPROM nova: a espera roda aqui mesmo
    LDI bank(gr_nova)
    STA ROM_TR
    LDA ROM_V           ; LDA mexe no ponteiro: o ponteiro vem depois
    PTRI ROM_TB
    GRV
gr_le:
    LDI ROM_TB
    PTR
    LER
    CMP ROM_V
    JNZ gr_le
    FRET

; ================= Banco 0x80 (EEPROM nova): ponte de gravação =================
.bank 0x80
.org gr_volta & 255
ponte:
    LDI ROM_TB          ; lê o byte do sistema (LER volta para cá: ROM_TR = 0x80)
    PTR
    LER
    CMP ROM_V
    JNZ ponte
    LJMP gr_volta

; =====================================================================
;  Programas (EEPROM nova): a IDE pode alterar, copiar e apagar
; =====================================================================
; ================= Banco 0x83: bloco de notas =================
; O texto fica na memória do próprio LCD principal (80 letras).
; F1 salva na RAM, F2 carrega de volta, Fn+apagar limpa.
.bank 0x83
notas:
    CMD1 0x0E           ; tela ligada com cursor
    CLS1
n_tecla:
    ESPERA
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
    LDI 0x80            ; lê na ordem da memória do LCD
    OUTC
    PTRI r(0)
s1: IN1
    STN
    STAT1
    CPI 0x00            ; 80 letras depois, o cursor volta a 0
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
    PTRI r(0)
c1: LDN
    OUT
    STAT1
    CPI 0x00
    JNZ c1
    JMP n_volta

; ================= Banco 0x81: calculadora (8 bits, 0 a 255) =================
.bank 0x81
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
    ESPERA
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
    LJMP c6_op          ; aplica a anterior (banco 0x82)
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

; ================= Banco 0x84: desenho 20x16 pontos =================
; As 8 figuras da CGRAM, num bloco 4x2 na tela, formam a área de desenho.
.bank 0x84
DX = r(0)
DY = r(1)
MSK = r(2)
ADR = r(3)
DT = r(4)
;  cópia das 64 linhas das figuras na DDRAM do LCD de RAM, em dois blocos de
;  32 células seguidas na memória dele: linha 1 coluna 8 até o fim da linha 3
;  (figuras 0-3) e linha 2 coluna 8 até o fim da linha 4 (figuras 4-7)
COPIA = r(8)
COPIA2 = r(28)
D_T = r(5)
desenho:
    LJMP d7_inicio      ; a preparação fica no banco 0x85
d_espera:               ; pisca o ponto do cursor enquanto espera
    CALL d_troca
    DELAY 100
    CALL d_troca
    TECLA
    CPI 0
    JNZ d_tecla
    DELAY 100
    TECLA
    CPI 0
    JZ d_espera
d_tecla:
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
    IN1                 ; lê a linha da figura no LCD
    XOR MSK             ; inverte o ponto
    STA DT
    LDA ADR
    OUTC
    LDA DT
    OUT                 ; grava de volta
    LDA ADR             ; e a mesma linha na cópia da RAM:
    ANI 0x3F            ; COPIA + linha, + 32 nas figuras 4-7
    STA D_T
    ANI 0x20
    ADD D_T
    ADI COPIA
    STA ADR
    LDA DT              ; LDA mexe no ponteiro: PTRM vem depois
    PTRM ADR
    STN
    RET

; ================= Banco 0x86: pontos aleatórios =================
; Sorteia sem parar os pontos das 8 figuras da CGRAM do LCD.
.bank 0x86
PSEED = r(0)
PCNT = r(1)
pontos:
    CMD1 0x0C
    CLS1
    PRINT "Pontos aleatorios"
    CMD1 pos(1,6)
    PRT 0
    PRT 1
    PRT 2
    PRT 3
    PRT 4
    PRT 5
    PRT 6
    PRT 7
    CMD1 pos(2,6)
    PRT 4
    PRT 5
    PRT 6
    PRT 7
    PRT 0
    PRT 1
    PRT 2
    PRT 3
    CMD1 pos(3,0)
    PRINT "Esc volta"
    LDI 1
    STA PSEED
p_lp:
    CMD1 0x40           ; escreve nas figuras, a partir do byte 0
    LDI 64
    STA PCNT
p2: LDA PSEED
    ASL
    JNC p3
    XRI 0x1D
p3: STA PSEED
    OUT
    LDA PCNT
    SUI 1
    STA PCNT
    JNZ p2
    TECLA
    CPI 0x1B
    JNZ p_lp
    LJMP menu

; ================= Banco 0x87: teste da RAM (144 bytes) =================
; Grava uma sequência pseudoaleatória nos 80 bytes da DDRAM e nos 64 da
; CGRAM do LCD de RAM, depois confere. Serve para testar o hardware real.
; Apaga as variáveis do sistema, por isso termina voltando ao menu do zero.
.bank 0x87
SEED = 0x2B
teste:
    CMD1 0x0C
    CLS1
    CMD1 pos(0,0)
    PRINT "Teste da RAM"
    CMD1 pos(1,0)
    PRINT "gravando"
    PTRI r(0)
    LDI SEED
w1: STN
    ASL
    JNC w2
    XRI 0x1D
w2: CPI lfsr(SEED,80)
    JNZ w1
    PTRI cg(0)
w3: STN
    ASL
    JNC w4
    XRI 0x1D
w4: CPI lfsr(SEED,144)
    JNZ w3
    CMD1 pos(1,0)
    PRINT "conferindo"
    PTRI r(0)
    LDI SEED
v1: CPN
    JNZ falha
    ASL
    JNC v2
    XRI 0x1D
v2: CPI lfsr(SEED,80)
    JNZ v1
    PTRI cg(0)
v3: CPN
    JNZ falha
    ASL
    JNC v4
    XRI 0x1D
v4: CPI lfsr(SEED,144)
    JNZ v3
ok: CMD1 pos(1,0)
    PRINT "RAM OK!   "
    JMP fim
falha:
    CMD1 pos(1,0)
    PRINT "RAM COM FALHA"
fim:
    CMD1 pos(3,0)
    PRINT "Esc volta"
f1: ESPERA
    CPI 0x1B
    JNZ f1
    LJMP menu

; ================= Banco 0x82: contas da calculadora =================
.bank 0x82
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

; ================= Banco 0x85: preparação do desenho =================
.bank 0x85
d7_inicio:
    CMD1 0x0C
    CLS1
    CMD1 0x40           ; apaga as 8 figuras do LCD principal
d_lp1: PRT 0
    STAT1
    CPI 0
    JNZ d_lp1
    PTRI COPIA          ; e a cópia na RAM (dois blocos de 32)
    LDI 32
d_lp2: STNI 0
    SUI 1
    JNZ d_lp2
    PTRI COPIA2
    LDI 32
d_lp3: STNI 0
    SUI 1
    JNZ d_lp3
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

