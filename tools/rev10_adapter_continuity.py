"""Export unpowered assembly checks; no commercial adapter or hardware signoff."""
import argparse
import csv
from pathlib import Path
import xml.etree.ElementTree as ET

FLASH = ('U14', 'U15', 'U20', 'U21', 'U212')
MODULE = {'U58','X56','R3','R5','J8','C56','C58','C62'}
HEADER = ('+5V','GND','+3V3','GND','CLK_EXT','GND',
          'CLK_31M25','GND','CLK_CAPTURE','GND','CLK_SRAM','GND')
VGA = ((301,1,'RED',6),(302,2,'GREEN',7),(303,3,'BLUE',8),
       (304,13,'HSYNC',10),(305,14,'VSYNC',10))
MARKER = 'PASS assembly continuity plan 160 Flash contacts 12 clock contacts 10 TVS paths 5 VGA NC six negatives; physical qualification BLOCKED'


def read(path):
    root = ET.parse(path).getroot()
    parts = {c.get('ref'): (c.findtext('value'), c.findtext('footprint'))
             for c in root.findall('./components/comp')}
    pins = {}
    for net in root.findall('./nets/net'):
        for node in net.findall('node'):
            key = node.get('ref'), node.get('pin')
            assert key not in pins
            pins[key] = (node.get('pinfunction'), net.get('name'))
    return parts, pins


def rows(board, header=HEADER):
    parts, pins = board
    assert len(parts) == 212 and sum(r.startswith('U') for r in parts) == 63
    assert {r for r, (v,f) in parts.items() if f == 'Package_LCC:PLCC-32_THT-Socket'} == set(FLASH)
    result = []
    for r in FLASH:
        assert parts[r][0] == 'SST39SF020A-55-4I-NHE'
        assert {p for ref,p in pins if ref == r} == {str(i) for i in range(1,33)}
        assert pins[r,'16'] == ('VSS','GND') and pins[r,'32'] == ('VDD','+5V')
        assert pins[r,'1'][0] == 'NC' and pins[r,'1'][1].startswith('unconnected-')
        for i in range(1,33):
            function, net = pins[r,str(i)]
            result.append(('Flash empty carrier', f'{r}.socket.{i}', f'{r}.P{i:02}', function, net, 'continuity'))
    assert header == HEADER
    local = {k:v[1] for k,v in pins.items() if k[0] in MODULE}
    external = {v[1] for k,v in pins.items() if k[0] not in MODULE}
    assert set(local.values()) & external == set(header)
    anchors = {'+5V':('U58','11'), '+3V3':('X56','4'), 'GND':('U58','1'),
               'CLK_EXT':('J8','3'), 'CLK_31M25':('U58','16'),
               'CLK_CAPTURE':('U58','3'), 'CLK_SRAM':('U58','6')}
    for i, net in enumerate(header, 1):
        ref,pin = anchors[net]
        assert local[ref,pin] == net
        result.append(('Clock bare module', f'H.{i}', f'{ref}.pad.{pin}', pins[ref,pin][0], net, 'continuity'))
    for d,pin,name,ret in VGA:
        r = f'D{d}'
        assert parts[r] == ('TPD1E05U06DYAR','Diode_SMD:D_SOD-523')
        net = '/Saída VGA RGB332/VGA_' + name
        assert pins[r,'1'] == ('IO',net) and pins['J301',str(pin)] == (name,net)
        assert pins[r,'2'] == ('GND','GND') and pins['J301',str(ret)][1] == 'GND'
        result.append(('VGA bare carrier', f'{r}.pad.1', f'J301.{pin}', name, net, 'continuity'))
        result.append(('VGA bare carrier', f'{r}.pad.2', f'J301.{ret}', 'return', 'GND', 'continuity'))
    for pin in (4,9,11,12,15):
        function,net = pins['J301',str(pin)]
        assert net.startswith('unconnected-')
        assert sum(v[1] == net for v in pins.values()) == 1
        result.append(('VGA bare carrier', f'J301.{pin}', 'all other contacts', function, net, 'isolation'))
    assert len(result) == 187 and len(set(result)) == 187
    return result


def selftest(board):
    p,n = board
    for b,h in (((p,n|{('U14','32'):('VDD','GND')}),HEADER),
                ((p,n|{('U15','1'):('NC','GND')}),HEADER),
                ((p,n|{('U58','16'):('1Y1','CLK_CAPTURE')}),HEADER),
                (board,HEADER[:1]+('+5V',)+HEADER[2:]),
                ((p,n|{('D303','1'):n['D302','1']}),HEADER),
                ((p,n|{('J301','9'):('DDC','+5V')}),HEADER)):
        try:
            rows(b,h)
        except AssertionError:
            pass
        else:
            raise AssertionError('invalid assembly contract accepted')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('netlist',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    board = read(args.netlist)
    checks = rows(board)
    selftest(board)
    with args.output.open('w',encoding='utf-8',newline='') as f:
        w = csv.writer(f)
        w.writerow(['fixture','contact_a','contact_b','function','board_net','expected','observed','evidence'])
        w.writerows((*row,'','') for row in checks)
    print('P01..P32 are proposed logical labels, not a commercial DIP pin map.')
    print('Bare carriers only, disconnected and unpowered; verify orientation and unintended shorts separately.')
    print(MARKER)


if __name__ == '__main__':
    main()
