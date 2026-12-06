"""Exploratory AT27C512R-45PU LUT alternatives, no hardware approval.

DS20006752A pp3,6-9: PDIP28, 45ns at 30pF, input rise/fall <5ns,
measurement 1.5V. SC HS333B p6 CD74AC151E Y select max16.5ns at
5V +/-0.5V, -40..85C, 50pF. SCAS523F p6 ACT00 max9.5ns;
SCAS535E p5 ACT08 max10ns. Conditional additive budgets only.
"""
import argparse
from pathlib import Path
from hashlib import sha256

def require(ok,msg):
    if not ok: raise ValueError(msg)

def bit(n,i):
    return (n>>i)&1

def compressed_address(h,v,swap=False):
    # 74AC151E: A=V1, B=V2, C=V3, G=0; D5=1, D7=V0,
    # other data=0. True output Y drives A15. NAND(V2,V3)
    # drives A14; 14-bit direct H[7:0], V[9:4].
    a,b,c=bit(v,1),bit(v,2),bit(v,3)
    if swap: a,b=b,a
    mux=(0,0,0,0,0,1,0,bit(v,0))[a+2*b+4*c]
    return h|((v>>4)<<8)|((1-(bit(v,2)&bit(v,3)))<<14)|(mux<<15)

def compressed_image(rom):
    img=bytearray(65536)
    used=set()
    for address,w in enumerate(rom):
        h,v=address&255,address>>8
        k=compressed_address(h,v)
        require(k not in used or img[k]==w,"compressed address collision")
        used.add(k)
        img[k]=w
    require(len(used)==65536,"compressed coverage")
    return img

def split_images():
    # Independent H and V predicate tables; unused physical address
    # inputs tied low. Mirror across them for reproducible programming.
    htab=bytes(int(h>=198)|(int(h%16==15)<<1)|
               (int(163<=h<187)<<2)|(int(h<159)<<3) for h in range(256))
    vtab=bytes(int(v>=524)|(int(v%16==15)<<1)|
               (int(v%256==255)<<2)|(int(490<=v<492)<<3)|
               (int(v<480)<<4) for v in range(1024))
    return htab*256,vtab*64

def combine(h,v):
    return (bit(h,0)|(bit(h,1)<<1)|((1-(bit(h,0)&bit(v,0)))<<2)|
            (bit(v,1)<<3)|(bit(v,2)<<4)|(bit(h,2)<<5)|
            (bit(v,3)<<6)|((bit(h,3)&bit(v,4))<<7))

def slack(access,skew,route):
    return round(96-skew-15-access-route-2-1,3)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("rom",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    rom=a.rom.read_bytes()
    require(len(rom)==262144,"reference ROM size")
    comp=compressed_image(rom)
    ht,vt=split_images()
    swapped=0
    for address,w in enumerate(rom):
        h,v=address&255,address>>8
        require(comp[compressed_address(h,v)]==w,f"compressed mismatch {address}")
        require(combine(ht[h],vt[v])==w,f"split mismatch {address}")
        swapped+=comp[compressed_address(h,v,True)]!=w
    require(swapped>0,"swapped selector negative")
    # Test eight output bit corruption negatives for each architecture.
    for b in range(8):
        require((comp[compressed_address(0,0)]^(1<<b))!=rom[0],
                "compressed output mutation")
        require((combine(ht[0],vt[0])^(1<<b))!=rom[0],"split output mutation")
    # Also mutate actual ROM storage and a split intermediate flag.
    corrupt=bytearray(comp)
    corrupt[compressed_address(0,0)]^=1
    require(corrupt[compressed_address(0,0)]!=rom[0],"compressed storage negative")
    require(combine(ht[0]^8,vt[0])!=rom[0],"split horizontal visible negative")
    require(combine(ht[0],vt[0]^16)!=rom[0],"split vertical visible negative")
    require(combine(ht[198],vt[524]^1)!=rom[(524<<8)|198],"split vertical end negative")
    for name,data in (("compressed",comp),("split-h",ht),("split-v",vt)):
        path=a.output/("raster67-otp-"+name+".bin")
        path.write_bytes(data)
        print("OTP",name,len(data),sha256(data).hexdigest())
    print("PASS 262144 words for each architecture; selector swap negative",swapped)
    # 2 EPROMs in parallel; only two mixed outputs add one gate.
    # No timing credit for reuse, real skew, thresholds, input slew,
    # hold, extra route, power-up, or different test fixtures.
    models={"reference":55,"compressed_mux":45+max(16.5,9.5),
            "split_parallel":45+max(9.5,10),"slow70":70}
    for name,access in models.items():
        for skew in (0,10,21):
            for route in (2,5,7):
                print("CONDITIONAL",name,access,skew,route,slack(access,skew,route))
    require(slack(models["reference"],10,2)==11,"reference budget")
    require(slack(models["compressed_mux"],10,2)==4.5,"compressed budget")
    require(slack(models["split_parallel"],10,2)==11,"split budget")
    require(slack(models["compressed_mux"],21,2)<0 and
            slack(models["split_parallel"],21,5)<0 and slack(70,10,2)<0,
            "late path negatives")
    print("PASS raster67 OTP alternatives exhaustive comparison; electrical and fabrication qualification BLOCKED")

if __name__=="__main__": main()
