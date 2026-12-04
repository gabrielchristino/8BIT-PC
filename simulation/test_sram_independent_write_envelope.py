"""Independent reference-load pin-event envelope, not physical signoff.
CY7C199CN 001-06435 Rev *J pp8/10 Fig5; ACT74/ACT574 ranges from
rev9_integrated_timing.txt and test_direct_store.py. Route allocations
are hypothetical. No analog/PVT/load extraction or D-input proof.
"""
from itertools import product

def margins(oe,fall,rise,on,off,hz,ro,rd,rf,rr,ra,capture,q,addrq,close,read):
    # FRAME of write cycle is zero; independent U46/U47 CP->/Q.
    start=64+fall+rf
    end=96+rise+rr
    enable=64+oe+ro
    ready=capture-160+q+rd
    valid=max(enable,ready)+on+rd
    prev_off=close+hz+ro+rd
    cpu_off=160+close+off+ro+rd
    ram_on=224+read
    addr=-7+ra
    next_addr=128+addrq
    return {
      "write_pulse":end-start-10,
      "data_setup":end-valid-10,
      "addr_setup_start":start-addr-1,
      "addr_setup_end":end-addr-11,
      "addr_hold":next_addr-end-1,
      "addr_cycle":next_addr-addr-16,
      "data_hold":133.5-end-1,
      "read_to_write":enable-prev_off-1,
      "write_to_read":ram_on-cpu_off-1,
      "store_ready_before_enable":enable-ready-1,
    }

def main():
    ranges=((3,11.5),(3,11.5),(4,13),(0,10),(0,11.5),(0,7),
            (0,1),(0,1),(0,1),(0,1),(0,1),(133.5,156),(0,12),
            (5.5,15),(3,13),(3,11.5))
    minima={}
    for p in product(*ranges):
        for k,v in margins(*p).items():
            if k not in minima or v<minima[k][0]: minima[k]=(v,p)
    assert len(minima)==10 and all(v>=0 for v,_ in minima.values()),minima
    assert minima["data_setup"][0]==2.5,minima
    print("PASS",2**len(ranges),"independent endpoint combinations")
    for k,(v,p) in minima.items(): print(k,v,"ns conditional",p)
    for i,value,key in ((3,15,"data_setup"),(7,5,"data_setup"),
                        (5,80,"read_to_write"),(4,80,"write_to_read"),
                        (13,-40,"addr_hold"),(11,240,"store_ready_before_enable"),
                        (1,30,"write_pulse")):
        p=list(minima[key][1]);p[i]=value
        result=margins(*p)[key]
        assert result<0,(key,result)
        print("PASS independent delay negative",key,result)
    print("OPEN: conditional 1ns route allocations and reference loads only; U42 capture hold remains unqualified")
if __name__=="__main__": main()
