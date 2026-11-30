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
