"""Synthetic USER1 snapshots. No JTAG hardware needed."""
from contextlib import redirect_stdout
from io import StringIO
import unittest

from check import report


def sample(status, cycles):
    return 0x53354344 | status << 32 | cycles << 64


class Preflight(unittest.TestCase):
    def setUp(self):
        status = 1 | 8 | 0xf000 | 23 << 15
        self.good = [(0, sample(status, 0xfffffff0)), (1000, sample(status, 49999984))]
        self.out = StringIO()
        stream = redirect_stdout(self.out)
        stream.__enter__()
        self.addCleanup(stream.__exit__, None, None, None)

    def test_counter_wrap(self):
        report(self.good, True)
        self.assertIn("50.00 MHz", self.out.getvalue())

    def test_both_snapshots(self):
        for index in (0, 1):
            for bit in (0, 32, 33, 35, 44, 45, 46, 47):
                rows = self.good.copy()
                t, v = rows[index]
                rows[index] = t, v ^ (1 << bit)
                with self.subTest(index=index, bit=bit), self.assertRaises(ValueError):
                    report(rows, True)

    def test_stopped_and_invalid_time(self):
        for t in (0, 1000):
            with self.assertRaises(ValueError):
                report([self.good[0], (t, self.good[0][1])], True)

    def test_running_guest_diagnostic(self):
        report([(t, v ^ (1 << 46)) for t, v in self.good])
