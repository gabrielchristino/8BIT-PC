"""Screen integer divider choices against VGA DMT ID 04h reference timing."""

from fractions import Fraction
import unittest


CPU_HZ = 6_250_000
DMT_PIXEL_HZ = 25_175_000
DMT_HORIZONTAL = (640, 16, 96, 48)  # Visible, front with border, sync, back with border.
HORIZONTAL = (159, 4, 24, 12)
LINES = 525


def line_error(total):
    return Fraction(CPU_HZ * sum(DMT_HORIZONTAL), total * DMT_PIXEL_HZ) - 1


class VgaTiming(unittest.TestCase):
    def test_nearest_integer_rate(self):
        total = sum(HORIZONTAL)
        self.assertEqual(total, 199)
        self.assertEqual(min(range(196, 202), key=lambda ticks: abs(line_error(ticks))), total)
        self.assertLess(abs(line_error(total)), Fraction(5, 1000))
        # DMT 04h's clock tolerance is a reference screen for frequency.
        # The prior software raster at 200 ticks exceeds it at this clock.
        self.assertGreater(abs(line_error(200)), Fraction(5, 1000))
        print(f"VGA H={CPU_HZ / total:.3f}Hz V={CPU_HZ / (total * LINES):.6f}Hz "
              f"line-rate error={float(line_error(total)) * 100:.6f}%")

    def test_nearest_porches_and_sync(self):
        expected = tuple(round(Fraction(pixels * CPU_HZ, DMT_PIXEL_HZ)) for pixels in DMT_HORIZONTAL)
        self.assertEqual(expected, HORIZONTAL)
        self.assertEqual(sum((480, 10, 2, 33)), LINES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
