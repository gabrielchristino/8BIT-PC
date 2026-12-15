"""Screen SRAM ownership transition contracts, not an implemented arbiter."""
from itertools import product
from pathlib import Path
from sys import argv
from xml.etree import ElementTree as ET

MARKER = 'PASS video SRAM turnaround contract screen; electrical qualification BLOCKED'

def audit(path):
    root=ET.parse(path).getroot()
    n={(a.get('ref'),int(a.get('pin'))):net.get('name') for net in root.findall('./nets/net') for a in net.findall('node')}
    for k,v in {('U40',20):'RAM_CE_N',('U40',22):'RAM_OE_N',('U40',27):'RAM_WE_N',('U42',1):'STORE_OE_N',('U46',6):'STORE_OE_N',('U46',8):'RAM_OE_N',('U47',6):'RAM_WE_N',('U51',19):'U51_OE_N',('U51',1):'+5V',('U55',8):'RAM_CE_N'}.items(): assert n[k]==v
    for i,p in enumerate((11,12,13,15,16,17,18,19)):
        assert n['U40',p]==n['U42',19-i]==n['U51',2+i]==f'DQ{i}'
    assert n['U47',11]==n['U47',12]==n['U47',13]=='GND'

def safe(events):
    # Events are abstract times in ns, not gate propagation predictions.
    store_off, video_addr, video_on, pixel, video_off, cpu_addr, cpu_on, we_on, we_off, next_addr=events
    return (store_off<=video_addr<=video_on and video_on+15+15<=pixel
            and pixel<=video_off and video_off+7<=cpu_addr<=cpu_on
            and cpu_addr+12<=we_off and cpu_on<=we_on and we_on+10<=we_off<=next_addr)


def gate_plan(path):
    """Proposed equations; inspect resources rather than assume spare gates."""
    root=ET.parse(path).getroot()
    parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
    nets={net.get('name'):list(net.findall('node')) for net in root.findall('./nets/net')}
    pins={(a.get('ref'),int(a.get('pin'))):name for name,nodes in nets.items() for a in nodes}
    assert parts['U47']=='SN74HCT74N'
    assert pins['U47',11]==pins['U47',12]==pins['U47',13]=='GND'
    # U47B pin 10 PRE# -> +5V; pin 13 CLR# -> qualified run/reset
    # (not selected); pin 11 CLK_SRAM; pin 12 NAND(PH4_N,PH0_N).
    # Pin 9 Q selects video; pin 8 /Q is late video OE#.
    # RAM_OE# = CPU_READ_N AND VIDEO_READ_N.
    # U51_OE# = original U51_OE_N OR Q; original reset gating required.
    # Early version also needs NAND(Q,PH0), no change to U42 or WE#.
    for pin in (8,9):
        name=pins.get(('U47',pin))
        assert name is None or len(nets[name])==1
    free={}
    for kind in ('00','08','32'):
        free[kind]=[]
        for ref,part in parts.items():
            if not any(f'74{family}{kind}' in part for family in ('HC','HCT')):
                continue
            for a,b,y in ((1,2,3),(4,5,6),(9,10,8),(12,13,11)):
                name=pins.get((ref,y))
                if all(pins.get((ref,p)) in ('GND','+5V') for p in (a,b)) and (name is None or len(nets[name])==1):
                    free[kind].append((ref,a,b,y))
    print('Unused tied-input two-input HC/HCT NAND/AND/OR gate inventory:',free)
    print('U47A CLR# existing net:',pins.get(('U47',1)),'U51 OE# original endpoints:',[(a.get('ref'),a.get('pin')) for a in nets['U51_OE_N']])
    print('Late proposal needs one NAND, one AND, one OR; early adds one NAND; actual reuse/reset fanout remains unqualified')


def arbiter(phase, pending, run, cpu_u51, mode='late', mutation=None):
    # U47B D = NAND(PH4_N, PH0_N); Q sampled on CLK_SRAM.
    old=(phase-1)%5
    sel=bool(run and old in (4,0))
    cpu_read=bool(run and not pending and old in (1,2,3))
    store=bool(run and pending and old in (1,2,3))
    we=bool(run and pending and old==1)
    video_read=sel and (mode=='late' or phase==0)
    ram_oe=cpu_read or video_read
    u51=bool(run and cpu_u51 and not sel)
    pixel=bool(run and phase==(2 if mode=='late' else 1))
    if mutation=='u51':u51=bool(run and cpu_u51)
    if mutation=='write':we=bool(run and pending and (old==1 or sel))
    if mutation=='reset':sel=bool(old in (4,0))
    if mutation=='oe':ram_oe=cpu_read or video_read or store
    return sel,ram_oe,store,we,u51,pixel,video_read


def logical(mutation=None):
    count=0
    for mode,phase,pending,run,u51 in product(('early','late'),range(5),range(2),range(2),range(2)):
        sel,oe,store,we,buf,pixel,vr=arbiter(phase,pending,run,u51,mode,mutation)
        assert sel==bool(run and phase in (0,1))
        assert not(oe and store) and not(sel and (store or we or buf))
        assert not we or store
        assert not vr or (sel and oe)
        assert run or not any((sel,oe,store,we,buf,pixel,vr))
        if pixel:
            prev=arbiter((phase-1)%5,pending,run,u51,mode,mutation)
            assert prev[0] and prev[1] and not prev[2]
        count+=1
    return count


def intervals():
    # Event times from a PH0 origin. These are sensitivity inputs, not
    # datasheet bounds for HCT74, gates, or their differential clocks.
    # A same-edge release/enable permits zero minimum on the new driver.
    results={}
    for mode in ('early','late'):
        margins=[]
        capture=50 if mode=='early' else 100
        for q,gate,release,enable,counter,su in product((0,15,30),(0,10,20),(0,15,30),(0,15,30),(37,46,76),(12,15)):
            # Counter launched 50 ns before PH0. Switch SEL->A <=5.3 ns
            # in stated load condition, SRAM tAA15/tOE7/tOHZ7.
            addr=max(q+5.3,counter-50+5.3)
            oe=q+gate
            data=max(addr+15,oe+7)
            setup=capture-data-su
            # CPU->video at PH0: previous store high-Z before address
            # switch/read; previous WE already nominally ended in PH3.
            enter=min(q-release,oe-release)
            # At PH2 CPU may start immediately; conservative proxy
            # requires address settled and SRAM high-Z before CPU use.
            cpu_addr=100+q+5.3
            cpu_drive=100+enable
            # Early releases at PH1; late releases at PH2. Gate delay
            # here is a hypothetical deassertion delay, not guaranteed min.
            ram_hiz=capture+q+gate+7
            exit=min(cpu_drive-ram_hiz,cpu_drive-cpu_addr)
            margins.append((setup,enter,exit))
        results[mode]=(len(margins),sum(min(m)>=0 for m in margins),tuple(round(min(m[i] for m in margins),1) for i in range(3)),tuple(round(max(m[i] for m in margins),1) for i in range(3)))
    return results


def registered_screen(path):
    gate_plan(path)
    assert logical()==80
    for bad in ('u51','write','reset','oe'):
        try:logical(bad)
        except AssertionError:pass
        else:raise AssertionError(bad)
    results=intervals()
    assert results['early'][:2]==(486,32)
    assert results['late'][:2]==(486,36)
    print('80 ideal registered-ownership states; four control mutations rejected')
    print('Hypothetical timing (cases, nonnegative proxy, min/max setup/entry/exit):',results)
    print('Both schedules admit adverse transitions. Pixel hold, actual min/max delays, reset release, RGB selection and write timing remain OPEN; no wired candidate')


def package_screen(path=None):
    # Conditional DIP14 pin plan using existing active-high U51 admission.
    # It is not yet established that such a signal exists on the board.
    from itertools import product
    def nand(a,b): return int(not(a and b))
    def plan(ph4,ph0,read,video,admit,mut=None):
        d=nand(1-ph4,1-ph0)
        temp=nand(1-read,1-video)
        oe=nand(temp,temp)
        buf=nand(admit,1-video)
        if mut=='oe': oe=temp
        if mut=='buf': buf=nand(admit,video)
        if mut=='phase': d=nand(ph4,1-ph0)
        return d,oe,buf
    for mutation in (None,'oe','buf','phase'):
        failures=0
        for ph4,ph0,read,video,admit in product(range(2),repeat=5):
            expected=(ph4|ph0,int(not(read or video)),int(not(admit and not video)))
            failures+=plan(ph4,ph0,read,video,admit,mutation)!=expected
        assert (failures==0)==(mutation is None)
    pins={1:'PH4_N',2:'PH0_N',3:'VIDEO_D',4:'CPU_READ_N',5:'VIDEO_N',6:'READ_ANY',7:'GND',8:'RAM_OE_N',9:'READ_ANY',10:'READ_ANY',11:'U51_OE_N_NEW',12:'U51_ADMIT_HYP',13:'VIDEO_N',14:'+5V'}
    assert set(pins)==set(range(1,15))
    print('32 gate truth combinations; three mutations rejected; four NAND gates only with qualified active-high U51 admission, otherwise five in this mapping')
    if path is not None:
        from xml.etree import ElementTree as ET
        root=ET.parse(path).getroot()
        parts={c.get('ref'):c.findtext('value') for c in root.findall('./components/comp')}
        ns={n.get('name'):list(n.findall('node')) for n in root.findall('./nets/net')}
        p={(a.get('ref'),int(a.get('pin'))):name for name,nodes in ns.items() for a in nodes}
        assert p['U46',8]=='RAM_OE_N' and p['U46',13]==p['U47',1]=='RUN_N'
        assert p['Q51',3]==p['U51',19]==p['R53',2]=='U51_OE_N'
        for ref in ('Q51','R53','U51','U47'):
            print('Resource',ref,parts[ref],[(pin,name,[(a.get('ref'),a.get('pin'),a.get('pinfunction')) for a in ns[name]]) for (r,pin),name in p.items() if r==ref and (ref in ('Q51','R53') or pin in (8,9,10,13,19))])
        print('Conditional new HCT00 pin plan:',pins,'; U51_ADMIT_HYP unresolved; keep original transistor/reset path until equivalent')
    # Independent edge-delay sensitivity for a retimed store/write window.
    # PH2=100, PH3=150, PH4=200, PH0 next=250 ns. Delays 0..30
    # hypothetical, not vendor minima/maxima. Address select at PH2;
    # read data may still drive until video OE# + tOHZ (7 ns).
    for label,store_phase,we_phase,store_end in (('original',100,100,250),('defer_write',100,150,250),('guarded_store',150,150,200),('guarded_end',150,150,250)):
        vals=[]
        for sel,video_off,store_on,store_off,we_on,we_off in product((0,15,30),repeat=6):
            addr=100+sel+5.3
            hiz=100+video_off+7
            start=store_phase+store_on
            end=store_end+store_off
            wstart=we_phase+we_on
            wend=we_phase+50+we_off
            # tAW12, tWP10, tDW8. Assume DQ stable at store enable
            # (optimistic); include no hold credit beyond write end.
            vals.append((start-hiz,wstart-addr,wend-addr-12,wend-wstart-10,wend-start-8,end-wend,250-end))
        good=sum(min(x)>=0 for x in vals)
        print(label,len(vals),good,'nonnegative necessary margins; minima',tuple(round(min(x[i] for x in vals),1) for i in range(7)))
        assert good<len(vals)
    print('No schedule guaranteed: separate address/driver/WE timing, read sampling, data enable settling, hold, RGB and reset remain open')


def main(path):
    audit(path)
    good=(10,20,25,60,70,80,100,110,125,250)
    assert safe(good)
    for i,v in ((0,30),(2,45),(4,55),(5,74),(7,126),(8,255)):
        x=list(good);x[i]=v;assert not safe(x)
    total=passed=0
    for release,select,enable,capture,disable,restore in product((0,10,20,30),(10,20,30),(20,30,40),(50,60,70),(60,70,80),(80,90,100)):
        total+=1;passed+=safe((release,select,enable,capture,disable,restore,100,110,125,250))
    # No timing guarantee from simultaneous phase transitions: late release
    # and early enable/selection are explicitly admitted by this sensitivity.
    assert 0<passed<total
    print(total,'abstract transition schedules;',passed,'satisfy necessary ordering; six negative controls rejected')
    print('U51 direction DQ->MEM_DATA; preserve CPU isolation during video; U47B unused but not an arbiter')
    print('OPEN actual gate delays, address settling, OE/WE/CE, reset, pixel hold, U51 control; no hardware approval')
    registered_screen(path)
    package_screen(path)
    print(MARKER)

if __name__=='__main__':main(Path(argv[1]))
