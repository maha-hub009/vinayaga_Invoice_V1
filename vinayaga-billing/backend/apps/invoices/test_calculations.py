from decimal import Decimal
from unittest import TestCase

from apps.invoices.services.calculations import CalculationError, calculate_invoice, calculate_line

D = Decimal


def line(**kw):
    base = dict(quantity="2", unit_price="1000", gst_rate="18", intra_state=True)
    base.update(kw)
    return calculate_line(**base)


class LineTests(TestCase):
    def test_intra_state_splits_cgst_sgst(self):
        r = line()
        self.assertEqual(r["line_amount"], D("2000.00"))
        self.assertEqual((r["cgst_amount"], r["sgst_amount"], r["igst_amount"]), (D("180.00"), D("180.00"), D("0.00")))
        self.assertEqual(r["line_total"], D("2360.00"))

    def test_inter_state_uses_igst(self):
        r = line(intra_state=False)
        self.assertEqual((r["cgst_amount"], r["sgst_amount"], r["igst_amount"]), (D("0.00"), D("0.00"), D("360.00")))
        self.assertEqual(r["line_total"], D("2360.00"))

    def test_percent_discount_reduces_taxable_value(self):
        r = line(discount_type="percent", discount_value="10")
        self.assertEqual(r["discount_amount"], D("200.00"))
        self.assertEqual(r["taxable_amount"], D("1800.00"))
        self.assertEqual(r["cgst_amount"], D("162.00"))
        self.assertEqual(r["line_total"], D("2124.00"))

    def test_amount_discount(self):
        r = line(discount_type="amount", discount_value="500")
        self.assertEqual(r["taxable_amount"], D("1500.00"))

    def test_discount_cannot_exceed_line(self):
        with self.assertRaises(CalculationError):
            line(discount_type="amount", discount_value="2000.01")
        with self.assertRaises(CalculationError):
            line(discount_type="percent", discount_value="100.5")
        self.assertEqual(line(discount_type="percent", discount_value="100")["line_total"], D("0.00"))

    def test_discount_needs_a_type(self):
        with self.assertRaises(CalculationError):
            line(discount_value="5")

    def test_zero_rate_is_valid(self):
        r = line(gst_rate="0")
        self.assertEqual(r["line_total"], D("2000.00"))

    def test_fractional_quantity_and_rounding(self):
        r = line(quantity="1.5", unit_price="33.33", gst_rate="5")
        self.assertEqual(r["line_amount"], D("50.00"))  # 49.995 -> half-up
        self.assertEqual(r["cgst_amount"], D("1.25"))

    def test_rejects_invalid_inputs(self):
        for bad in (
            dict(quantity="0"), dict(quantity="-1"), dict(unit_price="-0.01"), dict(gst_rate="101"),
            dict(gst_rate="-1"), dict(quantity="abc"), dict(quantity="NaN"), dict(discount_type="weird"),
            dict(discount_type="amount", discount_value="-1"),
        ):
            with self.assertRaises(CalculationError, msg=str(bad)):
                line(**bad)

    def test_no_float_drift(self):
        r = line(quantity="3", unit_price="0.10", gst_rate="0")
        self.assertEqual(r["line_amount"], D("0.30"))


class InvoiceTests(TestCase):
    def test_totals_add_up(self):
        calc = calculate_invoice(
            [
                dict(quantity="2", unit_price="1000", gst_rate="18"),
                dict(quantity="1", unit_price="500", gst_rate="5"),
            ],
            intra_state=True,
        )
        self.assertEqual(calc["subtotal"], D("2500.00"))
        self.assertEqual(calc["taxable_total"], D("2500.00"))
        self.assertEqual(calc["cgst_total"], D("192.50"))
        self.assertEqual(calc["sgst_total"], D("192.50"))
        self.assertEqual(calc["total_tax"], D("385.00"))
        self.assertEqual(calc["grand_total"], D("2885.00"))
        self.assertEqual(calc["round_off"], D("0.00"))

    def test_round_off_down_and_up(self):
        down = calculate_invoice([dict(quantity="1", unit_price="100.10", gst_rate="5")], True)
        self.assertEqual(down["grand_total"], D("105.00"))
        self.assertEqual(down["round_off"], D("-0.10"))
        up = calculate_invoice([dict(quantity="1", unit_price="105.50", gst_rate="0")], True)
        self.assertEqual(up["grand_total"], D("106.00"))
        self.assertEqual(up["round_off"], D("0.50"))

    def test_can_disable_rounding(self):
        calc = calculate_invoice([dict(quantity="1", unit_price="100.10", gst_rate="5")], True, round_to_rupee=False)
        self.assertEqual(calc["grand_total"], D("105.10"))
        self.assertEqual(calc["round_off"], D("0.00"))

    def test_error_names_the_line(self):
        with self.assertRaisesRegex(CalculationError, "Line 2"):
            calculate_invoice([dict(quantity="1", unit_price="1", gst_rate="0"), dict(quantity="0", unit_price="1", gst_rate="0")], True)

    def test_limit_on_lines(self):
        lines = [dict(quantity="1", unit_price="1", gst_rate="0")] * 101
        with self.assertRaises(CalculationError):
            calculate_invoice(lines, True)

    def test_empty_invoice_is_zero(self):
        self.assertEqual(calculate_invoice([], True)["grand_total"], D("0.00"))

    def test_lines_sum_to_invoice(self):
        lines = [dict(quantity="3", unit_price="19.99", gst_rate="12", discount_type="percent", discount_value="7.5")] * 7
        calc = calculate_invoice(lines, False)
        self.assertEqual(calc["igst_total"], sum(l["igst_amount"] for l in calc["lines"]))
        self.assertEqual(calc["taxable_total"], sum(l["taxable_amount"] for l in calc["lines"]))
