"""Partial timing screening, NOT qualification. ns; Rev9 registered windows."""
import csv
from pathlib import Path

def margins(tick, wp, dw, oe, hz):
    return {
        "write_pulse": tick + 4 - 11.5 - wp - 1,
        "write_data_setup": tick + 4 - 11.5 - 10.5 - dw - 1,
        "read_oe_to_capture": 2*tick + 4 - 2.5 - 11.5 - oe - 5 - 14.1 - 1,
        "read_to_write_turnaround": 2*tick + 4 - 13 - hz - 1,
    }

def main():
    rows = []
    for tick in (32, 40, 50, 60, 64, 80, 100):
        for name, vals in (("CY7C199 Rev9 assumptions", (9,9,7,7)), ("AS6C4008-55", (45,25,30,20))):
            m = margins(tick, *vals)
            rows.append(dict(part=name, tick_ns=tick, cpu_mhz=200/tick, **m, screen_pass=min(m.values())>0))
    assert margins(32,45,25,30,20)["write_pulse"] == -21.5
    assert margins(32,45,25,30,20)["write_data_setup"] == -12
    assert min(margins(32,9,9,7,7).values()) > 0
    assert min(margins(60,45,25,30,20).values()) > 0
    p=Path("reports"); p.mkdir(exist_ok=True)
    with (p/"sram-screen.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for row in rows: print(row)
    print("Screen only: address/CE timing, hold, load, voltage, full logic and VGA remain unqualified.")

if __name__ == "__main__": main()
