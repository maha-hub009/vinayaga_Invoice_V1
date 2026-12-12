"""Invoice maths. Pure Python + Decimal (no Django), so it is easy to test and audit.

Rules
- line amount      = quantity x unit price                      (rounded to paise, half-up)
- discount         = percent of line amount, or a fixed amount  (never more than the line amount)
- taxable amount   = line amount - discount
- intra-state      : CGST = SGST = taxable x (rate / 2) %, each rounded per line
- inter-state      : IGST = taxable x rate %, rounded per line
- invoice total    = sum of line totals, then rounded to the nearest rupee (round-off shown separately)
"""
from decimal import ROUND_HALF_UP, Decimal

from apps.core.money import D, money

ZERO = Decimal("0.00")
ROUND_TO_RUPEE = True
MAX_LINES = 100


class CalculationError(ValueError):
    pass


def _dec(value, label):
    try:
        d = D(value)
    except ValueError:
        raise CalculationError(f"{label} must be a number.")
    if not d.is_finite():
        raise CalculationError(f"{label} must be a number.")
    return d


def calculate_line(*, quantity, unit_price, gst_rate, intra_state, discount_type="", discount_value=0):
    qty = _dec(quantity, "Quantity")
    price = _dec(unit_price, "Unit price")
    rate = _dec(gst_rate, "GST rate")
    disc_value = _dec(discount_value or 0, "Discount")

    if qty <= 0:
        raise CalculationError("Quantity must be greater than zero.")
    if price < 0:
        raise CalculationError("Unit price cannot be negative.")
    if not Decimal(0) <= rate <= Decimal(100):
        raise CalculationError("GST rate must be between 0 and 100.")
    if disc_value < 0:
        raise CalculationError("Discount cannot be negative.")

    gross = money(qty * price)
    discount_type = discount_type or ""
    if discount_type == "percent":
        if disc_value > 100:
            raise CalculationError("A percentage discount cannot exceed 100%.")
        discount = money(gross * disc_value / 100)
    elif discount_type == "amount":
        discount = money(disc_value)
        if discount > gross:
            raise CalculationError("Discount cannot exceed the line amount.")
    elif discount_type == "":
        if disc_value != 0:
            raise CalculationError("Choose a discount type (percent or amount).")
        discount = ZERO
    else:
        raise CalculationError("Discount type must be 'percent' or 'amount'.")

    taxable = money(gross - discount)
    if intra_state:
        half = money(taxable * rate / 200)
        cgst, sgst, igst = half, half, ZERO
    else:
        cgst, sgst, igst = ZERO, ZERO, money(taxable * rate / 100)

    return {
        "line_amount": gross,
        "discount_amount": discount,
        "taxable_amount": taxable,
        "cgst_amount": cgst,
        "sgst_amount": sgst,
        "igst_amount": igst,
        "line_total": money(taxable + cgst + sgst + igst),
    }


def calculate_invoice(lines, intra_state, round_to_rupee=ROUND_TO_RUPEE):
    """`lines`: iterable of dicts with quantity, unit_price, gst_rate and optional discount_*."""
    lines = list(lines)
    if len(lines) > MAX_LINES:
        raise CalculationError(f"An invoice can have at most {MAX_LINES} line items.")
    results = []
    for index, line in enumerate(lines, start=1):
        try:
            results.append(
                calculate_line(
                    quantity=line.get("quantity"),
                    unit_price=line.get("unit_price"),
                    gst_rate=line.get("gst_rate"),
                    discount_type=line.get("discount_type", ""),
                    discount_value=line.get("discount_value", 0),
                    intra_state=intra_state,
                )
            )
        except CalculationError as exc:
            raise CalculationError(f"Line {index}: {exc}")

    def total(key):
        return money(sum((r[key] for r in results), ZERO))

    taxable_total = total("taxable_amount")
    cgst, sgst, igst = total("cgst_amount"), total("sgst_amount"), total("igst_amount")
    total_tax = money(cgst + sgst + igst)
    before_round = money(taxable_total + total_tax)
    grand = Decimal(before_round.quantize(Decimal("1"), rounding=ROUND_HALF_UP)) if round_to_rupee else before_round
    grand = money(grand)
    return {
        "lines": results,
        "subtotal": total("line_amount"),
        "total_discount": total("discount_amount"),
        "taxable_total": taxable_total,
        "cgst_total": cgst,
        "sgst_total": sgst,
        "igst_total": igst,
        "total_tax": total_tax,
        "round_off": money(grand - before_round),
        "grand_total": grand,
    }
