"""Replace only the approved Digital ALU LUT cones with netlist-driven HC logic.
The existing independent test data, CPU, PC, reset, SRAM, VGA and keyboard
models stay untouched. Digital is functional, not a propagation-delay test.
"""
import argparse
from pathlib import Path
from hashlib import sha256
from xml.etree import ElementTree as ET
import rev10_discrete_alu as hw

MARKER='PASS Digital discrete HC ALU integrated unchanged-oracle replay; electrical qualification BLOCKED'
ADDR_NAMES=[f'{r}{i}' for r in ('ACC','OPB') for i in range(8)]

def kind(e): return e.findtext('elementName')
def point(e): return tuple(int(e.get(k)) for k in ('x','y'))
def attr(e,key):
    vals=[a[1].text for a in e.findall('./elementAttributes/entry') if a[0].text==key]
    assert len(vals)==1,(kind(e),key)
    return vals[0]

def replace(root,base,candidate,mode,mutant=None):
    hw.audit(base,candidate,mode)
    n=candidate[1];es=root.find('visualElements');ws=root.find('wires')
    tc,=[e for e in es if kind(e)=='Testcase']
    data=tc.find('.//dataString').text
    digest=sha256(data.encode()).hexdigest()
    rows=len(data.strip().splitlines())-1
    initial_roms={point(e.find('pos')):sha256(attr(e,'Data').encode()).hexdigest() for e in es if kind(e)=='ROM'}
    removed=set()
    def take(k,x,y,label=None):
        found=[e for e in es if kind(e)==k and point(e.find('pos'))==(x,y)]
        assert len(found)==1,(k,x,y,len(found))
        e=found[0]
        if label is not None: assert attr(e,'NetName')==label,(k,x,y,label)
        es.remove(e);return e
    def cut(a,b):
        found=[w for w in ws if {point(p) for p in w}=={a,b}]
        assert len(found)==1,(a,b,len(found))
        ws.remove(found[0])
    def el(k,x,y,attrs=()):
        e=ET.SubElement(es,'visualElement');ET.SubElement(e,'elementName').text=k
        a=ET.SubElement(e,'elementAttributes')
        for key,t,val in attrs:
            node=ET.SubElement(a,'entry');ET.SubElement(node,'string').text=key;ET.SubElement(node,t).text=str(val)
        ET.SubElement(e,'pos',x=str(x),y=str(y))
    def wire(x,y,xx,yy):
        assert (x,y)!=(xx,yy) and (x==xx or y==yy)
        w=ET.SubElement(ws,'wire');ET.SubElement(w,'p1',x=str(x),y=str(y));ET.SubElement(w,'p2',x=str(xx),y=str(yy))
    def tap(name,x,y,xx,yy):
        el('Tunnel',x,y,[('NetName','string',name)]);wire(x,y,xx,yy)
    def net(ref,pin):
        q=n[ref,pin][0]
        return {'GND':'ZERO','+5V':'ONE'}.get(q,q)
    def remove_lut(op,j):
        x,y=360+j*620,3600
        a=take('ROM',x+100,y)
        values=bytes(int(v,16) for v in attr(a,'Data').split(','))
        assert attr(a,'AddrBits')=='16' and attr(a,'Bits')=='8' and len(values)==65536
        want=bytes(((i&255)+(i>>8))&255 if op=='ADD' else 255-((i&255)&(i>>8)) for i in range(65536))
        assert values==want,'unexpected original LUT'
        removed.add((x+100,y))
        for k,px,py,v in [('Splitter',x,y,None),('Splitter',x+220,y+20,None),('Tunnel',x+60,y+40,'ONE')]:
            take(k,px,py,v)
        cut((x+20,y),(x+100,y));cut((x+60,y+40),(x+100,y+40));cut((x+160,y+20),(x+220,y+20))
        for i,name in enumerate(ADDR_NAMES):
            h=y+i*20;take('Tunnel',x-40,h,name);cut((x-40,h),(x,h))
        for i in range(8):
            h=y+20+i*20;take('Tunnel',x+280,h,f'{op}{i}');cut((x+280,h),(x+240,h))
            # Deliberately leave the original Out and its tunnel / wire intact.
    remove_lut('NAND',1)
    if mode=='both':remove_lut('ADD',0)
    # Place discrete logic beyond the existing circuit, keeping all old coordinates.
    x0=max(int(e.find('pos').get('x')) for e in es)+600
    for j,ref in enumerate(('U21','U29')):
        for i,(pa,pb,py) in enumerate(hw.NAND_PINS):
            x=x0;y=100+(j*4+i)*120
            broken=mutant=='nand' and (j,i)==(0,0)
            el('And' if broken else 'NAnd',x,y)
            tap(net(ref,pa),x-40,y,x,y);tap(net(ref,pb),x-40,y+40,x,y+40)
            tap(net(ref,py),x+120,y+20,x+(60 if broken else 80),y+20)
    if mode=='both':
        for j,ref in enumerate(('U20','U28')):
            x=x0+700;y=260+j*400
            el('Add',x,y,[('Bits','int',4)])
            for which,(pinlist,h,out_y) in enumerate(((hw.A,y-120,y),(hw.B,y+100,y+20))):
                sx=x-160
                el('Splitter',sx,h,[('Input Splitting','string','1*4'),('Output Splitting','string','4')])
                for i,pin in enumerate(pinlist):
                    ty=h+i*20;tap(net(ref,pin),sx-40,ty,sx,ty)
                mid=x-100+which*40
                wire(sx+20,h,mid,h);wire(mid,h,mid,out_y);wire(mid,out_y,x,out_y)
            ci='ZERO' if mutant=='carry' and j==1 else net(ref,hw.CIN)
            tap(ci,x-40,y+40,x,y+40)
            sx=x+160
            wire(x+60,y,sx,y);el('Splitter',sx,y,[('Input Splitting','string','4'),('Output Splitting','string','1*4')])
            for i,pin in enumerate(hw.S):
                ty=y+i*20;tap(net(ref,pin),sx+80,ty,sx+20,ty)
            if net(ref,hw.COUT) is not None:tap(net(ref,hw.COUT),x+100,y+20,x+60,y+20)
    assert {point(e.find('pos')):sha256(attr(e,'Data').encode()).hexdigest() for e in es if kind(e)=='ROM'}=={k:v for k,v in initial_roms.items() if k not in removed}
    assert sha256(tc.find('.//dataString').text.encode()).hexdigest()==digest
    print(mode,mutant or 'positive',rows,'unchanged test rows; oracle SHA256',digest,'; removed LUTs',len(removed))
    return root

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True);p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--mode',choices=('nand','both'),required=True);p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--mutant',choices=('nand','carry'))
    a=p.parse_args();assert a.mutant!='carry' or a.mode=='both'
    root=replace(ET.parse(a.input).getroot(),hw.read(a.base),hw.read(a.candidate),a.mode,a.mutant)
    ET.indent(root);a.output.parent.mkdir(parents=True,exist_ok=True);ET.ElementTree(root).write(a.output,encoding='utf-8',xml_declaration=True)

if __name__=='__main__':main()
