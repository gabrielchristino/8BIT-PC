"""Pre-layout interval screening, not a physical delay simulation.
Bounds from rev9_integrated_timing.txt; additional uncertainty is hypothetical.
"""
from itertools import product
def margins(tick, extra, hz, oe, disable):
    return {
        "write_pulse": tick+4-11.5-9-1-extra,
        "write_data_setup": tick+4-11.5-10.5-9-1-extra,
        "read_to_write": 2*tick+4-13-hz-1-extra,
        "write_to_read": 2*tick+3-13-disable-1-extra,
        "read_capture": 2*tick+4-2.5-11.5-oe-5-14.1-1-extra,
        "reset_drain": 2*tick+7-13-1-extra,
    }
base=margins(32,0,7,7,10.5)
expected=[14.5,4,47,42.5,26.9,57]
assert all(abs(a-b)<1e-8 for a,b in zip(base.values(),expected)),base
assert all(v>0 for v in base.values())
assert margins(32,5,7,7,10.5)["write_data_setup"]<0
assert margins(32,0,55,7,10.5)["read_to_write"]<0
assert margins(32,0,7,35,10.5)["read_capture"]<0
print("PASS baseline timing envelope and negative controls")
print("tick_ns,extra_ns,hz_ns,oe_ns,disable_ns,min_margin_ns,limiting_path")
for tick,extra,hz,oe,disable in product((32,40,50,64),(0,1,2,4,5,10),(7,20,54),(7,20,33.9),(10.5,30,53)):
    m=margins(tick,extra,hz,oe,disable)
    key=min(m,key=m.get)
    print(f"{tick},{extra},{hz},{oe},{disable},{m[key]:.2f},{key}")
