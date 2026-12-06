# SPDX-License-Identifier: Apache-2.0
"""Exercise extended numeric constants at the NI heap and XML reader boundaries."""

from decimal import Decimal, localcontext
from fractions import Fraction
from io import BytesIO
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vendor" / "pylabview"))
from pylabview.LVdatatype import TD_FULL_TYPE, numericToStringUnequivocal, stringUnequivocalToNumeric
from pylabview.LVheap import HeapNodeTDDataFill


class ExtendedConstantTests(unittest.TestCase):
    def test_saved_physical_constants(self):
        for bits in ("3F90B860BDE023111330000000000000", "401B1DE784A000000000000000000000"):
            with self.subTest(bits=bits), localcontext() as ctx:
                ctx.prec = 7
                raw = bytes.fromhex(bits)
                value = HeapNodeTDDataFill.parseRSRCContentDirect(BytesIO(raw), TD_FULL_TYPE.UnitFloatExt)
                word = int(bits, 16)
                fraction = (1 << 112) + (word & ((1 << 112) - 1))
                expected = Fraction(fraction) * Fraction(2) ** ((word >> 112) - 16383 - 112)
                self.assertEqual(Fraction(value), expected)
                text = numericToStringUnequivocal(value, TD_FULL_TYPE.UnitFloatExt)
                restored = stringUnequivocalToNumeric(text, TD_FULL_TYPE.UnitFloatExt)
                self.assertEqual(HeapNodeTDDataFill.prepareRSRCContentDirect(restored, TD_FULL_TYPE.UnitFloatExt), raw)

    def test_special_values_and_boundaries(self):
        fraction_mask = (1 << 112) - 1
        for sign in (0, 1 << 127):
            for exponent, fraction in ((0, 0), (0, 1), (0, fraction_mask), (1, 0),
                                       (0x7ffe, fraction_mask), (0x7fff, 0),
                                       (0x7fff, 1), (0x7fff, (1 << 111) + 7)):
                bits = (sign | (exponent << 112) | fraction).to_bytes(16, "big")
                value = HeapNodeTDDataFill.parseRSRCContentDirect(BytesIO(bits), TD_FULL_TYPE.NumFloatExt)
                self.assertEqual(value.is_signed(), bool(sign))
                if exponent == 0:
                    self.assertEqual(Fraction(value), Fraction((-1 if sign else 1) * fraction, 1 << 16494))
                if exponent == 0x7fff:
                    self.assertEqual(value.is_infinite(), fraction == 0)
                    self.assertEqual(value.is_snan(), 0 < fraction < (1 << 111))
                self.assertEqual(HeapNodeTDDataFill.prepareRSRCContentDirect(value, TD_FULL_TYPE.NumFloatExt), bits)
        with self.assertRaises(EOFError):
            HeapNodeTDDataFill.parseRSRCContentDirect(BytesIO(bytes(15)), TD_FULL_TYPE.UnitFloatExt)

    def test_round_half_to_even(self):
        with localcontext() as ctx:
            ctx.prec = 150
            for steps, expected in ((1, 0), (3, 2)):
                value = Decimal(1) + Decimal(steps) * Decimal(2) ** -113
                bits = HeapNodeTDDataFill.prepareRSRCContentDirect(value, TD_FULL_TYPE.NumFloatExt)
                self.assertEqual(int.from_bytes(bits, "big"), (16383 << 112) + expected)


if __name__ == "__main__":
    unittest.main()
