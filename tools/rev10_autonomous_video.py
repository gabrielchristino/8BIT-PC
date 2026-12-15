"""Three-package shared-SRAM framebuffer screen; not a wired candidate.
Use the actual 60-IC exported netlist and 4MHz raster image.
"""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS autonomous video address mapping and three-package ownership screen; electrical qualification BLOCKED'


def read(path):
    root=ET.parse(path).getroot()
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    pins={(a.get('ref'),a.get('pinfunction')):n.get('name') for n in root.findall('./nets/net') for a in n.findall('node')}
    return parts,pins


def inspect(parts,pins):
    assert sum(r.startswith('U') for r in parts)==60
    assert all(r not in parts for r in ('U21','U22','U23'))
    assert parts['U40']=='AS7C256C-15PCN'
    assert all(parts[r]=='SN74HC574N' for r in ('U32','U33','U34','U42'))
    for i in range(15):
        net=f'MAR_L{i}' if i<8 else f'MAR_H{i-8}'
        assert pins['U40',f'A{i}']==net
        assert pins['U33' if i<8 else 'U34',f'Q{i%8}']==net
    for i in range(8):
        assert pins['U12' if i<4 else 'U13','ABCD'[i%4]]==f'MAR_H{i}'
        assert pins['U40',f'DQ{i}']==pins['U42',f'Q{i}']==f'DQ{i}'
        assert pins['U32',f'Q{i}']==f'OUT{i}'
    for i in range(7):
        assert pins['U212',f'A{i}']==f'/Raster VGA/H{i}'
    for i in range(1,9):
        assert pins['U212',f'A{i+8}']==f'/Raster VGA/V{i}'
    assert pins['U33','OE#']==pins['U34','OE#']=='GND'
    assert pins['U40','OE#']=='RAM_OE_N' and pins['U40','WE#']=='RAM_WE_N'
    assert pins['U42','OE#']=='STORE_OE_N' and pins['U51','OE#']=='U51_OE_N'
    assert pins['U9','Q1']=='PC_CLK' and pins['U9','D1']=='PC_STEP'
    assert pins['U54','2A']=='PH4' and pins['U54','2Y']=='PC_STEP'
    assert pins['U16','4A']==pins['U105','A3']=='MAR_H7'
    assert pins['U49','1A']==pins['U49','2A']=='PH0_N'
    assert pins['U49','1B']==pins['U49','2B']=='PH4_N'
    assert pins['U49','1C']=='PENDING' and pins['U49','2C']=='PENDING_N'
    assert pins['U32','CLK']=='CLK_OUT' and pins['U42','CLK']=='V_CLK'
    assert pins['U201','A0']=='PH4' and pins['U201','Y0']=='H_CLK'
    assert pins['U301','1A']=='OUT0' and pins['U302','2A']=='OUT5'
    print('60 IC netlist: 15 SRAM address bits; MAR_H[7:0] also drives PC, bit7 drives U16/U105; OUT retained')


def address(h,v,repeat):
    # Direct counter wiring, stride 128, not an adder.
    return h|((v//repeat)<<7)|(0x4000 if repeat==4 else 0)


def mapping(rom,mapper=address):
    assert len(rom)==262144
    visible=[(h,v) for v,h in product(range(525),range(127)) if rom[h|(v<<8)]&128]
    assert len(visible)==48000
    assert all(h<100 and v<480 for h,v in visible)
    for repeat in (2,4):
        pixels={}
        for h,v in visible:
            a=mapper(h,v,repeat)
            assert 0<=a<32768
            logical=(h,v//repeat)
            assert a==(v//repeat)*128+h+(0x4000 if repeat==4 else 0)
            assert pixels.setdefault(a,logical)==logical
        assert len(pixels)==48000//repeat
        print('mapping',100,480//repeat,'pixels',len(pixels),'address range',hex(min(pixels)),hex(max(pixels)))
    assert len(visible)>32768 # one byte per scan position cannot fit
    print('48000 visible positions; 100x240 and 100x120 are exploratory vertical repetition, not equivalent resolution')


def owners(cpu,video,read,write,store,pixel,pc_load):
    # Stable logical state only; physical enable/disable skew not modeled.
    return (not(cpu and video) and not(read and write) and
            (not write or (cpu and store and not video)) and
            (not store or (cpu and not read and not video)) and
            (not read or cpu or video) and
            (not pixel or (video and read and not store)) and
            (not pc_load or (cpu and not video)))


def ownership():
    assert owners(1,0,1,0,0,0,1)
    assert owners(1,0,0,1,1,0,0)
    assert owners(0,1,1,0,0,1,0)
    assert owners(0,0,0,0,0,0,0)
    assert not owners(1,1,1,0,0,0,0)
    assert not owners(0,1,0,1,1,0,0)
    assert not owners(0,1,1,0,0,1,1)
    assert not owners(0,0,1,0,0,0,0)
    # Two octal tri-state raster drivers plus HCT pixel register = 63
    # before extra enable/guard/blanking/mode logic. Disabling both MARs
    # changes the parallel branch data even if bit7 is actively driven.
    mismatch=0
    for y,mar in product(range(120),range(256)):
        video_high=address(0,4*y,4)>>8
        mismatch+=video_high!=mar
    assert mismatch==30600
    print('30720 hypothetical branch/MAR cases, video-address substitution disagrees in',mismatch)
    print('If raster drives only 15 bits MAR_H7 also floats; driving bit7 does not preserve branch or U16/U105 inputs')
    # Nominal five phase control: PH1/2/3 CPU memory windows;
    # PH4 -> PH0 contains PC_CLK derived from PH4. Neither half is a
    # verified video slot. Guards and enable delay are sensitivities.
    good=[]
    for width,enable,guard in product((50,100),(0,15,25,35,45),(10,20,25)):
        # 15ns SRAM + 15ns HCT273 setup proxy + 8ns skew/route proxy.
        slack=width-enable-15-15-8-2*guard
        if slack>=0:good.append((width,enable,guard,slack))
    assert len(good)==7 and all(w==100 for w,*_ in good),good
    print('30 hypothetical video-slot cases,',len(good),'nonnegative; all require both 50ns phases and overlap nominal PC edge')
    print('OPEN enable/disable minima, break-before-make, RAM_OE/WE, U51, reset, MAR_H7 and PC setup/hold; no promotion')


def main(netlist,rom):
    p,n=read(netlist);inspect(p,n);data=rom.read_bytes();mapping(data);ownership()
    for k in (('U40','A14'),('U13','D'),('U33','OE#')):
        try:inspect(p,n|{k:'BAD'})
        except AssertionError:pass
        else:raise AssertionError(('mutation accepted',k))
    try:mapping(data,lambda h,v,r:address(h^1,v,r))
    except AssertionError:pass
    else:raise AssertionError('mapping mutation accepted')
    print('four topology/mapping negative controls rejected')
    print(MARKER)


if __name__=='__main__':main(*(Path(s) for s in argv[1:]))
