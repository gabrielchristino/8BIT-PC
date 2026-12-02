# Rev10 — engenharia, etapa 0

Base: Rev9 integrada e CI commit 69e327a. Não homologada para fabricação.

## Evidências do gerador Rev9
- PC de 16 bits, Flash separadas para opcode e imediato (U14/U15).
- U20/U21 são tabelas ADD/NAND endereçadas por ACC e OPB.
- A16 das quatro Flash aterrado; WE# fixo alto. Não há escrita interna de Flash.
- SRAM CY7C199CN, barramento de dados com escrita postergada.
- Entrada IN possui apenas dois bits sincronizados; seis bits restantes aterrados.
- OUT0..5 são cor; OUT6/7 são sincronismo. RGB332 simultâneo não está implementado nessa interface.
- O gerador associa Flash com sufixo PHE a footprint DIP32: verificar encapsulamento e pinagem reais antes de comprar.

## Decisões Rev10
Protótipo DIP/adaptadores; placa final SOIC quando viável. Sem cartucho. Memória maior somente se custo e compatibilidade justificarem. Não adicionar bancos só para ocupar capacidade. Escrita interna de programa/save requer arquitetura explícita de programação, proteção e execução durante busy; não presumir que a Rev9 suporta isso. Teclado 4x16 sem diodos: definir seleção de colunas e leitura de linhas, debounce e ghosting. RGB332 requer separar sincronismo dos oito bits de cor. Não alterar simultaneamente esses subsistemas.

## Etapa 0
Inventário BOM e pinos a partir da netlist recém-exportada. Comparar datasheets e alternativas DIP/PLCC antes de modificar esquemático. Manter regressão e qualificação estrita. DRC e qualificação permanecem bloqueantes. Nenhum circuito Rev10 aprovado ainda.

## Candidato de CPU e teclado integrado

O projeto [rev10_mainboard.kicad_pro](../hardware/rev10_mainboard/rev10_mainboard.kicad_pro) reúne PC/Flash, barramento e ULA, SRAM, clock/reset e interface ativa do teclado. O gerador usa a Rev9 como referência. O painel de 64 teclas continua em projeto próprio, ligado a J101.

U14.20 e U14.21 expõem OP6 e OP7. OP6 inibe o decodificador legado em U4.5. U107 seleciona sua saída Y1 durante PH3 para a marca KSEL, sob REQ_BLOCK. U9B usa CLK_CAPTURE e RUN_N para produzir KSEL_CLK. A metade U9A continua a gerar PC_CLK. O barramento usa IN0–7 do receptor de teclado nas entradas D3 e D7 dos oito multiplexadores. A entrada PS/2 da Rev9 deixa lugar ao teclado mecânico do candidato. [Pinagem Microchip SST39SF010A, DS20005022F, figura 2-1](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/SST39SF010A-SST39SF020A-SST39SF040-Data-Sheet-DS20005022.pdf) · [TI CD74ACT138, SCHS329C](https://www.ti.com/lit/ds/symlink/cd74act138.pdf)

A netlist de 164 referências passou no ERC local. A auditoria compara os pinos preservados com uma exportação independente da Rev9 e verifica 1.024 combinações de byte, fase e bloqueio. O teclado usa a ROM de ensaio com `--events --tagged-ksel`. O vídeo ainda sai com seis bits de cor e dois de sincronismo, e as Flash de programa continuam protegidas contra escrita. RGB332 com sincronismo independente, armazenamento interno gravável, recursos pendentes de ISA, qualificação e roteamento continuam no roteiro.

## Raster VGA na hierarquia Rev10

A folha Raster VGA conecta FRAME_CLK, PH1, PH3 e POR_N ao raster discreto. Os clocks e reset chegam a ramos locais por U201. Três pontos de teste carregam as saídas registradas com a carga de placa a ser extraída. O ERC e a netlist conferiram 214 referências na placa principal, incluindo os 50 itens do raster, sem alterações nas conexões existentes de DQ, IN e KSEL. O DAC e o conector VGA serão os consumidores das saídas de vídeo no próximo ciclo.

## Saída RGB332 e conector na hierarquia Rev10

A placa principal inclui a folha de saída com U301/U302 para apagamento e U303/U304 para seleção analógica, referência local em U305, proteção e drivers de sincronismo em U306 e DE-15 J301. O footprint customizado e seus furos foram conferidos com ASS 4897 CO rev. 15. O esquema integrado tem 250 referências, incluindo 36 novas da saída. ERC, reprodução, BOM e auditoria local de 512 estados de cor passaram. A placa requer roteamento de retorno, impedâncias e ESD compatíveis com o conector. A triagem elétrica e as pendências estão em REV10_VIDEO.md.
