from pathlib import Path
from collections import defaultdict,Counter
from xml.etree import ElementTree as ET
import csv
p=Path(__file__).parent
root=ET.parse(p/'raster64-discrete-nand-netlist.xml').getroot()
xml={c.get('ref'):(c.findtext('value'),c.findtext('footprint')) for c in root.findall('./components/comp')}
assert len(xml)==206
kicad={}
for row in csv.DictReader(open(p/'raster64-discrete-nand-bom.csv',encoding='utf8')):
    refs=row['Refs'].split(',')
    assert len(refs)==int(row['Qty']) and not row['DNP']
    for ref in refs:
        assert ref not in kicad
        kicad[ref]=(row['Value'],row['Footprint'])
assert kicad==xml
classes={'U':'CI','C':'capacitor','R':'resistor','J':'conector','Q':'transistor','X':'oscilador','TP':'ponto_de_teste'}
groups=defaultdict(list)
for r,(v,f) in xml.items():groups[(classes[r.rstrip('0123456789')],v,f)].append(r)
g=Counter({k:sum(len(rs) for (cls,v,f),rs in groups.items() if cls==k) for k in classes.values()})
assert g=={'CI':64,'capacitor':77,'resistor':39,'conector':10,'transistor':9,'oscilador':1,'ponto_de_teste':6}
assert len(groups)==49
assert sum(len(rs) for (cls,v,f),rs in groups.items() if cls=='CI' and ('74HC' in v))==56
assert {r for r,(v,f) in xml.items() if v=='SST39SF020A-55-4I-NHE'}=={'U14','U15','U20','U212'}
assert {r for r,(v,f) in xml.items() if v=='SN74HC00N'}=={'U21','U29','U221'}
assert not any('74ACT' in v for v,f in xml.values())
result=p/'REV10_BOM_64_SELECTED.csv'
with result.open('w',newline='',encoding='utf8') as f:
    out=csv.writer(f)
    out.writerow(['classe','valor_ou_mpn','footprint','referencias','instalados','reserva_sugerida','quantidade_com_reserva','situacao_compra'])
    for (cls,v,fp),rs in sorted(groups.items(),key=lambda x:(x[0][0]!='CI',x[0][0],x[0][1],x[0][2])):
        n=len(rs)
        reserve=(2 if n>=4 else 1) if cls=='CI' else None
        # Reserve is a planning suggestion, not evidence of stock.
        status='A_COTAR'
        if v in {'SST39SF020A-55-4I-NHE','AS7C256C-15PCN','SN74ABTH245N'}: status='MPN_EXATO_NACIONAL_NAO_CONFIRMADO'
        if v=='HO-13C 20MHz 5V (experimental)': status='COTAR_SKU_COMPLETO_E_QUALIFICAR'
        if v=='SN74HC00N':status='OFERTA_NACIONAL_ANUNCIADA_RECONFIRMAR'
        if cls=='ponto_de_teste':status='PAD_NA_PCB_NAO_COMPRAR_COMO_CI'
        out.writerow([cls,v,fp,' '.join(rs),n,reserve,n+reserve if reserve is not None else '',status])
rows=list(csv.DictReader(result.open()))
assert sum(int(r['instalados']) for r in rows)==206
assert len({ref for r in rows for ref in r['referencias'].split()})==206
assert sum(int(r['instalados']) for r in rows if r['classe']=='CI')==64
print('PASS exact BOM vs netlist 206 unique refs / 49 grouped rows; CI reserves:',sum(int(r['reserva_sugerida']) for r in rows if r['classe']=='CI'), 'total:',sum(int(r['quantidade_com_reserva']) for r in rows if r['classe']=='CI'))
