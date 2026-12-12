from decimal import Decimal
from unittest import TestCase

from .gst import gstin_checksum_char, is_valid_gstin
from .money import D, money


class GstinTests(TestCase):
    def test_corrected_company_gstin_is_valid(self):
        self.assertTrue(is_valid_gstin("33ARYPB5059M1Z8"))

    def test_gstin_from_spec_fails_checksum(self):
        self.assertFalse(is_valid_gstin("33ARYPB5059MIZ8"))

    def test_lowercase_and_spaces_are_normalised(self):
        self.assertTrue(is_valid_gstin(" 33arypb5059m1z8 "))

    def test_rejects_bad_format_and_state(self):
        self.assertFalse(is_valid_gstin(""))
        self.assertFalse(is_valid_gstin("33ARYPB5059M1Z"))
        self.assertFalse(is_valid_gstin("99ARYPB5059M1Z8"))

    def test_checksum_char(self):
        self.assertEqual(gstin_checksum_char("33ARYPB5059M1Z"), "8")


class MoneyTests(TestCase):
    def test_half_up_rounding(self):
        self.assertEqual(money("2.675"), Decimal("2.68"))
        self.assertEqual(money("2.674"), Decimal("2.67"))

    def test_no_float_drift(self):
        self.assertEqual(money(D("0.1") + D("0.2")), Decimal("0.30"))

    def test_invalid_value(self):
        with self.assertRaises(ValueError):
            D("abc")
