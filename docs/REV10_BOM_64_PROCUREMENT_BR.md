# Levantamento de compra — ISA-1 64 CIs
Atualizado em 2026-12-15, base #377. Estoques e preços anunciados na consulta web, sem checkout ou compra. Quantidade instalada + reservas sugeridas conforme BOM. Não substituir MPN por sufixo/encapsulamento/família sem evidência.

| Ref | MPN | Qtd instalada + reserva | Tipo de oferta | Preço anunciado | Fonte | Decisão |
|---|---|---:|---|---|---|---|
| U51 | SN74ABTH245N Texas DIP20 | 1+1 | Importação, 780 anunciadas | US$2,11/un | [DigiKey Brasil](https://www.digikey.com.br/pt/products/detail/texas-instruments/SN74ABTH245N/375856) | Manter candidata; estoque nacional não confirmado; comparar entrega consolidada |
| U51 alternativa | SN74HCT245N Texas DIP20 | 1+1 se qualificada | Nacional, 25 anunciadas | R$4,86 Pix; R$5,40 nominal | [Mult Comercial](https://www.multcomercial.com.br/circuito-integrado-sn74hct245n-dip-20-cod-loja-1489-texas.html) | Não aprovada como substituta direta: sem bus-hold/Ioff equivalentes e atraso maior |

U51 recebe SRAM em DQ e entrega MEM_DATA aos HCT153. ABTH245 garante retenção integrada e proteção de alimentação parcial sob condições específicas (TI SCBS663D); HCT245 requer tratamento dos estados de barramento inativo e análise de alimentação e temporização (TI SCLS020H). Vínculos de pinos verificados em XML #377; ver HANDOFF. Não iniciar compra nem alterar esquemáticos por esta triagem. 
