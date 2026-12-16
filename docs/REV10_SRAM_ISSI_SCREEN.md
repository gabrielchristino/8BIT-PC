# ISA-1 — triagem diferencial de SRAM nacional (U40, #377)

2026-12-16. Manter circuito de 64 CIs raster64-discrete-nand selecionado. A ISSI IS61C256AH-15N é candidata **condicional** à reposição socket DIP28 da Alliance AS7C256C-15PCN; não aprovada eletricamente nem confirmada a compra. Nenhuma alteração de esquema/ROM/RTL, frequência, proteções ou BOM instalada.

## Evidência e método

Artefato inventory 16948667488 de [#377](https://github.com/gabrielchristino/8BIT-PC/actions/runs/49685639898), SHA técnico 7ace1b3c8f9f985b3305400b3c20eaaabff888cd, baixado novamente. ZIP SHA256 0fe84628f9ac510b68121f6003b771758dd2a3568691615dde4fc53978f4e6fc, XML SHA256 198f53bc1d46a9a7c58263b2a8da7a02bb9d49f66d5a959096756885a9b77f1d. Script [rev10_sram_issi_screen.py](examples/rev10_sram_issi_screen.py) executado localmente (py_compile e execução sobre XML real). Usa envelopes já registrados em [REV10_BOM_64_PROCUREMENT_BR.md](REV10_BOM_64_PROCUREMENT_BR.md), Alliance Rev1.0 June 2024 e ISSI SR020-10 24/05/1999. Não são medições e condições de fixture dos fabricantes diferem. Não foi feita nova pesquisa comercial.

Comando: python3 docs/examples/rev10_sram_issi_screen.py raster64-discrete-nand-netlist.xml

- Confere todos 28 pinos U40, 15 endereços MAR_L/H, 8 DQ com exatamente U40/U42/U51, donos exclusivos CE/OE/WE por U55/U46/U47, alimentação, HCT/HC atuantes e reset RUN_N/POWER_GOOD_N. Seis mutações de topologia rejeitadas.
- Reutiliza contrato lógico do Digital SRAM control: AND3 PH0_N, PH4_N e PENDING ou PENDING_N (U49); WE_WINDOW_D PENDING e PH1 (U48); captura U46/U47 CLK_SRAM. 20 combinações fase/pending/run; ambas transições de posse testadas. Em amostragem ideal PH1/2/3 ativa leitura OU STORE, WE só PH1 do estado amostrado numa escrita; PH4/0 ambos desligados (intervalo nominal de 2 períodos para handover). Isso não prova setup/hold dos próprios controles ou atraso real; não extrapolar para reset assíncrono.
- Não reexecuta RTL/CI nem a referência histórica Rev9 de 32ns; análise diferencial usa 50ns de fase da candidata atual, mantendo o mesmo hardware externo.

| Parâmetro de datasheet (ns) | Alliance | ISSI | Efeito |
|---|---:|---:|---|
| A/CE→dados (máx) | 15 | 15 | sem aumento |
| OE→dados (máx) | 7 | 7 | sem aumento |
| OE→Hi-Z (máx) | 7 | 7 | igual |
| CE→Hi-Z (máx) | 7 | 8 | +1 ns em desabilitação por CE |
| CE→Low-Z (mín) | 4 | 3 | saída pode conduzir 1 ns antes |
| Hold de saída (mín) | 3 | 2 | perde 1 ns |
| WE→Low-Z (mín, quando OE permite drive) | 4 | 0 | não creditar 4 ns de guarda |
| WE→Hi-Z (máx) | 8 | 7 | diferença de 1 ns, não usar como garantia de fixture |
| Setup dos dados para fim de escrita (mín) | 8 | 9 | +1 ns necessário |
| Pulso WE de referência (mín) | 10 | 10 | igual |

## Sensibilidade normal, não STA

Janela de 50ns, reserva ilustrativa de 1ns, intervalo de handover 100ns e atrasos de evento [lo..hi] hipotéticos. Comparar MPNs sem alterar hipóteses comuns. STORE pressupõe dado latched e estável antes do enable; tempo adicional até dados válidos e high-Z do HC574 são proxies, não valores garantidos. SRAM OE→Low-Z sem crédito mínimo.

| Atraso de evento (ns) | Proxy STORE válido/desativação (ns) | Margem pulso WE (ambos) | Setup escrito Alliance → ISSI | Handover read→store/store→read (ambos) |
|---|---:|---:|---:|---|
| 3–14 (proxy histórico) | 10 | +28 | +20 → +19 | +81/+78 |
| 3–14 | 20 | +28 | +10 → +9 | +81/+68 |
| 0–25 | 10 | +14 | +6 → +5 | +67/+64 |
| 0–25 | 20 | +14 | −4 → −5 | +67/+54 |
| 0–45 | 35 | −6 | −39 → −40 | +47/+19 |

9 cenários; negativo de fronteira verifica que +1ns na referência vira 0ns com ISSI, cenário estressado negativo continua negativo. O valor 0 não dá crédito de margem positiva. Não somar margens de blocos diferentes nem concluir que o circuito falha ou passa fisicamente pelo proxy.

Gates para medição: validar setup de dados no pino U40 antes de fim de escrita (>=9ns para ISSI nas condições aplicáveis; com reserva ilustrativa de 1ns, exigir >10ns), pulso, address/setup/hold, andamento /OE, /WE, CE e DQ, ausência de sobreposição U42/U40 e hold após mudança de MAR. CE pode liberar até 1ns depois e habilitar 1ns antes; não creditar atraso WE→driver quando OE permite. Operação ideal normal OE alto durante WE, mas reset assíncrono, glitches e margens reais continuam abertos. Corrente/PDN: envelopes registrados 140→145mA fMAX sem carga, diferença nominal 5mA sob condições distintas, não estimativa de consumo real. U51 ABTH segue inalterado, sem aprovação de alternativa. Não tratar reset como garantia de preservação de escrita interrompida.

## Decisão

A ISSI de 15ns não adiciona atraso máximo de leitura nos parâmetros comparados; não há necessidade demonstrada de redesenhar por causa dela. A diferença normal de setup de escrita é 1ns, mas a fronteira pode importar; retenção/controle e proteção no reset exigem comprovação. **Priorizar confirmação de oferta nacional, autenticidade, sufixo -15N e 2 unidades**, sem aceitar 20/70ns automaticamente. Manter Alliance como MPN da netlist/BOM até gates aplicáveis; somente uma SRAM U40, uma reserva. Não fazer compra pela mera existência de anúncio. Próximo passo focado: avaliar Flash nacional 040-70 em variante apenas se oferta/MPN confirmado, preservar 020A-55 como referência, depois U51, sem reabrir ULA ou vídeo. Sem CI redundante por triagem local documental.
