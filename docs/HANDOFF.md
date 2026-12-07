# ISA-1 — próxima rodada
2026-12-07 | rev10/development
#201 SHA ad63b0008a2a0c6af0afca0e3477c8024954d34f run 47792706270: regressão completa aprovada, inventory 146538769047, HC_SCREEN e cinco negativos buffer aprovados; CI_STATUS publicado 52b5bdb.
SHA técnico 3a889e61705d24fb1306076e957237507d116378 #202 run 47809054293 in_progress: triagem U202 reset VGA 6,25MHz, HC/HCT74 DIP14; sample PH0 skew21 ACT +12ns, HCT -10ns, HC -19ns; HCT PH4 +22ns para próxima PH2, mas coincide com contagem, precisa prova startup/min delay. Quatro novos negativos. Sem substituição promovida.
## Próxima ação
Conferir CI pelo SHA e log raster67-hct-audit/U202. Investigar PH4 reset com startup/hold/carga e outros caminhos lentos (U101 KSEL, lógica não crítica); contadores PC/VGA exigem orçamento da ROM/cascata. U102 não promovido (MAR negativo), não reduzir frequência/recursos. Flash VGA55ns/RGB332/proteções preservadas; consolidar fornecedores e reservas.
## Limites
67 referência funcional, 51 DIP candidato de conectividade, teto72, 62 exploratório; fabricação BLOCKED.
