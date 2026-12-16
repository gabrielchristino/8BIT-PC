# ISA-1 — BOM selecionada (64 CIs, 4 Flash)
Decisão do usuário em 2026-12-15: raster64-discrete-nand é a candidata de primeira montagem, não uma liberação elétrica ou de compra. [Execução #377](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49685639898), SHA técnico 7ace1b3c8f9f985b3305400b3c20eaaabff888cd. Inventory 16948667488 SHA256 0fe84628f9ac510b68121f6003b771758dd2a3568691615dde4fc53978f4e6fc.
 
A [BOM agrupada](REV10_BOM_64_SELECTED.csv) foi cruzada localmente com o XML exportado e a BOM KiCad da mesma execução: 206 referências únicas, 49 grupos por valor/footprint, quantidades e referências idênticas. O script de reprodução [REV10_BOM_64_REPRODUCE.py](REV10_BOM_64_REPRODUCE.py) exige ambos os arquivos originais no diretório do script, lê as referências e gera o CSV. As classificações de compra são triagem manual desta data, não consulta de estoque em tempo real.
 
| Classe | Quantidade instalada |
|---|---:|
| U (CI, inclui supervisor e regulador) | 64 |
| C | 77 |
| R | 39 |
| Q | 9 |
| J | 10 |
| X | 1 |
| TP (pads) | 6 |
| Total de referências | 206 |
 
U: 58 DIP nativos, quatro Flash PLCC32 em soquete, um TO220 e um TO92. 56 lógica HC/HCT (21 HC, 35 HCT), quatro Flash, uma SRAM, um transceptor ABTH na interface SRAM, dois componentes de alimentação. Zero ACT, não equivale a zero outras famílias. 27 reservas opcionais sugeridas (91 U se todas adquiridas; para orçamento reduzir a uma reserva por MPN quando necessário). Quantidades de passivos sem reserva, não cotadas. 
   
Itens externos que precisam de lista separada: matriz 64 teclas e seus diodos/conexões, adaptadores/soquetes PLCC para protoboard, demais soquetes desejados, cabos VGA/conversor, fonte, jumpers, placas, programador, ferramentas. Não considerar 206 como total de compra.
 
Gargalos: Flash U14/U15/U20/U212 (6 unidades com reservas), SRAM U40 (2), U51 ABTH245 (2), X56 HO-13C 20MHz 5V experimental (confirmar SKU). Fabricante/MPN/encapsulamento/tempo/custo entregue/quantidade nacional a confirmar; manter apenas alternativas já qualificadas até nova evidência. HC00 (U21/U29/U221) 3+1, oferta nacional anunciada R$2,50 em Achei Componentes; conferir no checkout. Não comprar ainda. 
   
Gates pendentes: OP5, hold, carga/slew real, SRAM/reset, compatibilidade de níveis, bancada/clock e VGA. Nenhum circuito novo, nenhuma promoção da velocidade, nenhum novo teste repetido na CI.
