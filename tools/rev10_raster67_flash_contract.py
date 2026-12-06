"""Raster67 Flash provisioning/footprint and startup contract, NOT signoff.

Source: repository's DS20005022C pinout and 100us power-up-to-read
requirement. Check the actual exported XML and installed KiCad footprint.
A successful synthetic readback comparison is not physical programming.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from verify_rev9_integrated import read,require
from rev10_flags_clock_reset_audit import branch
from rev10_spare_inventory import nc

MODEL="SST39SF020A-55-4I-NHE"
FOOTPRINT="Package_LCC:PLCC-32_11.4x14.0mm_P1.27mm"
SIZE=1<<18
WAIT_NS=100_000
ADDR=(12,11,10,9,8,7,6,5,27,26,23,25,4,28,29,3,2,30)
DATA=(13,14,15,17,18,19,20,21)

def package(pads):
    numbers=re.findall(r'\(pad\s+"(\d+)"\s+smd\s',pads)
    require(sorted(map(int,numbers))==list(range(1,33)),"PLCC32 SMD pad numbers")
    require(len(re.findall(r'\(pad\s+',pads))==32,"unexpected PLCC pad count")

def geometry(text):
    # Nominal KiCad land pattern, front/top view; not a tolerance stack.
    # Pin 1 is top centre, numbering runs counterclockwise.
    pattern = (r'\(pad\s+"?(\d+)"?\s+smd\s+\S+\s*'
               r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)\s*'
               r'\(size\s+([\d.]+)\s+([\d.]+)\)\s*'
               r'\(layers\s+([^)]*)\)')
    records = re.findall(pattern, text)
    require(len(records) == 32, "PLCC geometry records")
    expected = {}
    for i in range(1, 5): expected[i] = (-(i-1)*1.27, -6.8375, .6, 1.475)
    for i in range(5, 14): expected[i] = (-5.5625, (i-9)*1.27, 1.475, .6)
    for i in range(14, 21): expected[i] = ((i-17)*1.27, 6.8375, .6, 1.475)
    for i in range(21, 30): expected[i] = (5.5625, (25-i)*1.27, 1.475, .6)
    for i in range(30, 33): expected[i] = ((33-i)*1.27, -6.8375, .6, 1.475)
    require({int(r[0]) for r in records} == set(expected), "PLCC geometry pin set")
    for number, x, y, angle, width, height, layers in records:
        i = int(number)
        require(float(angle or 0) % 180 == 0, f"PLCC pad {i} rotation")
        require(all(abs(a-b) <= .01 for a,b in zip(map(float,(x,y,width,height)),expected[i])),
                f"PLCC pad {i} geometry")
        require(set(layers.replace('"','').split()) == {"F.Cu","F.Paste","F.Mask"},
                f"PLCC pad {i} layers")
    return {int(r[0]): tuple(map(float,(r[1],r[2]))) for r in records}

def courtyard_points(text):
    points=[]
    for chunk in re.split(r'(?=\(fp_[a-z_]+\b|\(pad\s)',text):
        if not chunk.startswith('(fp_line') or not re.search(r'\(layer\s+"?F\.CrtYd"?\s*\)',chunk):
            continue
        for kind in ('start','end'):
            m=re.search(r'\('+kind+r'\s+([-\d.]+)\s+([-\d.]+)\s*\)',chunk)
            require(m is not None,'PLCC courtyard endpoint')
            points.append(tuple(map(float,m.groups())))
    require(len(points)>=8,'PLCC courtyard lines')
    return points

def mechanical_screen(centres,points):
    # DS20005022C p25 Fig20 NH: dimensions in inches, top view.
    # This is an axis-projection screen, NOT a J-lead solder joint model.
    inch=25.4
    overall_min=(.485*inch,.585*inch)
    overall_max=(.495*inch,.595*inch)
    body_max=(.453*inch,.553*inch)
    mold_flash=.008*inch
    lead_width_max=.032*inch
    pitch=.050*inch
    require(abs(pitch-1.27)<1e-9,'PLCC datasheet pitch')
    axes=[]
    for axis,pair in enumerate(((9,25),(1,17))):
        lo,hi=sorted(centres[p][axis] for p in pair)
        radius=min(-lo,hi)
        c_lo=min(p[axis] for p in points)
        c_hi=max(p[axis] for p in points)
        envelope=max(overall_max[axis]/2,body_max[axis]/2+mold_flash)
        clearance=min(-c_lo,c_hi)-envelope
        require(clearance>0,'PLCC courtyard axis clearance')
        # Prior geometry screen allows 0.01 mm pad-size deviation.
        half_pad=1.475/2
        reach=overall_min[axis]/2-(max(-lo,hi)-half_pad+.005)
        require(reach>0,'PLCC pad radial projection')
        toe=radius+half_pad-overall_max[axis]/2
        axes.append({'courtyard_axis_clearance_mm':round(clearance,6),
                     'nominal_outer_pad_extension_mm':round(toe,6),
                     'outer_pad_extension_with_size_screen_mm':round(toe-.005,6),
                     'radial_projection_mm':round(reach,6)})
    return {'axes_xy':axes,'pitch_mm':pitch,'lead_width_max_mm':lead_width_max,
            'nominal_pad_tangential_width_mm':.6,'coplanarity_max_mm':.004*inch,
            'physical_solder_joint_verified':False}

def topology(data):
    parts,pins,drivers=data
    require(sum(r.startswith("U") for r in parts)==67,"IC budget")
    require(parts["U212"]==MODEL,"Flash model")
    for i,p in enumerate(ADDR):
        sig=f"H{i}" if i<8 else f"V{i-8}"
        require(pins["U212",p].split("/")[-1]==sig,f"Flash address A{i}")
    for i,p in enumerate(DATA):
        require(pins["U212",p].split("/")[-1]==f"LUT_D{i}",f"Flash data D{i}")
    for p,n in {16:"GND",32:"+5V",22:"GND",24:"GND",31:"+5V"}.items():
        require(pins["U212",p]==n,f"Flash power/control {p}")
    require(nc(pins.get(("U212",1))),"Flash NC pin 1")
    # U59 is a provisional part, not an approved physical supervisor.
    require(parts["U59"]=="MCP100T-475I/TT","supervisor candidate drift")
    require(parts["U55"]=="SN74ACT74D","POR synchronizer model")
    for sig,src,sinks in (
        ("POWER_GOOD_N",("U59",1),{("U55",1),("U55",13)}),
        ("POR_STAGE",("U55",5),{("U55",12)}),
    ):
        d,ps,_,_=branch(data,sig)
        require(d=={src} and ps==sinks,f"startup chain {sig}")
    for p,n in {2:"+5V",3:"CLK_SRAM",4:"+5V",10:"+5V",11:"CLK_CAPTURE"}.items():
        require(pins["U55",p].split("/")[-1]==n,f"POR pin {p}")
    require(pins["U59",2]=="+5V" and pins["U59",3]=="GND","supervisor supply")
    d,ps,_,_=branch(data,"POR_N")
    require(d=={("U55",9)} and {("U202",1),("U202",13)}<=ps,"raster POR source")

def readback(expected,observed):
    require(len(expected)==SIZE and len(observed)==SIZE,"Flash image/readback length")
    for i,(a,b) in enumerate(zip(expected,observed,strict=True)):
        require(a==b,f"readback mismatch at 0x{i:05x}: {a:02x} != {b:02x}")
    return hashlib.sha256(expected).hexdigest()

def first_use_margin(rail_valid_ns,por_release_ns):
    # Conservatively credit zero extra time from POR to first use; the
    # physical part is read-enabled continuously, so this checks only
    # the earliest permitted *use* of its output, not CE/OE sequencing.
    return por_release_ns-rail_valid_ns-WAIT_NS

# Microchip DS11187F pp1,2,7,9: SOT-23, industrial range.
# Same numbered pins as the historical corrected D bondout.
# tRPU is specified 150..700 ms, tRPD 10 us is TYPICAL only.
SUPERVISOR_PINS={1:"POWER_GOOD_N",2:"+5V",3:"GND"}
SUPERVISOR_TRIP_MV=(4500,4750)
SUPERVISOR_DELAY_US=(150_000,700_000)

def supervisor_footprint_screen(text):
    # DS11187F p8: straight leads 0.050in pitch; B <= 0.022in,
    # c <= 0.020in. Conservative rectangular cross section.
    # A circular finished hole must clear the diagonal, not just B.
    pattern=(r'\(pad\s+"?(\d+)"?\s+thru_hole\s+(\S+)\s*'
             r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)\s*'
             r'\(size\s+([\d.]+)\s+([\d.]+)\)\s*'
             r'\(drill\s+([\d.]+)\)\s*\(layers\s+([^)]*)\)')
    pads=re.findall(pattern,text)
    require(len(pads)==3 and {int(p[0]) for p in pads}=={1,2,3},
            "U59 plated pad set")
    require(len(re.findall(r'\(pad\s+',text))==3,"U59 unexpected pads")
    diagonal=((.022*25.4)**2+(.020*25.4)**2)**.5
    results=[]
    shapes={}
    for n,shape,x,y,angle,w,h,drill,layers in sorted(pads,key=lambda p:int(p[0])):
        i=int(n)
        x,y,w,h,drill=map(float,(x,y,w,h,drill))
        require(abs(x-(i-1)*1.27)<=.001 and abs(y)<=.001,
                f"U59 pin {i} pitch/order")
        require(float(angle or 0)%180==0,f"U59 pin {i} rotation")
        require(set(layers.replace('"','').split())=={"*.Cu","*.Mask"},
                f"U59 pin {i} plated layers")
        require(0<drill<min(w,h),f"U59 pin {i} drill")
        shapes[i]=shape
        results.append({"pin":i,"drill_mm":drill,"pad_width_mm":w,
                        "nominal_diagonal_clearance_mm":round(drill-diagonal,6),
                        "nominal_annular_ring_mm":round((min(w,h)-drill)/2,6)})
    require(shapes[1] in ("rect","roundrect") and
            shapes[2]==shapes[3] and shapes[1]!=shapes[2],"U59 pin1 pad marker")
    # Candidate values are design sensitivity only. Neither finished-hole
    # tolerance nor registration/annular ring capability is selected.
    alternatives=[]
    for hole in (.75,.80,.85,.90):
        for tolerance in (0,.05):
            alternatives.append({"nominal_hole_mm":hole,
                "hypothetical_negative_tolerance_mm":tolerance,
                "worst_case_clearance_mm":round(hole-tolerance-diagonal,6),
                "nominal_ring_at_1_05mm_pad_mm":round((1.05-hole)/2,6)})
    return {"lead_diagonal_max_mm":round(diagonal,6),"pads":results,
            "nominal_diagonal_clearance_positive":all(
                p["nominal_diagonal_clearance_mm"]>0 for p in results),
            "illustrative_hole_sweep":alternatives,
            "finished_hole_tolerance_verified":False,
            "assembly_orientation_verified":False,"physical_fit_verified":False}

def supervisor_dfm_screen():
    # Example rigid FR4 1oz manufacturing profile, NOT selected fab.
    # https://jlcpcb.com/capabilities/Capabilities (2026-12-06):
    # PTH finished hole +0.13/-0.08mm, nominal pad hole spacing 0.45mm,
    # minimum annular ring 0.18mm (2-layer) / 0.15mm (multilayer).
    # Treat hole spacing as edge-to-edge for conservative screening.
    # Additional assembly clearance 0.10mm and copper gap 0.15mm
    # are engineering targets, not datasheet/factory guarantees.
    lead=((.022*25.4)**2+(.020*25.4)**2)**.5
    profiles=[]
    for pitch in (1.27,2.54):
        for ring in (.18,.15):
            for clearance in (0,.10):
                minimum=lead+.08+clearance
                maximum=min(pitch-.45,pitch-.15-2*ring)
                profiles.append({"pitch_mm":pitch,"nominal_ring_mm":ring,
                    "assembly_clearance_target_mm":clearance,
                    "min_nominal_hole_mm":round(minimum,6),
                    "max_nominal_hole_mm":round(maximum,6),
                    "interval_margin_mm":round(maximum-minimum,6),
                    "nominal_interval_exists":maximum>minimum})
    require(len(profiles)==8,"U59 DFM profile count")
    require(not any(p["nominal_interval_exists"] for p in profiles if p["pitch_mm"]==1.27),
            "U59 straight-lead DFM conflict missed")
    require(all(p["nominal_interval_exists"] for p in profiles if p["pitch_mm"]==2.54),
            "U59 formed-lead nominal alternative missed")
    # The wider option is geometry only: lead forming must be qualified.
    # No actual pad stack, registration, body standoff, solder mask,
    # insertion tolerance or board vendor is approved by this screen.
    return {"profiles":profiles,"selected_footprint":False,
            "lead_forming_qualified":False,"fabrication_approved":False}

def supervisor_smd_screen(text):
    # DS11187F p9: 0.038in pitch, width E max .104in,
    # lead width B max .020in. KiCad standard SOT-23 top view.
    pattern=(r'\(pad\s+"?(\d+)"?\s+smd\s+\S+\s*'
             r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)\s*'
             r'\(size\s+([\d.]+)\s+([\d.]+)\)\s*'
             r'\(layers\s+([^)]*)\)')
    records=re.findall(pattern,text)
    require(len(records)==3 and {int(r[0]) for r in records}=={1,2,3}
            and len(re.findall(r'\(pad\s+',text))==3,"U59 SMD pad set")
    # KiCad 5 legacy and current library geometries, not a widened tolerance.
    # Current source: https://gitlab.com/kicad/libraries/kicad-footprints/-/blob/master/Package_TO_SOT_SMD.pretty/SOT-23.kicad_mod
    profiles=((1.0,.9,.8),(.9375,1.475,.6))
    expected={1:(-1,-.95),2:(-1,.95),3:(1,0)}
    pads={}
    for n,x,y,angle,w,h,layers in records:
        i=int(n)
        x,y,w,h=map(float,(x,y,w,h))
        require(x*expected[i][0]>0 and abs(y-expected[i][1])<=.001 and
                any(abs(abs(x)-cx)<=.001 for cx,_,_ in profiles),
                f"U59 SMD pin {i} position")
        require(any(all(abs(a-b)<=.001 for a,b in zip((abs(x),w,h),p))
                    for p in profiles),f"U59 SMD pin {i} pad profile")
        require(float(angle or 0)%180==0,f"U59 SMD pin {i} rotation")
        require(set(layers.replace('"','').split())=={"F.Cu","F.Paste","F.Mask"},
                f"U59 SMD pin {i} layers")
        require(w>0 and h>.020*25.4,f"U59 SMD pin {i} land width")
        require(abs(x)+w/2>.104*25.4/2,f"U59 SMD pin {i} radial reach")
        pads[i]=(x,y,w,h)
    require(len({(abs(x),w,h) for x,y,w,h in pads.values()})==1,"U59 mixed SMD pad profiles")
    gap=pads[2][1]-pads[1][1]-(pads[1][3]+pads[2][3])/2
    require(gap>=.15,"U59 SMD copper gap")
    return {"pad_centres_mm":{i:p[:2] for i,p in pads.items()},
            "pair_copper_gap_mm":round(gap,6),"lead_pitch_mm":.038*25.4,
            "marking_prefix":"QO","physical_solder_joint_verified":False,
            "assembly_orientation_verified":False}

def supervisor_pin_mismatches(pins):
    return [p for p,n in SUPERVISOR_PINS.items() if pins.get(("U59",p))!=n]

def supervisor_margin_us(rail_lag_us,delay_us):
    # Credit no synchronizer delay. rail_lag is measured from U59
    # threshold detection until the local Flash rail is valid/stable.
    require(rail_lag_us>=0 and delay_us>=0,"startup time domain")
    return delay_us-rail_lag_us-WAIT_NS//1000

def supervisor_screen(pins):
    bad=supervisor_pin_mismatches(pins)
    print("SUPERVISOR physical pin mismatches",bad)
    require(not bad,"U59 physical pinout mismatch")
    print("PASS U59 SOT-23 net connectivity; electrical startup remains OPEN")
    cases=0
    for delay in SUPERVISOR_DELAY_US:
        limit=delay-WAIT_NS//1000
        for lag in (0,limit-1,limit,limit+1,delay):
            margin=supervisor_margin_us(lag,delay)
            require((margin>=0)==(lag<=limit),"supervisor startup boundary")
            cases+=1
            print("SUPERVISOR CONDITIONAL",delay,lag,margin,"us")
    require(cases==10,"supervisor startup coverage")
    # Supply must exceed maximum trip level at U59, including drops.
    # At 4.75 V upstream and zero drop there is no guaranteed headroom.
    rail_cases=[]
    for source in (4750,5000,5250):
        for drop in (0,50,100):
            rail_cases.append({"source_mv":source,"drop_mv":drop,
                               "trip_headroom_mv":source-drop-SUPERVISOR_TRIP_MV[1]})
    require(len(rail_cases)==9,"supervisor supply coverage")
    return {"physical_pin_mismatches":bad,"physical_pinout_compatible":not bad,
            "trip_range_mv":SUPERVISOR_TRIP_MV,"release_delay_us":SUPERVISOR_DELAY_US,
            "conditional_min_delay_margin_us":supervisor_margin_us(0,SUPERVISOR_DELAY_US[0]),
            "conditional_supply_cases":rail_cases,
            "ce_oe_startup_qualified":False,"brownout_qualified":False,
            "startup_qualified":False}

def reject(fn,reason):
    try: fn()
    except ValueError as exc:
        require(reason in str(exc),f"unexpected negative: {exc}")
        print("PASS negative",str(exc))
    else: raise ValueError(f"missed negative {reason}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path)
    p.add_argument("rom",type=Path)
    p.add_argument("footprints",type=Path)
    p.add_argument("--manifest",required=True,type=Path)
    p.add_argument("--readback",type=Path)
    a=p.parse_args()
    data=read(a.netlist)
    topology(data)
    root=ET.parse(a.netlist).getroot()
    u59=next(c for c in root.findall("./components/comp") if c.get("ref")=="U59")
    require(u59.findtext("footprint")=="Package_TO_SOT_SMD:SOT-23",
            "U59 footprint")
    pin_names={int(n.get("pin")):n.get("pinfunction")
               for n in root.findall("./nets/net/node") if n.get("ref")=="U59"}
    require(pin_names=={1:"RESET#",2:"VDD",3:"VSS"},"U59 symbol pin names")
    print("PASS U59 symbol pin names and SOT-23 footprint assignment")
    smd_text=(a.footprints/"Package_TO_SOT_SMD.pretty"/"SOT-23.kicad_mod").read_text(encoding="utf-8")
    print("U59 installed pad records",re.findall(r'\(pad\s+[^\n]*\s*\(at\s+[^)]*\)\s*\(size\s+[^)]*\)',smd_text))
    smd=supervisor_smd_screen(smd_text)
    print("PASS U59 active SOT-23 mechanical screen",json.dumps(smd,sort_keys=True))
    swapped_smd=re.sub(r'(\(pad\s+)"?1"?(\s+smd)',r'\g<1>"99"\2',smd_text,count=1)
    reject(lambda:supervisor_smd_screen(swapped_smd),"U59 SMD pad set")
    reject(lambda:supervisor_smd_screen(re.sub(r'(\(pad\s+"?\d+"?\s+)smd',r'\g<1>thru_hole',smd_text,count=1)),"U59 SMD pad set")
    moved=re.sub(r'(\(pad\s+"?1"?\s+smd\s+\S+\s*\(at\s+)-[\d.]+',r'\g<1>0.1',smd_text,count=1)
    reject(lambda:supervisor_smd_screen(moved),"U59 SMD pin 1 position")
    # Preserve historical TO-92 comparison; it is not the active footprint.
    u59_text=(a.footprints/"Package_TO_SOT_THT.pretty"/"TO-92_Inline.kicad_mod").read_text(encoding="utf-8")
    u59_mechanical=supervisor_footprint_screen(u59_text)
    u59_dfm=supervisor_dfm_screen()
    print("PASS U59 illustrative DFM interval screen",json.dumps(u59_dfm,sort_keys=True))
    print("PASS U59 installed footprint mechanical screen",json.dumps(u59_mechanical,sort_keys=True))
    if not u59_mechanical["nominal_diagonal_clearance_positive"]:
        print("HISTORICAL TO-92 rejected: nominal hole smaller than maximum rectangular lead diagonal")
    reject(lambda:supervisor_footprint_screen(
        re.sub(r'(\(pad\s+"?2"?\s+thru_hole\s+\S+\s*\(at\s+)1\.27',r'\g<1>1.4',u59_text,count=1)),
        "U59 pin 2 pitch/order")
    reject(lambda:supervisor_footprint_screen(
        re.sub(r'(\(pad\s+"?1"?\s+thru_hole\s+)rect\b',r'\g<1>oval',u59_text,count=1)),
        "U59 pin1 pad marker")
    reject(lambda:supervisor_footprint_screen(u59_text.replace("thru_hole","smd",1)),
        "U59 plated pad set")

    comp=next(c for c in root.findall("./components/comp") if c.get("ref")=="U212")
    require(comp.findtext("footprint")==FOOTPRINT,"Flash footprint assignment")
    lib,name=FOOTPRINT.split(":")
    text=(a.footprints/(lib+".pretty")/(name+".kicad_mod")).read_text(encoding="utf-8")
    package(text)
    centres=geometry(text)
    points=courtyard_points(text)
    mechanical=mechanical_screen(centres,points)
    print("PASS PLCC32 datasheet dimensional axis screen",json.dumps(mechanical,sort_keys=True))
    print("PASS PLCC32 nominal front-side pad geometry, pitch and pin-1 position")
    print("PASS PLCC32 footprint exists, 32 numbered SMD pads and Flash pinout")
    image=a.rom.read_bytes()
    digest=readback(image,image)
    print("ROM",len(image),"bytes SHA256",digest)
    if a.readback:
        readback(image,a.readback.read_bytes())
        print("PASS supplied readback matches exact image; fixture provenance external")
    else:
        print("OPEN physical programmer readback; only synthetic comparison")
    for i in (0,0x20000,0x3ffff):
        wrong=bytearray(image)
        wrong[i]^=1
        reject(lambda:readback(image,wrong),f"0x{i:05x}")
    reject(lambda:readback(image,image[:-1]),"length")
    reject(lambda:package(text.replace('(pad "30"','(pad "29"',1)),"pad numbers")
    swapped=text.replace('(pad "1"','(pad "99"',1).replace('(pad "2"','(pad "1"',1).replace('(pad "99"','(pad "2"',1)
    reject(lambda:geometry(swapped),"PLCC pad 2 geometry")
    pad1=r'(\(pad\s+"1"\s+smd\s+\S+\s*\(at\s+)'
    reject(lambda:geometry(re.sub(pad1+r'[-\d.]+',r'\g<1>0.1',text,count=1)),"PLCC pad 1 geometry")
    reject(lambda:geometry(re.sub(pad1+r'[-\d.]+\s+[-\d.]+(?:\s+[-\d.]+)?\)',r'\g<1>0 -6.8375 90)',text,count=1)),"PLCC pad 1 rotation")
    reject(lambda:geometry(re.sub(r'(\(layers\s+[^)]*?)"?F\.Cu"?',r'\g<1>"B.Cu"',text,count=1)),"PLCC pad 1 layers")
    reject(lambda:courtyard_points(""),"PLCC courtyard lines")
    reject(lambda:mechanical_screen(centres,[(x*.9,y*.9) for x,y in points]),"PLCC courtyard axis clearance")
    reject(lambda:mechanical_screen(centres|{9:(-8,0),25:(8,0)},points),"PLCC pad radial projection")
    parts,pins,drivers=data
    for key,n,reason in (
        (("U212",30),"GND","address A17"),
        (("U212",31),"GND","power/control 31"),
        (("U59",2),"GND","supervisor supply"),
        (("U59",3),"+5V","supervisor supply"),
        (("U55",13),"+5V","startup chain POWER_GOOD_N"),
        (("U202",13),"+5V","raster POR source"),
    ):
        reject(lambda:topology((parts,pins|{key:n},drivers)),reason)
    supervisor=supervisor_screen(pins)
    # Exercise the pinout detector independently of the provisional topology.
    correct=pins|{("U59",p):n for p,n in SUPERVISOR_PINS.items()}
    require(supervisor_pin_mismatches(correct)==[],"correct D bondout rejected")
    require(supervisor_pin_mismatches(correct|{("U59",2):"GND",("U59",3):"+5V"})==[2,3],
            "reversed supervisor rails undetected")
    require(supervisor_pin_mismatches(correct|{("U59",1):"GND"})==[1],
            "incorrect reset pin undetected")
    reject(lambda:supervisor_margin_us(-1,150_000),"startup time domain")
    require(supervisor_margin_us(149_901,150_000)==-1,"late Flash rail undetected")
    print("PASS supervisor pinout and startup boundary controls")
    # Synthetic rail-valid and POR timestamps, ns. No selected
    # supervisor minimum delay or rail ramp is inferred from these.
    cases=0
    for valid in (0,25_000,100_000):
        for interval in (0,50_000,99_999,100_000,100_001,200_000):
            m=first_use_margin(valid,valid+interval)
            require((m>=0)==(interval>=WAIT_NS),"startup boundary")
            print("STARTUP CONDITIONAL",valid,valid+interval,m,"ns",
                  "within first-use screen" if m>=0 else "too early")
            cases+=1
    require(cases==18,"startup coverage")
    require(first_use_margin(100_000,50_000)<0,"POR before valid rail")
    a.manifest.write_text(json.dumps({
        "reference":"U212","model":MODEL,"footprint":FOOTPRINT,
        "nominal_pad_geometry_checked":True,"pin1_centre_mm":centres[1],
        "physical_package_fit_verified":False,"mechanical_axis_screen":mechanical,
        "bytes":len(image),"address_range":"0x00000..0x3ffff",
        "sha256":digest,"physical_readback_verified":False,
        "power_up_to_read_ns":WAIT_NS,"hardware_programming_approved":False,
        "startup_qualified":False,"supervisor_screen":supervisor,
        "supervisor_active_smd_screen":smd,"supervisor_footprint_screen":u59_mechanical,
        "supervisor_dfm_screen":u59_dfm,"legacy_to92_fields_historical":True},indent=2)+"\n")
    print("OPEN physical J-lead contact, full courtyard polygon/assembly tolerances and orientation, supply ramp, supervisor U59, CE/OE during startup, physical program/readback")
    print("PASS raster67 Flash provisioning screen; fabrication BLOCKED")

if __name__=="__main__": main()
