#!/usr/bin/env python3
"""JTAG-side debug for designs/soc-s5: PCIe link, DDR3 calibration, guest reset, TLP and memory counters."""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools"))
from jtagdr import read_dr, words  # noqa: E402

def report(samples, preflight=False):
    (t0, a), (t1, b) = samples
    wa, w = words(a, 24), words(b, 24)
    if any(row[0] != 0x53354344 for row in (wa, w)):
        raise ValueError("unexpected S5 USER1 signature")
    if t1 <= t0:
        raise ValueError("invalid sample interval")
    cycles = (w[2] - wa[2]) & 0xFFFFFFFF
    st = w[1]
    print(f"pcie: lnk_up={st & 1} user_reset={(st >> 1) & 1} ltssm=0x{(st >> 4) & 0x3F:02x} "
          f"mem_enable={(st >> 10) & 1} bus_master={(st >> 11) & 1}")
    print(f"ddr3: pll_locked={(st >> 3) & 1} calib_complete={(st >> 12) & 1} ram_ready={(st >> 13) & 1} "
          f"calibration state={(st >> 15) & 0x1F}")
    print(f"guest_reset={(st >> 14) & 1}  SoC clock {cycles / ((t1 - t0) * 1000):.2f} MHz")
    print(f"RX TLPs {w[3]}  TX TLPs {w[4]}  wishbone requests {w[5]} acks {w[6]}")
    if preflight:
        for n, row in enumerate((wa, w), 1):
            status = row[1]
            if not status & 1 or status & 2:
                raise ValueError(f"sample {n}: PCIe link down or in reset")
            for bit, label in [(3, "PLL lock"), (12, "calibration"), (13, "RAM ready"), (14, "guest reset")]:
                if not status & (1 << bit):
                    raise ValueError(f"sample {n}: missing {label}")
            if (status >> 15) & 31 != 23:
                raise ValueError(f"sample {n}: DDR3 calibration state is not 23")
        if not cycles:
            raise ValueError("SoC counter did not advance")
        print("S5 preflight passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="require a ready card with guest held in reset")
    args = parser.parse_args()
    try:
        report(read_dr(bits=768, count=2, gap_ms=1000), args.preflight)
    except ValueError as error:
        sys.exit(str(error))
