"""Screen normalized scope captures; synthetic self-tests are NOT PSU data."""
import argparse
import csv
import math
import unittest
from dataclasses import dataclass, replace

# Existing engineering allocations, not guarantees of a selected source.
EMERGENCY_HIGH = 4.941077434887237
FLOOR, CEILING = 4.75, 5.25
WINDOW_NS, DRAIN_NS = 3320., 1320.


@dataclass(frozen=True)
class Sample:
    time_ns: float
    local_v: float
    pg_v: float
    run: int
    ce_n: int
    we_n: int


def require(ok, message):
    if not ok:
        raise ValueError(message)


def screen(rows, mode, voltage_error, time_error):
    """One event; calibrated digitals and uncertainty supplied by operator.

    A sample screen cannot exclude unsampled glitches, prove thresholds,
    qualify startup, or replace analog probe/clock/address/DQ inspection.
    """
    require(mode in ('warning', 'emergency'), 'unknown mode')
    require(math.isfinite(voltage_error) and 0 <= voltage_error <= .020,
            'voltage uncertainty outside screen allocation')
    require(math.isfinite(time_error) and 0 <= time_error <= 1.,
            'time uncertainty outside screen allocation')
    require(len(rows) >= 2, 'empty capture')
    for i, x in enumerate(rows):
        require(all(math.isfinite(v) for v in (x.time_ns, x.local_v, x.pg_v)), 'nonfinite sample')
        require(all(v in (0, 1) for v in (x.run, x.ce_n, x.we_n)), 'unknown digital level')
        require(x.local_v + voltage_error <= CEILING, 'local overvoltage')
        if i:
            require(0 < x.time_ns-rows[i-1].time_ns <= 2.001, 'sample gap/order')
    require(rows[0].pg_v-voltage_error >= 2.4 and rows[0].run == 1
            and rows[0].ce_n == 0 and rows[0].local_v-voltage_error > EMERGENCY_HIGH,
            'missing energized precondition')
    # At the first sample not definitely above a threshold, use the
    # previous sample time as the pessimistic beginning of the crossing.
    def crossing(threshold):
        i = next((i for i,x in enumerate(rows) if x.local_v-voltage_error <= threshold), None)
        require(i is not None and i > 0, 'missing local threshold crossing')
        return i
    em, floor = crossing(EMERGENCY_HIGH), crossing(FLOOR)
    require(em < floor, 'emergency and logic floor unresolved')
    safe = rows[:floor]  # do not interpret digital samples below rated rail
    require(any(not x.we_n and not x.ce_n and x.run for x in rows[:em]),
            'no active STORE witness before emergency threshold')
    idle = lambda x: not x.run and x.ce_n and x.we_n
    last_busy = max((i for i,x in enumerate(safe) if not idle(x)), default=-1)
    require(last_busy+1 < len(safe), 'emergency inhibit not observed above floor')
    emergency_margin = safe[-1].time_ns-safe[last_busy+1].time_ns-2*time_error
    require(emergency_margin > 0, 'no measured emergency margin')
    result = {'emergency_margin_ns': emergency_margin}
    if mode == 'emergency':
        require(all(x.pg_v-voltage_error >= 2.4 for x in safe), 'not an independent local fault')
        return result
    low = next((i for i,x in enumerate(rows) if x.pg_v+voltage_error <= .4), None)
    require(low is not None and 0 < low < em, 'no definite PWR_OK warning before emergency')
    require(any(not x.we_n and not x.ce_n and x.run for x in rows[:low]),
            'no STORE witness before warning')
    require(rows[low].time_ns-rows[0].time_ns >= 160., 'short prewarning capture')
    require(all(x.pg_v+voltage_error <= .4 for x in rows[low:floor]), 'warning not held low')
    window = rows[em-1].time_ns-rows[low].time_ns-2*time_error
    require(window >= WINDOW_NS, 'insufficient local warning window')
    last_running = max((i for i in range(low,em) if rows[i].run or not rows[i].we_n), default=low-1)
    require(last_running+1 < em, 'no orderly drain before emergency')
    # Earliest plausible warning: last definitely-high sample before low.
    high = max(i for i in range(low) if rows[i].pg_v-voltage_error >= 2.4)
    drain = rows[last_running+1].time_ns-rows[high].time_ns+2*time_error
    require(drain <= DRAIN_NS, 'orderly drain too slow')
    require(all(not x.run and x.we_n for x in rows[last_running+1:floor]), 'execution resumed')
    require(all(not x.ce_n for x in rows[:em]), 'CE interrupted before emergency threshold')
    result.update(window_ns=window, drain_ns=drain)
    return result


def fixture(emergency=False):
    # Deliberately fabricated samples to exercise the checker only.
    return [Sample(t, 5.10-max(0,t-4000)*.0001,
                   5. if emergency or t<200 else 0.,
                   int(t<(5700 if emergency else 650)),
                   int(t>=5700), int(not (60<=t<92 or 220<=t<252)))
            for t in range(0,8001,2)]


@dataclass(frozen=True)
class WriteSample:
    time_ns: float
    local_v: float
    ce_n: int
    we_n: int
    oe_n: int
    address: int
    dq: int | None


def write_screen(rows, voltage_error, time_error):
    """Conservative sampled SRAM write-window screen; not analog signoff."""
    def require(ok, msg):
        if not ok: raise ValueError(msg)
    require(math.isfinite(voltage_error) and 0 <= voltage_error <= .020, 'voltage error')
    require(math.isfinite(time_error) and 0 <= time_error <= 1., 'time error')
    require(len(rows) >= 3, 'short record')
    for i,x in enumerate(rows):
        require(math.isfinite(x.time_ns) and math.isfinite(x.local_v), 'nonfinite sample')
        require(all(type(v) is int and v in (0,1) for v in (x.ce_n,x.we_n,x.oe_n)), 'control level')
        require(type(x.address) is int and 0 <= x.address < 32768, 'address range')
        require(x.dq is None or type(x.dq) is int and 0 <= x.dq < 256, 'data range')
        if i: require(0 < x.time_ns-rows[i-1].time_ns <= 2.001, 'sample gap/order')
    active=lambda x: x.ce_n==0 and x.we_n==0
    require(not active(rows[0]) and not active(rows[-1]), 'truncated write')
    results=[]
    for start in range(1,len(rows)):
        if not active(rows[start]) or active(rows[start-1]): continue
        end=next(i for i in range(start+1,len(rows)) if not active(rows[i]))
        a,d=rows[start].address,rows[end-1].dq
        require(d is not None, 'unknown end data')
        require(all(x.address==a for x in rows[start-1:end+1]), 'address changed at write')
        require(rows[end].dq==d, 'data not observed through termination')
        require(all(4.75<=x.local_v-voltage_error and x.local_v+voltage_error<=5.25 for x in rows[start-1:end+1]), 'write outside system rail')
        def suffix(field,value):
            i=end-1
            while i>0 and getattr(rows[i-1],field)==value and 4.75<=rows[i-1].local_v-voltage_error and rows[i-1].local_v+voltage_error<=5.25: i-=1
            if field=='dq': i=max(i,start)
            return i
        def span(i): return rows[end-1].time_ns-rows[i].time_ns-2*time_error
        aw,cw,wp,dw=(span(suffix(k,v)) for k,v in [('address',a),('ce_n',0),('we_n',0),('dq',d)])
        require(aw>=12 and cw>=12 and wp>=10 and dw>=8, 'write timing margin')
        if rows[start-1].ce_n==0 and any(x.oe_n==0 for x in rows[start-1:end]):
            require(wp>16, 'WE/OE turnaround allocation')
        results.append({'end':'CE' if rows[end].ce_n else 'WE','address':a,'data':d,'aw_ns':aw,'cw_ns':cw,'wp_ns':wp,'dw_ns':dw})
    require(bool(results),'no complete write witness')
    return results


def write_fixture(ce_end=False):
    return [WriteSample(t,5.,int(t<20 or (ce_end and t>=50)),int(t<16 or (not ce_end and t>=50)),1,0x1234,0xA5 if t>=28 else None) for t in range(0,61,2)]


def write_selftest():
    for ce_end in (False,True):
        result,=write_screen(write_fixture(ce_end),.01,.5)
        assert result['end']==('CE' if ce_end else 'WE')
    rows=write_fixture()
    oe_low=[replace(x,ce_n=0,oe_n=0,we_n=int(not 20<=x.time_ns<50)) for x in rows]
    assert write_screen(oe_low,.01,.5)[0]['wp_ns']>16
    bad=[rows[10:], rows[:15]+rows[16:],
         [replace(x,address=7) if x.time_ns==30 else x for x in rows],
         [replace(x,dq=0x11) if x.time_ns==46 else x for x in rows],
         [replace(x,dq=None) if x.time_ns==50 else x for x in rows],
         [replace(x,local_v=4.74) if x.time_ns==36 else x for x in rows],
         [replace(x,we_n=1) for x in rows],
         [replace(x,we_n=1) if x.time_ns>=28 else x for x in rows],
         [replace(x,dq=256) if x.time_ns==40 else x for x in rows],
         [replace(x,we_n=1) if x.time_ns>=38 else x for x in oe_low]]
    for data in bad:
        try: write_screen(data,.01,.5)
        except ValueError: pass
        else: raise AssertionError('bad write capture accepted')
    print('SRAM_CAPTURE_SYNTHETIC_WRITES 3 positives 10 negatives; physical qualification BLOCKED')


class CaptureContract(unittest.TestCase):
    def test_sram_write_capture(self):
        write_selftest()

    def test_warning(self):
        r=screen(fixture(),'warning',.01,1.)
        self.assertGreater(r['window_ns'],3320)
        self.assertLess(r['drain_ns'],1320)
        print('ATX_CAPTURE_SYNTHETIC_WARNING',r)

    def test_independent_emergency(self):
        r=screen(fixture(True),'emergency',.01,1.)
        self.assertGreater(r['emergency_margin_ns'],0)
        print('ATX_CAPTURE_SYNTHETIC_EMERGENCY',r)

    def test_negative(self):
        rows=fixture()
        bad=[('insufficient local warning window', [replace(x,local_v=5.10-max(0,x.time_ns-1000)*.0001) for x in rows]),
             ('orderly drain too slow', [replace(x,run=int(x.time_ns<1800)) for x in rows]),
             ('emergency inhibit not observed', [replace(x,ce_n=0) for x in rows]),
             ('sample gap/order', rows[:50]+rows[51:]),
             ('no active STORE witness', [replace(x,we_n=1) for x in rows]),
             ('warning not held low', [replace(x,pg_v=5.) if x.time_ns==1000 else x for x in rows]),
             ('execution resumed', [replace(x,run=1) if x.time_ns==6000 else x for x in rows]),
             ('local overvoltage', [replace(rows[0],local_v=5.26)]+rows[1:])]
        # Keep CE/idle visible before the floor in the short-window mutant.
        bad[0]=(bad[0][0],[replace(x,ce_n=int(x.time_ns>=2700)) for x in bad[0][1]])
        for reason,data in bad:
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(ValueError,reason):
                    screen(data,'warning',.01,1.)
        with self.assertRaisesRegex(ValueError,'not an independent local fault'):
            screen(rows,'emergency',.01,1.)
        print('ATX_CAPTURE_SYNTHETIC_NEGATIVES',len(bad)+1)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture')
    p.add_argument('--write-capture',help='normalized SRAM CSV, separate sampled write-window screen')
    p.add_argument('--mode',choices=('warning','emergency'))
    p.add_argument('--voltage-error',type=float)
    p.add_argument('--time-error-ns',type=float)
    args=p.parse_args()
    if args.capture and args.write_capture:
        p.error('select one capture type')
    if args.write_capture:
        if None in (args.voltage_error,args.time_error_ns):
            p.error('capture requires instrument uncertainty allocations')
        with open(args.write_capture,newline='',encoding='utf-8-sig') as handle:
            data=[WriteSample(float(x['time_ns']),float(x['local_v']),int(x['ce_n']),int(x['we_n']),int(x['oe_n']),int(x['address'],0),int(x['dq'],0) if x['dq'].strip() else None) for x in csv.DictReader(handle)]
        print('SRAM_CAPTURE_SCREEN_ONLY',write_screen(data,args.voltage_error,args.time_error_ns))
    elif args.capture:
        if None in (args.mode,args.voltage_error,args.time_error_ns):
            p.error('capture requires mode and instrument uncertainty allocations')
        with open(args.capture,newline='',encoding='utf-8-sig') as handle:
            data=[Sample(float(x['time_ns']),float(x['local_v']),float(x['pg_v']),
                         int(x['run']),int(x['ce_n']),int(x['we_n'])) for x in csv.DictReader(handle)]
        print('ATX_CAPTURE_SCREEN_ONLY',screen(data,args.mode,args.voltage_error,args.time_error_ns))
    else:
        unittest.main(argv=['capture-self-test'],verbosity=2)
